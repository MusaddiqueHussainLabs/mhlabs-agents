# US-051 — Workflow nodes invoke compiled agents; formalize the agent/workflow streaming split

```
You are implementing US-051, story 3 of 6 in the `create_agent()` migration (read SPEC.md §0's
v0.7.0 entry first if you haven't in a prior session). This story depends on US-049 (BaseAgent
rebuilt on `create_agent()`). Its scope is the Workflow/Supervisor layer and the Streaming
Contract's workflow half — confirming/completing what SPEC.md §13 and §18 now specify, since a
workflow node calling `agent.invoke()` must now be calling a `create_agent()`-compiled agent, not
the old hand-built one, and `BaseWorkflow.astream()`'s LangGraph-native contract must stay
explicitly, deliberately distinct from `BaseAgent.astream()`'s new `stream_events()` contract.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §13 (BaseWorkflow ABC — the rationale paragraph on why a workflow's own graph stays a hand-built
       `StateGraph`, NOT a `create_agent()` harness, plus the note that node functions now invoke
       `create_agent()`-compiled `BaseAgent`s; the worked `nodes.py` example)
  §14 (WorkflowToolAdapter + WorkflowRegistry — confirm no changes needed here; read it anyway)
  §15 (Example Agents + Supervisor — the `_middleware()` note for `SupervisorAgent`, and its
       `name=`/`response_format=` wiring)
  §16 (Example Workflow Spec)
  §17 (Checkpointer Backend — the note that the same checkpointer instance is threaded into both
       `create_agent(checkpointer=...)` for agents and `.compile(checkpointer=...)` for workflows)
  §18 (Streaming Contract, full section — both halves: `BaseAgent.astream()`'s `stream_events()`
       contract, already implemented by US-049, and `BaseWorkflow.astream()`'s LangGraph-native
       `stream_mode="updates"` contract, which is this story's job to confirm/complete)
Read CLAUDE.md completely, in particular the rewritten rule 5's streaming-split sentence.

STEP 2 — Read the existing `shared/workflows/base_workflow.py`, `workflow_node.py`,
  `workflows/example_workflow/nodes.py`, `workflows/example_workflow/workflow.py`,
  `agents/supervisor/agent.py` in full before changing anything.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase16-workflow-streaming-split

STEP 4 — Confirm/update `shared/workflows/base_workflow.py`:
  - `_build_graph() -> StateGraph` stays exactly as it was — this is NOT touched by the
    `create_agent()` migration, per SPEC.md §13's explicit rationale. Do not "helpfully" migrate
    it; that would contradict the spec.
  - `astream()` must use `graph.astream(stream_mode=STREAM_MODE, version=STREAM_VERSION)` — confirm
    this is what it already does; if a previous session mistakenly changed it to
    `stream_events()`, revert that, since a bare compiled `StateGraph` has no `stream_events()`
    method at all and this would be a real bug, not a style preference.
  - Confirm `STREAM_EVENT_WORKFLOW_START`/`STREAM_EVENT_WORKFLOW_NODE_START`/
    `STREAM_EVENT_WORKFLOW_NODE_END`/`STREAM_EVENT_WORKFLOW_END`/`STREAM_EVENT_DONE` are all
    correctly emitted around each node's `agent.invoke()` call — per SPEC.md §18, the workflow
    layer does NOT re-stream an individual agent's own tokens by default, only start/end and status.

STEP 5 — Confirm `workflows/example_workflow/nodes.py`'s `make_example_research_node()`/
  `make_example_writer_node()` call `agent.invoke()` against agents that are now
  `create_agent()`-compiled (via US-049) — the call site itself (`await agent.invoke(agent_input)`)
  should need NO changes, since `BaseAgent.invoke()`'s external signature didn't change; this step
  is verification, not rewriting, unless you find the call site was doing something that assumed
  the old hand-built graph's internals (it shouldn't have been, per the constructor-injection/ABC
  discipline, but confirm).

STEP 6 — Update `agents/supervisor/agent.py` per SPEC.md §15: confirm `_middleware()` omits
  `SkillMiddleware`'s domain-skill behavior appropriately (supervisor has no domain skills, so its
  `_build_static_skills()` returns `[]` and its `SkillMiddleware` instance is a no-op over an empty
  skill set — not a special-cased missing middleware) but keeps every core fault-tolerance/
  guardrail/steering middleware, per §15's explicit statement that a routing mistake is exactly
  what `HumanInTheLoopMiddleware` should be able to gate. Confirm `create_agent(name=AGENT_SUPERVISOR,
  response_format=SupervisorResult, ...)` is wired (response_format's actual population depends on
  US-052's I/O envelope changes — it's fine if `response_format=self._result_model()` is passed
  here but not yet fully exercised/asserted until US-054's demo scenario).

STEP 7 — Verify:
  ruff check .
  python main.py --demo workflow
  python main.py --demo supervisor
  Specifically confirm `--demo workflow`'s streamed output still shows
  `STREAM_EVENT_WORKFLOW_NODE_START`/`END` events wrapping each node, and that a workflow's
  `astream()` call does NOT attempt to call `.stream_events()` anywhere (grep the workflow-layer
  source for `stream_events` — it should return zero matches; that method belongs exclusively to
  `BaseAgent`).

STEP 8 — git add -A
          git commit -m "US-051: confirm workflow nodes invoke create_agent()-compiled agents; formalize agent/workflow streaming split per SPEC.md §13/§18"
          git push origin feature/phase16-workflow-streaming-split

ACCEPTANCE CRITERIA:
- `BaseWorkflow`'s own compiled graph remains a hand-built `StateGraph`, never a `create_agent()`
  harness — this is a confirmed, deliberate, documented exception (SPEC.md §13), not an oversight.
- Zero occurrences of `stream_events` anywhere in `shared/workflows/`/`workflows/` — that streaming
  method is exclusive to `BaseAgent` (SPEC.md §18).
- `BaseWorkflow.astream()` still uses `stream_mode=STREAM_MODE, version=STREAM_VERSION` exactly as
  before this migration — unchanged behavior, confirmed rather than assumed.
- `SupervisorAgent`'s middleware stack matches SPEC.md §15's description (no domain skills, but
  every core middleware present).
- `python main.py --demo workflow` and `--demo supervisor` both pass with the same
  externally-observable event sequence as before this migration.
```
