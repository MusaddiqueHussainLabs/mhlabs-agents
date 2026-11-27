import os

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from mhlabs_agents.shared.constants import (
    VALID_ENVIRONMENTS,
    VALID_SECRETS_PROVIDERS,
    VALID_OBJECT_STORAGE_PROVIDERS,
    VALID_MEMORY_BACKENDS,
    VALID_LLM_ROUTING,
    VALID_LLM_OBSERVABILITY,
    VALID_PLATFORM_OBSERVABILITY,
    ERR_ENVIRONMENT_INVALID,
    ERR_UNKNOWN_SECRETS_PROVIDER,
    ERR_UNKNOWN_OBJECT_STORAGE_PROVIDER,
    ERR_UNKNOWN_CHECKPOINTER,
    ERR_UNKNOWN_LLM_ROUTING,
    ERR_UNKNOWN_LLM_OBSERVABILITY,
    ERR_UNKNOWN_PLATFORM_OBSERVABILITY,
    STREAM_MODE,
    STREAM_VERSION,
    MEMORY_BACKEND_MONGODB,
    WORKFLOW_MODE_SEQUENTIAL,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    # ── Core ──────────────────────────────────────────────────────────────────
    ENVIRONMENT: str = "development"
    PACKAGE_VERSION: str = "0.1.0"
    LOG_LEVEL: str = "INFO"

    # ── Provider Selection ────────────────────────────────────────────────────
    SECRETS_PROVIDER: str = "azure_keyvault"
    OBJECT_STORAGE_PROVIDER: str = "azure_blob"
    CHECKPOINTER: str = "mongodb"
    LLM_ROUTING: str = "direct"
    LLM_OBSERVABILITY: str = "langfuse"
    PLATFORM_OBSERVABILITY: str = "none"
    MCP_ENABLED: bool = True
    DYNAMIC_SKILLS_ENABLED: bool = True

    # ── MongoDB (hard dependency — always required) ───────────────────────────
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "mhlabs_agents"
    MONGODB_MAX_POOL_SIZE: int = 50
    MONGODB_MIN_POOL_SIZE: int = 5
    MONGODB_CONNECT_TIMEOUT_MS: int = 5000
    LANGGRAPH_CHECKPOINTS_COLLECTION: str = "langgraph_checkpoints"

    # ── Redis (when CHECKPOINTER=redis) ────────────────────────────────────
    REDIS_URL: str = ""
    REDIS_TTL_SECONDS: int = 86400

    # ── Secrets providers ──────────────────────────────────────────────────
    AZURE_KEY_VAULT_URL: str = ""
    AWS_SECRETS_MANAGER_REGION: str = ""
    AWS_SECRETS_MANAGER_PREFIX: str = ""
    GCP_SECRET_MANAGER_PROJECT_ID: str = ""
    VAULT_ADDR: str = ""
    VAULT_ROLE_ID: str = ""
    VAULT_SECRET_ID: str = ""
    VAULT_TOKEN: str = ""
    VAULT_K8S_ROLE: str = ""

    # ── Object storage providers ───────────────────────────────────────────
    AZURE_BLOB_ACCOUNT_URL: str = ""
    AZURE_BLOB_CONNECTION_STRING: str = ""
    AZURE_BLOB_USE_MANAGED_IDENTITY: bool = False
    SKILL_DOC_DEFAULT_CONTAINER: str = "skill-docs"
    SKILL_DOC_CACHE_TTL_SECONDS: int = 300
    SKILL_DOC_HTTP_TIMEOUT_SECONDS: int = 10
    AWS_S3_BUCKET: str = ""
    AWS_REGION: str = ""
    GCP_GCS_BUCKET: str = ""
    GCP_PROJECT_ID: str = ""
    MINIO_ENDPOINT_URL: str = ""
    MINIO_ACCESS_KEY: str = ""
    MINIO_SECRET_KEY: str = ""
    MINIO_BUCKET: str = ""

    # ── LLM providers ──────────────────────────────────────────────────────
    DEFAULT_LLM_PROVIDER: str = "azure_openai"
    ANTHROPIC_API_KEY: str = ""
    DEFAULT_LLM_MODEL: str = "claude-sonnet-5"
    OPENAI_API_KEY: str = ""
    OPENAI_DEFAULT_MODEL: str = "gpt-4o"
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_VERSION: str = "2024-10-21"
    AZURE_OPENAI_DEPLOYMENT_NAME: str = "gpt-4o"
    GCP_VERTEX_LOCATION: str = ""
    OLLAMA_BASE_URL: str = ""

    # ── LiteLLM auto-router ────────────────────────────────────────────────
    LITELLM_PROXY_BASE_URL: str = ""
    LITELLM_PROXY_API_KEY: str = ""

    # ── Workflow defaults ──────────────────────────────────────────────────
    WORKFLOW_ENABLED: bool = True
    WORKFLOW_DEFAULT_MODE: str = WORKFLOW_MODE_SEQUENTIAL
    WORKFLOW_PARALLEL_MAX_CONCURRENCY: int = 5

    # ── Prompts ────────────────────────────────────────────────────────────
    AUTO_SEED_PROMPTS: bool = True

    # ── Streaming ──────────────────────────────────────────────────────────
    STREAM_MODE: str = STREAM_MODE
    STREAM_VERSION: str = STREAM_VERSION

    # ── Observability ──────────────────────────────────────────────────────
    LANGFUSE_ENABLED: bool = True
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"
    LANGFUSE_TRACE_LEVEL: str = "full"
    APPINSIGHTS_ENABLED: bool = False
    APPINSIGHTS_CONNECTION_STRING: str = ""
    APPINSIGHTS_TRACE_LEVEL: str = "full"
    AWS_CLOUDWATCH_LOG_GROUP: str = ""
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""
    EMIT_PHI_FIELDS: bool = False
    MONGO_TRACES_ENABLED: bool = True

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        if v not in VALID_ENVIRONMENTS:
            raise ValueError(
                ERR_ENVIRONMENT_INVALID.format(value=v, valid=sorted(VALID_ENVIRONMENTS))
            )
        return v

    @field_validator("SECRETS_PROVIDER")
    @classmethod
    def validate_secrets_provider(cls, v: str) -> str:
        if v not in VALID_SECRETS_PROVIDERS:
            raise ValueError(
                ERR_UNKNOWN_SECRETS_PROVIDER.format(value=v, valid=sorted(VALID_SECRETS_PROVIDERS))
            )
        return v

    @field_validator("OBJECT_STORAGE_PROVIDER")
    @classmethod
    def validate_object_storage_provider(cls, v: str) -> str:
        if v not in VALID_OBJECT_STORAGE_PROVIDERS:
            raise ValueError(
                ERR_UNKNOWN_OBJECT_STORAGE_PROVIDER.format(value=v, valid=sorted(VALID_OBJECT_STORAGE_PROVIDERS))
            )
        return v

    @field_validator("CHECKPOINTER")
    @classmethod
    def validate_checkpointer(cls, v: str) -> str:
        if v not in VALID_MEMORY_BACKENDS:
            raise ValueError(
                ERR_UNKNOWN_CHECKPOINTER.format(value=v, valid=sorted(VALID_MEMORY_BACKENDS))
            )
        return v

    @field_validator("LLM_ROUTING")
    @classmethod
    def validate_llm_routing(cls, v: str) -> str:
        if v not in VALID_LLM_ROUTING:
            raise ValueError(
                ERR_UNKNOWN_LLM_ROUTING.format(value=v, valid=sorted(VALID_LLM_ROUTING))
            )
        return v

    @field_validator("LLM_OBSERVABILITY")
    @classmethod
    def validate_llm_observability(cls, v: str) -> str:
        if v not in VALID_LLM_OBSERVABILITY:
            raise ValueError(
                ERR_UNKNOWN_LLM_OBSERVABILITY.format(value=v, valid=sorted(VALID_LLM_OBSERVABILITY))
            )
        return v

    @field_validator("PLATFORM_OBSERVABILITY")
    @classmethod
    def validate_platform_observability(cls, v: str) -> str:
        if v not in VALID_PLATFORM_OBSERVABILITY:
            raise ValueError(
                ERR_UNKNOWN_PLATFORM_OBSERVABILITY.format(value=v, valid=sorted(VALID_PLATFORM_OBSERVABILITY))
            )
        return v

    def apply_secrets(self, provider: "BaseSecretsProvider") -> None:
        self.MONGODB_URI = provider.get_optional("MONGODB-URI", self.MONGODB_URI)
        self.ANTHROPIC_API_KEY = provider.get_optional("ANTHROPIC-API-KEY", self.ANTHROPIC_API_KEY)
        self.AZURE_OPENAI_API_KEY = provider.get_optional("AZURE-OPENAI-API-KEY", self.AZURE_OPENAI_API_KEY)
        # init_chat_model()'s anthropic/azure_openai branches (§8) read these directly from the
        # process environment rather than accepting an explicit api_key kwarg, so resolve_secrets()
        # must export them, not just populate this Settings instance.
        if self.ANTHROPIC_API_KEY:
            os.environ["ANTHROPIC_API_KEY"] = self.ANTHROPIC_API_KEY
        if self.AZURE_OPENAI_API_KEY:
            os.environ["AZURE_OPENAI_API_KEY"] = self.AZURE_OPENAI_API_KEY
        self.AZURE_OPENAI_ENDPOINT = provider.get_optional("AZURE-OPENAI-ENDPOINT", self.AZURE_OPENAI_ENDPOINT)
        self.AZURE_OPENAI_DEPLOYMENT_NAME = provider.get_optional("AZURE-OPENAI-DEPLOYMENT-NAME", self.AZURE_OPENAI_DEPLOYMENT_NAME)
        self.LANGFUSE_PUBLIC_KEY = provider.get_optional("LANGFUSE-PUBLIC-KEY", self.LANGFUSE_PUBLIC_KEY)
        self.LANGFUSE_SECRET_KEY = provider.get_optional("LANGFUSE-SECRET-KEY", self.LANGFUSE_SECRET_KEY)
        self.AZURE_BLOB_CONNECTION_STRING = provider.get_optional("AZURE-BLOB-CONNECTION-STRING", self.AZURE_BLOB_CONNECTION_STRING)
        self.LITELLM_PROXY_BASE_URL = provider.get_optional("LITELLM-PROXY-BASE-URL", self.LITELLM_PROXY_BASE_URL)
        self.LITELLM_PROXY_API_KEY = provider.get_optional("LITELLM-PROXY-API-KEY", self.LITELLM_PROXY_API_KEY)
