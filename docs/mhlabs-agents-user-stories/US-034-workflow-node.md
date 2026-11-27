# US-034 — `shared/workflows/workflow_node.py`

```
You are implementing US-034 (this backlog's own numbering — unrelated to the sample US-034 you
uploaded, which was from the source healthcare_agents repo's Key Vault story, used only as a
formatting reference): the make_*_node() factory pattern every workflow's nodes are built from,
including the from_prior_outputs() handoff wired concretely.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §13 (BaseWorkflow — "Node functions are built via make_*_node() factories... never inline
       lambdas" AND the FULL worked example code block: make_example_research_node,
       make_example_writer_node, make_aggregator_node)
  §7  (AgentInput.from_prior_outputs() — the exact contract this file calls into)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/workflows/base_workflow.py  (US-033 — WorkflowState)
  src/mhlabs_agents/shared/models/pydantic_io.py       (US-005 — AgentInput.from_prior_outputs())
  src/mhlabs_agents/shared/constants.py                (US-001 — NODE_*, STATUS_*, ERR_WORKFLOW_NODE_FAILED)

  NOTE: this file references ExampleResearchAgent/ExampleWriterAgent types, which don't exist
  until US-037/US-038. Use `if TYPE_CHECKING:` imports / forward-reference type hints (string
  literals) so this file has zero runtime import dependency on agents/ — that dependency
  direction (workflows importing agent TYPES only, never constructing them) matters for
  CLAUDE.md rule 9 (shared/ never depends on agents/; this file lives under shared/workflows/).

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase8-workflow-node

STEP 4 — Create src/mhlabs_agents/shared/workflows/workflow_node.py implementing, EXACTLY
  per SPEC.md §13's code block:
  - make_example_research_node(agent) -> a research_node(state) coroutine, updating node_statuses/
    node_errors on both the success and exception paths, never raising out of the node itself.
  - make_example_writer_node(agent) -> a writer_node(state) coroutine that checks the upstream
    research node's node_statuses entry before trusting agent_outputs, then calls
    AgentInput.from_prior_outputs(research_output, request_id=..., thread_id=..., trace_id=...) —
    this MUST be the literal mechanism used, not a hand-rolled context dict.
  - make_aggregator_node() -> an aggregator_node(state) coroutine building the final WorkflowResult
    from agent_outputs/node_statuses/node_errors.
  These three factories are domain-specific to the example workflow (US-039 will import them) but
  live under shared/workflows/ per §3's repository layout, since the make_*_node() PATTERN itself
  (not these three specific functions) is the reusable shared abstraction — note in a code
  comment that a real (non-example) domain would likely move its own node factories into its own
  workflows/<name>/nodes.py instead, following exactly this shape.

STEP 5 — Verify (uses a fake agent stub, not a real ExampleResearchAgent, since that doesn't
  exist yet — this proves the node-function shape and error handling independent of any real agent):
  python -c "
  import asyncio
  from datetime import datetime, timezone
  from mhlabs_agents.shared.workflows.workflow_node import make_example_research_node, make_aggregator_node
  from mhlabs_agents.shared.models.pydantic_io import AgentOutput, ExampleResearchResult

  class FakeAgent:
      async def invoke(self, agent_input):
          return AgentOutput(
              trace_id=agent_input.trace_id, thread_id=agent_input.thread_id,
              agent_name='example_research', status='success',
              messages=[{'role': 'assistant', 'content': 'done'}],
              result=ExampleResearchResult(summary='s', findings=['f'], sources=['src']),
              started_at=datetime.now(timezone.utc), completed_at=datetime.now(timezone.utc),
          )

  async def run():
      node = make_example_research_node(FakeAgent())
      state = {'messages': [], 'thread_id': 'th1', 'trace_id': 't1', 'workflow_name': 'example_workflow',
                'request_id': 'r1', 'workflow_mode': 'sequential', 'agent_outputs': {},
                'node_statuses': {}, 'node_errors': {}, 'workflow_result': None, 'metadata': {}}
      delta = await node(state)
      assert delta['node_statuses']['example_research_node'] == 'success'
      print('make_example_research_node OK')
      state.update(delta)
      agg = make_aggregator_node()
      final_delta = await agg(state)
      assert final_delta['workflow_result'].node_statuses['example_research_node'] == 'success'
      print('make_aggregator_node OK')
  asyncio.run(run())
  "

STEP 6 — git add -A
          git commit -m "US-034: shared/workflows/workflow_node.py per SPEC.md §13"
          git push origin feature/phase8-workflow-node

ACCEPTANCE CRITERIA:
- No node function ever raises out of itself — every failure path is captured into
  node_statuses/node_errors and returned as a normal state delta, per §13's rule.
- make_example_writer_node() literally calls AgentInput.from_prior_outputs(), not a hand-built
  context dict — grep the diff to confirm.
- This file has no runtime (non-TYPE_CHECKING) import of anything under agents/.
- No hardcoded strings outside constants.py (NODE_EXAMPLE_RESEARCH etc., not literal strings).
- ruff clean.
```
