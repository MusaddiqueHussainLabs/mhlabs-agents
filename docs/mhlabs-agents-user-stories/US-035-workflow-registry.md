# US-035 — `shared/workflows/workflow_tool_adapter.py` + `workflow_registry.py`

```
You are implementing US-035: the mechanism that exposes any BaseWorkflow back to agents as a
callable LangChain tool, and the registry that wires that exposure into SharedToolRegistry.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §14 (WorkflowToolAdapter + WorkflowRegistry — the FULL section, including the naming
       convention run_workflow_{name} and the register()/get()/list_all()/list_enabled()/
       get_as_tools() method surface)
  §9  (Tool Registry — "Workflow tools" row: registered by WorkflowRegistry.register(),
       tool_type=TOOL_TYPE_WORKFLOW)
Read CLAUDE.md completely, in particular the rule against wiring workflow routing by hand — this
file is exactly what makes that unnecessary later (US-040).

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/workflows/base_workflow.py         (US-033)
  src/mhlabs_agents/shared/tools/shared_tool_registry.py     (US-025)
  src/mhlabs_agents/shared/db/repositories/workflow_repository.py (US-016)
  src/mhlabs_agents/shared/models/pydantic_io.py              (US-005 — AgentInput)
  src/mhlabs_agents/shared/constants.py                       (US-001 — LABEL_WORKFLOW_TOOL_PREFIX)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase8-workflow-registry

STEP 4 — Create src/mhlabs_agents/shared/workflows/workflow_tool_adapter.py:
  class WorkflowToolInput(BaseModel):
      query: str
      request_id: str | None = None
      context: dict[str, Any] = Field(default_factory=dict)
      thread_id: str | None = None

  class WorkflowToolAdapter:
      def __init__(self, workflow: BaseWorkflow) -> None: ...
      def as_tool(self) -> BaseTool:
          """
          Returns a LangChain tool named f"{LABEL_WORKFLOW_TOOL_PREFIX}{workflow.workflow_name}",
          args_schema=WorkflowToolInput, description=workflow.description. Invocation builds an
          AgentInput from the tool args (folding request_id into context), calls
          workflow.invoke(agent_input), returns output.model_dump_json().
          """

STEP 5 — Create src/mhlabs_agents/shared/workflows/workflow_registry.py:
  class DuplicateWorkflowError(Exception): ...
  class WorkflowNotFoundError(Exception): ...

  class WorkflowRegistry:
      def __init__(self, workflow_repository, shared_tool_registry) -> None: ...
      async def register(self, workflow: BaseWorkflow) -> None:
          """Stores the instance, raises DuplicateWorkflowError(ERR_WORKFLOW_DUPLICATE) on name
          collision, wraps via WorkflowToolAdapter, registers the resulting tool in
          SharedToolRegistry (tool_type=TOOL_TYPE_WORKFLOW, source=workflow.workflow_name),
          and upserts a WorkflowDocument via workflow_repository.upsert()."""
      def get(self, name: str) -> BaseWorkflow: ...   # raises WorkflowNotFoundError(ERR_WORKFLOW_NOT_FOUND)
      def list_all(self) -> list[BaseWorkflow]: ...
      def list_enabled(self) -> list[BaseWorkflow]: ...   # filters on workflow._definition.enabled
      def get_as_tools(self) -> list[BaseTool]: ...          # delegates to shared_tool_registry.get_workflow_tools()

STEP 6 — Verify (uses a fake BaseWorkflow subclass, not the real ExampleWorkflow, since that
  doesn't exist until US-039):
  python -c "
  import asyncio
  from mhlabs_agents.shared.workflows.base_workflow import BaseWorkflow
  from mhlabs_agents.shared.workflows.workflow_registry import WorkflowRegistry, DuplicateWorkflowError
  from mhlabs_agents.shared.tools.shared_tool_registry import SharedToolRegistry

  class FakeDefinition:
      enabled = True

  class FakeWorkflow(BaseWorkflow):
      def __init__(self):
          self._definition = FakeDefinition()
      @property
      def workflow_name(self): return 'example_workflow'
      @property
      def description(self): return 'A fake workflow for smoke testing.'
      def _build_graph(self): raise NotImplementedError

  class FakeWorkflowRepository:
      async def upsert(self, doc): return doc

  async def run():
      registry = WorkflowRegistry(FakeWorkflowRepository(), SharedToolRegistry())
      wf = FakeWorkflow()
      await registry.register(wf)
      assert registry.get('example_workflow') is wf
      tools = registry.get_as_tools()
      assert len(tools) == 1 and tools[0].name == 'run_workflow_example_workflow'
      try:
          await registry.register(wf)
          raise SystemExit('expected DuplicateWorkflowError, got none')
      except DuplicateWorkflowError as e:
          print('Correct duplicate rejection:', str(e))
      print('workflow_registry.py + workflow_tool_adapter.py OK')
  asyncio.run(run())
  "

STEP 7 — git add -A
          git commit -m "US-035: shared/workflows/workflow_tool_adapter.py + workflow_registry.py per SPEC.md §14"
          git push origin feature/phase8-workflow-registry

ACCEPTANCE CRITERIA:
- The tool name is exactly f"{LABEL_WORKFLOW_TOOL_PREFIX}{workflow_name}" — verified above.
- register() raises DuplicateWorkflowError on a second registration of the same workflow_name,
  without partially registering (no orphaned tool left in SharedToolRegistry on failure).
- get_as_tools() delegates to SharedToolRegistry.get_workflow_tools() rather than maintaining a
  second, parallel list of tools.
- No hardcoded strings outside constants.py.
- ruff clean.
```
