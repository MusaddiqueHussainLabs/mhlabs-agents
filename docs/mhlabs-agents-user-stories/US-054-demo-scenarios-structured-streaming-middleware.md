# US-054 — `main.py` demo scenarios: structured output, streaming, middleware

```
You are implementing US-054, the last of six stories in the `create_agent()` migration set
(US-049 through US-054; read SPEC.md §0's v0.7.0 entry first if you haven't in a prior session).
This story depends on US-049 through US-052 being merged first (it exercises `response_format`,
`stream_events()`, and the five core middleware — none of that exists to demo until those stories
land). It does NOT depend on US-053 (secrets hardening is orthogonal to this story's scope).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §27 (main.py Spec — the three new `demo_*` functions: `demo_structured_output`, `demo_streaming`,
       `demo_middleware`, their exact bodies, their `DEMO_SCENARIOS` entries, and the three new
       rows in the full `--demo` scenario table)
  §7  (Canonical I/O Schemas — confirms what `AgentOutput.structured_response` looks like, for
       `demo_structured_output` to assert against)
  §18 (Streaming Contract — confirms `STREAM_EVENT_DONE` is always the terminal chunk, for
       `demo_streaming` to assert against)
  §10 (BaseAgent ABC — the standard middleware stack and ordering, for `demo_middleware` to
       exercise each one against)
Read CLAUDE.md completely.

STEP 2 — Read the existing `main.py` in full before changing anything — confirm exactly which
  `demo_*` functions and `DEMO_SCENARIOS` entries already exist from before this migration, so you
  add the three new ones without duplicating or renaming any existing scenario.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase17-demo-structured-streaming-middleware

STEP 4 — Implement `demo_structured_output(settings)` per SPEC.md §27's exact body: build the full
  system, invoke `example_research`, assert `output.structured_response is not None` and that it's
  an instance of the agent's own `_result_model()`, log the structured response.

STEP 5 — Implement `demo_streaming(settings)` per SPEC.md §27's exact body: consume
  `agent.astream()` end to end, collect every `chunk.type` seen, assert `STREAM_EVENT_DONE` is
  among them, log the full set of event types observed (this is also a useful diagnostic — if a
  future regression drops an event type, this scenario's log output makes that visible even before
  it becomes a hard failure).

STEP 6 — Implement `demo_middleware(settings)` and its helper `factory.run_middleware_smoke_checks(
  agent)` per SPEC.md §27's description of what each of the five checks does:
  - `ModelRetryMiddleware`: force one transient failure (e.g. a test double or a mock that raises
    once then succeeds) and confirm a retry actually occurred, not just that the final call succeeded.
  - `ToolRetryMiddleware`: same, for a tool call.
  - `PIIMiddleware`: send a prompt containing a fake, clearly-non-real email address and confirm
    it's redacted/blocked before reaching the model — inspect the actual outbound request/traced
    event, don't just assert the final response "seems fine."
  - `TodoListMiddleware`: confirm a todo-list-shaped state field appears in the agent's state after
    invocation.
  - `HumanInTheLoopMiddleware`: invoke against a tool configured in `interrupt_on` and confirm the
    graph actually pauses for approval (e.g. raises/returns an interrupt signal) rather than
    executing that tool immediately.
  Return a `dict[str, bool]` keyed by middleware name, and have `demo_middleware` assert
  `all(report.values())`.

STEP 7 — Add all three to `DEMO_SCENARIOS` and to the `--demo` scenario table's markdown (already
  done in SPEC.md itself — this step is just making the actual `main.py` match what §27 documents).

STEP 8 — Verify:
  ruff check .
  python main.py --demo structured-output
  python main.py --demo streaming
  python main.py --demo middleware
  python main.py --demo all
  Confirm each of the three new scenarios actually fails loudly (temporarily break one on purpose,
  e.g. comment out `response_format=` in one agent, confirm `--demo structured-output` fails with
  a clear assertion error, then restore it) — a demo scenario that can't actually fail isn't
  proving anything, per this repo's existing `main.py` philosophy (SPEC.md §27's rules).

STEP 9 — git add -A
          git commit -m "US-054: add structured-output/streaming/middleware demo scenarios per SPEC.md §27"
          git push origin feature/phase17-demo-structured-streaming-middleware

ACCEPTANCE CRITERIA:
- `demo_structured_output`, `demo_streaming`, `demo_middleware` exist, are registered in
  `DEMO_SCENARIOS`, and match SPEC.md §27's described bodies.
- Each of the five middleware smoke checks in `demo_middleware` genuinely exercises that
  middleware's specific behavior (a forced retry, an actual redaction, an actual pause) — not a
  shallow "the agent still runs with it attached" check.
- Deliberately breaking any one of the three new scenarios' underlying feature causes that
  scenario to fail loudly — verified by actually breaking one temporarily during this story's
  verification step, not assumed.
- `python main.py --demo all` passes, now covering every scenario in SPEC.md §27's full table.
```
