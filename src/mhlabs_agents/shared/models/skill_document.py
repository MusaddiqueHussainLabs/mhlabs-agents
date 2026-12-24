from datetime import datetime
from typing import Annotated

from beanie import Document, Indexed
from pymongo import ASCENDING
from pymongo.collection import IndexModel
from pydantic import Field, field_validator

from mhlabs_agents.shared.constants import (
    SKILL_DOC_SOURCE_OBJECT_STORAGE,
    SKILL_TOOL_CODE_MAX_LENGTH,
    SKILL_TYPE_DYNAMIC,
)


class SkillDocument(Document):
    name: Annotated[str, Indexed(unique=True)]
    display_name: str
    agent_name: Annotated[str, Indexed()]
    category: str = ""
    tool_description: str
    tool_code: str | None = None
    skill_type: str = SKILL_TYPE_DYNAMIC
    is_builtin: bool = False
    enabled: bool = True
    version: int = 1
    doc_source: str = SKILL_DOC_SOURCE_OBJECT_STORAGE
    doc_container: str | None = None
    doc_blob_path: str | None = None
    doc_url: str | None = None
    local_doc_path: str | None = None
    doc_cache_ttl_seconds: int = 300
    mcp_server_keys: list[str] = Field(default_factory=list)
    has_mcp_tools: bool = False
    output_format: str = "text"
    parallel_safe: bool = True
    tags: list[str] = Field(default_factory=list)
    requires_confirmation: bool = False
    timeout_seconds: int = 30
    max_retries: int = 2
    created_by: str | None = None
    updated_by: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("tool_code")
    @classmethod
    def validate_tool_code_length(cls, v: str | None) -> str | None:
        if v is not None and len(v) > SKILL_TOOL_CODE_MAX_LENGTH:
            raise ValueError(
                f"tool_code exceeds maximum length of {SKILL_TOOL_CODE_MAX_LENGTH} characters"
            )
        return v

    class Settings:
        name = "skills"
        indexes = [
            IndexModel([("name", ASCENDING)], unique=True),
            IndexModel([("agent_name", ASCENDING)]),
            IndexModel([("enabled", ASCENDING)]),
            IndexModel([("is_builtin", ASCENDING)]),
            IndexModel([("category", ASCENDING)]),
        ]
