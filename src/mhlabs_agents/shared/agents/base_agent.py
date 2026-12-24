import asyncio
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Annotated
from datetime import datetime

import structlog
from langchain_core.messages import BaseMessage
from langchain_core.tools import BaseTool
from langchain_core.language_models import BaseChatModel
from typing_extensions import TypedDict
from langgraph.graph import add_messages
from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    PIIMiddleware,
    HumanInTheLoopMiddleware,
    ModelRetryMiddleware,
    ToolRetryMiddleware,
    TodoListMiddleware,
)
from langgraph.checkpoint.base import BaseCheckpointSaver

from mhlabs_agents.shared.constants import (
    STREAM_EVENTS_VERSION,
    LANGGRAPH_THREAD_ID_KEY,
    LANGGRAPH_CONFIGURABLE_KEY,
    ERR_AGENT_NOT_BUILT,
    ERR_STRUCTURED_OUTPUT_PARSE,
    ERR_AGENT_INVOCATION_TIMEOUT,
    LOG_AGENT_BUILD_START,
    LOG_AGENT_BUILD_COMPLETE,
    LOG_AGENT_INVOKE_START,
    LOG_AGENT_INVOKE_COMPLETE,
    LOG_AGENT_STREAM_START,
    LOG_AGENT_STREAM_COMPLETE,
    STATUS_SUCCESS,
    STREAM_EVENT_TOKEN,
    STREAM_EVENT_TOOL_CALL_START,
    STREAM_EVENT_AGENT_STEP,
    STREAM_EVENT_DONE,
    STREAM_EVENT_SKILL_LOAD,
    TOOL_TYPE_LANGCHAIN,
    TOOL_TYPE_MCP,
    TOOL_TYPE_SKILL,
    LLM_PROVIDER_AWS_BEDROCK,
    LLM_PROVIDER_AZURE_OPENAI,
    LLM_PROVIDER_GCP_VERTEX_AI,
    LLM_PROVIDER_GROQ,
    LLM_PROVIDER_OLLAMA,
    MODEL_RETRY_ON_FAILURE,
    PROVIDERS_REQUIRING_TOOL_STRATEGY,
    TOOL_STRATEGY_COMPLETION_INSTRUCTION,
    LLM_PROVIDER_LITELLM_ROUTER,
)
from mhlabs_agents.shared.models.pydantic_io import (
    AgentInput,
    AgentOutput,
    AgentResult,
    AgentStreamChunk,
)
from mhlabs_agents.shared.models.agent_config_document import (
    AgentConfigDocument,
)
from mhlabs_agents.shared.observability.tracer_composite import (
    CompositeTracer,
    TraceEvent,
)
from mhlabs_agents.shared.db.repositories.audit_repository import (
    AuditRepository,
)
from mhlabs_agents.shared.prompts.shared_prompt_store import (
    SharedPromptStore,
    AgentConfigNotFoundError,
)
from mhlabs_agents.shared.skills.base_skill import BaseSkill
from mhlabs_agents.shared.skills.skill_registry import SkillRegistry
from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader
from mhlabs_agents.shared.skills.skill_middleware import SkillMiddleware
from mhlabs_agents.shared.tools.shared_tool_registry import (
    SharedToolRegistry,
    ToolRegistration,
)
from mhlabs_agents.shared.mcp.mcp_client_factory import (
    MCPClientFactory,
)
from mhlabs_agents.shared.llm.llm_provider_factory import LLMProviderFactory

logger = structlog.get_logger(__name__)


class AgentState(TypedDict):
    """
    Shared LangGraph state for every BaseAgent. One state schema for the whole
    repo — no per-agent subclass — since thread_id/trace_id/agent_name/the skill- and
    LLM-call-record lists/metadata are needed uniformly by every agent's tracer/audit
    path, by SkillMiddleware's hooks, and by the standard middleware stack.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    thread_id: str
    trace_id: str
    agent_name: str
    skills_injected: list[str]
    skills_loaded: list[str]
    skill_call_records: list[dict[str, Any]]
    llm_call_records: list[dict[str, Any]]
    metadata: dict[str, Any]


class AgentNotBuiltError(Exception):
    """Raised when invoke/astream is called before build()."""

    pass


class StructuredOutputError(Exception):
    """Raised when the LLM output doesn't conform to the result model."""

    pass


class AgentInvocationTimeoutError(Exception):
    """Raised when an agent invocation exceeds the timeout."""

    pass


class BaseAgent(ABC):
    """
    Abstract base class for all agents. Subclasses must implement:
    - agent_name property
    - _result_model() method
    - _build_static_skills() method

    Constructor injection pattern:
    - llm: BaseChatModel (from LLMProviderFactory)
    - config: AgentConfigDocument (from MongoDB)
    - registry: SkillRegistry (per-agent instance)
    - doc_loader: SkillDocLoader (shared)
    - tracer: CompositeTracer (shared)
    - checkpointer: BaseCheckpointSaver (shared)
    - mcp_client_factory: MCPClientFactory | None (shared; None if mcp_enabled=false)
    - prompt_store: SharedPromptStore (shared)
    - tool_registry: SharedToolRegistry (shared)
    """

    def __init__(
        self,
        llm: BaseChatModel,
        config: AgentConfigDocument,
        registry: SkillRegistry,
        doc_loader: SkillDocLoader,
        tracer: CompositeTracer,
        checkpointer: BaseCheckpointSaver,
        mcp_client_factory: "MCPClientFactory | None",
        prompt_store: SharedPromptStore,
        tool_registry: SharedToolRegistry,
        audit_repository: AuditRepository,
        llm_provider_factory: LLMProviderFactory,
    ) -> None:
        self._llm = llm
        self._config = config
        self._registry = registry
        self._doc_loader = doc_loader
        self._tracer = tracer
        self._checkpointer = checkpointer
        self._mcp_client_factory = mcp_client_factory
        self._prompt_store = prompt_store
        self._tool_registry = tool_registry
        self._audit_repository = audit_repository
        self._llm_provider_factory = llm_provider_factory

        self._graph: Any = None
        self._mcp_session: Any = None
        self._state_ref: dict[str, Any] = {}
        self._skill_middleware: SkillMiddleware | None = None

    @property
    @abstractmethod
    def agent_name(self) -> str:
        """Return the agent's name constant (e.g., AGENT_EXAMPLE_RESEARCH)."""
        pass

    @abstractmethod
    def _result_model(self) -> type[AgentResult]:
        """Return the Pydantic result model for structured output."""
        pass

    @abstractmethod
    def _build_static_skills(self, mcp_tools: list[BaseTool]) -> list[BaseSkill]:
        """Build static skills for this agent, optionally using MCP tools."""
        pass

    def _build_native_tools(self) -> list[BaseTool]:
        """
        Return plain LangChain tools not backed by the skill system.
        Default: []. SupervisorAgent overrides this to return workflow tools.
        """
        return []

    def _input_schema(self) -> type[Any] | None:
        """
        Optional strict input schema describing the shape this agent expects inside
        AgentInput.context. Default: None — no extra validation beyond the generic envelope.
        """
        return None

    def _hitl_tools(self) -> dict[str, bool]:
        """Build HumanInTheLoopMiddleware's interrupt_on dict from AgentConfigDocument.interrupt_before_tools."""
        return {name: True for name in self._config.interrupt_before_tools}

    def _middleware(self) -> list[AgentMiddleware]:
        """
        Return this agent's full, ordered middleware list for create_agent(middleware=...).
        Standard stack — overridable only to ADD agent-specific middleware after it,
        never to reorder or remove from it.
        """
        return [
            self._skill_middleware,
            PIIMiddleware("email"),
            HumanInTheLoopMiddleware(interrupt_on=self._hitl_tools()),
            ModelRetryMiddleware(max_retries=self._config.llm.max_retries, on_failure=MODEL_RETRY_ON_FAILURE),
            ToolRetryMiddleware(max_retries=2),
            TodoListMiddleware(),
        ]

    async def build(self) -> "BaseAgent":
        """
        Build the agent's compiled graph via create_agent(). Executes 9 steps in exact order.

        Raises:
            AgentConfigNotFoundError: If the agent's config is not seeded in MongoDB.
            Exception: Various exceptions from MCP initialization, skill loading, etc.
        """
        logger.info(LOG_AGENT_BUILD_START, agent_name=self.agent_name)

        try:
            # Step 1: Load system prompt (validates that config exists and prompt is available)
            system_prompt = await self._prompt_store.build_system_prompt(self.agent_name)
            if self._config.llm.provider in PROVIDERS_REQUIRING_TOOL_STRATEGY:
                system_prompt += TOOL_STRATEGY_COMPLETION_INSTRUCTION.format(tool=self._result_model().__name__)

            # Step 2: Extract skill_flags
            skill_flags = self._config.skill_flags

            # Step 3: MCP tools (or empty list if mcp_enabled=false)
            mcp_session: Any = None
            mcp_tools: list[BaseTool] = []
            if self._mcp_client_factory is not None and self._config.mcp.enabled:
                mcp_session, mcp_tools = await self._mcp_client_factory.create_for_agent(
                    self.agent_name
                )
                self._mcp_session = mcp_session

            # Step 4: Build static skills
            static_skills = self._build_static_skills(mcp_tools)

            # Step 5: Load skills (merges DB + static, applies flags, pre-warms docs)
            await self._registry.load(skill_flags, static_skills)

            # Step 6: Construct SkillMiddleware and assemble the full, fixed-order middleware list
            self._skill_middleware = SkillMiddleware(self._registry, self._doc_loader, self._state_ref)

            # Step 7: Build native tools
            native_tools = self._build_native_tools()

            # Step 8: Assemble all tools and register each into tool_registry
            enabled_skills = self._registry.get_enabled()
            skill_tools_by_source = {skill.name: skill.get_tool() for skill in enabled_skills}

            all_tools = self._register_tools(
                mcp_tools=mcp_tools,
                native_tools=native_tools,
                skill_tools_by_source=skill_tools_by_source,
            )
            all_tools.extend(self._skill_middleware.tools)

            # Step 9: create_agent() — replaces the hand-built StateGraph
            if self._config.llm.provider in {
                LLM_PROVIDER_AZURE_OPENAI,
                LLM_PROVIDER_AWS_BEDROCK,
                LLM_PROVIDER_GCP_VERTEX_AI,
                LLM_PROVIDER_OLLAMA,
                LLM_PROVIDER_LITELLM_ROUTER,
                LLM_PROVIDER_GROQ,
            }:
                # Providers needing explicit constructor kwargs use the pre-built BaseChatModel
                model = self._llm
            else:
                model = self._config.llm.as_model_string()

            self._graph = create_agent(
                model=model,
                tools=all_tools,
                system_prompt=system_prompt,
                middleware=self._middleware(),
                response_format=self._response_format(),
                state_schema=AgentState,
                checkpointer=self._checkpointer,
                name=self.agent_name,
            )

            logger.info(
                LOG_AGENT_BUILD_COMPLETE,
                agent_name=self.agent_name,
                tools_count=len(all_tools),
            )
            return self

        except AgentConfigNotFoundError:
            logger.error(
                LOG_AGENT_BUILD_COMPLETE,
                agent_name=self.agent_name,
                error="Agent config not found",
            )
            raise
        except Exception as e:
            logger.error(
                LOG_AGENT_BUILD_COMPLETE,
                agent_name=self.agent_name,
                error=str(e),
            )
            raise

    async def invoke(
        self, input: AgentInput, config: dict[str, Any] | None = None
    ) -> AgentOutput:
        """
        Invoke the agent synchronously and return the complete output.

        Raises:
            AgentNotBuiltError: If build() hasn't been called yet.
            AgentInvocationTimeoutError: If invocation exceeds invocation_timeout_seconds.
            StructuredOutputError: If the output doesn't conform to the result model.
        """
        if self._graph is None:
            raise AgentNotBuiltError(ERR_AGENT_NOT_BUILT.format(agent_name=self.agent_name))

        logger.info(
            LOG_AGENT_INVOKE_START,
            agent_name=self.agent_name,
            thread_id=input.thread_id,
        )

        started_at = datetime.utcnow()

        try:
            lg_input = self._build_lg_input(input)
            lg_config = self._build_lg_config(input, config)

            timeout_seconds = self._config.invocation_timeout_seconds
            try:
                output = await asyncio.wait_for(
                    self._graph.ainvoke(lg_input, config=lg_config),
                    timeout=timeout_seconds,
                )
            except asyncio.TimeoutError:
                logger.error(
                    LOG_AGENT_INVOKE_COMPLETE,
                    agent_name=self.agent_name,
                    thread_id=input.thread_id,
                    error="Invocation timeout",
                )
                raise AgentInvocationTimeoutError(
                    ERR_AGENT_INVOCATION_TIMEOUT.format(
                        agent_name=self.agent_name,
                        timeout=timeout_seconds,
                    )
                )

            completed_at = datetime.utcnow()
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)

            agent_output = self._to_agent_output(
                output, input, started_at, completed_at, duration_ms
            )

            # Emit trace event (fire-and-forget)
            self._tracer.emit(TraceEvent.from_output(agent_output))

            # Write audit log
            await self._audit_repository.log_invocation(
                trace_id=input.trace_id,
                thread_id=input.thread_id,
                agent_name=self.agent_name,
                request_type="invoke",
                status=STATUS_SUCCESS,
                duration_ms=duration_ms,
            )

            logger.info(
                LOG_AGENT_INVOKE_COMPLETE,
                agent_name=self.agent_name,
                thread_id=input.thread_id,
                duration_ms=duration_ms,
            )

            return agent_output

        except (AgentNotBuiltError, AgentInvocationTimeoutError, StructuredOutputError):
            raise
        except Exception as e:
            logger.error(
                LOG_AGENT_INVOKE_COMPLETE,
                agent_name=self.agent_name,
                thread_id=input.thread_id,
                error=str(e),
            )
            raise

    async def astream(
        self, input: AgentInput, config: dict[str, Any] | None = None
    ) -> AsyncIterator[AgentStreamChunk]:
        """
        Stream the agent's execution via stream_events(version=STREAM_EVENTS_VERSION),
        translating LangGraph's "v3" event stream into this repo's AgentStreamChunk/STREAM_EVENT_*
        vocabulary. Never uses the LangGraph-native stream_mode="updates" path — that contract
        stays exclusive to BaseWorkflow.

        Raises:
            AgentNotBuiltError: If build() hasn't been called yet.
            AgentInvocationTimeoutError: If invocation exceeds invocation_timeout_seconds.
            StructuredOutputError: If the output doesn't conform to the result model.
        """
        if self._graph is None:
            raise AgentNotBuiltError(ERR_AGENT_NOT_BUILT.format(agent_name=self.agent_name))

        logger.info(
            LOG_AGENT_STREAM_START,
            agent_name=self.agent_name,
            thread_id=input.thread_id,
        )

        started_at = datetime.utcnow()
        sequence = 0
        latest_state: dict[str, Any] = {}
        known_skills_loaded: set[str] = set()

        try:
            lg_input = self._build_lg_input(input)
            lg_config = self._build_lg_config(input, config)

            timeout_seconds = self._config.invocation_timeout_seconds
            try:
                async with asyncio.timeout(timeout_seconds):
                    event_stream = await self._graph.astream_events(
                        lg_input, config=lg_config, version=STREAM_EVENTS_VERSION
                    )
                    async for event in event_stream:
                        for chunk in self._translate_stream_event(
                            event, sequence, input, known_skills_loaded
                        ):
                            sequence += 1
                            yield chunk
                        if event.get("method") == "values":
                            data = event.get("params", {}).get("data")
                            if isinstance(data, dict):
                                latest_state = data
                                self._tracer.emit(
                                    TraceEvent(
                                        trace_id=input.trace_id,
                                        thread_id=input.thread_id,
                                        agent_name=self.agent_name,
                                        event_type=STREAM_EVENT_AGENT_STEP,
                                        status=STATUS_SUCCESS,
                                        started_at=started_at,
                                    )
                                )
            except asyncio.TimeoutError:
                logger.error(
                    LOG_AGENT_STREAM_COMPLETE,
                    agent_name=self.agent_name,
                    thread_id=input.thread_id,
                    error="Stream timeout",
                )
                raise AgentInvocationTimeoutError(
                    ERR_AGENT_INVOCATION_TIMEOUT.format(
                        agent_name=self.agent_name,
                        timeout=timeout_seconds,
                    )
                )

            completed_at = datetime.utcnow()
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)

            final_output = self._to_agent_output(
                latest_state, input, started_at, completed_at, duration_ms
            )

            yield AgentStreamChunk(
                trace_id=input.trace_id,
                thread_id=input.thread_id,
                agent_name=self.agent_name,
                sequence=sequence,
                event_type=STREAM_EVENT_DONE,
                final_output=final_output,
            )

            # Emit trace event (fire-and-forget)
            self._tracer.emit(TraceEvent.from_output(final_output))

            # Write audit log — once, after the terminal STREAM_EVENT_DONE chunk
            await self._audit_repository.log_invocation(
                trace_id=input.trace_id,
                thread_id=input.thread_id,
                agent_name=self.agent_name,
                request_type="astream",
                status=STATUS_SUCCESS,
                duration_ms=duration_ms,
            )

            logger.info(
                LOG_AGENT_STREAM_COMPLETE,
                agent_name=self.agent_name,
                thread_id=input.thread_id,
                duration_ms=duration_ms,
            )

        except (AgentNotBuiltError, AgentInvocationTimeoutError, StructuredOutputError):
            raise
        except Exception as e:
            logger.error(
                LOG_AGENT_STREAM_COMPLETE,
                agent_name=self.agent_name,
                thread_id=input.thread_id,
                error=str(e),
            )
            raise

    async def reload_skills(self) -> None:
        """
        Reload skills by re-reading skill_flags, calling registry.reload(),
        rebuilding the prompt, and invalidating cached config.
        """
        skill_flags = self._config.skill_flags
        await self._registry.reload(skill_flags)
        self._prompt_store.invalidate(self.agent_name)
        logger.info("agent.skills.reload", agent_name=self.agent_name)

    def _response_format(self) -> Any:
        """The result schema, wrapped in ToolStrategy for providers whose API rejects JSON mode + tools."""
        model = self._result_model()
        if self._config.llm.provider in PROVIDERS_REQUIRING_TOOL_STRATEGY:
            from langchain.agents.structured_output import ToolStrategy

            return ToolStrategy(model)
        return model

    async def close(self) -> None:
        """Release the MCP client if one exists. Never raises (lifecycle)."""
        session, self._mcp_session = self._mcp_session, None
        if session is None:
            return
        closer = getattr(session, "aclose", None) or getattr(session, "close", None)
        if closer is not None:
            try:
                result = closer()
                if hasattr(result, "__await__"):
                    await result
            except Exception as e:
                logger.warning("agent.mcp.close_failed", agent_name=self.agent_name, error=str(e))
        logger.info("agent.mcp.closed", agent_name=self.agent_name)

    async def __aenter__(self) -> "BaseAgent":
        await self.build()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    # ── Private helpers ────────────────────────────────────────────────────────

    def _register_tools(
        self,
        mcp_tools: list[BaseTool],
        native_tools: list[BaseTool],
        skill_tools_by_source: dict[str, BaseTool],
    ) -> list[BaseTool]:
        """
        Register all tools (MCP, native, skill) into self._tool_registry and return
        the assembled list in registration order: mcp_tools + native_tools + skill tools.
        """
        all_tools: list[BaseTool] = []

        for tool in mcp_tools:
            self._tool_registry.register(
                ToolRegistration(
                    name=tool.name,
                    tool_type=TOOL_TYPE_MCP,
                    tool=tool,
                    description=tool.description or "",
                    source=tool.name,
                    agent_scope=[self.agent_name],
                    enabled=True,
                )
            )
            all_tools.append(tool)

        for tool in native_tools:
            # Some agents' native tools (e.g. SupervisorAgent's run_workflow_* tools) are
            # already registered elsewhere (WorkflowRegistry.register()) and merely looked up
            # here via get_for_agent() — re-registering them would collide.
            if not self._tool_registry.is_registered(tool.name):
                self._tool_registry.register(
                    ToolRegistration(
                        name=tool.name,
                        tool_type=TOOL_TYPE_LANGCHAIN,
                        tool=tool,
                        description=tool.description or "",
                        source="native",
                        agent_scope=[self.agent_name],
                        enabled=True,
                    )
                )
            all_tools.append(tool)

        for skill_name, tool in skill_tools_by_source.items():
            self._tool_registry.register(
                ToolRegistration(
                    name=tool.name,
                    tool_type=TOOL_TYPE_SKILL,
                    tool=tool,
                    description=tool.description or "",
                    source=skill_name,
                    agent_scope=[self.agent_name],
                    enabled=True,
                )
            )
            all_tools.append(tool)

        return all_tools

    def _build_lg_input(self, input: AgentInput) -> dict[str, Any]:
        """Build LangGraph input dict from AgentInput."""
        return {
            "messages": [
                {"role": msg.get("role", "user"), "content": msg.get("content", "")}
                for msg in input.messages
            ],
            "thread_id": input.thread_id,
            "trace_id": input.trace_id,
            "agent_name": self.agent_name,
            "skills_injected": [],
            "skills_loaded": [],
            "skill_call_records": [],
            "llm_call_records": [],
            "metadata": {},
        }

    def _build_lg_config(
        self, input: AgentInput, config: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Build LangGraph config dict with thread_id for checkpointing."""
        lg_config = dict(config) if config else {}
        lg_config[LANGGRAPH_CONFIGURABLE_KEY] = {
            **lg_config.get(LANGGRAPH_CONFIGURABLE_KEY, {}),
            LANGGRAPH_THREAD_ID_KEY: input.thread_id,
        }
        return lg_config

    def _extract_messages(self, output: dict[str, Any]) -> list[dict[str, Any]]:
        """Extract messages from LangGraph output."""
        messages = output.get("messages", [])
        return [
            {"role": getattr(msg, "type", "assistant"), "content": msg.content}
            for msg in messages
            if hasattr(msg, "content")
        ]

    def _extract_result(self, output: dict[str, Any]) -> AgentResult:
        """
        Extract the structured result populated by create_agent(response_format=...).
        Raises StructuredOutputError if a response_format was declared but the model's
        final response didn't populate structured_response.
        """
        structured_response = output.get("structured_response")
        if structured_response is None:
            raise StructuredOutputError(
                ERR_STRUCTURED_OUTPUT_PARSE.format(
                    agent_name=self.agent_name,
                    error="the model's final response did not populate structured_response",
                )
            )

        result_model = self._result_model()
        if isinstance(structured_response, result_model):
            return structured_response

        try:
            return result_model.model_validate(structured_response)
        except Exception as e:
            raise StructuredOutputError(
                ERR_STRUCTURED_OUTPUT_PARSE.format(
                    agent_name=self.agent_name,
                    error=str(e),
                )
            )

    def _to_agent_output(
        self,
        output: dict[str, Any],
        input: AgentInput,
        started_at: datetime,
        completed_at: datetime,
        duration_ms: int,
    ) -> AgentOutput:
        """Build an AgentOutput from a LangGraph state dict (from ainvoke() or the final stream snapshot)."""
        result = self._extract_result(output)
        return AgentOutput(
            trace_id=input.trace_id,
            thread_id=input.thread_id,
            agent_name=self.agent_name,
            status=STATUS_SUCCESS,
            messages=self._extract_messages(output),
            result=result,
            structured_response=result,
            skills_injected=self._state_ref.get("skills_injected", []),
            skills_loaded=self._state_ref.get("skills_loaded", []),
            total_prompt_tokens=0,
            total_completion_tokens=0,
            total_tokens=0,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
        )

    def _translate_stream_event(
        self,
        event: dict[str, Any],
        sequence: int,
        input: AgentInput,
        known_skills_loaded: set[str],
    ) -> list[AgentStreamChunk]:
        """
        Translate one LangGraph stream_events(version="v3") event into zero or more
        AgentStreamChunk(s). "values" events carry the full accumulated state
        snapshot (mirrors the snapshot["messages"][-1] shape's contract describes);
        "messages" events carry per-token message deltas. SkillMiddleware's
        after_model hook folds newly loaded skills into state["skills_loaded"];
        this is where those state updates get merged into the stream as
        STREAM_EVENT_SKILL_LOAD chunks,'s note that they're emitted from within
        the middleware's hooks but merged into this stream by BaseAgent itself.
        """
        chunks: list[AgentStreamChunk] = []
        method = event.get("method")
        data = event.get("params", {}).get("data")

        if method == "values" and isinstance(data, dict):
            for skill_name in data.get("skills_loaded", []):
                if skill_name in known_skills_loaded:
                    continue
                known_skills_loaded.add(skill_name)
                chunks.append(
                    AgentStreamChunk(
                        trace_id=input.trace_id,
                        thread_id=input.thread_id,
                        agent_name=self.agent_name,
                        sequence=sequence + len(chunks),
                        event_type=STREAM_EVENT_SKILL_LOAD,
                        skill_name=skill_name,
                    )
                )
            messages = data.get("messages", [])
            if messages:
                latest = messages[-1]
                tool_calls = getattr(latest, "tool_calls", None)
                if tool_calls:
                    for tc in tool_calls:
                        chunks.append(
                            AgentStreamChunk(
                                trace_id=input.trace_id,
                                thread_id=input.thread_id,
                                agent_name=self.agent_name,
                                sequence=sequence + len(chunks),
                                event_type=STREAM_EVENT_TOOL_CALL_START,
                                tool_name=tc.get("name"),
                                tool_input=tc.get("args"),
                            )
                        )
            chunks.append(
                AgentStreamChunk(
                    trace_id=input.trace_id,
                    thread_id=input.thread_id,
                    agent_name=self.agent_name,
                    sequence=sequence + len(chunks),
                    event_type=STREAM_EVENT_AGENT_STEP,
                    step_messages=self._extract_messages(data),
                )
            )
        elif method == "messages" and isinstance(data, tuple) and len(data) == 2:
            chunk_event, _metadata = data
            if isinstance(chunk_event, dict) and chunk_event.get("event") == "content-block-delta":
                delta = chunk_event.get("delta", {})
                if delta.get("type") == "text-delta" and delta.get("text"):
                    chunks.append(
                        AgentStreamChunk(
                            trace_id=input.trace_id,
                            thread_id=input.thread_id,
                            agent_name=self.agent_name,
                            sequence=sequence + len(chunks),
                            event_type=STREAM_EVENT_TOKEN,
                            content_delta=delta["text"],
                        )
                    )

        return chunks
