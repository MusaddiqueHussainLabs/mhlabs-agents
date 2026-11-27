# US-039 — `workflows/example_workflow/`

```
You are implementing US-039: ExampleWorkflow — the three-node graph (research -> writer ->
aggregator) that is the first full multi-agent pipeline in this repo.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §16 (Example Workflow Spec — the ENTIRE section, including the ASCII graph diagram and the
       "strictly sequential, non-conditional graph by design" paragraph)
  §13 (BaseWorkflow — _build_graph() contract; the make_*_node() factories built in US-034)
  §25 (SeederService's seeded WorkflowDocument — this is the document this workflow's
       WorkflowRegistry.register() call, later in US-040/US-036, will upsert/match against)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/workflows/base_workflow.py    (US-033)
  src/mhlabs_agents/shared/workflows/workflow_node.py   (US-034 — make_example_research_node,
                                                                    make_example_writer_node, make_aggregator_node)
  src/mhlabs_agents/agents/example_research/agent.py    (US-037)
  src/mhlabs_agents/agents/example_writer/agent.py      (US-038)
  src/mhlabs_agents/shared/constants.py                  (US-001 — WORKFLOW_EXAMPLE, NODE_*)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase10-example-workflow

STEP 4 — Create src/mhlabs_agents/workflows/__init__.py (empty),
  src/mhlabs_agents/workflows/example_workflow/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/workflows/example_workflow/nodes.py:
  Thin re-export of make_example_research_node/make_example_writer_node/make_aggregator_node from
  shared/workflows/workflow_node.py (US-034) — this file is the "domain-specific home" the US-034
  code comment mentioned; keep it a re-export for this reference build rather than duplicating
  the function bodies, since the shared module already IS this workflow's specific implementation.

STEP 6 — Create src/mhlabs_agents/workflows/example_workflow/workflow.py:
  class ExampleWorkflow(BaseWorkflow):
      @property
      def workflow_name(self) -> str:
          return WORKFLOW_EXAMPLE
      @property
      def description(self) -> str:
          return "Runs example research followed by drafting a written summary from the findings."
      def _build_graph(self) -> StateGraph:
          """
          Three-node StateGraph(WorkflowState):
          START -> NODE_EXAMPLE_RESEARCH -> NODE_EXAMPLE_WRITER -> NODE_AGGREGATOR -> END
          Using make_example_research_node(self._agents[AGENT_EXAMPLE_RESEARCH]),
          make_example_writer_node(self._agents[AGENT_EXAMPLE_WRITER]), make_aggregator_node().
          Strictly sequential — no conditional edges in this reference build (§16 notes this as
          a deliberate simplicity choice; conditional_edges is a documented, unused extension point).
          """

STEP 7 — Verify:
  python -c "
  from mhlabs_agents.workflows.example_workflow.workflow import ExampleWorkflow
  assert ExampleWorkflow.__abstractmethods__ == frozenset()
  print('ExampleWorkflow OK — concrete subclass complete, workflow_name:', ExampleWorkflow.workflow_name.fget(None) if False else 'see instance')
  "
  (Adjust the print to instantiate a minimal instance if your constructor requires agents/tracer/
  checkpointer/prompt_store arguments — the key check is that the abstract surface is fully
  implemented and _build_graph() returns a StateGraph with exactly three nodes plus START/END.)

STEP 8 — git add -A
          git commit -m "US-039: workflows/example_workflow/ per SPEC.md §13, §16"
          git push origin feature/phase10-example-workflow

ACCEPTANCE CRITERIA:
- _build_graph() wires exactly START -> example_research_node -> example_writer_node ->
  aggregator_node -> END, no conditional edges, matching §16's ASCII diagram precisely.
- ExampleWorkflow.__abstractmethods__ is empty.
- nodes.py re-exports from shared/workflows/workflow_node.py rather than duplicating logic.
- No hardcoded strings outside constants.py.
- ruff clean.
```
