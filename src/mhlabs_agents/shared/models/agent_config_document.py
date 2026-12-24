from datetime import datetime
from typing import Annotated

from beanie import Document, Indexed
from pymongo import ASCENDING, DESCENDING
from pymongo.collection import IndexModel
from pydantic import BaseModel, Field

from mhlabs_agents.shared.constants import (
    LLM_PROVIDER_ANTHROPIC,
    LLM_PROVIDER_AZURE_OPENAI,
    LLM_PROVIDER_AWS_BEDROCK,
    LLM_PROVIDER_GCP_VERTEX_AI,
    LLM_PROVIDER_LITELLM_ROUTER,
    LLM_PROVIDER_OLLAMA,
    LLM_PROVIDER_OPENAI,
    MEMORY_BACKEND_MONGODB,
    DEFAULT_LLM_PROVIDER_VALUE,
    DEFAULT_LLM_MODEL_VALUE,
    GROQ_MODEL_PROVIDER_PREFIX,
    LLM_PROVIDER_GROQ,
    OLLAMA_MODEL_PROVIDER_PREFIX,
)


class LLMConfig(BaseModel):
    provider: str = DEFAULT_LLM_PROVIDER_VALUE
    model: str = DEFAULT_LLM_MODEL_VALUE
    temperature: float = 0.0
    max_tokens: int = 4096
    top_p: float | None = None
    streaming: bool = True
    timeout_seconds: int = 120
    max_retries: int = 3
    azure_deployment: str = ""
    azure_endpoint: str | None = None
    azure_api_version: str | None = None

    def as_model_string(self) -> str:
        """
        Returns the LangChain "provider:model" identifier consumed directly by
        create_agent(model=...) and by init_chat_model() — e.g.
        "azure_openai:{azure_deployment}", "anthropic:{model}", "openai:{model}".
        Dispatches on provider using LLM_PROVIDER_* constants.

        NOTE: init_chat_model()'s own provider-prefix registry does not always match
        this repo's internal LLM_PROVIDER_* constant spelling — verified against the
        installed langchain==1.3.15 at implementation time (US-052): aws_bedrock's
        prefix is "bedrock_converse" (not "aws_bedrock") and gcp_vertex_ai's prefix is
        "google_vertexai" (not "gcp_vertex_ai"). The internal LLM_PROVIDER_* constant
        values are unchanged everywhere else in this repo (AgentConfigDocument.llm.provider,
        dispatch in LLMProviderFactory.build(), etc.) — only the string this method emits
        for init_chat_model's benefit differs for these two providers.
        """
        if self.provider == LLM_PROVIDER_AZURE_OPENAI:
            return f"{LLM_PROVIDER_AZURE_OPENAI}:{self.azure_deployment}"
        elif self.provider == LLM_PROVIDER_GROQ:
            return f"{GROQ_MODEL_PROVIDER_PREFIX}:{self.model}"
        elif self.provider == LLM_PROVIDER_ANTHROPIC:
            return f"{LLM_PROVIDER_ANTHROPIC}:{self.model}"
        elif self.provider == LLM_PROVIDER_OPENAI:
            return f"{LLM_PROVIDER_OPENAI}:{self.model}"
        elif self.provider == LLM_PROVIDER_AWS_BEDROCK:
            return f"bedrock_converse:{self.model}"
        elif self.provider == LLM_PROVIDER_GCP_VERTEX_AI:
            return f"google_vertexai:{self.model}"
        elif self.provider == LLM_PROVIDER_OLLAMA:
            return f"{OLLAMA_MODEL_PROVIDER_PREFIX}:{self.model}"
        elif self.provider == LLM_PROVIDER_LITELLM_ROUTER:
            return f"{LLM_PROVIDER_LITELLM_ROUTER}:{self.model}"
        else:
            return f"{self.provider}:{self.model}"


class MemoryConfig(BaseModel):
    backend: str = MEMORY_BACKEND_MONGODB
    ttl_seconds: int = 3600
    max_messages_per_thread: int = 100
    checkpoints_collection: str = "langgraph_checkpoints"


class SkillFeatureFlag(BaseModel):
    skill_name: str
    enabled: bool
    override_timeout_seconds: int | None = None
    override_max_retries: int | None = None
    override_requires_confirmation: bool | None = None


class ObservabilityConfig(BaseModel):
    langfuse_enabled: bool = True
    langfuse_trace_level: str = "full"
    appinsights_enabled: bool = True
    appinsights_trace_level: str = "summary"
    mongo_traces_enabled: bool = True
    emit_sensitive_fields: bool = False
    async_emission: bool = True


class MCPConfig(BaseModel):
    enabled: bool = True
    server_timeout_seconds: int = 30
    connection_retries: int = 3
    server_overrides: dict[str, str] = {}


class PromptConfig(BaseModel):
    base: str
    constraints: str = ""
    output_contract: str = ""
    tools_intro: str = ""
    context_preamble: str = ""
    fallback_instructions: str = ""
    routing_instructions: str = ""


class AgentConfigDocument(Document):
    agent_name: Annotated[str, Indexed(unique=True)]
    display_name: str
    description: str
    version: str = "1.0.0"
    graph_recursion_limit: int = 25
    interrupt_before_tools: list[str] = []
    interrupt_after_tools: list[str] = []
    llm: LLMConfig = Field(default_factory=LLMConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    prompt: PromptConfig = Field(default_factory=PromptConfig)
    skill_flags: list[SkillFeatureFlag] = []
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)
    mcp: MCPConfig = Field(default_factory=MCPConfig)
    max_concurrent_invocations: int = 10
    invocation_timeout_seconds: int = 180
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "agent_configs"
        indexes = [
            IndexModel([("agent_name", ASCENDING)], unique=True),
            IndexModel([("is_active", ASCENDING)]),
            IndexModel([("updated_at", DESCENDING)]),
        ]
