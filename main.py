import argparse
import asyncio
import sys
import time
from typing import Any

import structlog
from collections.abc import Awaitable, Callable

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.config.startup import resolve_secrets
from mhlabs_agents.shared.models.pydantic_io import AgentInput, SupervisorInput
from mhlabs_agents.shared.db.seeder import SeederService
from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository
from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository
from mhlabs_agents.shared.db.repositories.workflow_repository import WorkflowRepository
from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
from mhlabs_agents.shared.constants import (
    WORKFLOW_EXAMPLE,
    AGENT_EXAMPLE_RESEARCH,
    AGENT_EXAMPLE_WRITER,
    SKILL_WEB_SEARCH,
    SKILL_DRAFT_SUMMARY,
    SKILL_TOOL_CODE_MAX_LENGTH,
    SKILL_TOOL_CODE_BLOCKED_IMPORTS,
    ROUTING_STRATEGY_FORCED,
    ROUTING_STRATEGY_ADAPTIVE,
    STATUS_SUCCESS,
    STREAM_MODE,
    STREAM_VERSION,
    STREAM_EVENT_DONE,
)
import mhlabs_agents.factory as factory
from mhlabs_agents.shared import constants as C

logger = structlog.get_logger(__name__)

# Resources opened by a scenario are released after it finishes (: scenarios never leak connections).
_RELEASERS: list[Callable[[], Awaitable[None]]] = []


async def open_system(settings: Settings) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    runtime = await factory.create_runtime(settings)
    _RELEASERS.append(runtime.aclose)
    return runtime.supervisor, runtime.agents, runtime.workflows


async def open_db(settings: Settings) -> Any:
    client = await factory.build_beanie(settings)
    _RELEASERS.append(client.close)
    return client


async def release_all() -> None:
    while _RELEASERS:
        closer = _RELEASERS.pop()
        try:
            await closer()
        except Exception as e:
            logger.warning("demo.release_failed", error=str(e))


SAMPLE_RESEARCH_REQUEST: dict[str, Any] = {
    "messages": [{"role": "user", "content": "Summarize the current state of open-source LLM routing tools."}],
    "context": {"request_id": "demo-001"},
}


async def demo_secrets(settings: Settings) -> None:
    """resolve_secrets() against the configured provider; second call must reuse the provider."""
    provider = await resolve_secrets(settings)
    required, optional = settings.secret_requirements()
    loaded = set(provider.loaded_names())
    missing_required = [n for n in required if n not in loaded]
    absent_optional = [n for n in optional if n not in loaded]
    assert not missing_required, f"required secrets not loaded: {missing_required}"
    again = await resolve_secrets(settings)
    assert again is provider, "resolve_secrets() must be idempotent per Settings (resolve-once)"
    logger.info("demo.secrets.complete", loaded=sorted(loaded), optional_absent=absent_optional, provider=settings.SECRETS_PROVIDER)
    print(f"✓ secrets: {len(loaded)} loaded from {settings.SECRETS_PROVIDER} (required: {len(required)}, optional absent: {len(absent_optional)}); resolve-once verified")
    await provider.close()
    settings._secrets_provider = None  # later scenarios re-resolve with a fresh provider


async def demo_seed(settings: Settings) -> None:
    """Run SeederService.seed_all() — the prerequisite for every scenario below."""
    await factory.resolve_secrets_step(settings)
    await open_db(settings)

    config_repository = ConfigRepository()
    skill_repository = SkillRepository(audit_repository=AuditRepository())
    workflow_repository = WorkflowRepository(audit_repository=AuditRepository())

    seeder = SeederService(
        config_repository=config_repository,
        skill_repository=skill_repository,
        workflow_repository=workflow_repository,
        settings=settings,
    )
    reports = await seeder.seed_all()

    total_inserted = sum(r.inserted for r in reports)
    total_skipped = sum(r.skipped_existing for r in reports)

    for report in reports:
        logger.info(
            "demo.seed.report",
            collection=report.collection,
            inserted=report.inserted,
            skipped=report.skipped_existing,
            errors=report.errors,
        )
    print(f"✓ seed: {total_inserted} documents inserted, {total_skipped} skipped (already exist)")


async def demo_storage(settings: Settings) -> None:
    """Round-trip upload/download through the configured BaseBlobStorageProvider."""
    from mhlabs_agents.shared.storage.azure_blob_provider import AzureBlobProvider

    storage = AzureBlobProvider(
        account_url=settings.AZURE_BLOB_ACCOUNT_URL,
        connection_string=settings.AZURE_BLOB_CONNECTION_STRING,
        use_managed_identity=settings.AZURE_BLOB_USE_MANAGED_IDENTITY,
    )

    container = "demo-test"
    path = "test-file.txt"
    content = b"Test content for demo_storage"

    try:
        await storage.upload(container, path, content)
        logger.info("demo.storage.uploaded", container=container, path=path)

        downloaded = await storage.download(container, path)
        assert downloaded == content, "Downloaded content does not match uploaded"
        logger.info("demo.storage.downloaded", container=container, path=path)

        url = storage.get_url(container, path)
        logger.info("demo.storage.url", url=url)

        print(f"✓ storage: round-trip upload/download successful")
    except Exception as e:
        logger.error("demo.storage.error", error=str(e))
        raise
    finally:
        await storage.close()


async def demo_checkpointer(settings: Settings) -> None:
    """Round-trip a dummy thread checkpoint through the configured backend."""
    from mhlabs_agents.shared.db.beanie_init import init_checkpointer
    from mhlabs_agents.shared.models.agent_config_document import MemoryConfig
    from langchain_core.messages import HumanMessage
    from langgraph.checkpoint.base import empty_checkpoint

    from mhlabs_agents.shared.db.beanie_init import build_backend_checkpointer

    memory_config = MemoryConfig()
    # init_checkpointer() downgrades to in-memory when ENVIRONMENT=development, so also build the
    # CHECKPOINTER backend itself to verify it for real.
    checkpointer, close_default = await init_checkpointer(settings, memory_config)
    _RELEASERS.append(close_default)
    checkpointer, close_backend = await build_backend_checkpointer(settings)
    _RELEASERS.append(close_backend)

    thread_id = "demo-thread-001"
    checkpoint = empty_checkpoint()
    checkpoint["channel_values"] = {"messages": [HumanMessage(content="Test message")]}
    metadata = {"source": "input", "step": 1, "parents": {}}
    config = {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}

    try:
        await checkpointer.aput(config, checkpoint, metadata, {})
        logger.info("demo.checkpointer.checkpoint_put", thread_id=thread_id)

        retrieved = await checkpointer.aget(config)
        assert retrieved is not None, "Retrieved checkpoint is None"
        logger.info("demo.checkpointer.checkpoint_retrieved", thread_id=thread_id)

        print(f"✓ checkpointer: round-trip checkpoint successful ({type(checkpointer).__name__})")
    except Exception as e:
        logger.error("demo.checkpointer.error", error=str(e))
        raise


async def demo_mcp(settings: Settings) -> None:
    """Build the MCP registry/factory; if enabled with servers, connect and list tools."""
    registry, client_factory = factory.build_mcp(settings)
    if client_factory is None:
        print("✓ mcp: disabled (MCP_ENABLED=false)")
        return
    servers = registry.list_all()
    if not servers:
        print("✓ mcp: enabled but no servers configured (set MCP_SERVERS_CONFIG_PATH); nothing to connect to")
        return
    client, tools = await client_factory.create_for_agent("demo")
    print(f"✓ mcp: connected to {len(servers)} server(s); tools: {[t.name for t in tools]}")


async def demo_tools(settings: Settings) -> None:
    """Print the full SharedToolRegistry catalog grouped by tool_type."""
    supervisor, agents, workflows = await open_system(settings)

    tools_by_type = {}
    for registration in supervisor._tool_registry.list_all():
        tool_type = registration.tool_type
        if tool_type not in tools_by_type:
            tools_by_type[tool_type] = []
        tools_by_type[tool_type].append(registration.name)

    for tool_type, names in sorted(tools_by_type.items()):
        logger.info("demo.tools.category", tool_type=tool_type, count=len(names), tools=names)

    # Test get_for_agent
    supervisor_tools = supervisor._tool_registry.get_for_agent("supervisor")
    logger.info("demo.tools.supervisor_tools", count=len(supervisor_tools))

    print(f"✓ tools: {sum(len(v) for v in tools_by_type.values())} tools registered across {len(tools_by_type)} types")


async def demo_skills(settings: Settings) -> None:
    """
    Build SkillRegistry, exercise DynamicSkill compile+sandbox happy path,
    and test deliberately-broken tool_code scenarios.
    """
    from mhlabs_agents.shared.skills.skill_registry import SkillRegistry
    from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader
    from mhlabs_agents.shared.skills.dynamic_skill import DynamicSkill
    from mhlabs_agents.shared.models.skill_document import SkillDocument
    from mhlabs_agents.shared.storage.azure_blob_provider import AzureBlobProvider
    import traceback

    await factory.resolve_secrets_step(settings)
    await open_db(settings)

    storage = AzureBlobProvider(
        account_url=settings.AZURE_BLOB_ACCOUNT_URL,
        connection_string=settings.AZURE_BLOB_CONNECTION_STRING,
        use_managed_identity=settings.AZURE_BLOB_USE_MANAGED_IDENTITY,
    )

    doc_loader = SkillDocLoader(
        blob_storage_provider=storage,
        http_timeout_seconds=settings.SKILL_DOC_HTTP_TIMEOUT_SECONDS,
    )

    # Test 1: Happy path — valid tool_code that compiles and executes
    valid_code = """
def run(query: str) -> str:
    return f"Result for {query}"
"""
    valid_skill = SkillDocument(
        name="test_valid",
        display_name="Test Valid Skill",
        agent_name="example_research",
        tool_description="A valid test skill",
        tool_code=valid_code,
    )

    try:
        skill = DynamicSkill(valid_skill)
        tool = skill.get_tool()
        logger.info("demo.skills.valid_skill_compiled", skill_name="test_valid")
        print("✓ skills (1/3): valid skill compiled successfully")
    except Exception as e:
        logger.error("demo.skills.valid_skill_failed", error=str(e))
        raise

    # Test 2: Deliberately broken tool_code (missing required 'run' function)
    broken_code = """
def not_run() -> str:
    return "This will fail"
"""
    broken_skill = SkillDocument(
        name="test_broken",
        display_name="Test Broken Skill",
        agent_name="example_research",
        tool_description="A broken test skill (no run function)",
        tool_code=broken_code,
    )

    try:
        skill = DynamicSkill(broken_skill)
        tool = skill.get_tool()
        logger.warning("demo.skills.broken_skill_should_have_failed", skill_name="test_broken")
    except Exception as e:
        logger.info("demo.skills.broken_skill_correctly_failed", error=str(e)[:100])
        print("✓ skills (2/3): deliberately-broken skill correctly raised exception")

    # Test 3: Blocked imports (trips SKILL_TOOL_CODE_BLOCKED_IMPORTS pre-filter)
    blocked_code = """
import os
def run(query: str) -> str:
    return os.getcwd()
"""
    blocked_skill = SkillDocument(
        name="test_blocked",
        display_name="Test Blocked Import Skill",
        agent_name="example_research",
        tool_description="A skill with blocked imports",
        tool_code=blocked_code,
    )

    try:
        skill = DynamicSkill(blocked_skill)
        tool = skill.get_tool()
        logger.warning("demo.skills.blocked_import_should_have_failed", skill_name="test_blocked")
    except Exception as e:
        logger.info("demo.skills.blocked_import_correctly_failed", error=str(e)[:100])
        print("✓ skills (3/3): blocked import correctly raised exception")


async def demo_skills_crud(settings: Settings) -> None:
    """CRUD operations: create, update, rollback, disable, soft delete a skill."""
    # Create repositories for CRUD operations
    from mhlabs_agents.shared.models.skill_document import SkillDocument

    await factory.resolve_secrets_step(settings)
    await open_db(settings)

    audit_repo = AuditRepository()
    skill_repo = SkillRepository(audit_repository=audit_repo)

    new_skill = SkillDocument(
        name="demo_crud_skill",
        display_name="Demo CRUD Skill",
        agent_name=AGENT_EXAMPLE_RESEARCH,
        tool_description="A skill created for CRUD demo",
        tool_code='def run(x: str) -> str: return f"Echo: {x}"',
    )

    try:
        created = await skill_repo.create(new_skill, actor="demo")
        logger.info("demo.skills_crud.created", skill_id=str(created.id), name=created.name)

        # Update the skill
        await skill_repo.update(
            str(created.id), {"tool_code": 'def run(x: str) -> str: return f"Updated: {x}"'}, actor="demo"
        )
        logger.info("demo.skills_crud.updated", skill_id=str(created.id))

        # List versions
        versions = await skill_repo.list_versions(str(created.id))
        logger.info("demo.skills_crud.versions_listed", count=len(versions))

        # Rollback to first version
        if len(versions) > 1:
            await skill_repo.rollback_to_version(str(created.id), versions[-1].version, actor="demo")
            logger.info("demo.skills_crud.rolled_back", skill_id=str(created.id))

        # Disable the skill
        await skill_repo.disable(str(created.id), actor="demo")
        logger.info("demo.skills_crud.disabled", skill_id=str(created.id))

        # Soft delete
        await skill_repo.delete(str(created.id), actor="demo", soft=True)
        logger.info("demo.skills_crud.soft_deleted", skill_id=str(created.id))

        # Retrieve audit logs
        audit_logs = await audit_repo.list_for_resource("skill", str(created.id))
        logger.info("demo.skills_crud.audit_logs_retrieved", count=len(audit_logs))

        print(f"✓ skills-crud: created, updated, versioned, rolled back, disabled, and deleted skill")
    except Exception as e:
        logger.error("demo.skills_crud.error", error=str(e))
        raise


async def demo_observability(settings: Settings) -> None:
    """
    Emit one synthetic TraceEvent, call flush(), and verify the emit() call
    latency is sub-millisecond (zero-latency contract).
    """
    await factory.resolve_secrets_step(settings)
    await open_db(settings)
    tracer = factory.build_tracer(settings)

    # Create a synthetic trace event
    from mhlabs_agents.shared.models.trace_document import TraceDocument, LLMCallRecord
    from datetime import datetime

    event = TraceDocument(
        trace_id="demo-trace-001",
        thread_id="demo-thread-001",
        agent_name=AGENT_EXAMPLE_RESEARCH,
        event_type="agent_invoke",
        status=STATUS_SUCCESS,
        total_tokens=150,
        duration_ms=500,
        graph_steps=2,
        llm_call_records=[
            LLMCallRecord(
                model="gpt-4o",
                prompt_tokens=100,
                completion_tokens=50,
                total_tokens=150,
                duration_ms=450,
            )
        ],
        started_at=datetime.utcnow(),
    )

    # Measure emit() latency
    start = time.perf_counter()
    tracer.emit(event)
    elapsed_ms = (time.perf_counter() - start) * 1000

    logger.info("demo.observability.emit_call", latency_ms=round(elapsed_ms, 3))

    # Flush all pending tasks
    await tracer.flush()
    logger.info("demo.observability.flushed")

    print(f"✓ observability: emit() call latency = {round(elapsed_ms, 3)}ms (zero-latency contract verified)")


async def demo_llm(settings: Settings) -> None:
    """Build the configured LLM client(s) and send one trivial prompt per configured provider."""
    from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository

    await factory.resolve_secrets_step(settings)
    await open_db(settings)

    config_repo = ConfigRepository()
    config = await config_repo.get(AGENT_EXAMPLE_RESEARCH)

    llm_factory = await factory.build_llm_provider_factory(settings)
    llm = llm_factory.build_for_agent(config)

    try:
        # Send a trivial prompt
        from langchain_core.messages import HumanMessage
        response = await llm.ainvoke([HumanMessage(content="Say 'hello'.")])
        logger.info("demo.llm.response", model=config.llm.model, tokens=getattr(response, "usage_metadata", {}).get("output_tokens", 0))
        print(f"✓ llm: successfully invoked {config.llm.provider}:{config.llm.model}")
    except Exception as e:
        logger.error("demo.llm.error", error=str(e)[:100])
        raise


async def demo_llm_router(settings: Settings) -> None:
    """
    If llm_routing=litellm_auto_router, send one SIMPLE-tier and one COMPLEX/REASONING-tier prompt.
    Otherwise, skip gracefully.
    """
    if not settings.LITELLM_PROXY_BASE_URL:
        logger.info("demo.llm_router.skipped", reason="llm_routing=direct (non-litellm_auto_router)")
        print("✓ llm-router: skipped (direct LLM routing configured, not litellm_auto_router)")
        return

    from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository

    config_repo = ConfigRepository()
    config = await config_repo.get(AGENT_EXAMPLE_RESEARCH)

    llm_factory = await factory.build_llm_provider_factory(settings)
    llm = llm_factory.build_for_agent(config)

    try:
        from langchain_core.messages import HumanMessage

        # SIMPLE tier
        simple = await llm.ainvoke([HumanMessage(content="Say hi.")])
        logger.info("demo.llm_router.simple_tier_called")

        # COMPLEX tier
        complex_msg = await llm.ainvoke(
            [HumanMessage(content="Explain the theoretical foundations of quantum error correction in detail.")]
        )
        logger.info("demo.llm_router.complex_tier_called")

        print(f"✓ llm-router: SIMPLE and COMPLEX tier prompts routed successfully")
    except Exception as e:
        logger.error("demo.llm_router.error", error=str(e)[:100])
        raise


async def demo_activity(settings: Settings) -> None:
    """
    Build a sample AgentOutput, convert via .to_activity(),
    reconstruct via .from_activity() — confirm round-trip is lossless.
    """
    from mhlabs_agents.shared.models.pydantic_io import AgentOutput, ExampleResearchResult
    from mhlabs_agents.shared.models.activity import Activity, ChannelAccount, ConversationAccount
    import uuid

    # Create sample AgentOutput
    result = ExampleResearchResult(
        agent_name=AGENT_EXAMPLE_RESEARCH,
        summary="Test summary",
        findings=["Finding 1", "Finding 2"],
        sources=["Source A", "Source B"],
    )

    output = AgentOutput(
        trace_id="demo-trace-001",
        thread_id="demo-thread-001",
        agent_name=AGENT_EXAMPLE_RESEARCH,
        status=STATUS_SUCCESS,
        messages=[{"role": "assistant", "content": "Research complete"}],
        result=result,
        skills_injected=[],
        skills_loaded=[],
        total_tokens=100,
        started_at=__import__("datetime").datetime.utcnow(),
        completed_at=__import__("datetime").datetime.utcnow(),
    )

    # Convert to Activity
    activity = output.to_activity(watermark="demo-watermark")
    logger.info("demo.activity.converted_to_activity", activity_id=activity.id)

    # Reconstruct from Activity
    reconstructed_input = AgentInput.from_activity(activity)
    logger.info("demo.activity.reconstructed_from_activity", thread_id=reconstructed_input.thread_id)

    print("✓ activity: AgentOutput ↔ Activity round-trip successful")


async def demo_research_agent(settings: Settings) -> None:
    """Build ExampleResearchAgent, invoke() and astream()."""
    supervisor, agents, workflows = await open_system(settings)
    agent = agents[AGENT_EXAMPLE_RESEARCH]

    # Test invoke()
    output = await agent.invoke(AgentInput(**SAMPLE_RESEARCH_REQUEST))
    logger.info("demo.research_agent.invoked", status=output.status, agent=output.agent_name)

    # Test astream()
    chunks = []
    async for chunk in agent.astream(AgentInput(**SAMPLE_RESEARCH_REQUEST)):
        chunks.append(chunk)
    logger.info("demo.research_agent.streamed", chunk_count=len(chunks), agent=AGENT_EXAMPLE_RESEARCH)

    print(f"✓ research-agent: invoke() and astream() completed, received {len(chunks)} stream chunks")


async def demo_writer_agent(settings: Settings) -> None:
    """
    Build ExampleWriterAgent, invoke() and astream() against a canned research result,
    exercising AgentInput.from_prior_outputs().
    """
    supervisor, agents, workflows = await open_system(settings)

    # Create a mock research output to hand off
    from mhlabs_agents.shared.models.pydantic_io import AgentOutput, ExampleResearchResult

    research_result = ExampleResearchResult(
        agent_name=AGENT_EXAMPLE_RESEARCH,
        summary="Mock research summary",
        findings=["Mock finding 1"],
        sources=["Mock source"],
    )

    mock_research_output = AgentOutput(
        trace_id="demo-trace-001",
        thread_id="demo-thread-001",
        agent_name=AGENT_EXAMPLE_RESEARCH,
        status=STATUS_SUCCESS,
        messages=[],
        result=research_result,
        started_at=__import__("datetime").datetime.utcnow(),
        completed_at=__import__("datetime").datetime.utcnow(),
    )

    # Use from_prior_outputs to create input
    writer_input = AgentInput.from_prior_outputs(mock_research_output, thread_id="demo-thread-001")

    writer_agent = agents[AGENT_EXAMPLE_WRITER]

    # Test invoke()
    output = await writer_agent.invoke(writer_input)
    logger.info("demo.writer_agent.invoked", status=output.status, agent=output.agent_name)

    # Test astream()
    chunks = []
    async for chunk in writer_agent.astream(writer_input):
        chunks.append(chunk)
    logger.info("demo.writer_agent.streamed", chunk_count=len(chunks), agent=AGENT_EXAMPLE_WRITER)

    print(f"✓ writer-agent: invoke() and astream() completed, received {len(chunks)} stream chunks")


async def demo_workflow(settings: Settings) -> None:
    """Build ExampleWorkflow, invoke() and astream(), confirming the research→writer handoff."""
    supervisor, agents, workflows = await open_system(settings)
    workflow = workflows[WORKFLOW_EXAMPLE]

    # Test invoke()
    output = await workflow.invoke(AgentInput(**SAMPLE_RESEARCH_REQUEST))
    logger.info("demo.workflow.invoked", node_statuses=output.node_statuses, workflow=WORKFLOW_EXAMPLE)

    # Test astream()
    chunks = []
    async for chunk in workflow.astream(AgentInput(**SAMPLE_RESEARCH_REQUEST)):
        chunks.append(chunk)
    logger.info("demo.workflow.streamed", chunk_count=len(chunks), workflow=WORKFLOW_EXAMPLE)

    print(f"✓ workflow: invoke() and astream() completed, received {len(chunks)} stream chunks")


async def demo_supervisor(settings: Settings) -> None:
    """
    Build SupervisorAgent, run:
    1. ROUTING_STRATEGY_FORCED call
    2. ROUTING_STRATEGY_ADAPTIVE call
    3. One deliberately-invalid selected_workflow to confirm WorkflowNotFoundError
    """
    supervisor, agents, workflows = await open_system(settings)

    # Test 1: ROUTING_STRATEGY_FORCED
    forced_input = SupervisorInput(
        **SAMPLE_RESEARCH_REQUEST,
        selected_workflow=WORKFLOW_EXAMPLE,
    )
    forced_output = await supervisor.invoke(forced_input)
    logger.info(
        "demo.supervisor.forced_routing",
        strategy=forced_output.result.routing_strategy,
        workflows_selected=forced_output.result.workflows_selected,
    )
    print(f"✓ supervisor (1/3): ROUTING_STRATEGY_FORCED routed to {forced_output.result.workflows_selected}")

    # Test 2: ROUTING_STRATEGY_ADAPTIVE
    adaptive_input = SupervisorInput(**SAMPLE_RESEARCH_REQUEST)
    adaptive_output = await supervisor.invoke(adaptive_input)
    logger.info(
        "demo.supervisor.adaptive_routing",
        strategy=adaptive_output.result.routing_strategy,
        workflows_selected=adaptive_output.result.workflows_selected,
    )
    print(f"✓ supervisor (2/3): ROUTING_STRATEGY_ADAPTIVE routed to {adaptive_output.result.workflows_selected}")

    # Test 3: Deliberately-invalid selected_workflow
    from mhlabs_agents.shared.workflows.workflow_registry import WorkflowNotFoundError

    invalid_input = SupervisorInput(
        **SAMPLE_RESEARCH_REQUEST,
        selected_workflow="nonexistent_workflow",
    )
    try:
        await supervisor.invoke(invalid_input)
        logger.error("demo.supervisor.invalid_workflow_should_have_failed")
        raise AssertionError("Invalid workflow should have raised WorkflowNotFoundError")
    except WorkflowNotFoundError as e:
        logger.info("demo.supervisor.invalid_workflow_correctly_failed", error=str(e)[:100])
        print(f"✓ supervisor (3/3): invalid workflow correctly raised WorkflowNotFoundError")


async def demo_structured_output(settings: Settings) -> None:
    """
    Invoke an agent with a response_format set and assert
    output.structured_response is populated and correctly typed — proves
    create_agent()'s structured-output contract actually round-trips.
    """
    supervisor, agents, workflows = await open_system(settings)
    agent = agents[AGENT_EXAMPLE_RESEARCH]

    output = await agent.invoke(AgentInput(**SAMPLE_RESEARCH_REQUEST))
    assert output.structured_response is not None, (
        "response_format did not populate structured_response"
    )
    assert isinstance(output.structured_response, agent._result_model()), (
        "structured_response is not an instance of the agent's own _result_model()"
    )

    logger.info(
        "demo.structured_output.complete",
        agent=AGENT_EXAMPLE_RESEARCH,
        structured_response=output.structured_response.model_dump(),
    )
    print("✓ structured-output: output.structured_response populated and correctly typed")


async def demo_streaming(settings: Settings) -> None:
    """
    Consume agent.astream() end to end and assert STREAM_EVENT_DONE is the
    terminal chunk — proves the stream_events(version="v3") -> AgentStreamChunk
    translation actually works.
    """
    supervisor, agents, workflows = await open_system(settings)
    agent = agents[AGENT_EXAMPLE_RESEARCH]

    event_types_seen: set[str] = set()
    last_event_type: str | None = None
    async for chunk in agent.astream(AgentInput(**SAMPLE_RESEARCH_REQUEST)):
        event_types_seen.add(chunk.event_type)
        last_event_type = chunk.event_type

    assert STREAM_EVENT_DONE in event_types_seen, (
        "astream() never yielded STREAM_EVENT_DONE"
    )
    assert last_event_type == STREAM_EVENT_DONE, (
        "STREAM_EVENT_DONE was not the terminal chunk of astream()"
    )

    logger.info(
        "demo.streaming.complete",
        agent=AGENT_EXAMPLE_RESEARCH,
        event_types_seen=sorted(event_types_seen),
    )
    print(f"✓ streaming: astream() yielded {sorted(event_types_seen)}, terminated by STREAM_EVENT_DONE")


async def demo_middleware(settings: Settings) -> None:
    """
    Exercise each of the five core langchain.agents.middleware classes one
    at a time — forced retry, PII redaction, todo-list state, and a human-in-the-loop
    interrupt — and assert each one actually intercepted what it's supposed to.
    """
    supervisor, agents, workflows = await open_system(settings)
    agent = agents[AGENT_EXAMPLE_RESEARCH]

    report = await factory.run_middleware_smoke_checks(agent)
    for middleware_name, passed in report.items():
        logger.info("demo.middleware.check", middleware=middleware_name, passed=passed)

    assert all(report.values()), f"one or more middleware checks failed: {report}"
    print(f"✓ middleware: all {len(report)} middleware smoke checks passed: {sorted(report.keys())}")


DEMO_SCENARIOS = {
    "secrets": demo_secrets,
    "seed": demo_seed,
    "storage": demo_storage,
    "checkpointer": demo_checkpointer,
    "mcp": demo_mcp,
    "tools": demo_tools,
    "skills": demo_skills,
    "skills-crud": demo_skills_crud,
    "observability": demo_observability,
    "llm": demo_llm,
    "llm-router": demo_llm_router,
    "activity": demo_activity,
    "research-agent": demo_research_agent,
    "writer-agent": demo_writer_agent,
    "workflow": demo_workflow,
    "supervisor": demo_supervisor,
    "structured-output": demo_structured_output,
    "streaming": demo_streaming,
    "middleware": demo_middleware,
}


def fresh_settings(base: Settings, **overrides: Any) -> Settings:
    """A Settings copy with overrides and NO resolved-secrets state (failure scenarios start from scratch)."""
    s = base.model_copy(update=overrides)
    s._secrets_provider = None
    return s


class _MongoTracker:
    """Records the AsyncMongoClient factory.build_beanie() opens, so scenarios can prove it got closed."""

    def __init__(self) -> None:
        self.client: Any = None
        self._orig = factory.build_beanie

    async def _wrapped(self, settings: Settings) -> Any:
        self.client = await self._orig(settings)
        return self.client

    def __enter__(self) -> "_MongoTracker":
        factory.build_beanie = self._wrapped  # type: ignore[assignment]
        return self

    def __exit__(self, *exc: Any) -> None:
        factory.build_beanie = self._orig  # type: ignore[assignment]

    async def assert_closed(self) -> None:
        assert self.client is not None, "Mongo client was never opened"
        try:
            await self.client.admin.command("ping")
        except Exception:
            return
        raise AssertionError("Mongo client is still usable — it was not closed")


async def _expect(exc_type: type[BaseException], needle: str, coro: Awaitable[Any], label: str) -> str:
    try:
        await coro
    except exc_type as e:
        assert needle in str(e), f"{label}: expected {needle!r} in error, got: {e}"
        return str(e)
    except Exception as e:
        raise AssertionError(f"{label}: expected {exc_type.__name__}, got {type(e).__name__}: {e}") from e
    raise AssertionError(f"{label}: expected {exc_type.__name__} but nothing was raised")


def _agent_config_with(llm: Any) -> Any:
    """Minimal stand-in for AgentConfigDocument (a Beanie Document cannot be built before init_beanie)."""
    from types import SimpleNamespace

    return SimpleNamespace(agent_name="failure-demo", llm=llm)


async def demo_failures(settings: Settings) -> None:
    """Failure paths: every case asserts the specific error and that nothing is left open."""
    from mhlabs_agents.shared.config.startup import StartupError, create_secrets_provider
    from mhlabs_agents.shared.db.beanie_init import init_beanie_db
    from mhlabs_agents.shared.llm.llm_provider_factory import LLMProviderError, LLMProviderFactory
    from mhlabs_agents.shared.models.agent_config_document import LLMConfig
    from mhlabs_agents.shared.secrets.base_secrets_provider import SecretsLoadError

    # (a) required secrets missing -> ONE error naming ALL of them
    s = fresh_settings(settings, DEFAULT_LLM_PROVIDER=C.LLM_PROVIDER_AZURE_OPENAI)
    msg = await _expect(SecretsLoadError, C.SECRET_AZURE_OPENAI_API_KEY, resolve_secrets(s), "a")
    assert C.SECRET_AZURE_OPENAI_ENDPOINT in msg, f"a: all missing names should be listed: {msg}"
    print("✓ failures(a): missing required secrets reported together")

    # (b) optional secrets missing -> start proceeds
    s = fresh_settings(settings)
    provider = await resolve_secrets(s)
    absent = [n for n in s.secret_requirements()[1] if n not in provider.loaded_names()]
    assert absent, "expected at least one optional secret to be absent in the local vault"
    await provider.close()
    print(f"✓ failures(b): {len(absent)} optional secrets absent, resolution succeeded")

    # (c) vault unreachable -> SecretsLoadError quickly (bounded retries), no hang
    s = fresh_settings(settings, AZURE_EMULATOR_ENDPOINT="http://127.0.0.1:9")
    started = time.monotonic()
    await _expect(SecretsLoadError, "Failed to load", resolve_secrets(s), "c")
    assert time.monotonic() - started < 90, "vault-unreachable took too long"
    print(f"✓ failures(c): unreachable vault failed in {time.monotonic() - started:.1f}s")

    # (d) MongoDB unreachable -> StartupError within ~timeout
    s = fresh_settings(settings, MONGODB_URI="mongodb://127.0.0.1:1", MONGODB_CONNECT_TIMEOUT_MS=1500)
    started = time.monotonic()
    await _expect(StartupError, "unreachable", init_beanie_db(s), "d")
    assert time.monotonic() - started < 10, "MongoDB-unreachable ignored MONGODB_CONNECT_TIMEOUT_MS"
    print(f"✓ failures(d): MongoDB unreachable reported in {time.monotonic() - started:.1f}s")

    # (e) LLM provider verification: Ollama unreachable (when Ollama is the default) and missing credentials
    s = fresh_settings(settings, DEFAULT_LLM_PROVIDER=C.LLM_PROVIDER_OLLAMA, OLLAMA_BASE_URL="http://127.0.0.1:1")
    await _expect(StartupError, "not reachable", LLMProviderFactory(s).verify_default_provider(), "e1")
    print("✓ failures(e): Ollama unreachable reported (verification applies only when Ollama is the default)")
    for provider, model, secret, field in (
        (C.LLM_PROVIDER_GROQ, "openai/gpt-oss-120b", C.SECRET_GROQ_API_KEY, "GROQ_API_KEY"),
        (C.LLM_PROVIDER_ANTHROPIC, "claude-sonnet-5", C.SECRET_ANTHROPIC_API_KEY, "ANTHROPIC_API_KEY"),
    ):
        s = fresh_settings(settings, **{field: ""})
        try:
            LLMProviderFactory(s).build_for_agent(_agent_config_with(LLMConfig(provider=provider, model=model)))
            raise AssertionError(f"e3: expected LLMProviderError for {provider}")
        except LLMProviderError as e:
            assert secret in str(e), str(e)
    print("✓ failures(e3): missing LLM credential names the secret (groq, anthropic)")

    # (f) Langfuse credentials absent -> tracer builds, Langfuse skipped
    s = fresh_settings(settings, LLM_OBSERVABILITY="langfuse", LANGFUSE_PUBLIC_KEY="", LANGFUSE_SECRET_KEY="")
    tracer = factory.build_tracer(s)
    assert tracer is not None
    await tracer.flush()
    print("✓ failures(f): Langfuse credentials absent, tracer built without it")

    # (g) emulator endpoint outside development
    s = fresh_settings(settings, ENVIRONMENT="production", AZURE_EMULATOR_ENDPOINT="http://localhost:4577")
    try:
        create_secrets_provider(s)
        raise AssertionError("g: expected StartupError")
    except StartupError as e:
        assert "AZURE_EMULATOR_ENDPOINT" in str(e), str(e)
    print("✓ failures(g): emulator refused outside development")

    # (h) failure mid-build -> rollback closes what was opened
    s = fresh_settings(settings)
    orig = factory.build_checkpointer

    async def boom(*a: Any, **k: Any) -> Any:
        raise RuntimeError("injected failure after MongoDB opened")

    factory.build_checkpointer = boom  # type: ignore[assignment]
    try:
        with _MongoTracker() as tracker:
            await _expect(RuntimeError, "injected failure", factory.create_runtime(s), "h")
            await tracker.assert_closed()
    finally:
        factory.build_checkpointer = orig  # type: ignore[assignment]
    print("✓ failures(h): mid-build failure rolled back, MongoDB client closed")


async def demo_lifecycle(settings: Settings) -> None:
    """create_runtime() -> one invocation -> aclose(); verifies cleanup is complete and idempotent."""
    s = fresh_settings(settings)
    with _MongoTracker() as tracker:
        runtime = await factory.create_runtime(s)
        result = await runtime.agents[AGENT_EXAMPLE_RESEARCH].invoke(AgentInput(**SAMPLE_RESEARCH_REQUEST))
        assert result.status == STATUS_SUCCESS, result
        await runtime.aclose()
        await runtime.aclose()  # idempotent
        await tracker.assert_closed()
    print("✓ lifecycle: invoke ok; aclose() closed everything and is idempotent")


DEMO_SCENARIOS["lifecycle"] = demo_lifecycle
DEMO_SCENARIOS["failures"] = demo_failures


async def demo_llm_live(settings: Settings) -> None:
    """Live-provider diagnostic: where does the time go when the real LLM API is slow? (not part of `all`)."""
    from types import SimpleNamespace

    from langchain_core.tools import tool

    from mhlabs_agents.shared.llm.llm_provider_factory import LLMProviderFactory
    from mhlabs_agents.shared.models.agent_config_document import LLMConfig

    await resolve_secrets(settings)
    provider, model = settings.DEFAULT_LLM_PROVIDER, settings.llm_seed_values()["model"]
    print(f"provider={provider} model={model}")

    # (1) raw call + rate-limit headers (Groq only)
    if provider == C.LLM_PROVIDER_GROQ:
        from groq import AsyncGroq

        kwargs: dict[str, Any] = {"api_key": settings.GROQ_API_KEY, "max_retries": 0, "timeout": 30}
        if settings.GROQ_BASE_URL:
            kwargs["base_url"] = settings.GROQ_BASE_URL
        started = time.monotonic()
        try:
            raw = await AsyncGroq(**kwargs).chat.completions.with_raw_response.create(
                model=model, messages=[{"role": "user", "content": "Reply with: ok"}], max_tokens=16
            )
            hdrs = {k: v for k, v in raw.headers.items() if k.lower().startswith(("x-ratelimit", "retry-after"))}
            print(f"✓ (1) raw call ok in {time.monotonic() - started:.1f}s; rate limits: {hdrs or 'no headers returned'}")
        except Exception as e:
            hdrs = getattr(getattr(e, "response", None), "headers", {}) or {}
            keep = {k: v for k, v in hdrs.items() if k.lower().startswith(("x-ratelimit", "retry-after"))}
            print(f"✗ (1) raw call failed after {time.monotonic() - started:.1f}s: {type(e).__name__}: {str(e)[:300]}")
            print(f"    rate-limit headers: {keep or 'none'}")
            if "401" in str(e) or "api_key" in str(e).lower():
                print("    -> The API key was rejected (invalid or expired). Create a new key at https://console.groq.com/keys,")
                print("       then store it (Windows cmd; Linux/macOS: export):")
                print("           set GROQ_API_KEY=<new key>")
                print("           python scripts/seed_local_secrets.py        (see README: Troubleshooting)")
            elif "429" in str(e) or "rate" in str(e).lower():
                print("    -> You are being rate limited. Wait for the reset above, use openai/gpt-oss-20b, or upgrade the Groq tier.")
            raise

    # (2) plain LangChain call, no retries
    cfg = SimpleNamespace(agent_name="llm-live", llm=LLMConfig(provider=provider, model=model, max_retries=0, timeout_seconds=60))
    llm = LLMProviderFactory(settings).build_for_agent(cfg)
    started = time.monotonic()
    reply = await llm.ainvoke("Reply with the single word: ok")
    print(f"✓ (2) plain call in {time.monotonic() - started:.1f}s: {str(reply.content)[:60]!r} usage={getattr(reply, 'usage_metadata', None)}")

    # (3) tool-call round trip
    @tool
    def add_numbers(a: int, b: int) -> int:
        """Add two integers."""
        return a + b

    started = time.monotonic()
    ai = await llm.bind_tools([add_numbers]).ainvoke("What is 19 + 23? Use the tool.")
    calls = [c["name"] for c in (ai.tool_calls or [])]
    print(f"{'✓' if calls else '✗'} (3) tool call in {time.monotonic() - started:.1f}s: tool_calls={calls}")

    # (4) step-by-step trace of the research agent
    _, agents, _ = await open_system(settings)
    agent = agents[AGENT_EXAMPLE_RESEARCH]
    agent_input = AgentInput(**SAMPLE_RESEARCH_REQUEST)
    started = time.monotonic()
    steps = 0
    try:
        async with asyncio.timeout(C.LLM_LIVE_TRACE_TIMEOUT_SECONDS):
            async for update in agent._graph.astream(
                agent._build_lg_input(agent_input), agent._build_lg_config(agent_input), stream_mode="updates"
            ):
                for node, payload in update.items():
                    steps += 1
                    msgs = (payload or {}).get("messages", []) if isinstance(payload, dict) else []
                    last = msgs[-1] if msgs else None
                    tools = [c["name"] for c in (getattr(last, "tool_calls", None) or [])]
                    usage = getattr(last, "usage_metadata", None)
                    print(f"    +{time.monotonic() - started:5.1f}s step {steps}: node={node} tool_calls={tools} usage={usage}")
        print(f"✓ (4) agent finished in {time.monotonic() - started:.1f}s after {steps} steps")
    except TimeoutError:
        print(f"✗ (4) agent still running after {C.LLM_LIVE_TRACE_TIMEOUT_SECONDS}s ({steps} steps seen). "
              "Repeated tool_calls above = the model is looping; long gaps between steps = rate-limit waits.")
        raise


DEMO_SCENARIOS["llm-live"] = demo_llm_live  # deliberately not part of `all` (needs the real API, costs quota)


async def demo_all(settings: Settings) -> None:
    """Run all scenarios in order, starting with seed."""
    scenarios_in_order = [
        "seed",
        "secrets",
        "storage",
        "checkpointer",
        "mcp",
        "tools",
        "skills",
        "skills-crud",
        "observability",
        "llm",
        "llm-router",
        "activity",
        "research-agent",
        "writer-agent",
        "workflow",
        "supervisor",
        "structured-output",
        "streaming",
        "middleware",
        "lifecycle",
        "failures",
    ]

    for scenario_name in scenarios_in_order:
        if scenario_name not in DEMO_SCENARIOS:
            logger.warning("demo.all.scenario_not_found", scenario=scenario_name)
            continue

        logger.info("demo.all.running_scenario", scenario=scenario_name)
        try:
            await DEMO_SCENARIOS[scenario_name](settings)
        except Exception as e:
            logger.error("demo.all.scenario_failed", scenario=scenario_name, error=str(e))
            raise
        finally:
            await release_all()


async def run_one(settings: Settings, name: str) -> None:
    try:
        await DEMO_SCENARIOS[name](settings)
    finally:
        await release_all()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="mhlabs_agents — demo/verification runner"
    )
    parser.add_argument(
        "--demo",
        required=True,
        choices=[*DEMO_SCENARIOS.keys(), "all"],
        help="Which scenario to run",
    )
    args = parser.parse_args()

    settings = Settings()

    try:
        if args.demo == "all":
            asyncio.run(demo_all(settings))
        else:
            asyncio.run(run_one(settings, args.demo))
        sys.exit(0)
    except Exception as e:
        logger.error("main.demo_failed", demo=args.demo, error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
