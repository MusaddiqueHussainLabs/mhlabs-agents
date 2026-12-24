from __future__ import annotations

from collections.abc import Awaitable, Callable
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import PrivateAttr
from pymongo import AsyncMongoClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool as build_tool
from langchain.agents import create_agent
from langchain.agents.middleware import (
    PIIMiddleware,
    HumanInTheLoopMiddleware,
    ModelRetryMiddleware,
    ToolRetryMiddleware,
    TodoListMiddleware,
)
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
import structlog

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.config.startup import resolve_secrets
from mhlabs_agents.shared.constants import (
    ERR_UNKNOWN_OBJECT_STORAGE_PROVIDER,
    OBJECT_STORAGE_AZURE_BLOB,
    OBJECT_STORAGE_AWS_S3,
    OBJECT_STORAGE_GCP_CLOUD_STORAGE,
    OBJECT_STORAGE_MINIO,
    LLM_ROUTING_LITELLM_AUTO_ROUTER,
    LOG_BUILD_ROLLBACK,
    LOG_MCP_ENABLED_NO_SERVERS,
    LOG_MCP_SERVERS_LOADED,
    LOG_RUNTIME_CLOSE_STEP_FAILED,
    LOG_RUNTIME_CLOSED,
    LOG_RUNTIME_CLOSING,
)
from mhlabs_agents.shared.db.beanie_init import init_beanie_db, init_checkpointer
from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository
from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository
from mhlabs_agents.shared.db.repositories.workflow_repository import WorkflowRepository
from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
from mhlabs_agents.shared.db.seeder import SeederService
from mhlabs_agents.shared.llm.llm_provider_factory import LLMProviderFactory
from mhlabs_agents.shared.observability.tracer_composite import CompositeTracer
from mhlabs_agents.shared.observability.build_tracer import build_composite_tracer
from mhlabs_agents.shared.prompts.shared_prompt_store import SharedPromptStore
from mhlabs_agents.shared.storage.base_blob_storage_provider import BaseBlobStorageProvider
from mhlabs_agents.shared.storage.azure_blob_provider import AzureBlobProvider
from mhlabs_agents.shared.storage.aws_s3_provider import AWSS3Provider
from mhlabs_agents.shared.storage.gcp_cloud_storage_provider import GCPCloudStorageProvider
from mhlabs_agents.shared.storage.minio_provider import MinIOProvider
from mhlabs_agents.shared.tools.shared_tool_registry import SharedToolRegistry
from mhlabs_agents.shared.workflows.workflow_registry import WorkflowRegistry
from mhlabs_agents.shared.models.agent_config_document import MemoryConfig

logger = structlog.get_logger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════════
# Provider Selection Factory Functions
# ═══════════════════════════════════════════════════════════════════════════════════


def create_blob_storage_provider(settings: Settings) -> BaseBlobStorageProvider:
    """Factory dispatch for object storage provider selection."""
    if settings.OBJECT_STORAGE_PROVIDER == OBJECT_STORAGE_AZURE_BLOB:
        return AzureBlobProvider(
            account_url=settings.AZURE_BLOB_ACCOUNT_URL,
            connection_string=settings.AZURE_BLOB_CONNECTION_STRING,
            use_managed_identity=settings.AZURE_BLOB_USE_MANAGED_IDENTITY,
        )
    elif settings.OBJECT_STORAGE_PROVIDER == OBJECT_STORAGE_AWS_S3:
        return AWSS3Provider(
            bucket=settings.AWS_S3_BUCKET,
            region=settings.AWS_REGION,
        )
    elif settings.OBJECT_STORAGE_PROVIDER == OBJECT_STORAGE_GCP_CLOUD_STORAGE:
        return GCPCloudStorageProvider(
            bucket=settings.GCP_GCS_BUCKET,
            project_id=settings.GCP_PROJECT_ID,
        )
    elif settings.OBJECT_STORAGE_PROVIDER == OBJECT_STORAGE_MINIO:
        return MinIOProvider(
            endpoint_url=settings.MINIO_ENDPOINT_URL,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            bucket=settings.MINIO_BUCKET,
        )
    else:
        raise ValueError(
            ERR_UNKNOWN_OBJECT_STORAGE_PROVIDER.format(
                value=settings.OBJECT_STORAGE_PROVIDER,
                valid=sorted([
                    OBJECT_STORAGE_AZURE_BLOB,
                    OBJECT_STORAGE_AWS_S3,
                    OBJECT_STORAGE_GCP_CLOUD_STORAGE,
                    OBJECT_STORAGE_MINIO,
                ]),
            )
        )


# ═══════════════════════════════════════════════════════════════════════════════════
# STEP 1–9: Individual wiring functions, order
# ═══════════════════════════════════════════════════════════════════════════════════


async def resolve_secrets_step(settings: Settings) -> Any:
    """STEP 1: Resolve secrets from the configured provider (once per Settings instance)."""
    return await resolve_secrets(settings)


async def build_beanie(settings: Settings) -> AsyncMongoClient:
    """STEP 2: Initialize Beanie/MongoDB and return the client."""
    return await init_beanie_db(settings)


async def build_checkpointer(
    settings: Settings, memory_config: MemoryConfig
) -> tuple[BaseCheckpointSaver, Callable[[], Awaitable[None]]]:
    """STEP 3: Initialize the checkpointer (LangGraph thread checkpoint backend)."""
    return await init_checkpointer(settings, memory_config)


def build_blob_storage_provider(settings: Settings) -> BaseBlobStorageProvider:
    """STEP 4: Build the blob storage provider (dispatches to selected provider)."""
    return create_blob_storage_provider(settings)


def build_tracer(settings: Settings) -> CompositeTracer:
    """STEP 5: Build the composite tracer (fan-out to all observability backends)."""
    return build_composite_tracer(settings)


async def build_llm_provider_factory(settings: Settings) -> LLMProviderFactory:
    """
    STEP 6: Build the LLM provider factory.
    If llm_routing=litellm_auto_router, verify the proxy is reachable before returning.
    """
    factory = LLMProviderFactory(settings)
    await factory.verify_default_provider()
    # If using litellm auto-router, verify reachability
    if settings.LLM_ROUTING == LLM_ROUTING_LITELLM_AUTO_ROUTER and settings.LITELLM_PROXY_BASE_URL:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.get(
                    f"{settings.LITELLM_PROXY_BASE_URL}/health",
                )
            logger.info("factory.litellm_proxy.verified", url=settings.LITELLM_PROXY_BASE_URL)
        except Exception as e:
            from mhlabs_agents.shared.constants import ERR_LITELLM_ROUTER_UNREACHABLE
            raise RuntimeError(
                ERR_LITELLM_ROUTER_UNREACHABLE.format(
                    url=settings.LITELLM_PROXY_BASE_URL,
                    error=str(e),
                )
            ) from e
    return factory


def build_mcp(settings: Settings) -> tuple[Any, Any] | tuple[None, None]:
    """
    STEP 7: Build MCP server registry and client factory.
    MCP_ENABLED=false -> (None, None). Enabled -> (registry, client_factory); servers come from
    MCP_SERVERS_CONFIG_PATH. Enabled with no servers is legal but logged at warning level.
    """
    if not settings.MCP_ENABLED:
        logger.info("factory.mcp.disabled", mcp_enabled=settings.MCP_ENABLED)
        return None, None
    from mhlabs_agents.shared.mcp.mcp_client_factory import MCPClientFactory
    from mhlabs_agents.shared.mcp.mcp_registry import MCPServerRegistry

    registry = MCPServerRegistry()
    if settings.MCP_SERVERS_CONFIG_PATH:
        count = registry.load_from_file(settings.MCP_SERVERS_CONFIG_PATH)
        logger.info(LOG_MCP_SERVERS_LOADED, count=count, path=settings.MCP_SERVERS_CONFIG_PATH)
    if not registry.list_all():
        logger.warning(LOG_MCP_ENABLED_NO_SERVERS, hint="set MCP_SERVERS_CONFIG_PATH or MCP_ENABLED=false")
    return registry, MCPClientFactory(registry)


def build_prompt_store(config_repository: ConfigRepository) -> SharedPromptStore:
    """STEP 8: Build the shared prompt store (MongoDB-backed with in-memory cache)."""
    return SharedPromptStore(config_repository)


def build_shared_tool_registry() -> SharedToolRegistry:
    """STEP 9: Build the shared tool registry (unified registration point for all tools)."""
    return SharedToolRegistry()


# ═══════════════════════════════════════════════════════════════════════════════════
# STEP 10: Shared dependencies bundle
# ═══════════════════════════════════════════════════════════════════════════════════


@dataclass
class SharedDeps:
    """
    Bundles shared, constructor-injected collaborators built once in create_full_system()
    and threaded through every create_*_agent/create_*_workflow call.
    """

    checkpointer: BaseCheckpointSaver
    tracer: CompositeTracer
    tool_registry: SharedToolRegistry
    prompt_store: SharedPromptStore
    mcp_client_factory: Any
    blob_storage_provider: BaseBlobStorageProvider
    secrets_provider: Any
    config_repository: ConfigRepository
    skill_repository: SkillRepository
    workflow_repository: WorkflowRepository
    audit_repository: AuditRepository
    llm_provider_factory: LLMProviderFactory


# ═══════════════════════════════════════════════════════════════════════════════════
# Per-component factory functions (explicit signatures)
# ═══════════════════════════════════════════════════════════════════════════════════


async def create_example_research_agent(
    settings: Settings, deps: SharedDeps
) -> Any:
    """Create ExampleResearchAgent (import deferred — agent module not yet built in US-036)."""
    from mhlabs_agents.agents.example_research.agent import ExampleResearchAgent
    from mhlabs_agents.shared.skills.skill_registry import SkillRegistry
    from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader

    config = await deps.config_repository.get("example_research")
    skill_registry = SkillRegistry(
        agent_name="example_research",
        skill_repository=deps.skill_repository,
        doc_loader=SkillDocLoader(
            blob_storage_provider=deps.blob_storage_provider,
            http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
        ),
        dynamic_skills_enabled=settings.DYNAMIC_SKILLS_ENABLED,
    )
    llm = deps.llm_provider_factory.build_for_agent(config)
    agent = ExampleResearchAgent(
        llm=llm,
        config=config,
        registry=skill_registry,
        doc_loader=SkillDocLoader(
            blob_storage_provider=deps.blob_storage_provider,
            http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
        ),
        tracer=deps.tracer,
        checkpointer=deps.checkpointer,
        mcp_client_factory=deps.mcp_client_factory,
        prompt_store=deps.prompt_store,
        tool_registry=deps.tool_registry,
        audit_repository=deps.audit_repository,
        llm_provider_factory=deps.llm_provider_factory,
    )
    await agent.build()
    return agent


async def create_example_writer_agent(
    settings: Settings, deps: SharedDeps
) -> Any:
    """Create ExampleWriterAgent (import deferred — agent module not yet built in US-036)."""
    from mhlabs_agents.agents.example_writer.agent import ExampleWriterAgent
    from mhlabs_agents.shared.skills.skill_registry import SkillRegistry
    from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader

    config = await deps.config_repository.get("example_writer")
    skill_registry = SkillRegistry(
        agent_name="example_writer",
        skill_repository=deps.skill_repository,
        doc_loader=SkillDocLoader(
            blob_storage_provider=deps.blob_storage_provider,
            http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
        ),
        dynamic_skills_enabled=settings.DYNAMIC_SKILLS_ENABLED,
    )
    llm = deps.llm_provider_factory.build_for_agent(config)
    agent = ExampleWriterAgent(
        llm=llm,
        config=config,
        registry=skill_registry,
        doc_loader=SkillDocLoader(
            blob_storage_provider=deps.blob_storage_provider,
            http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
        ),
        tracer=deps.tracer,
        checkpointer=deps.checkpointer,
        mcp_client_factory=deps.mcp_client_factory,
        prompt_store=deps.prompt_store,
        tool_registry=deps.tool_registry,
        audit_repository=deps.audit_repository,
        llm_provider_factory=deps.llm_provider_factory,
    )
    await agent.build()
    return agent


async def create_supervisor_agent(
    settings: Settings,
    deps: SharedDeps,
    workflow_registry: WorkflowRegistry,
) -> Any:
    """Create SupervisorAgent (import deferred — agent module not yet built in US-036)."""
    from mhlabs_agents.agents.supervisor.agent import SupervisorAgent
    from mhlabs_agents.shared.skills.skill_registry import SkillRegistry
    from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader

    config = await deps.config_repository.get("supervisor")
    skill_registry = SkillRegistry(
        agent_name="supervisor",
        skill_repository=deps.skill_repository,
        doc_loader=SkillDocLoader(
            blob_storage_provider=deps.blob_storage_provider,
            http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
        ),
        dynamic_skills_enabled=settings.DYNAMIC_SKILLS_ENABLED,
    )
    llm = deps.llm_provider_factory.build_for_agent(config)
    agent = SupervisorAgent(
        llm=llm,
        config=config,
        registry=skill_registry,
        doc_loader=SkillDocLoader(
            blob_storage_provider=deps.blob_storage_provider,
            http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
        ),
        tracer=deps.tracer,
        checkpointer=deps.checkpointer,
        mcp_client_factory=deps.mcp_client_factory,
        prompt_store=deps.prompt_store,
        tool_registry=deps.tool_registry,
        audit_repository=deps.audit_repository,
        llm_provider_factory=deps.llm_provider_factory,
        workflow_registry=workflow_registry,
    )
    await agent.build()
    return agent


async def create_example_workflow(
    settings: Settings,
    deps: SharedDeps,
    agents: dict[str, Any],
) -> Any:
    """Create ExampleWorkflow (import deferred — workflow module not yet built in US-036)."""
    from mhlabs_agents.workflows.example_workflow.workflow import ExampleWorkflow

    workflow_doc = await deps.workflow_repository.get("example_workflow")
    workflow = ExampleWorkflow(
        definition=workflow_doc,
        agents=agents,
        tracer=deps.tracer,
        checkpointer=deps.checkpointer,
        prompt_store=deps.prompt_store,
        audit_repository=deps.audit_repository,
    )
    await workflow.build()
    return workflow


# ═══════════════════════════════════════════════════════════════════════════════════
# Main entry point: create_full_system
# ═══════════════════════════════════════════════════════════════════════════════════


async def build_agent_from_spec(settings: Settings, deps: SharedDeps, spec: Any) -> Any:
    """Upsert the AgentConfigDocument for a consumer AgentSpec and build the agent."""
    from mhlabs_agents.registration import RegistrationError
    from mhlabs_agents.shared.agents.generic_agent import GenericAgent
    from mhlabs_agents.shared.models.agent_config_document import (
        AgentConfigDocument,
        LLMConfig,
        PromptConfig,
    )
    from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader
    from mhlabs_agents.shared.skills.skill_registry import SkillRegistry

    llm_config = spec.llm or LLMConfig(
        streaming=spec.streaming, max_tokens=spec.max_tokens, **settings.llm_seed_values()
    )
    wanted = AgentConfigDocument(
        agent_name=spec.name,
        display_name=spec.display_name or spec.name,
        description=spec.description,
        graph_recursion_limit=spec.graph_recursion_limit,
        llm=llm_config,
        invocation_timeout_seconds=spec.invocation_timeout_seconds,
        prompt=PromptConfig(base=spec.system_prompt),
        is_active=True,
    )
    config = await deps.config_repository.get(spec.name)
    if config is None:
        config = await deps.config_repository.upsert(wanted)
    elif spec.update_existing:
        config.display_name = wanted.display_name
        config.description = wanted.description
        config.graph_recursion_limit = wanted.graph_recursion_limit
        config.llm = wanted.llm
        config.invocation_timeout_seconds = wanted.invocation_timeout_seconds
        config.prompt.base = spec.system_prompt
        await config.save()

    def make_loader() -> SkillDocLoader:
        return SkillDocLoader(
            blob_storage_provider=deps.blob_storage_provider,
            http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
        )

    agent_class = spec.agent_class or GenericAgent
    extra: dict[str, Any] = {}
    if agent_class is GenericAgent:
        extra = {"agent_name": spec.name, "result_model": spec.result_model, "tools": spec.tools}
    agent = agent_class(
        llm=deps.llm_provider_factory.build_for_agent(config),
        config=config,
        registry=SkillRegistry(
            agent_name=spec.name,
            skill_repository=deps.skill_repository,
            doc_loader=make_loader(),
            dynamic_skills_enabled=settings.DYNAMIC_SKILLS_ENABLED,
        ),
        doc_loader=make_loader(),
        tracer=deps.tracer,
        checkpointer=deps.checkpointer,
        mcp_client_factory=deps.mcp_client_factory,
        prompt_store=deps.prompt_store,
        tool_registry=deps.tool_registry,
        audit_repository=deps.audit_repository,
        llm_provider_factory=deps.llm_provider_factory,
        **extra,
    )
    if agent.agent_name != spec.name:
        raise RegistrationError(
            f"AgentSpec name {spec.name!r} does not match {agent_class.__name__}.agent_name {agent.agent_name!r}"
        )
    await agent.build()
    return agent


async def build_workflow_from_spec(
    settings: Settings, deps: SharedDeps, spec: Any, agents: dict[str, Any]
) -> Any:
    """Upsert the WorkflowDocument for a consumer WorkflowSpec and build the workflow."""
    from mhlabs_agents.shared.constants import NODE_AGGREGATOR, WORKFLOW_MODE_SEQUENTIAL
    from mhlabs_agents.shared.models.workflow_document import WorkflowDocument, WorkflowNodeConfig
    from mhlabs_agents.shared.workflows.sequential_workflow import SequentialWorkflow

    agent_names = list(spec.agents)
    nodes = [WorkflowNodeConfig(node_name=f"{a}_node", agent_name=a) for a in agent_names]
    nodes.append(WorkflowNodeConfig(node_name=NODE_AGGREGATOR, agent_name=""))
    wanted = WorkflowDocument(
        workflow_name=spec.name,
        display_name=spec.display_name or spec.name,
        description=spec.description,
        is_builtin=False,
        agent_names=agent_names,
        nodes=nodes,
        node_order=[n.node_name for n in nodes],
        default_mode=WORKFLOW_MODE_SEQUENTIAL,
        can_run_parallel=False,
    )
    doc = await deps.workflow_repository.get(spec.name)
    if doc is None:
        doc = await deps.workflow_repository.upsert(wanted)
    elif spec.update_existing:
        doc.display_name, doc.description = wanted.display_name, wanted.description
        doc.agent_names, doc.nodes, doc.node_order = wanted.agent_names, wanted.nodes, wanted.node_order
        await doc.save()
    workflow_class = spec.workflow_class or SequentialWorkflow
    workflow = workflow_class(
        definition=doc,
        agents=agents,
        tracer=deps.tracer,
        checkpointer=deps.checkpointer,
        prompt_store=deps.prompt_store,
        audit_repository=deps.audit_repository,
    )
    await workflow.build()
    return workflow


class SystemRuntime:
    """
    Owns every resource the wiring opens and closes them in reverse order (lifecycle).
    Usable as `async with await create_runtime(settings) as rt:`; aclose() is idempotent and never raises.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.supervisor: Any = None
        self.agents: dict[str, Any] = {}
        self.workflows: dict[str, Any] = {}
        self._closers: list[tuple[str, Callable[[], Awaitable[None]]]] = []
        self._closed = False

    def register_closer(self, name: str, closer: Callable[[], Awaitable[None]]) -> None:
        self._closers.append((name, closer))

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        logger.info(LOG_RUNTIME_CLOSING, steps=[n for n, _ in reversed(self._closers)])
        for name, closer in reversed(self._closers):
            try:
                await closer()
            except Exception as e:
                logger.warning(LOG_RUNTIME_CLOSE_STEP_FAILED, step=name, error=str(e))
        logger.info(LOG_RUNTIME_CLOSED)

    async def run_agent(self, name: str, text: str, **context: Any) -> Any:
        """Invoke one agent with a plain text request. Returns its AgentOutput."""
        from mhlabs_agents.shared.models.pydantic_io import AgentInput

        agent = self._lookup(self.agents, name, "agent")
        return await agent.invoke(AgentInput(messages=[{"role": "user", "content": text}], context=context))

    async def run_workflow(self, name: str, text: str) -> Any:
        """Invoke one workflow with a plain text request."""
        from mhlabs_agents.shared.models.pydantic_io import AgentInput

        workflow = self._lookup(self.workflows, name, "workflow")
        return await workflow.invoke(AgentInput(messages=[{"role": "user", "content": text}]))

    async def ask(self, text: str, workflow: str | None = None) -> Any:
        """Send a request to the supervisor; workflow= forces routing to that workflow."""
        from mhlabs_agents.registration import RegistrationError
        from mhlabs_agents.shared.models.pydantic_io import SupervisorInput

        if self.supervisor is None:
            raise RegistrationError("No supervisor was built (create_runtime(..., supervisor=False)).")
        return await self.supervisor.invoke(
            SupervisorInput(messages=[{"role": "user", "content": text}], selected_workflow=workflow)
        )

    @staticmethod
    def _lookup(registry: dict[str, Any], name: str, kind: str) -> Any:
        if name not in registry:
            raise KeyError(f"Unknown {kind} {name!r}. Available: {sorted(registry)}")
        return registry[name]

    async def __aenter__(self) -> "SystemRuntime":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()


async def create_runtime(
    settings: Settings,
    *,
    agents: Sequence[Any] = (),
    workflows: Sequence[Any] = (),
    include_examples: bool = True,
    supervisor: bool = True,
) -> SystemRuntime:
    """
    The primary entry point: wires the whole system, returns a SystemRuntime that
    owns every open resource. On any failure the partially-built system is rolled back (closed) and
    the original exception re-raised.

    agents / workflows: consumer declarations (AgentSpec / WorkflowSpec) validated BEFORE anything
    is opened. include_examples=False omits the built-in example agents/workflow; supervisor=False
    omits the supervisor. With no arguments the behavior is exactly the pre-v0.10.0 behavior.
    """
    from mhlabs_agents.registration import validate_specs

    validate_specs(agents, workflows, include_examples)
    logger.info("factory.create_full_system.start")
    runtime = SystemRuntime(settings)
    try:
        # STEP 1: Resolve secrets (unconditional, first; resolved once, provider reused)
        secrets_provider = await resolve_secrets_step(settings)
        runtime.register_closer("secrets_provider", secrets_provider.close)
        logger.info("factory.step1.secrets_resolved")

        # STEP 2: Initialize Beanie/MongoDB (client retained so it can be closed)
        mongo_client = await build_beanie(settings)
        runtime.register_closer("mongodb_client", mongo_client.close)
        logger.info("factory.step2.beanie_initialized")

        # STEP 3: Checkpointer
        checkpointer, checkpointer_closer = await build_checkpointer(settings, MemoryConfig())
        runtime.register_closer("checkpointer", checkpointer_closer)
        logger.info("factory.step3.checkpointer_initialized")

        # STEP 4: Blob storage provider
        blob_storage_provider = build_blob_storage_provider(settings)
        runtime.register_closer("blob_storage", getattr(blob_storage_provider, "close", _noop))
        logger.info("factory.step4.blob_storage_initialized")

        # STEP 5: Tracer (flush closes it)
        tracer = build_tracer(settings)
        runtime.register_closer("tracer_flush", tracer.flush)
        logger.info("factory.step5.tracer_initialized")

        # STEP 6: LLM provider factory (+ Ollama / LiteLLM verification)
        llm_provider_factory = await build_llm_provider_factory(settings)
        logger.info("factory.step6.llm_provider_factory_initialized")

        # STEP 7: MCP (conditional)
        _mcp_registry, mcp_client_factory = build_mcp(settings)
        logger.info("factory.step7.mcp_initialized")

        # STEP 8-9: prompt store, tool registry
        config_repository = ConfigRepository()
        prompt_store = build_prompt_store(config_repository)
        tool_registry = build_shared_tool_registry()
        logger.info("factory.step8.prompt_store_initialized")
        logger.info("factory.step9.tool_registry_initialized")

        audit_repository = AuditRepository()
        skill_repository = SkillRepository(audit_repository=audit_repository)
        workflow_repository = WorkflowRepository(audit_repository=audit_repository)

        deps = SharedDeps(
            checkpointer=checkpointer,
            tracer=tracer,
            tool_registry=tool_registry,
            prompt_store=prompt_store,
            mcp_client_factory=mcp_client_factory,
            blob_storage_provider=blob_storage_provider,
            secrets_provider=secrets_provider,
            config_repository=config_repository,
            skill_repository=skill_repository,
            workflow_repository=workflow_repository,
            audit_repository=audit_repository,
            llm_provider_factory=llm_provider_factory,
        )

        # STEP 10: Seed
        seeder = SeederService(
            config_repository=config_repository,
            skill_repository=skill_repository,
            workflow_repository=workflow_repository,
            settings=settings,
        )
        for report in await seeder.seed_all(include_examples=include_examples):
            logger.info(
                "factory.seeder_report",
                collection=report.collection,
                inserted=report.inserted,
                skipped=report.skipped_existing,
                errors=report.errors,
            )
        logger.info("factory.step10.seeding_complete")

        # STEP 11: built-in example agents (closed before everything else)
        agents_map: dict[str, Any] = {}
        workflows_map: dict[str, Any] = {}
        if include_examples:
            agents_map["example_research"] = await create_example_research_agent(settings, deps)
            runtime.register_closer("agent:example_research", agents_map["example_research"].close)
            logger.info("factory.agent_built", agent="example_research")
            agents_map["example_writer"] = await create_example_writer_agent(settings, deps)
            runtime.register_closer("agent:example_writer", agents_map["example_writer"].close)
            logger.info("factory.agent_built", agent="example_writer")

        # STEP 11b: consumer-declared agents
        for agent_spec in agents:
            built = await build_agent_from_spec(settings, deps, agent_spec)
            agents_map[agent_spec.name] = built
            runtime.register_closer(f"agent:{agent_spec.name}", built.close)
            logger.info("factory.agent_built", agent=agent_spec.name)

        # STEP 12-13: workflows + registry
        workflow_registry = WorkflowRegistry(workflow_repository, tool_registry)
        if include_examples:
            example_wf = await create_example_workflow(settings, deps, agents_map)
            workflows_map["example_workflow"] = example_wf
            logger.info("factory.workflow_built", workflow="example_workflow")
            await workflow_registry.register(example_wf)
            logger.info("factory.workflow_registered", workflow="example_workflow")
        for workflow_spec in workflows:
            wf = await build_workflow_from_spec(settings, deps, workflow_spec, agents_map)
            workflows_map[workflow_spec.name] = wf
            logger.info("factory.workflow_built", workflow=workflow_spec.name)
            await workflow_registry.register(wf)
            logger.info("factory.workflow_registered", workflow=workflow_spec.name)

        # STEP 14: supervisor LAST (so it can route to every registered workflow)
        supervisor_agent: Any = None
        if supervisor:
            supervisor_agent = await create_supervisor_agent(settings, deps, workflow_registry)
            runtime.register_closer("agent:supervisor", supervisor_agent.close)
            logger.info("factory.agent_built", agent="supervisor")

        runtime.supervisor, runtime.agents, runtime.workflows = supervisor_agent, agents_map, workflows_map
        logger.info("factory.create_full_system.complete")
        return runtime
    except BaseException:
        logger.error(LOG_BUILD_ROLLBACK)
        await runtime.aclose()
        raise


async def _noop() -> None:
    return None


async def create_full_system(
    settings: Settings,
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    """
    Tuple-returning entry point kept for existing callers. Prefer create_runtime().
    The runtime is attached as `supervisor.runtime`; release it with `await supervisor.runtime.aclose()`.
    """
    runtime = await create_runtime(settings)
    runtime.supervisor.runtime = runtime
    return runtime.supervisor, runtime.agents, runtime.workflows


# ═══════════════════════════════════════════════════════════════════════════════════
# Middleware smoke checks (demo_middleware) — one isolated create_agent()
# graph per middleware, built with a deterministic fake chat model/tool so each check
# proves the middleware's actual interception behavior (a real retry occurred, a real
# redaction happened, a real pause occurred) rather than a real LLM's non-deterministic
# output happening to look fine.
# ═══════════════════════════════════════════════════════════════════════════════════


class _ScriptedChatModel(BaseChatModel):
    """
    Deterministic fake BaseChatModel: returns pre-scripted AIMessage/Exception
    responses in order and records every prompt it actually receives, so a check
    can assert on retry counts or on what content reached the model.
    """

    responses: list[Any]

    _call_count: int = PrivateAttr(default=0)
    _received: list[list[BaseMessage]] = PrivateAttr(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted-fake-chat-model"

    def bind_tools(self, tools: Any, *, tool_choice: str | None = None, **kwargs: Any) -> Any:
        return self.bind(tools=tools)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self._received.append(list(messages))
        index = min(self._call_count, len(self.responses) - 1)
        self._call_count += 1
        response = self.responses[index]
        if isinstance(response, Exception):
            raise response
        return ChatResult(generations=[ChatGeneration(message=response)])


async def _check_model_retry_middleware() -> bool:
    """Forces one transient model failure; confirms ModelRetryMiddleware actually retries."""
    model = _ScriptedChatModel(responses=[RuntimeError("transient model failure"), AIMessage(content="ok")])
    graph = create_agent(model=model, tools=[], middleware=[ModelRetryMiddleware(max_retries=2)])
    result = await graph.ainvoke({"messages": [HumanMessage(content="hello")]})
    return model._call_count >= 2 and result["messages"][-1].content == "ok"


async def _check_tool_retry_middleware() -> bool:
    """Forces one transient tool failure; confirms ToolRetryMiddleware actually retries the tool call."""
    call_count = {"n": 0}

    @build_tool
    def flaky_tool(value: str) -> str:
        """A tool that fails once, then succeeds."""
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise RuntimeError("transient tool failure")
        return f"ok:{value}"

    tool_call = {"name": "flaky_tool", "args": {"value": "smoke-test"}, "id": "call-1"}
    model = _ScriptedChatModel(
        responses=[AIMessage(content="", tool_calls=[tool_call]), AIMessage(content="done")]
    )
    graph = create_agent(model=model, tools=[flaky_tool], middleware=[ToolRetryMiddleware(max_retries=2)])
    result = await graph.ainvoke({"messages": [HumanMessage(content="run the flaky tool")]})
    return call_count["n"] >= 2 and result["messages"][-1].content == "done"


async def _check_pii_middleware() -> bool:
    """Sends a fake email address; confirms PIIMiddleware redacts it before the model sees it."""
    model = _ScriptedChatModel(responses=[AIMessage(content="acknowledged")])
    graph = create_agent(model=model, tools=[], middleware=[PIIMiddleware("email", strategy="redact")])
    fake_email = "smoke.test.user" + "@" + "example.invalid"
    await graph.ainvoke({"messages": [HumanMessage(content=f"Contact me at {fake_email} about this.")]})
    if not model._received:
        return False
    last_prompt = model._received[-1]
    return not any(fake_email in getattr(msg, "content", "") for msg in last_prompt)


async def _check_todo_list_middleware() -> bool:
    """Confirms a todo-list-shaped state field is populated after write_todos is called."""
    todo_call = {
        "name": "write_todos",
        "args": {"todos": [{"content": "smoke-test step", "status": "pending"}]},
        "id": "call-1",
    }
    model = _ScriptedChatModel(
        responses=[AIMessage(content="", tool_calls=[todo_call]), AIMessage(content="done")]
    )
    graph = create_agent(model=model, tools=[], middleware=[TodoListMiddleware()])
    result = await graph.ainvoke({"messages": [HumanMessage(content="plan this out")]})
    return bool(result.get("todos"))


async def _check_human_in_the_loop_middleware(thread_id: str) -> bool:
    """Confirms invoking a tool configured in interrupt_on pauses the graph instead of executing it."""
    executed = {"n": 0}

    @build_tool
    def dangerous_tool(value: str) -> str:
        """A tool gated behind human approval."""
        executed["n"] += 1
        return f"executed:{value}"

    tool_call = {"name": "dangerous_tool", "args": {"value": "smoke-test"}, "id": "call-1"}
    model = _ScriptedChatModel(responses=[AIMessage(content="", tool_calls=[tool_call])])
    graph = create_agent(
        model=model,
        tools=[dangerous_tool],
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"dangerous_tool": True})],
        checkpointer=InMemorySaver(),
    )
    lg_config: dict[str, Any] = {"configurable": {"thread_id": thread_id}}
    result = await graph.ainvoke(  # type: ignore[call-overload]
        {"messages": [HumanMessage(content="do the dangerous thing")]}, config=lg_config
    )
    return executed["n"] == 0 and bool(result.get("__interrupt__"))


async def run_middleware_smoke_checks(agent: Any) -> dict[str, bool]:
    """
    Exercise each of the five core langchain.agents.middleware classes used by
    BaseAgent._middleware(), one at a time, against an isolated, deterministic
    create_agent() graph — proving each middleware actually intercepted what it's
    supposed to (a forced retry, an actual redaction, an actual pause), not merely
    that an agent still runs with it attached. `agent` is accepted so the
    HumanInTheLoopMiddleware check can scope its checkpoint thread_id to the
    calling agent, even though every check below builds its own synthetic graph
    rather than reusing the agent's own compiled one.
    """
    return {
        ModelRetryMiddleware.__name__: await _check_model_retry_middleware(),
        ToolRetryMiddleware.__name__: await _check_tool_retry_middleware(),
        PIIMiddleware.__name__: await _check_pii_middleware(),
        TodoListMiddleware.__name__: await _check_todo_list_middleware(),
        HumanInTheLoopMiddleware.__name__: await _check_human_in_the_loop_middleware(
            f"{agent.agent_name}-middleware-smoke-hitl"
        ),
    }
