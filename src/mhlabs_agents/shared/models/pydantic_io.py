from __future__ import annotations

from typing import Annotated, Any, Literal
from datetime import datetime
from uuid6 import uuid7
from pydantic import BaseModel, Field, ConfigDict, model_validator

from ..constants import (
    WORKFLOW_MODE_SUPERVISOR_DECIDES,
    VALID_WORKFLOW_MODES,
    ERR_WORKFLOW_MODE_INVALID,
    ACTIVITY_TYPE_MESSAGE,
    ACTIVITY_TYPE_TYPING,
    CHANNEL_ROLE_USER,
    CHANNEL_ROLE_ASSISTANT,
    STREAM_EVENT_DONE,
)
from .activity import Activity, ChannelAccount, ConversationAccount


class AgentInput(BaseModel):
    messages: list[dict[str, Any]]
    thread_id: str = Field(default_factory=lambda: str(uuid7()))
    trace_id: str = Field(default_factory=lambda: str(uuid7()))
    context: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    model_config = ConfigDict(extra="allow")

    def validated_payload(self, input_schema: type[BaseModel] | None) -> BaseModel | None:
        """
        Optional strict-validation hook. If the calling agent declares an
        input_schema (a Pydantic model describing the shape it actually expects,
        distinct from this envelope's generic context/metadata dicts), this validates
        self.context against it and returns the parsed model, raising the model's own
        ValidationError on mismatch. Returns None when input_schema is None — the
        common case, and the only behavior every existing agent/workflow that doesn't
        opt in ever sees. Never mutates AgentInput itself.
        """
        if input_schema is None:
            return None
        return input_schema.model_validate(self.context)

    @classmethod
    def from_activity(cls, activity: Activity, thread_id: str | None = None) -> "AgentInput":
        """Inbound Activity -> AgentInput. thread_id defaults to activity.conversation.id."""
        resolved_thread_id = thread_id if thread_id is not None else activity.conversation.id
        role = activity.from_.role or CHANNEL_ROLE_USER
        return cls(
            messages=[{"role": role, "content": activity.text}],
            thread_id=resolved_thread_id,
        )

    @classmethod
    def from_prior_outputs(
        cls,
        *prior_outputs: "AgentOutput",
        request_id: str | None = None,
        extra_context: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> "AgentInput":
        """
        Generic, reusable constructor for building the input to one agent/node from one or
        more PRECEDING agents' AgentOutput — the extensible handoff pattern any workflow node
 or future aggregator agent can use instead of hand-rolling context dicts inline.

        Builds `context["prior_results"] = {output.agent_name: output.result.model_dump() for
        output in prior_outputs}`, merges `extra_context`, carries forward `thread_id`/`trace_id`
        from the first prior_output if not explicitly overridden via kwargs, and synthesizes a
        `messages` entry summarizing what happened upstream if the caller doesn't supply its own.
        This is a base-class method (not tied to any specific agent pair) so it is available to
        any future agent without modifying AgentInput itself — for a concrete, wired
        usage in ExampleWriterAgent's node function.
        """
        if not prior_outputs:
            raise ValueError("from_prior_outputs requires at least one prior_output")

        first_output = prior_outputs[0]

        # Carry forward thread_id/trace_id from first prior_output unless overridden
        if "thread_id" not in kwargs:
            kwargs["thread_id"] = first_output.thread_id
        if "trace_id" not in kwargs:
            kwargs["trace_id"] = first_output.trace_id

        # Build prior_results context
        prior_results = {
            output.agent_name: output.result.model_dump()
            for output in prior_outputs
            if output.result is not None
        }

        # Initialize context from kwargs or default
        context = kwargs.pop("context", {})
        context["prior_results"] = prior_results

        # Merge extra_context if provided
        if extra_context:
            context.update(extra_context)

        # Synthesize messages if not provided
        if "messages" not in kwargs:
            summary = f"Prior agents completed: {', '.join(o.agent_name for o in prior_outputs)}"
            kwargs["messages"] = [{"role": "system", "content": summary}]

        return cls(context=context, **kwargs)


class SupervisorInput(AgentInput):
    """Input envelope for SupervisorAgent with workflow routing parameters."""
    workflow_names: list[str] = Field(
        default=[], description="Ordered list of workflow names. Empty = supervisor decides."
    )
    selected_workflow: str | None = Field(
        default=None, description="Force exactly one workflow. Bypasses the LLM. Highest priority."
    )
    workflow_mode: str = Field(default=WORKFLOW_MODE_SUPERVISOR_DECIDES)
    prior_outputs: dict[str, dict] = Field(
        default_factory=dict, description="Carry-forward context from prior invocations."
    )

    @model_validator(mode="after")
    def validate_workflow_mode(self) -> "SupervisorInput":
        if self.workflow_mode not in VALID_WORKFLOW_MODES:
            raise ValueError(
                ERR_WORKFLOW_MODE_INVALID.format(
                    mode=self.workflow_mode, valid=VALID_WORKFLOW_MODES
                )
            )
        return self


class AgentOutput(BaseModel):
    trace_id: str
    thread_id: str
    agent_name: str
    status: str
    error: str | None = None
    messages: list[dict[str, Any]]
    result: "AgentResult | BaseModel | None" = None
    structured_response: BaseModel | None = None
    skills_injected: list[str] = []
    skills_loaded: list[str] = []
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    started_at: datetime
    completed_at: datetime
    langfuse_trace_id: str | None = None
    appinsights_operation_id: str | None = None
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)

    def to_activity(self, watermark: str) -> Activity:
        """Full result -> one 'message' Activity. Used by REST send/poll and webhook delivery."""
        text_content = ""
        for msg in reversed(self.messages):
            if msg.get("role") == "assistant":
                text_content = msg.get("content", "")
                break

        return Activity(
            id=self.trace_id,
            timestamp=self.completed_at,
            **{"from": ChannelAccount(id=self.agent_name, role=CHANNEL_ROLE_ASSISTANT)},
            conversation=ConversationAccount(id=self.thread_id),
            text=text_content,
            type=ACTIVITY_TYPE_MESSAGE,
            channel_data={"watermark": watermark},
        )


class AgentStreamChunk(BaseModel):
    trace_id: str
    thread_id: str
    agent_name: str
    sequence: int
    event_type: str
    step_name: str | None = None
    content_delta: str | None = None
    tool_name: str | None = None
    tool_input: dict | None = None
    tool_output: str | None = None
    skill_name: str | None = None
    step_messages: list[dict[str, Any]] = []
    workflow_name: str | None = None
    node_name: str | None = None
    supervisor_decision: dict | None = None
    total_tokens: int = 0
    final_output: AgentOutput | None = None

    def to_activity(self) -> Activity:
        """
        STREAM_EVENT_TOKEN/STREAM_EVENT_AGENT_STEP -> 'typing' Activity, content_delta in channel_data.
        STREAM_EVENT_DONE -> delegates to self.final_output.to_activity(...) for the terminal 'message' Activity.
        """
        if self.event_type == STREAM_EVENT_DONE:
            if self.final_output is None:
                raise ValueError("STREAM_EVENT_DONE requires final_output to be set")
            return self.final_output.to_activity(watermark=str(self.sequence))

        return Activity(
            id=self.trace_id,
            timestamp=datetime.utcnow(),
            **{"from": ChannelAccount(id=self.agent_name, role=CHANNEL_ROLE_ASSISTANT)},
            conversation=ConversationAccount(id=self.thread_id),
            type=ACTIVITY_TYPE_TYPING,
            channel_data={"content_delta": self.content_delta} if self.content_delta else {},
        )


# Result models (discriminated union)

class ExampleResearchResult(BaseModel):
    agent_name: Literal["example_research"] = "example_research"
    summary: str
    findings: list[str] = []
    sources: list[str] = []


class AgentTextResult(BaseModel):
    """Default structured result for agents declared with AgentSpec and no result_model."""

    answer: str


class ExampleWriterResult(BaseModel):
    agent_name: Literal["example_writer"] = "example_writer"
    draft: str
    word_count: int = 0


class WorkflowExecutionRecord(BaseModel):
    workflow_name: str
    status: str
    output: dict | None = None
    error: str | None = None
    duration_ms: int = 0


class WorkflowResult(BaseModel):
    agent_name: Literal["workflow"] = "workflow"
    workflow_name: str
    agent_results: dict[str, "AgentResult | BaseModel | None"] = {}
    node_statuses: dict[str, str] = {}
    node_errors: dict[str, str] = {}


class SupervisorResult(BaseModel):
    agent_name: Literal["supervisor"] = "supervisor"
    routing_strategy: str
    workflows_selected: list[str]
    workflow_mode: str
    workflow_executions: list[WorkflowExecutionRecord]
    final_summary: str | None = None
    routing_rationale: str


AgentResult = Annotated[
    ExampleResearchResult | ExampleWriterResult | SupervisorResult | WorkflowResult,
    Field(discriminator="agent_name"),
]
