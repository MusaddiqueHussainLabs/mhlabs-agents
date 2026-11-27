from datetime import datetime
from typing import Any

from beanie import Document
from pymongo import ASCENDING, DESCENDING
from pymongo.collection import IndexModel
from pydantic import Field


class AuditLogDocument(Document):
    # ── Path (a): invocation audit — written by BaseAgent.invoke()/BaseWorkflow.invoke() on EVERY call ──
    invocation_id: str | None = None
    trace_id: str | None = None
    thread_id: str | None = None
    agent_name: str | None = None
    request_type: str | None = None  # "invoke" | "astream"
    skill_names_called: list[str] = Field(default_factory=list)
    tool_calls_made: int = 0
    messages_count: int = 0
    status: str | None = None  # one of STATUS_* (§5)
    error_type: str | None = None
    error_message: str | None = None
    duration_ms: int | None = None
    agent_version: str | None = None  # AgentConfigDocument.version at invocation time
    package_version: str | None = None  # Settings.PACKAGE_VERSION
    llm_model: str | None = None
    environment: str | None = None  # one of ENV_* (§5)

    # ── Path (b): CRUD audit — written by SkillRepository / config / workflow repositories on every mutation ──
    actor: str | None = None  # user id, service principal, or "system"
    action: str | None = None  # one of the SKILL_ACTION_* constants, or an equivalent for configs/workflows
    resource_type: str | None = None  # "skill" | "agent_config" | "workflow"
    resource_id: str | None = None
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None

    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "audit_logs"
        indexes = [
            IndexModel([("action", ASCENDING)]),
            IndexModel([("resource_type", ASCENDING), ("resource_id", ASCENDING)]),
            IndexModel([("created_at", DESCENDING)]),
            IndexModel([("trace_id", ASCENDING)]),
            IndexModel([("thread_id", ASCENDING)]),
            IndexModel([("invocation_id", ASCENDING)]),
        ]
