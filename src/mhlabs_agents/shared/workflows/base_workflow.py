import asyncio
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Annotated
from datetime import datetime

import structlog
from langchain_core.messages import BaseMessage
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, add_messages
from langgraph.checkpoint.base import BaseCheckpointSaver

from mhlabs_agents.shared.constants import (
    STREAM_MODE,
    STREAM_VERSION,
    LANGGRAPH_THREAD_ID_KEY,
    LANGGRAPH_CONFIGURABLE_KEY,
    ERR_WORKFLOW_NOT_BUILT,
    ERR_WORKFLOW_BUILD_FAILED,
    LOG_WORKFLOW_BUILD_START,
    LOG_WORKFLOW_BUILD_COMPLETE,
    LOG_WORKFLOW_INVOKE_START,
    LOG_WORKFLOW_INVOKE_COMPLETE,
    LOG_WORKFLOW_STREAM_START,
    LOG_WORKFLOW_STREAM_COMPLETE,
    STATUS_SUCCESS,
    STREAM_EVENT_WORKFLOW_START,
    STREAM_EVENT_WORKFLOW_NODE_START,
    STREAM_EVENT_WORKFLOW_NODE_END,
    STREAM_EVENT_WORKFLOW_END,
    STREAM_EVENT_DONE,
)
from mhlabs_agents.shared.models.pydantic_io import (
    AgentInput,
    WorkflowResult,
)
from mhlabs_agents.shared.observability.tracer_composite import (
    CompositeTracer,
    TraceEvent,
)
from mhlabs_agents.shared.db.repositories.audit_repository import (
    AuditRepository,
)
from mhlabs_agents.shared.prompts.shared_prompt_store import (
    SharedPromptStore,
)

logger = structlog.get_logger(__name__)


class WorkflowState(TypedDict):
    """LangGraph state for a BaseWorkflow."""

    messages: Annotated[list[BaseMessage], add_messages]
    thread_id: str
    trace_id: str
    workflow_name: str
    request_id: str | None
    workflow_mode: str
    agent_outputs: dict[str, Any]
    node_statuses: dict[str, str]
    node_errors: dict[str, str]
    workflow_result: "WorkflowResult | None"
    metadata: dict[str, Any]


class WorkflowBuildError(Exception):
    """Raised when the workflow fails to build or is invoked before build()."""

    pass


class BaseWorkflow(ABC):
    """
    Abstract base class for all workflows. Subclasses must implement:
    - workflow_name property
    - description property
    - _build_graph() method

    Constructor injection pattern:
    - definition: Any (workflow definition/metadata)
    - agents: dict[str, Any] (agents available to this workflow)
    - tracer: CompositeTracer (shared)
    - checkpointer: BaseCheckpointSaver (shared)
    - prompt_store: SharedPromptStore (shared)
    - audit_repository: AuditRepository (shared)
    """

    def __init__(
        self,
        definition: Any,
        agents: dict[str, Any],
        tracer: CompositeTracer,
        checkpointer: BaseCheckpointSaver,
        prompt_store: SharedPromptStore,
        audit_repository: AuditRepository,
    ) -> None:
        self._definition = definition
        self._agents = agents
        self._tracer = tracer
        self._checkpointer = checkpointer
        self._prompt_store = prompt_store
        self._audit_repository = audit_repository

        self._graph: Any = None

    @property
    @abstractmethod
    def workflow_name(self) -> str:
        """Return the workflow's name constant (e.g., WORKFLOW_EXAMPLE)."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Return a human-readable description of this workflow."""
        pass

    @abstractmethod
    def _build_graph(self) -> StateGraph:
        """Build and return the LangGraph StateGraph for this workflow."""
        pass

    async def build(self) -> "BaseWorkflow":
        """
        Build the workflow's LangGraph graph.

        Raises:
            WorkflowBuildError: If graph compilation fails.
        """
        logger.info(LOG_WORKFLOW_BUILD_START, workflow_name=self.workflow_name)

        try:
            state_graph = self._build_graph()
            self._graph = state_graph.compile(checkpointer=self._checkpointer)

            logger.info(
                LOG_WORKFLOW_BUILD_COMPLETE,
                workflow_name=self.workflow_name,
            )
            return self

        except Exception as e:
            logger.error(
                LOG_WORKFLOW_BUILD_COMPLETE,
                workflow_name=self.workflow_name,
                error=str(e),
            )
            raise WorkflowBuildError(
                ERR_WORKFLOW_BUILD_FAILED.format(name=self.workflow_name, error=f"{type(e).__name__}: {e}")
            ) from e

    async def invoke(
        self, input: AgentInput, config: dict[str, Any] | None = None
    ) -> WorkflowResult:
        """
        Invoke the workflow synchronously and return the complete output.

        Raises:
            WorkflowBuildError: If build() hasn't been called yet.
        """
        if self._graph is None:
            raise WorkflowBuildError(
                ERR_WORKFLOW_NOT_BUILT.format(name=self.workflow_name)
            )

        logger.info(
            LOG_WORKFLOW_INVOKE_START,
            workflow_name=self.workflow_name,
            thread_id=input.thread_id,
        )

        started_at = datetime.utcnow()

        try:
            lg_input = self._build_lg_input(input)
            lg_config = self._build_lg_config(input)

            output = await self._graph.ainvoke(lg_input, config=lg_config)

            completed_at = datetime.utcnow()
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)

            result = output.get("workflow_result")

            self._tracer.emit(
                TraceEvent(
                    trace_id=input.trace_id,
                    thread_id=input.thread_id,
                    agent_name=self.workflow_name,
                    event_type=STREAM_EVENT_WORKFLOW_END,
                    status=STATUS_SUCCESS,
                    started_at=started_at,
                    completed_at=completed_at,
                    duration_ms=duration_ms,
                )
            )

            await self._audit_repository.log_invocation(
                trace_id=input.trace_id,
                thread_id=input.thread_id,
                agent_name=self.workflow_name,
                request_type="invoke",
                status=STATUS_SUCCESS,
                duration_ms=duration_ms,
            )

            logger.info(
                LOG_WORKFLOW_INVOKE_COMPLETE,
                workflow_name=self.workflow_name,
                thread_id=input.thread_id,
                duration_ms=duration_ms,
            )

            return result if result is not None else WorkflowResult(
                workflow_name=self.workflow_name,
                agent_results={},
                node_statuses={},
                node_errors={},
            )

        except WorkflowBuildError:
            raise
        except Exception as e:
            logger.error(
                LOG_WORKFLOW_INVOKE_COMPLETE,
                workflow_name=self.workflow_name,
                thread_id=input.thread_id,
                error=str(e),
            )
            raise

    async def astream(
        self, input: AgentInput, config: dict[str, Any] | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        """
        Stream the workflow's execution, yielding chunks as they're generated.

        Raises:
            WorkflowBuildError: If build() hasn't been called yet.
        """
        if self._graph is None:
            raise WorkflowBuildError(
                ERR_WORKFLOW_NOT_BUILT.format(name=self.workflow_name)
            )

        logger.info(
            LOG_WORKFLOW_STREAM_START,
            workflow_name=self.workflow_name,
            thread_id=input.thread_id,
        )

        started_at = datetime.utcnow()

        try:
            lg_input = self._build_lg_input(input)
            lg_config = self._build_lg_config(input)

            yield {
                "event_type": STREAM_EVENT_WORKFLOW_START,
                "workflow_name": self.workflow_name,
                "trace_id": input.trace_id,
                "thread_id": input.thread_id,
            }

            async for chunk in self._graph.astream(
                lg_input,
                config=lg_config,
                stream_mode=STREAM_MODE,
                version=STREAM_VERSION,
            ):
                for node_name, state_update in chunk.items():
                    if isinstance(state_update, dict):
                        yield {
                            "event_type": STREAM_EVENT_WORKFLOW_NODE_START,
                            "node_name": node_name,
                            "workflow_name": self.workflow_name,
                            "trace_id": input.trace_id,
                            "thread_id": input.thread_id,
                        }

                        yield {
                            "event_type": STREAM_EVENT_WORKFLOW_NODE_END,
                            "node_name": node_name,
                            "workflow_name": self.workflow_name,
                            "trace_id": input.trace_id,
                            "thread_id": input.thread_id,
                            "node_output": state_update,
                        }

            yield {
                "event_type": STREAM_EVENT_WORKFLOW_END,
                "workflow_name": self.workflow_name,
                "trace_id": input.trace_id,
                "thread_id": input.thread_id,
            }

            completed_at = datetime.utcnow()
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)

            self._tracer.emit(
                TraceEvent(
                    trace_id=input.trace_id,
                    thread_id=input.thread_id,
                    agent_name=self.workflow_name,
                    event_type=STREAM_EVENT_DONE,
                    status=STATUS_SUCCESS,
                    started_at=started_at,
                    completed_at=completed_at,
                    duration_ms=duration_ms,
                )
            )

            await self._audit_repository.log_invocation(
                trace_id=input.trace_id,
                thread_id=input.thread_id,
                agent_name=self.workflow_name,
                request_type="astream",
                status=STATUS_SUCCESS,
                duration_ms=duration_ms,
            )

            logger.info(
                LOG_WORKFLOW_STREAM_COMPLETE,
                workflow_name=self.workflow_name,
                thread_id=input.thread_id,
                duration_ms=duration_ms,
            )

            yield {
                "event_type": STREAM_EVENT_DONE,
                "workflow_name": self.workflow_name,
                "trace_id": input.trace_id,
                "thread_id": input.thread_id,
            }

        except WorkflowBuildError:
            raise
        except Exception as e:
            logger.error(
                LOG_WORKFLOW_STREAM_COMPLETE,
                workflow_name=self.workflow_name,
                thread_id=input.thread_id,
                error=str(e),
            )
            raise

    # ── Private helpers ────────────────────────────────────────────────────────

    def _build_lg_input(self, input: AgentInput) -> dict[str, Any]:
        """Build LangGraph input dict from AgentInput."""
        return {
            "messages": [
                {"role": msg.get("role", "user"), "content": msg.get("content", "")}
                for msg in input.messages
            ],
            "thread_id": input.thread_id,
            "trace_id": input.trace_id,
            "workflow_name": self.workflow_name,
            "request_id": input.context.get("request_id"),
            "workflow_mode": "sequential",
            "agent_outputs": {},
            "node_statuses": {},
            "node_errors": {},
            "workflow_result": None,
            "metadata": input.metadata,
        }

    def _build_lg_config(self, input: AgentInput) -> dict[str, Any]:
        """Build LangGraph config dict with thread_id for checkpointing."""
        return {
            LANGGRAPH_CONFIGURABLE_KEY: {
                LANGGRAPH_THREAD_ID_KEY: input.thread_id,
            }
        }
