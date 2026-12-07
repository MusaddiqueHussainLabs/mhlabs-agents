from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from contextlib import AsyncExitStack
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
from mhlabs_agents.shared.config.startup import resolve_secrets, create_secrets_provider
from mhlabs_agents.shared.constants import (
    ERR_UNKNOWN_OBJECT_STORAGE_PROVIDER,
    OBJECT_STORAGE_AZURE_BLOB,
    OBJECT_STORAGE_AWS_S3,
    OBJECT_STORAGE_GCP_CLOUD_STORAGE,
    OBJECT_STORAGE_MINIO,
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

@dataclass
class AgentRuntime:
    """Managed agent system with explicit resource lifecycle."""

    supervisor: Any
    agents: dict[str, Any]
    workflows: dict[str, Any]
    workflow_repository: WorkflowRepository
    workflow_registry: Any
    mongo_client: AsyncMongoClient
    resource_stack: AsyncExitStack

    async def close(self) -> None:
        """Release all resources owned by this runtime."""
        await self.resource_stack.aclose()

# Retain resources for legacy callers that cannot explicitly close runtimes.
_LEGACY_RUNTIMES: list[AgentRuntime] = []

# ═══════════════════════════════════════════════════════════════════════════════════
# Provider Selection Factory Functions (§4, §23)
# ═══════════════════════════════════════════════════════════════════════════════════


def create_blob_storage_provider(settings: Settings) -> BaseBlobStorageProvider:
    """Factory dispatch for object storage provider selection (§8)."""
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
# STEP 1–9: Individual wiring functions, in §23 order
# ═══════════════════════════════════════════════════════════════════════════════════


async def resolve_secrets_step(settings: Settings) -> None:
    """STEP 1: Resolve secrets from the configured provider."""
    await resolve_secrets(settings)


async def build_beanie(settings: Settings) -> AsyncMongoClient:
    """STEP 2: Initialize Beanie/MongoDB and return the client."""
    return await init_beanie_db(settings)


async def build_checkpointer(
    settings: Settings,
    memory_config: MemoryConfig,
    resource_stack: AsyncExitStack,
) -> BaseCheckpointSaver:
    """STEP 3: Initialize the checkpointer and retain its resources."""
    return await init_checkpointer(
        settings,
        memory_config,
        resource_stack,
    )


def build_blob_storage_provider(settings: Settings) -> BaseBlobStorageProvider:
    """STEP 4: Build the blob storage provider (dispatches to selected provider per §4)."""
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
    # If using litellm auto-router, verify reachability
    if settings.LITELLM_PROXY_BASE_URL:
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
    STEP 7: Build MCP server registry and client factory (if MCP_ENABLED=True).
    Returns (None, None) if MCP is disabled; otherwise (server_registry, client_factory).
    For now, returns (None, None) as this reference build defers actual MCP wiring
    to US-037+ (agent-specific MCP setup).
    """
    if not settings.MCP_ENABLED:
        logger.info("factory.mcp.disabled", mcp_enabled=settings.MCP_ENABLED)
        return None, None
    # MCP wiring deferred to agent construction (US-037+)
    logger.info("factory.mcp.enabled", mcp_enabled=settings.MCP_ENABLED)
    return None, None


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
    Bundles shared, constructor-injected collaborators built once during
    system initialization and threaded through every create_*_agent/create_*_workflow call.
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
# Per-component factory functions (§23 explicit signatures)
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
# Main entry point: build_system_components
# ═══════════════════════════════════════════════════════════════════════════════════


async def _build_system_components(
    settings: Settings,
    resource_stack: AsyncExitStack,
) -> tuple[Any, dict[str, Any], dict[str, Any], Any, Any, AsyncMongoClient]:
    """
    Internal builder for the complete agent system.

    Initializes shared dependencies, agents, workflows, and supervisor.
    Returns the system components together with the Beanie MongoDB client.
    The caller owns the lifecycle of the supplied resource_stack and returned client.

    Runs the full wiring order (SPEC.md §23) end-to-end:
      1. resolve_secrets
      2. beanie (MongoDB)
      3. checkpointer
      4. blob storage provider
      5. tracer
      6. LLM provider factory (+ litellm verification if applicable)
      7. MCP (if enabled)
      8. prompt store
      9. tool registry
      10. SeederService.seed_all()
      11. build each agent
      12. build each workflow
      13. register workflows in WorkflowRegistry
      14. build SupervisorAgent LAST (depends on workflow tools already registered)

    Returns the supervisor, agents, workflows, workflow repository,
    workflow registry, and Beanie MongoDB client.
    """
    logger.info("factory.build_system_components.start")

    # STEP 1: Resolve secrets (unconditional, first)
    await resolve_secrets_step(settings)
    logger.info("factory.step1.secrets_resolved")

    # STEP 2: Initialize Beanie/MongoDB
    mongo_client = await build_beanie(settings)
    resource_stack.push_async_callback(mongo_client.close)
    logger.info("factory.step2.beanie_initialized")

    # STEP 3: Initialize checkpointer
    memory_config = MemoryConfig()
    checkpointer = await build_checkpointer(
        settings,
        memory_config,
        resource_stack,
    )
    logger.info("factory.step3.checkpointer_initialized")

    # STEP 4: Build blob storage provider
    blob_storage_provider = build_blob_storage_provider(settings)
    logger.info("factory.step4.blob_storage_initialized")

    # STEP 5: Build tracer
    tracer = build_tracer(settings)
    logger.info("factory.step5.tracer_initialized")

    # STEP 6: Build LLM provider factory (with litellm verification if needed)
    llm_provider_factory = await build_llm_provider_factory(settings)
    logger.info("factory.step6.llm_provider_factory_initialized")

    # STEP 7: Build MCP (conditional)
    mcp_server_registry, mcp_client_factory = build_mcp(settings)
    logger.info("factory.step7.mcp_initialized")

    # STEP 8: Build shared prompt store and secrets provider
    secrets_provider = create_secrets_provider(settings)
    config_repository = ConfigRepository()
    prompt_store = build_prompt_store(config_repository)
    logger.info("factory.step8.prompt_store_initialized")

    # STEP 9: Build shared tool registry
    tool_registry = build_shared_tool_registry()
    logger.info("factory.step9.tool_registry_initialized")

    # Build repository instances for SeederService
    audit_repository = AuditRepository()
    skill_repository = SkillRepository(audit_repository=audit_repository)
    workflow_repository = WorkflowRepository(audit_repository=audit_repository)

    # Create SharedDeps bundle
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

    # STEP 10: Seed all documents (agent_configs, skills, workflows)
    seeder = SeederService(
        config_repository=config_repository,
        skill_repository=skill_repository,
        workflow_repository=workflow_repository,
        settings=settings,
    )
    seed_reports = await seeder.seed_all()
    for report in seed_reports:
        logger.info(
            "factory.seeder_report",
            collection=report.collection,
            inserted=report.inserted,
            skipped=report.skipped_existing,
            errors=report.errors,
        )
    logger.info("factory.step10.seeding_complete")

    # STEP 11: Build each agent
    agents: dict[str, Any] = {}
    agents["example_research"] = await create_example_research_agent(settings, deps)
    logger.info("factory.agent_built", agent="example_research")

    agents["example_writer"] = await create_example_writer_agent(settings, deps)
    logger.info("factory.agent_built", agent="example_writer")

    # STEP 12: Build workflows
    workflows: dict[str, Any] = {}
    workflow_instance = await create_example_workflow(settings, deps, agents)
    workflows["example_workflow"] = workflow_instance
    logger.info("factory.workflow_built", workflow="example_workflow")

    # STEP 13: Register workflows in WorkflowRegistry (also registers their tools in SharedToolRegistry)
    workflow_registry = WorkflowRegistry(workflow_repository, tool_registry)
    await workflow_registry.register(workflow_instance)
    logger.info("factory.workflow_registered", workflow="example_workflow")

    # STEP 14: Build SupervisorAgent LAST (depends on workflow tools being registered)
    supervisor = await create_supervisor_agent(settings, deps, workflow_registry)
    logger.info("factory.agent_built", agent="supervisor")

    logger.info("factory.build_system_components.complete")
    return (
        supervisor,
        agents,
        workflows,
        workflow_repository,
        workflow_registry,
        mongo_client,
    )

async def create_managed_system(settings: Settings) -> AgentRuntime:
    """
    Create a managed agent system with explicit resource lifecycle.

    The caller must invoke runtime.close() during application shutdown.
    """
    resource_stack = AsyncExitStack()

    try:
        supervisor, agents, workflows, workflow_repository, workflow_registry, mongo_client = (
            await _build_system_components(settings, resource_stack)
        )

        return AgentRuntime(
            supervisor=supervisor,
            agents=agents,
            workflows=workflows,
            workflow_repository=workflow_repository,
            workflow_registry=workflow_registry,
            mongo_client=mongo_client,
            resource_stack=resource_stack,
        )

    except BaseException:
        await resource_stack.aclose()
        raise

async def create_full_system(
    settings: Settings,
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    """
    Legacy entry point retained for backward compatibility.

    Prefer create_managed_system() for new integrations.
    """
    runtime = await create_managed_system(settings)

    _LEGACY_RUNTIMES.append(runtime)

    return runtime.supervisor, runtime.agents, runtime.workflows

# ═══════════════════════════════════════════════════════════════════════════════════
# Middleware smoke checks (§10, §27 demo_middleware) — one isolated create_agent()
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
    BaseAgent._middleware() (§10), one at a time, against an isolated, deterministic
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
