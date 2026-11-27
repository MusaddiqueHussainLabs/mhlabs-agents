# US-032 — `shared/agents/base_agent.py` + `skill_mixin.py` + `agent_middleware.py`

```
You are implementing US-032: BaseAgent, the single most load-bearing abstraction in this repo —
every agent in agents/ (built in later stories) subclasses it. Take this one slowly.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §10 (BaseAgent ABC + AgentState — the ENTIRE section: the class definition, the exact 9-step
       build() order — do not reorder it — the compiled graph ASCII diagram, and the
       invoke()/astream() paragraph)
  §8  (the "two ways BaseAgent.build() can hand a model to create_agent()" paragraph — which
       providers need the BaseChatModel fallback vs config.llm.as_model_string())
  §9  (Tool Registry — ToolRegistration registration happens inside build() step 8)
  §18 (LangGraph Streaming Contract — STREAM_MODE/STREAM_VERSION, chunk shape)
  §20 (Zero-Latency Contract — emit() call inside invoke()/astream(), never awaited)
Read CLAUDE.md completely, in particular rule 5 (respect existing patterns — constructor
injection, the astream(stream_mode="updates", version="v2") pattern).

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/models/agent_config_document.py     (US-007)
  src/mhlabs_agents/shared/models/pydantic_io.py               (US-005/US-006)
  src/mhlabs_agents/shared/skills/skill_registry.py            (US-029)
  src/mhlabs_agents/shared/skills/skill_doc_loader.py          (US-028)
  src/mhlabs_agents/shared/skills/skill_middleware.py          (US-030)
  src/mhlabs_agents/shared/mcp/mcp_client_factory.py           (US-024)
  src/mhlabs_agents/shared/prompts/shared_prompt_store.py      (US-031)
  src/mhlabs_agents/shared/tools/shared_tool_registry.py       (US-025)
  src/mhlabs_agents/shared/observability/tracer_composite.py   (US-019)
  src/mhlabs_agents/shared/db/repositories/audit_repository.py (US-014)
  src/mhlabs_agents/shared/llm/llm_provider_factory.py         (US-022)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase7-base-agent

STEP 4 — Create src/mhlabs_agents/shared/agents/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/agents/agent_middleware.py:
  Thin re-export/composition point — SkillMiddleware (US-030) is the concrete AgentMiddleware
  used today; this file exists so future cross-cutting middleware (rate limiting, PII
  redaction at the message level, etc.) has an obvious home without touching base_agent.py.
  For this story, it may simply be `from mhlabs_agents.shared.skills.skill_middleware
  import SkillMiddleware` plus a short docstring explaining the extension point.

STEP 6 — Create src/mhlabs_agents/shared/agents/skill_mixin.py:
  class SkillAwareMixin:
      """
      Shared helper logic BaseAgent uses to assemble mcp_tools + native_tools + skill tools into
      one list and register each into SharedToolRegistry with the correct ToolRegistration
      (tool_type=TOOL_TYPE_MCP/TOOL_TYPE_LANGCHAIN/TOOL_TYPE_SKILL, source=server_key/"native"/
      skill.name respectively) — factored out of build() so the registration logic is unit-testable
      in isolation and reusable if a future BaseWorkflow-level construct needs the same assembly.
      """
      def _register_tools(self, tool_registry, agent_name, mcp_tools, native_tools, skill_tools_by_source) -> list[BaseTool]: ...

STEP 7 — Create src/mhlabs_agents/shared/agents/base_agent.py:
  class AgentState(TypedDict):
      messages: Annotated[list[BaseMessage], add_messages]
      thread_id: str
      trace_id: str
      agent_name: str
      skills_injected: list[str]
      skills_loaded: list[str]
      skill_call_records: list[dict[str, Any]]
      llm_call_records: list[dict[str, Any]]
      metadata: dict[str, Any]

  class BaseAgent(ABC, SkillAwareMixin):
      def __init__(self, llm, config, registry, doc_loader, tracer, checkpointer,
                    mcp_client_factory, prompt_store, tool_registry) -> None: ...
      # agent_name (abstract property), _result_model() (abstract), _build_static_skills()
      # (abstract), _build_native_tools() (concrete, returns [] by default — SupervisorAgent,
      # built in US-040, overrides this).

      async def build(self) -> "BaseAgent":
          """
          EXACT 9-step order from §10 — do not reorder:
          1. system_prompt = await self._prompt_store.build_system_prompt(self.agent_name)
          2. skill_flags = self._config.skill_flags
          3. mcp_session, mcp_tools = (None, []) if self._mcp_client_factory is None else
             await self._mcp_client_factory.create_for_agent(self.agent_name)
          4. static_skills = self._build_static_skills(mcp_tools)
          5. await self._registry.load(skill_flags, static_skills)
          6. skill_middleware = SkillMiddleware(self._registry, self._doc_loader, self._state_ref)
          7. native_tools = self._build_native_tools()
          8. all_tools = mcp_tools + native_tools + [s.get_tool() for s in self._registry.get_enabled()]
             + skill_middleware.tools; register each into self._tool_registry via
             self._register_tools(...) (US step 6's SkillAwareMixin method).
          9. self._graph = create_agent(
                 model=self._config.llm.as_model_string(),   # or self._llm for azure_openai/
                                                              # ollama_self_hosted/litellm_router,
                                                              # per §8's two-path rule
                 tools=all_tools, checkpointer=self._checkpointer,
                 response_format=self._result_model(),
             )
          Wrap any step's failure clearly — do not let a bare exception from an internal call
          leak past build() without at least logging LOG_AGENT_BUILD_START/LOG_AGENT_BUILD_COMPLETE
          appropriately.
          """

      async def invoke(self, input: AgentInput, config: dict | None = None) -> AgentOutput:
          """
          Raise AgentNotBuiltError(ERR_AGENT_NOT_BUILT) if self._graph is None. Build LangGraph
          input/config via internal _build_lg_input()/_build_lg_config() helpers keyed on
          input.thread_id. Call self._graph.ainvoke(...). Emit a TraceEvent via
          self._tracer.emit(...) — call it, do not await it (§20). Write one AuditLogDocument
          invocation record via self._audit_repository.log_invocation(...) (US-014). Raise
          StructuredOutputError(ERR_STRUCTURED_OUTPUT_PARSE...) if the final message doesn't
          conform to self._result_model(). Enforce self._config.invocation_timeout_seconds via
          asyncio.wait_for, raising AgentInvocationTimeoutError(ERR_AGENT_INVOCATION_TIMEOUT...)
          on expiry.
          """

      async def astream(self, input: AgentInput, config: dict | None = None) -> AsyncIterator[AgentStreamChunk]:
          """Same guard rails as invoke(); calls self._graph.astream(stream_mode=STREAM_MODE,
          version=STREAM_VERSION) and maps chunks to AgentStreamChunk per §18's content_blocks
          inspection rule (text -> STREAM_EVENT_TOKEN, tool_use -> STREAM_EVENT_TOOL_CALL_START,
          one STREAM_EVENT_AGENT_STEP per LangGraph step, final STREAM_EVENT_DONE carrying the
          complete AgentOutput)."""

      async def reload_skills(self) -> None: ...   # re-reads skill_flags, registry.reload(), rebuilds+invalidates cached prompt
      async def close(self) -> None: ...             # closes the MCP session bundle if one exists
      async def __aenter__(self): await self.build(); return self
      async def __aexit__(self, *args): await self.close()

STEP 8 — Verify (constructs a minimal concrete BaseAgent subclass with no MCP/no skills, to
  prove the build()/invoke() plumbing without needing a real LLM call — mock the LLM):
  python -c "
  print('Manual verification note: BaseAgent is fully exercised end-to-end once')
  print('ExampleResearchAgent (US-037) exists — this story proves it IMPORTS and its')
  print('ABC surface is correctly shaped. Run:')
  print()
  print('python -c \"')
  print('from mhlabs_agents.shared.agents.base_agent import BaseAgent, AgentState')
  print('import inspect')
  print('assert inspect.isabstract(BaseAgent)')
  print('for name in [\\'agent_name\\', \\'_result_model\\', \\'_build_static_skills\\']:')
  print('    assert name in BaseAgent.__abstractmethods__, name')
  print('print(\\'base_agent.py OK \\u2014 abstract surface correct\\')')
  print('\"')
  "
  # Then actually run the printed python -c command.

STEP 9 — git add -A
          git commit -m "US-032: shared/agents/base_agent.py + skill_mixin.py + agent_middleware.py per SPEC.md §10"
          git push origin feature/phase7-base-agent

ACCEPTANCE CRITERIA:
- build()'s 9 steps execute in EXACTLY the documented order — this is explicitly called out in
  §10 as "do not reorder", because later steps depend on earlier ones (tools must be assembled
  before create_agent() is called, skills must be loaded before the middleware is built, etc.).
- invoke()/astream() both raise AgentNotBuiltError if called before build().
- self._tracer.emit(...) is called without `await` anywhere in invoke()/astream() — grep your own
  diff for `await self._tracer.emit` and confirm there are zero matches.
- as_model_string() is used for anthropic (per this reference build's provider list); the
  BaseChatModel fallback path is used for azure_openai (per §8's exception list) — confirm both
  paths are reachable, not just one.
- No hardcoded strings outside constants.py.
- ruff clean.
```
