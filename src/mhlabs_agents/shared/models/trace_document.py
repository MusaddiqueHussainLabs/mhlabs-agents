from datetime import datetime
from typing import Annotated, Any

from beanie import Document, Indexed
from pymongo import ASCENDING, DESCENDING
from pymongo.collection import IndexModel
from pydantic import BaseModel, Field

from mhlabs_agents.shared.constants import STATUS_SUCCESS


class SkillCallRecord(BaseModel):
    skill_name: str
    tool_name: str
    input_tokens: int = 0
    output_tokens: int = 0
    duration_ms: int = 0
    status: str = STATUS_SUCCESS
    error: str | None = None
    doc_version: int | None = None


class LLMCallRecord(BaseModel):
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    finish_reason: str | None = None
    langfuse_generation_id: str | None = None


class TraceDocument(Document):
    trace_id: Annotated[str, Indexed()]
    thread_id: Annotated[str, Indexed()]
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

    class Settings:
        name = "traces"
        indexes = [
            IndexModel([("trace_id", ASCENDING)], unique=True),
            IndexModel([("thread_id", ASCENDING)]),
            IndexModel([("started_at", DESCENDING)]),
            IndexModel([("agent_name", ASCENDING), ("status", ASCENDING)]),
        ]
