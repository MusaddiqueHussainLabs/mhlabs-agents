# US-033 — `shared/workflows/base_workflow.py`

```
You are implementing US-033: BaseWorkflow, the multi-agent orchestration ABC every workflow
subclasses — the workflow-level counterpart to BaseAgent (US-032).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §13 (BaseWorkflow ABC + WorkflowState + Workflow Node Pattern — the WorkflowState TypedDict,
       BaseWorkflow's constructor/abstract members, build()/invoke()/astream() paragraph)
  §18 (Streaming Contract — workflows add STREAM_EVENT_WORKFLOW_* events on top of the base contract)
  §20 (tracer.emit() fire-and-forget applies here exactly as it does in BaseAgent)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/agents/base_agent.py             (US-032 — mirror its
                                                                        invoke()/astream() shape)
  src/mhlabs_agents/shared/models/pydantic_io.py            (US-005/006 — WorkflowResult)
  src/mhlabs_agents/shared/prompts/shared_prompt_store.py  (US-031)
  src/mhlabs_agents/shared/observability/tracer_composite.py (US-019)
  src/mhlabs_agents/shared/db/repositories/audit_repository.py (US-014)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase8-base-workflow

STEP 4 — Create src/mhlabs_agents/shared/workflows/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/workflows/base_workflow.py:
  class WorkflowState(TypedDict):
      messages: Annotated[list[BaseMessage], add_messages]
      thread_id: str
      trace_id: str
      workflow_name: str
      request_id: str | None
      workflow_mode: str
      agent_outputs: dict[str, AgentOutput | None]
      node_statuses: dict[str, str]
      node_errors: dict[str, str]
      workflow_result: "WorkflowResult | None"
      metadata: dict[str, Any]

  class BaseWorkflow(ABC):
      def __init__(self, definition, agents: dict[str, Any], tracer, checkpointer, prompt_store) -> None: ...
      @property
      @abstractmethod
      def workflow_name(self) -> str: ...
      @property
      @abstractmethod
      def description(self) -> str: ...
      @abstractmethod
      def _build_graph(self) -> StateGraph: ...

      async def build(self) -> "BaseWorkflow":
          """self._graph = self._build_graph().compile(checkpointer=self._checkpointer), wrapping
          any failure in WorkflowBuildError(ERR_WORKFLOW_NOT_BUILT.format(name=self.workflow_name))."""

      async def invoke(self, input, config=None):
          """Mirrors BaseAgent's pattern: _build_lg_input()/_build_lg_config() keyed on
          input.thread_id, self._graph.ainvoke(...), tracer.emit() fire-and-forget, one
          AuditLogDocument invocation record. Raises WorkflowBuildError if invoked before build()."""

      async def astream(self, input, config=None):
          """Same as invoke() but streams STREAM_EVENT_WORKFLOW_START,
          STREAM_EVENT_WORKFLOW_NODE_START/END per LangGraph step, STREAM_EVENT_WORKFLOW_END,
          then STREAM_EVENT_DONE — on top of the base STREAM_MODE='updates'/STREAM_VERSION='v2' contract."""

STEP 6 — Verify:
  python -c "
  from mhlabs_agents.shared.workflows.base_workflow import BaseWorkflow, WorkflowState
  import inspect
  assert inspect.isabstract(BaseWorkflow)
  for name in ['workflow_name', 'description', '_build_graph']:
      assert name in BaseWorkflow.__abstractmethods__, name
  print('base_workflow.py OK — abstract surface correct')
  "

STEP 7 — git add -A
          git commit -m "US-033: shared/workflows/base_workflow.py per SPEC.md §13"
          git push origin feature/phase8-base-workflow

ACCEPTANCE CRITERIA:
- WorkflowState matches §13's TypedDict exactly — agent_outputs is a generic dict keyed by
  agent_name, not fixed fields per domain agent (this is what keeps BaseWorkflow reusable for any
  future workflow).
- invoke()/astream() raise WorkflowBuildError if called before build().
- tracer.emit() is called without await, mirroring BaseAgent's contract.
- No hardcoded strings outside constants.py.
- ruff clean.
```
