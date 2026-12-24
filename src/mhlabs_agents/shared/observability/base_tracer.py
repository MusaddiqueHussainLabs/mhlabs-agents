from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from mhlabs_agents.shared.models.pydantic_io import AgentOutput
from mhlabs_agents.shared.models.trace_document import LLMCallRecord, SkillCallRecord


class TraceEvent(BaseModel):
    trace_id: str
    thread_id: str
    agent_name: str
    event_type: str
    status: str
    error: str | None = None
    total_tokens: int = 0
    duration_ms: int = 0
    graph_steps: int = 0
    skill_call_records: list[SkillCallRecord] = Field(default_factory=list)
    llm_call_records: list[LLMCallRecord] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime
    completed_at: datetime | None = None
    raw_messages: list[dict[str, Any]] | None = None
    raw_context: dict[str, Any] | None = None

    @classmethod
    def from_output(cls, output: AgentOutput, emit_sensitive_fields: bool = False) -> "TraceEvent":
        """
        Build a TraceEvent from AgentOutput. Strips raw_messages and raw_context
        unless emit_sensitive_fields=True — this is the sensitive-data guard.
        """
        raw_messages = output.messages if emit_sensitive_fields else None
        raw_context = output.metadata if emit_sensitive_fields else None

        return cls(
            trace_id=output.trace_id,
            thread_id=output.thread_id,
            agent_name=output.agent_name,
            event_type="invoke",
            status=output.status,
            error=output.error,
            total_tokens=output.total_tokens,
            duration_ms=output.duration_ms,
            skill_call_records=[],
            llm_call_records=[],
            metadata={},
            started_at=output.started_at,
            completed_at=output.completed_at,
            raw_messages=raw_messages,
            raw_context=raw_context,
        )


class BaseTracer(ABC):
    """Abstract base class for observability backends."""

    @abstractmethod
    async def emit_async(self, event: TraceEvent) -> None:
        """
        Async emission of a trace event to this tracer's backend.
        Raised exceptions must be caught by the caller (CompositeTracer).
        """
        pass

    async def flush(self) -> None:
        """
        Optional async flush for pending events. Default is a no-op.
        Override if the backend needs to flush buffered data.
        """
        pass
