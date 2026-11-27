# US-005 — `shared/models/pydantic_io.py`

```
You are implementing US-005: the canonical AgentInput/AgentOutput/AgentStreamChunk envelope
every agent and workflow in this repo uses — including the from_prior_outputs() extensible
handoff pattern.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §7  (Canonical I/O Schemas — the full AgentInput/SupervisorInput/AgentOutput/AgentStreamChunk
       definitions, the AgentResult discriminated union, and from_prior_outputs())
  §13 (BaseWorkflow — WorkflowState uses AgentOutput values)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001 — WORKFLOW_MODE_*, VALID_WORKFLOW_MODES)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase2-pydantic-io

STEP 4 — Create src/mhlabs_agents/shared/models/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/models/pydantic_io.py implementing, EXACTLY
per SPEC.md §7:
  - AgentInput (messages, thread_id via uuid7, trace_id via uuid7, context, metadata,
    extra="allow"), with from_activity() (stub raising NotImplementedError with a comment
    "# implemented once shared/models/activity.py exists — US-006" is acceptable for THIS story;
    from_prior_outputs() must be FULLY implemented now per §7's docstring — it does not depend
    on activity.py).
  - SupervisorInput(AgentInput) with workflow_names/selected_workflow/workflow_mode/prior_outputs
    and the validate_workflow_mode model_validator raising ValueError(ERR_WORKFLOW_MODE_INVALID...).
  - AgentOutput (extra="forbid"), with to_activity() stubbed the same way as from_activity() above.
  - AgentStreamChunk, with to_activity() stubbed the same way.
  - ExampleResearchResult, ExampleWriterResult, WorkflowExecutionRecord, WorkflowResult,
    SupervisorResult, and the AgentResult discriminated union (Field(discriminator="agent_name")).

STEP 6 — Verify:
  python -c "
  from mhlabs_agents.shared.models.pydantic_io import (
      AgentInput, AgentOutput, ExampleResearchResult, AgentResult,
  )
  from datetime import datetime, timezone
  inp = AgentInput(messages=[{'role': 'user', 'content': 'hi'}])
  assert inp.thread_id and inp.trace_id
  out = AgentOutput(
      trace_id=inp.trace_id, thread_id=inp.thread_id, agent_name='example_research',
      status='success', messages=[{'role': 'assistant', 'content': 'done'}],
      result=ExampleResearchResult(summary='s', findings=['f1'], sources=['src1']),
      started_at=datetime.now(timezone.utc), completed_at=datetime.now(timezone.utc),
  )
  child = AgentInput.from_prior_outputs(out, request_id='demo-001')
  assert 'prior_results' in child.context
  assert child.context['prior_results']['example_research']['summary'] == 's'
  print('pydantic_io OK — from_prior_outputs() round-trips correctly')
  "

STEP 7 — git add -A
          git commit -m "US-005: shared/models/pydantic_io.py per SPEC.md §7"
          git push origin feature/phase2-pydantic-io

ACCEPTANCE CRITERIA:
- AgentInput.from_prior_outputs() works standalone (does not require activity.py) and matches
  the §7 docstring contract: builds context["prior_results"], merges extra_context, carries
  forward thread_id/trace_id from the first prior_output unless overridden by kwargs.
- AgentResult union discriminates correctly on agent_name for all four result models.
- SupervisorInput rejects an invalid workflow_mode with ERR_WORKFLOW_MODE_INVALID.
- from_activity()/to_activity() are present as named methods (stubbed is fine for this story —
  US-006 supplies the real Activity type they need).
- No hardcoded strings outside constants.py.
- ruff clean.
```
