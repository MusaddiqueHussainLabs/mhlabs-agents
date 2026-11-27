# US-040 — `agents/supervisor/agent.py`

```
You are implementing US-040: SupervisorAgent — the last agent built, since it depends on
ExampleWorkflow already being registered in WorkflowRegistry so its workflow tools exist.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §15 (Example Agents + Supervisor Agent — the ENTIRE SupervisorAgent paragraph, the EXACT
       routing-priority pseudocode code block (FORCED validated before any LLM call, ORDERED
       sequential/parallel via asyncio.gather, ADAPTIVE entering the compiled graph, ALL as the
       fallthrough), and the seed configuration table row for supervisor)
  §9  (get_for_agent(AGENT_SUPERVISOR) — how _build_native_tools() discovers workflow tools with
       zero special-case wiring)
  §7  (SupervisorInput, SupervisorResult, WorkflowExecutionRecord)
Read CLAUDE.md completely, in particular the rule against wiring workflow routing by hand — this
story is the proof that the rule works: SupervisorAgent needs ZERO changes when a new workflow
is registered later.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/agents/base_agent.py                (US-032)
  src/mhlabs_agents/shared/tools/shared_tool_registry.py      (US-025 — get_for_agent())
  src/mhlabs_agents/shared/workflows/workflow_registry.py     (US-035 — WorkflowNotFoundError)
  src/mhlabs_agents/shared/models/pydantic_io.py               (US-005 — SupervisorInput/SupervisorResult)
  src/mhlabs_agents/workflows/example_workflow/workflow.py    (US-039)
  src/mhlabs_agents/shared/constants.py                       (US-001 — AGENT_SUPERVISOR,
                                                                          ROUTING_STRATEGY_*, ERR_SUPERVISOR_NO_WORKFLOWS)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase10-supervisor-agent

STEP 4 — Create src/mhlabs_agents/agents/supervisor/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/agents/supervisor/agent.py:
  DEFAULT_SYSTEM_PROMPT = (
      "You are a routing supervisor. You have access to workflows exposed as run_workflow_*
      tools. Given a request, decide which workflow(s) to run to satisfy it."
  )
  # routing_instructions default — this governs ROUTING_STRATEGY_ADAPTIVE decisions specifically:
  DEFAULT_ROUTING_INSTRUCTIONS = (
      "When multiple workflows could apply, prefer the most specific one. If uncertain, call "
      "the single most relevant run_workflow_* tool rather than calling several speculatively."
  )

  class SupervisorAgent(BaseAgent):
      def __init__(self, *args, workflow_registry, **kwargs) -> None:
          super().__init__(*args, **kwargs)
          self._workflow_registry = workflow_registry

      @property
      def agent_name(self) -> str:
          return AGENT_SUPERVISOR
      def _result_model(self):
          return SupervisorResult
      def _build_static_skills(self, mcp_tools):
          return []   # the supervisor has no domain skills
      def _build_native_tools(self):
          return self._tool_registry.get_for_agent(AGENT_SUPERVISOR)   # §9's zero-special-case mechanism

      async def invoke(self, input: "SupervisorInput", config=None) -> "AgentOutput":
          """
          EXACT routing priority from §15's pseudocode, evaluated top to bottom, first match wins:
          1. input.selected_workflow is not None -> validate it exists in
             self._workflow_registry.list_all() BEFORE any LLM call; raise
             WorkflowNotFoundError(ERR_WORKFLOW_NOT_FOUND) immediately if not, else
             ROUTING_STRATEGY_FORCED via self._run_forced(input).
          2. input.workflow_names non-empty -> ROUTING_STRATEGY_ORDERED; workflow_mode=parallel
             uses asyncio.gather via self._run_ordered_parallel(input), else sequential awaits
             each in turn via self._run_ordered_sequential(input).
          3. input.workflow_mode == WORKFLOW_MODE_SUPERVISOR_DECIDES -> if
             self._workflow_registry.list_enabled() is empty, raise
             SupervisorNoWorkflowsError(ERR_SUPERVISOR_NO_WORKFLOWS); else ROUTING_STRATEGY_ADAPTIVE
             via self._run_adaptive(input) (enters the compiled graph — super().invoke()-like path).
          4. Otherwise -> ROUTING_STRATEGY_ALL via self._run_all(input) — every registered,
             enabled workflow, unconditionally.
          Each branch logs LOG_SUPERVISOR_ROUTING_DECISION and streams
          STREAM_EVENT_SUPERVISOR_DECISION (via astream(), not invoke()) BEFORE execution begins.
          Aggregates into SupervisorResult.workflow_executions: list[WorkflowExecutionRecord].
          """

STEP 6 — Update shared/db/seeder.py (US-017): supervisor's prompt.base/prompt.routing_instructions
  now import DEFAULT_SYSTEM_PROMPT/DEFAULT_ROUTING_INSTRUCTIONS from this file instead of the
  placeholder text; apply the seed-config table row from §15 (graph_recursion_limit=15,
  invocation_timeout_seconds=180) to the supervisor's AgentConfigDocument seed values if not
  already applied.

STEP 7 — Verify (the forced-routing validation path, which needs no live LLM call):
  python -c "
  import asyncio
  from mhlabs_agents.agents.supervisor.agent import SupervisorAgent
  from mhlabs_agents.shared.models.pydantic_io import SupervisorInput
  from mhlabs_agents.shared.workflows.workflow_registry import WorkflowRegistry, WorkflowNotFoundError
  from mhlabs_agents.shared.tools.shared_tool_registry import SharedToolRegistry
  assert SupervisorAgent.__abstractmethods__ == frozenset()
  print('SupervisorAgent OK — concrete subclass complete')
  # Full forced-routing-against-a-nonexistent-workflow check requires a constructed instance with
  # an empty WorkflowRegistry — instantiate with whatever minimal fakes your BaseAgent constructor
  # needs, then:
  #   try:
  #       await supervisor.invoke(SupervisorInput(messages=[...], selected_workflow='does_not_exist'))
  #       raise SystemExit('expected WorkflowNotFoundError, got none')
  #   except WorkflowNotFoundError as e:
  #       print('Correct forced-routing validation:', str(e))
  "

STEP 8 — git add -A
          git commit -m "US-040: agents/supervisor/agent.py per SPEC.md §15"
          git push origin feature/phase10-supervisor-agent

ACCEPTANCE CRITERIA:
- _build_native_tools() returns exactly self._tool_registry.get_for_agent(AGENT_SUPERVISOR) —
  no manual workflow-tool wiring, no special-casing.
- selected_workflow validation happens BEFORE any LLM call or graph invocation — confirmed by
  the verify step raising WorkflowNotFoundError without needing a real LLM.
- The four routing strategies match §15's priority order exactly (forced > ordered > adaptive >
  all), not some other precedence.
- No hardcoded strings outside constants.py.
- ruff clean.
```
