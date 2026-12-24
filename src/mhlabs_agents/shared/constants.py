# ── Invocation status ─────────────────────────────────────────────────────────
STATUS_SUCCESS = "success"
STATUS_ERROR = "error"
STATUS_TIMEOUT = "timeout"
STATUS_INTERRUPTED = "interrupted"

# ── Stream event types ────────────────────────────────────────────────────────
STREAM_EVENT_TOKEN = "token"
STREAM_EVENT_TOOL_CALL_START = "tool_call_start"
STREAM_EVENT_TOOL_CALL_END = "tool_call_end"
STREAM_EVENT_SKILL_LOAD = "skill_load"
STREAM_EVENT_AGENT_STEP = "agent_step"
STREAM_EVENT_WORKFLOW_START = "workflow_start"
STREAM_EVENT_WORKFLOW_NODE_START = "workflow_node_start"
STREAM_EVENT_WORKFLOW_NODE_END = "workflow_node_end"
STREAM_EVENT_WORKFLOW_END = "workflow_end"
STREAM_EVENT_SUPERVISOR_DECISION = "supervisor_decision"
STREAM_EVENT_DONE = "done"
STREAM_EVENT_ERROR = "error"

# ── LangGraph streaming config ────────────────────────────────────────────────
STREAM_MODE = "updates"
STREAM_VERSION = "v2"
STREAM_EVENTS_VERSION = "v3"
LANGGRAPH_THREAD_ID_KEY = "thread_id"
LANGGRAPH_CONFIGURABLE_KEY = "configurable"

# ── LLM providers ─────────────────────────────────────────────────────────────
LLM_PROVIDER_ANTHROPIC = "anthropic"
LLM_PROVIDER_OPENAI = "openai"
LLM_PROVIDER_AZURE_OPENAI = "azure_openai"
LLM_PROVIDER_AWS_BEDROCK = "aws_bedrock"
LLM_PROVIDER_GCP_VERTEX_AI = "gcp_vertex_ai"
LLM_PROVIDER_OLLAMA = "ollama_self_hosted"
LLM_PROVIDER_GROQ = "groq"
LLM_PROVIDER_LITELLM_ROUTER = "litellm_router"
VALID_LLM_PROVIDERS: frozenset[str] = frozenset([
    LLM_PROVIDER_ANTHROPIC, LLM_PROVIDER_OPENAI, LLM_PROVIDER_AZURE_OPENAI,
    LLM_PROVIDER_AWS_BEDROCK, LLM_PROVIDER_GCP_VERTEX_AI, LLM_PROVIDER_OLLAMA,
    LLM_PROVIDER_LITELLM_ROUTER, LLM_PROVIDER_GROQ,
])

# ── Secrets providers ─────────────────────────────────────────────────────────
SECRETS_PROVIDER_AZURE_KEYVAULT = "azure_keyvault"
SECRETS_PROVIDER_AWS_SECRETS_MANAGER = "aws_secrets_manager"
SECRETS_PROVIDER_GCP_SECRET_MANAGER = "gcp_secret_manager"
SECRETS_PROVIDER_HASHICORP_VAULT = "hashicorp_vault"

# ── Object storage providers ──────────────────────────────────────────────────
OBJECT_STORAGE_AZURE_BLOB = "azure_blob"
OBJECT_STORAGE_AWS_S3 = "aws_s3"
OBJECT_STORAGE_GCP_CLOUD_STORAGE = "gcp_cloud_storage"
OBJECT_STORAGE_MINIO = "minio"

# ── SKILL.md document source backends ──────────────────────────────────
SKILL_DOC_SOURCE_OBJECT_STORAGE = "object_storage"   # BaseBlobStorageProvider — the default
SKILL_DOC_SOURCE_URL = "url"                          # any HTTPS URL, cloud-agnostic fallback
SKILL_DOC_SOURCE_LOCAL_PATH = "local_path"            # filesystem path, local dev / air-gapped only
VALID_SKILL_DOC_SOURCES: frozenset[str] = frozenset(
    [SKILL_DOC_SOURCE_OBJECT_STORAGE, SKILL_DOC_SOURCE_URL, SKILL_DOC_SOURCE_LOCAL_PATH]
)

# ── Memory / checkpointer backends ───────────────────────────────────────────
MEMORY_BACKEND_MONGODB = "mongodb"
MEMORY_BACKEND_REDIS = "redis"
MEMORY_BACKEND_IN_MEMORY = "in_memory"
VALID_MEMORY_BACKENDS: frozenset[str] = frozenset(
    [MEMORY_BACKEND_MONGODB, MEMORY_BACKEND_REDIS, MEMORY_BACKEND_IN_MEMORY]
)

# ── Secrets provider selection ────────────────────────────────────────────────
VALID_SECRETS_PROVIDERS: frozenset[str] = frozenset([
    "azure_keyvault", "aws_secrets_manager", "gcp_secret_manager", "hashicorp_vault"
])

# ── Object storage provider selection ─────────────────────────────────────────
VALID_OBJECT_STORAGE_PROVIDERS: frozenset[str] = frozenset([
    "azure_blob", "aws_s3", "gcp_cloud_storage", "minio"
])

# ── LLM routing selection ─────────────────────────────────────────────────────
LLM_ROUTING_DIRECT = "direct"
LLM_ROUTING_LITELLM_AUTO_ROUTER = "litellm_auto_router"
VALID_LLM_ROUTING: frozenset[str] = frozenset([LLM_ROUTING_DIRECT, LLM_ROUTING_LITELLM_AUTO_ROUTER])

# ── Observability backends ───────────────────────────────────────────────────
VALID_LLM_OBSERVABILITY: frozenset[str] = frozenset(["langfuse", "none"])
VALID_PLATFORM_OBSERVABILITY: frozenset[str] = frozenset(
    ["none", "appinsights", "aws_cloudwatch", "gcp_cloud_monitoring", "otel_prometheus"]
)

# ── Environments ──────────────────────────────────────────────────────────────
ENV_DEVELOPMENT = "development"
ENV_STAGING = "staging"
ENV_PRODUCTION = "production"
VALID_ENVIRONMENTS: frozenset[str] = frozenset([ENV_DEVELOPMENT, ENV_STAGING, ENV_PRODUCTION])

# ── Tool types (shared/tools/shared_tool_registry.py) ────────────────────
TOOL_TYPE_LANGCHAIN = "langchain"    # native LangChain tools, not skill- or MCP-backed
TOOL_TYPE_MCP = "mcp"
TOOL_TYPE_WORKFLOW = "workflow"
TOOL_TYPE_SKILL = "skill"

# ── Skill constants ───────────────────────────────────────────────────────────
SKILL_TYPE_STATIC = "static"
SKILL_TYPE_DYNAMIC = "dynamic"

# ── Skill CRUD audit actions ────────────────────────────────────────────
SKILL_ACTION_CREATE = "skill.create"
SKILL_ACTION_UPDATE = "skill.update"
SKILL_ACTION_DELETE = "skill.delete"
SKILL_ACTION_ENABLE = "skill.enable"
SKILL_ACTION_DISABLE = "skill.disable"
SKILL_ACTION_ROLLBACK = "skill.rollback"

# ── Dynamic skill sandbox limits ──────────────────────────────────
SKILL_TOOL_CODE_MAX_LENGTH = 4000
SKILL_TOOL_CODE_BLOCKED_IMPORTS: frozenset[str] = frozenset([
    "os", "sys", "subprocess", "socket", "shutil", "pathlib",
    "importlib", "ctypes", "pickle", "marshal",
])
SKILL_TOOL_CODE_BLOCKED_CALLS: frozenset[str] = frozenset(["eval", "exec", "__import__", "open"])

# ── Workflow / routing constants ──────────────────────────────────
WORKFLOW_MODE_SEQUENTIAL = "sequential"
WORKFLOW_MODE_PARALLEL = "parallel"
WORKFLOW_MODE_SUPERVISOR_DECIDES = "supervisor_decides"
VALID_WORKFLOW_MODES: frozenset[str] = frozenset(
    [WORKFLOW_MODE_SEQUENTIAL, WORKFLOW_MODE_PARALLEL, WORKFLOW_MODE_SUPERVISOR_DECIDES]
)
ROUTING_STRATEGY_FORCED = "forced"       # SupervisorInput.selected_workflow set — bypasses the LLM
ROUTING_STRATEGY_ORDERED = "ordered"     # SupervisorInput.workflow_names given, run in that order
ROUTING_STRATEGY_ADAPTIVE = "adaptive"   # supervisor's LLM decides via tool-calling
ROUTING_STRATEGY_ALL = "all"             # run every registered, enabled workflow
VALID_ROUTING_STRATEGIES: frozenset[str] = frozenset(
    [ROUTING_STRATEGY_FORCED, ROUTING_STRATEGY_ORDERED, ROUTING_STRATEGY_ADAPTIVE, ROUTING_STRATEGY_ALL]
)

# ── Activity schema — generic, no external-framework naming ────────────
ACTIVITY_TYPE_MESSAGE = "message"
ACTIVITY_TYPE_TYPING = "typing"
ACTIVITY_TYPE_END_OF_CONVERSATION = "end_of_conversation"
CHANNEL_ROLE_USER = "user"
CHANNEL_ROLE_ASSISTANT = "assistant"
CHANNEL_ROLE_SYSTEM = "system"

# ── Example domain — DELETE when include_example_domain=false, or replace with your own ──
AGENT_EXAMPLE_RESEARCH = "example_research"
AGENT_EXAMPLE_WRITER = "example_writer"
AGENT_SUPERVISOR = "supervisor"
WORKFLOW_EXAMPLE = "example_workflow"
NODE_EXAMPLE_RESEARCH = "example_research_node"
NODE_EXAMPLE_WRITER = "example_writer_node"
NODE_AGGREGATOR = "aggregator_node"
VALID_AGENT_NAMES: frozenset[str] = frozenset(
    [AGENT_EXAMPLE_RESEARCH, AGENT_EXAMPLE_WRITER, AGENT_SUPERVISOR]
)  # extend as you add agents
SKILL_WEB_SEARCH = "web_search"
SKILL_DRAFT_SUMMARY = "draft_summary"

# ── Prompt fragment keys (PromptConfig fields) ──────────────────────
PROMPT_KEY_BASE = "base"
PROMPT_KEY_CONSTRAINTS = "constraints"
PROMPT_KEY_OUTPUT_CONTRACT = "output_contract"
PROMPT_KEY_TOOLS_INTRO = "tools_intro"
PROMPT_KEY_CONTEXT_PREAMBLE = "context_preamble"
PROMPT_KEY_FALLBACK = "fallback_instructions"
PROMPT_KEY_ROUTING = "routing_instructions"
VALID_PROMPT_KEYS: frozenset[str] = frozenset([
    PROMPT_KEY_BASE, PROMPT_KEY_CONSTRAINTS, PROMPT_KEY_OUTPUT_CONTRACT, PROMPT_KEY_TOOLS_INTRO,
    PROMPT_KEY_CONTEXT_PREAMBLE, PROMPT_KEY_FALLBACK, PROMPT_KEY_ROUTING,
])

# ── Audit log field keys (AuditLogDocument.metadata / invocation fields) ─
AUDIT_TRACE_ID = "trace_id"
AUDIT_THREAD_ID = "thread_id"
AUDIT_AGENT_NAME = "agent_name"
AUDIT_SKILL_NAMES_CALLED = "skill_names_called"
AUDIT_TOOL_CALLS_MADE = "tool_calls_made"
AUDIT_DURATION_MS = "duration_ms"
AUDIT_STATUS = "status"
AUDIT_TOTAL_TOKENS = "total_tokens"
AUDIT_SKILLS_LOADED = "skills_loaded"

# ── Error message templates ──────────────────────────────────────────────────
ERR_ENVIRONMENT_INVALID = "ENVIRONMENT '{value}' invalid. Valid: {valid}"
ERR_AGENT_NOT_BUILT = "Agent '{agent_name}' invoked before build() was called."
ERR_WORKFLOW_NOT_BUILT = "Workflow '{name}' invoked before build() was called."
ERR_LLM_PROVIDER_UNKNOWN = "Unknown LLM provider '{provider}'. Valid: {valid}"
ERR_MCP_SERVER_NOT_FOUND = "MCP server '{key}' not found in registry."
ERR_MCP_CLIENT_INIT = "Failed to initialize MCP client for agent '{agent}': {error}"
ERR_SKILL_COMPILE = "Skill '{name}' failed to compile: {error}"
ERR_SKILL_SECURITY = "Skill '{name}' failed sandbox execution: {error}"
ERR_SKILL_NOT_FOUND = "Skill '{name}' not found for agent '{agent}'."
ERR_SKILL_NOT_ENABLED = "Skill '{name}' is disabled for agent '{agent}'."
ERR_SKILL_IS_BUILTIN = "Skill '{name}' is a builtin and cannot be hard-deleted; disable it instead."
ERR_SKILL_VERSION_NOT_FOUND = "Skill '{name}' has no version {version} to roll back to."
ERR_SKILL_DUPLICATE = "Skill '{name}' already exists for agent '{agent}'."
ERR_SKILL_DOC_LOAD_FAILED = "Failed to load SKILL.md for '{name}' from {source}: {error}"
ERR_SKILL_DOC_VALIDATION = "SKILL.md frontmatter for '{name}' is invalid: {error}"
ERR_SKILL_TOOL_CODE_TOO_LONG = "tool_code for skill '{name}' exceeds {max_length} characters."
ERR_SKILL_TOOL_CODE_BLOCKED = "tool_code for skill '{name}' uses a blocked import or call: '{token}'."
ERR_WORKFLOW_DUPLICATE = "Workflow '{name}' is already registered."
ERR_WORKFLOW_NOT_FOUND = "Workflow '{name}' not found in registry."
ERR_WORKFLOW_DELETE_BUILTIN = "Workflow '{name}' is a builtin and cannot be deleted; disable it instead."
ERR_WORKFLOW_NODE_FAILED = "Workflow '{workflow}' node '{node}' failed: {error}"
ERR_TOOL_DUPLICATE = "Tool '{name}' is already registered in SharedToolRegistry."
ERR_TOOL_NOT_FOUND = "Tool '{name}' not found in SharedToolRegistry."
ERR_PROMPT_FRAGMENT_NOT_FOUND = "Prompt fragment '{key}' not found for agent '{agent}'."
ERR_SECRETS_LOAD = "Failed to load secret '{secret}' from {provider}: {error}"
ERR_SECRETS_CACHE = "Secret '{secret}' was not loaded at startup."
ERR_SECRETS_CONFIG_REQUIRED = "Secrets provider configuration is required in every environment. No bypass exists."
ERR_CHECKPOINTER_INIT = "Failed to initialize checkpointer: {error}"
ERR_LITELLM_ROUTER_UNREACHABLE = "LiteLLM proxy at '{url}' did not respond: {error}"
ERR_WORKFLOW_MODE_INVALID = "workflow_mode '{mode}' invalid. Valid: {valid}"
ERR_AGENT_CONFIG_NOT_FOUND = "AgentConfigDocument not found for agent_name '{agent_name}'; seed it first."
ERR_STRUCTURED_OUTPUT_PARSE = "Agent '{agent_name}' response did not conform to its declared result model: {error}"
ERR_AGENT_INVOCATION_TIMEOUT = "Agent '{agent_name}' invocation exceeded invocation_timeout_seconds={timeout}."
ERR_SUPERVISOR_NO_WORKFLOWS = "SupervisorAgent has no registered, enabled workflows to route to."
ERR_SEED_MISSING_REQUIRED_FIELD = "Cannot seed '{collection}' document '{key}': required field '{field}' has no default and was not provided."
ERR_UNKNOWN_SECRETS_PROVIDER = "Unknown secrets provider '{value}'. Valid: {valid}"
ERR_UNKNOWN_OBJECT_STORAGE_PROVIDER = "Unknown object storage provider '{value}'. Valid: {valid}"
ERR_UNKNOWN_CHECKPOINTER = "Unknown checkpointer backend '{value}'. Valid: {valid}"
ERR_UNKNOWN_LLM_ROUTING = "Unknown LLM routing '{value}'. Valid: {valid}"
ERR_UNKNOWN_LLM_OBSERVABILITY = "Unknown LLM observability backend '{value}'. Valid: {valid}"
ERR_UNKNOWN_PLATFORM_OBSERVABILITY = "Unknown platform observability backend '{value}'. Valid: {valid}"

# ── Log event names (structlog event= values) ────────────────────────────────
LOG_AGENT_BUILD_START = "agent.build.start"
LOG_AGENT_BUILD_COMPLETE = "agent.build.complete"
LOG_AGENT_INVOKE_START = "agent.invoke.start"
LOG_AGENT_INVOKE_COMPLETE = "agent.invoke.complete"
LOG_AGENT_STREAM_START = "agent.stream.start"
LOG_AGENT_STREAM_COMPLETE = "agent.stream.complete"
LOG_WORKFLOW_BUILD_START = "workflow.build.start"
LOG_WORKFLOW_BUILD_COMPLETE = "workflow.build.complete"
LOG_WORKFLOW_INVOKE_START = "workflow.invoke.start"
LOG_WORKFLOW_INVOKE_COMPLETE = "workflow.invoke.complete"
LOG_WORKFLOW_STREAM_START = "workflow.stream.start"
LOG_WORKFLOW_STREAM_COMPLETE = "workflow.stream.complete"
LOG_LLM_PROVIDER_INIT = "llm_provider.init"
LOG_MCP_CLIENT_INIT = "mcp_client.init"
LOG_MCP_CLIENT_INIT_FAILED = "mcp_client.init.failed"
LOG_TOOL_REGISTERED = "shared_tool_registry.registered"
LOG_SECRETS_LOAD = "secrets.load"
LOG_SECRETS_LOAD_FAILED = "secrets.load.failed"
LOG_CHECKPOINTER_INIT = "checkpointer.init"
LOG_LITELLM_ROUTER_CALL = "litellm_router.call"
LOG_SUPERVISOR_ROUTING_DECISION = "supervisor.routing_decision"
LOG_SKILL_LOAD = "skill.load"
LOG_SKILL_DOC_CACHE_HIT = "skill.doc.cache_hit"
LOG_SKILL_DOC_CACHE_MISS = "skill.doc.cache_miss"
LOG_SHARED_PROMPT_LOAD = "shared_prompt_store.load"
LOG_SHARED_PROMPT_HOT_RELOAD = "shared_prompt_store.hot_reload"
LOG_SEED_START = "seeder.start"
LOG_SEED_COMPLETE = "seeder.complete"
LOG_SEED_SKIPPED_EXISTING = "seeder.skipped_existing"

# ── UI/prompt labels ──────────────────────────────────────────────────────────
LABEL_LOAD_SKILL_TOOL = "load_skill"
LABEL_LOAD_SKILL_DESCRIPTION = "Load the full documentation for a named skill."
LABEL_SKILLS_SECTION_HEADER = "## Available Skills"
LABEL_SKILLS_LOAD_HINT = "Call load_skill(name) to load full instructions for any skill above."
LABEL_WORKFLOW_TOOL_PREFIX = "run_workflow_"
LABEL_WORKFLOW_PARALLEL_NOTE = "This workflow's nodes may run concurrently; do not assume ordering in aggregated output."
LABEL_WORKFLOW_SEQUENTIAL_NOTE = "This workflow's nodes run strictly in order; each node may rely on the previous node's output."
# ══════════════════════════════════════════════════════════════════════════════
# v0.8.0 additions — secrets contract, default LLM, local emulator,
# startup/lifecycle, MCP config. Every English string lives here (project rule).
# ══════════════════════════════════════════════════════════════════════════════

# ── Canonical secret names (provider-agnostic; each provider maps them natively) ──
SECRET_MONGODB_URI = "MONGODB-URI"
SECRET_ANTHROPIC_API_KEY = "ANTHROPIC-API-KEY"
SECRET_OPENAI_API_KEY = "OPENAI-API-KEY"
SECRET_AZURE_OPENAI_API_KEY = "AZURE-OPENAI-API-KEY"
SECRET_AZURE_OPENAI_ENDPOINT = "AZURE-OPENAI-ENDPOINT"
SECRET_AZURE_OPENAI_DEPLOYMENT_NAME = "AZURE-OPENAI-DEPLOYMENT-NAME"
SECRET_LANGFUSE_PUBLIC_KEY = "LANGFUSE-PUBLIC-KEY"
SECRET_LANGFUSE_SECRET_KEY = "LANGFUSE-SECRET-KEY"
SECRET_AZURE_BLOB_CONNECTION_STRING = "AZURE-BLOB-CONNECTION-STRING"
SECRET_LITELLM_PROXY_BASE_URL = "LITELLM-PROXY-BASE-URL"
SECRET_LITELLM_PROXY_API_KEY = "LITELLM-PROXY-API-KEY"
SECRET_GROQ_API_KEY = "GROQ-API-KEY"
ALL_SECRET_NAMES: tuple[str, ...] = (
    SECRET_MONGODB_URI,
    SECRET_ANTHROPIC_API_KEY,
    SECRET_OPENAI_API_KEY,
    SECRET_AZURE_OPENAI_API_KEY,
    SECRET_AZURE_OPENAI_ENDPOINT,
    SECRET_AZURE_OPENAI_DEPLOYMENT_NAME,
    SECRET_LANGFUSE_PUBLIC_KEY,
    SECRET_LANGFUSE_SECRET_KEY,
    SECRET_AZURE_BLOB_CONNECTION_STRING,
    SECRET_LITELLM_PROXY_BASE_URL,
    SECRET_LITELLM_PROXY_API_KEY,
    SECRET_GROQ_API_KEY,
)

# ── Default LLM (Ollama + gpt-oss:20b) ────────────────────────────────────────
GROQ_MODEL_PROVIDER_PREFIX = "groq"
DEFAULT_LLM_PROVIDER_VALUE = LLM_PROVIDER_GROQ
DEFAULT_LLM_MODEL_VALUE = "openai/gpt-oss-120b"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_NUM_CTX = 8192
OLLAMA_MODEL_PROVIDER_PREFIX = "ollama"
OLLAMA_TAGS_PATH = "/api/tags"

# ── Azure emulator (floci-az) — local development only ────────────────────────
FLOCI_AZ_DEFAULT_ENDPOINT = "http://localhost:4577"
FLOCI_AZ_DEFAULT_ACCOUNT = "devstoreaccount1"
FLOCI_AZ_DEFAULT_ACCOUNT_KEY = (
    "Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw=="
)
FLOCI_AZ_KEYVAULT_SUFFIX = "-keyvault"
FLOCI_AZ_FAKE_TOKEN = "floci-az-emulator-token"
FLOCI_AZ_FAKE_TOKEN_TTL_SECONDS = 3600
SKILL_DOCS_DEFAULT_CONTAINER = "skill-docs"

# ── Startup / lifecycle errors ────────────────────────────────────────────────
ERR_SECRETS_REQUIRED_MISSING = (
    "Required secret(s) not found in {provider}: {names}. Create them in the vault, or change the "
    "setting that makes them required."
)
ERR_AZURE_EMULATOR_NOT_ALLOWED = (
    "AZURE_EMULATOR_ENDPOINT is set but ENVIRONMENT='{environment}'. The Azure emulator is for "
    "ENVIRONMENT=development only; unset AZURE_EMULATOR_ENDPOINT and use a real Key Vault."
)
ERR_MONGODB_UNREACHABLE = (
    "MongoDB is unreachable at {host} (waited {timeout_ms} ms): {error}. Start it with "
    "`docker compose up -d mongodb` or correct the MONGODB-URI secret."
)
ERR_LLM_CREDENTIAL_MISSING = (
    "LLM provider '{provider}' needs '{secret}' but it was not resolved. Add it to the secrets "
    "provider, or point DEFAULT_LLM_PROVIDER / the agent's LLMConfig at a provider you have set up."
)
ERR_OLLAMA_UNREACHABLE = (
    "Ollama is not reachable at {url}: {error}. Start it (`ollama serve`) and pull the model "
    "(`ollama run {model}`), or set OLLAMA_BASE_URL."
)
ERR_OLLAMA_MODEL_NOT_FOUND = (
    "Ollama at {url} does not have model '{model}'. Run `ollama run {model}` (or `ollama pull "
    "{model}`) first. Models available: {available}."
)
ERR_BLOB_STORAGE_NOT_CONFIGURED = (
    "Azure Blob storage is not configured: set the AZURE-BLOB-CONNECTION-STRING secret, or "
    "AZURE_BLOB_USE_MANAGED_IDENTITY=true with AZURE_BLOB_ACCOUNT_URL."
)
ERR_BLOB_STORAGE_OPERATION = "Blob storage {operation} failed for '{container}/{path}' ({provider}): {error}"
ERR_MCP_CONFIG_INVALID = "MCP servers config '{path}' is invalid: {error}"

# ── Startup / lifecycle log events ────────────────────────────────────────────
LOG_SECRETS_OPTIONAL_MISSING = "secrets.optional_missing"
LOG_SECRETS_ALREADY_RESOLVED = "secrets.already_resolved"
LOG_AZURE_EMULATOR_ACTIVE = "azure.emulator.active"
LOG_MONGODB_CONNECTED = "mongodb.connected"
LOG_OLLAMA_VERIFIED = "ollama.verified"
LOG_LANGFUSE_DISABLED = "langfuse.disabled"
LOG_MCP_ENABLED_NO_SERVERS = "factory.mcp.enabled_no_servers"
LOG_MCP_SERVERS_LOADED = "factory.mcp.servers_loaded"
LOG_RUNTIME_CLOSING = "runtime.closing"
LOG_RUNTIME_CLOSE_STEP_FAILED = "runtime.close_step_failed"
LOG_RUNTIME_CLOSED = "runtime.closed"
LOG_BUILD_ROLLBACK = "factory.build_failed_rollback"

# ── Azure Key Vault client bounds (an unreachable vault must fail in seconds, not minutes) ──
AZURE_KEYVAULT_RETRY_TOTAL = 3
AZURE_KEYVAULT_CONNECTION_TIMEOUT_SECONDS = 10

# ── v0.9.0: ModelRetryMiddleware raises the original error once retries are exhausted ──
MODEL_RETRY_ON_FAILURE = "error"

# ── v0.9.0: providers whose API rejects JSON-schema mode combined with tools -> structured output via ToolStrategy ──
PROVIDERS_REQUIRING_TOOL_STRATEGY: frozenset[str] = frozenset([LLM_PROVIDER_GROQ])

# ── v0.9.0: llm-live diagnostic ──
LLM_LIVE_TRACE_TIMEOUT_SECONDS = 100

# ── v0.9.0: appended to the system prompt for PROVIDERS_REQUIRING_TOOL_STRATEGY ──
TOOL_STRATEGY_COMPLETION_INSTRUCTION = (
    "\n\nHOW TO FINISH: when you have enough information, you MUST end by calling the `{tool}` tool "
    "with your final result. Never reply with plain text. Do not repeat a tool call that already returned "
    "a result, and treat results marked as stub or placeholder as final (do not search again for them)."
)

# ── v0.10.0 ──
ERR_WORKFLOW_BUILD_FAILED = "Workflow '{name}' failed to build: {error}"
