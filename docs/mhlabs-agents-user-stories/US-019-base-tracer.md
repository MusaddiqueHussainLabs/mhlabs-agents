# US-019 — `shared/observability/base_tracer.py` + `tracer_composite.py`

```
You are implementing US-019: the zero-latency observability contract's core mechanism —
BaseTracer and the fan-out CompositeTracer, before any concrete backend exists.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §20 (Observability Zero-Latency Contract — the ENTIRE section, this is a hard, verifiable
       contract, not a best-effort goal)
  §6  (TraceDocument, SkillCallRecord, LLMCallRecord — TraceEvent.from_output() builds from these shapes)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py                  (US-001)
  src/mhlabs_agents/shared/models/pydantic_io.py         (US-005/US-006 — AgentOutput)
  src/mhlabs_agents/shared/models/trace_document.py      (US-010 — TraceDocument shape)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase4-base-tracer

STEP 4 — Create src/mhlabs_agents/shared/observability/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/observability/base_tracer.py:
  class TraceEvent(BaseModel):
      # mirrors TraceDocument's fields (US-010), plus a raw_messages/raw_context pair that only
      # ever reaches a backend when ObservabilityConfig.emit_phi_fields is True.
      @classmethod
      def from_output(cls, output: AgentOutput, emit_phi_fields: bool = False) -> "TraceEvent": ...
          # strips messages/context unless emit_phi_fields=True — this IS the PHI/PII guard (§20).

  class BaseTracer(ABC):
      async def emit_async(self, event: TraceEvent) -> None: ...   # abstract — actual per-backend send
      async def flush(self) -> None: ...                            # default no-op, override if needed

STEP 6 — Create src/mhlabs_agents/shared/observability/tracer_composite.py:
  class CompositeTracer:
      def __init__(self, tracers: list[BaseTracer]) -> None: ...
      def emit(self, event: TraceEvent) -> None:
          """
          SYNCHRONOUS, NON-BLOCKING (§20): schedules asyncio.create_task(self._emit_all(event))
          and returns immediately. If self.tracers is empty, short-circuits with a single `if`
          check — no task creation overhead at all in the no-op configuration.
          """
      async def _emit_all(self, event: TraceEvent) -> None:
          """asyncio.gather(*[t.emit_async(event) for t in self.tracers], return_exceptions=True),
          logging (not raising) on any per-backend exception."""
      async def flush(self) -> None:
          """The ONLY blocking observability call in the codebase — awaits all pending tasks with
          a 30-second timeout, logs (never raises) on timeout. Called exactly once, at shutdown."""

STEP 7 — Verify (measures the §20 contract directly — this IS effectively the --demo observability
  scenario's core logic, wired properly into main.py later in US-041):
  python -c "
  import asyncio, time
  from datetime import datetime, timezone
  from mhlabs_agents.shared.observability.base_tracer import BaseTracer, TraceEvent
  from mhlabs_agents.shared.observability.tracer_composite import CompositeTracer

  class SlowFakeTracer(BaseTracer):
      async def emit_async(self, event):
          await asyncio.sleep(2)  # simulates an unreachable/slow backend

  async def run():
      tracer = CompositeTracer(tracers=[SlowFakeTracer()])
      event = TraceEvent(trace_id='t1', thread_id='th1', agent_name='example_research',
                          event_type='invoke', status='success',
                          started_at=datetime.now(timezone.utc))
      start = time.perf_counter()
      tracer.emit(event)
      elapsed_ms = (time.perf_counter() - start) * 1000
      assert elapsed_ms < 5, f'emit() took {elapsed_ms}ms — should be sub-millisecond even with a slow backend'
      print('emit() call latency:', round(elapsed_ms, 3), 'ms — zero-latency contract holds')
      await tracer.flush()
      print('flush() completed')
  asyncio.run(run())
  "

STEP 8 — git add -A
          git commit -m "US-019: shared/observability/base_tracer.py + tracer_composite.py per SPEC.md §20"
          git push origin feature/phase4-base-tracer

ACCEPTANCE CRITERIA:
- emit() never awaits anything directly — verified by the SlowFakeTracer test above staying
  sub-5ms despite a 2-second simulated backend.
- CompositeTracer(tracers=[]) is a fully supported no-op — emit() must not even construct a
  TraceEvent-processing task in that case.
- flush() is the only method in this file that awaits tracer work, and it has a 30s timeout that
  logs rather than raises.
- TraceEvent.from_output() strips raw content by default (emit_phi_fields=False).
- No hardcoded strings outside constants.py.
- ruff clean.
```
