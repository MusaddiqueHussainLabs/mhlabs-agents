from datetime import datetime
from typing import Annotated, Any

from beanie import Document, Indexed
from pymongo import ASCENDING
from pymongo.collection import IndexModel
from pydantic import BaseModel, Field

from mhlabs_agents.shared.constants import WORKFLOW_MODE_SEQUENTIAL
from mhlabs_agents.shared.models.agent_config_document import LLMConfig


class WorkflowNodeConfig(BaseModel):
    node_name: str
    agent_name: str
    enabled: bool = True
    timeout_seconds: int = 60
    retry_on_failure: bool = False
    max_retries: int = 1


class WorkflowDocument(Document):
    workflow_name: Annotated[str, Indexed(unique=True)]
    display_name: str
    description: str
    definition: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True
    is_builtin: bool = False  # builtins can only be disabled, never deleted — mirrors SkillDocument's rule
    agent_names: list[str] = []
    nodes: list[WorkflowNodeConfig] = []
    node_order: list[str] = []
    conditional_edges: list[dict[str, Any]] = []
    can_run_parallel: bool = False
    default_mode: str = WORKFLOW_MODE_SEQUENTIAL
    llm_override: LLMConfig | None = None
    tool_name: str = ""
    tags: list[str] = []
    version: str = "1.0.0"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "workflows"
        indexes = [
            IndexModel([("workflow_name", ASCENDING)], unique=True),
            IndexModel([("enabled", ASCENDING)]),
            IndexModel([("is_builtin", ASCENDING)]),
        ]
