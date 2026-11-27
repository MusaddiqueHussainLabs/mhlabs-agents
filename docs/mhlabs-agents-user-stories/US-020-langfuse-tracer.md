# US-020 — Langfuse tracer backend

```
You are implementing US-020: the LangfuseTracer backend (this reference build's
llm_observability=langfuse selection).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §8  (CompositeTracer / backend families paragraph — LangfuseTracer's Trace/Generation/Span
       mapping and PHI/PII guard)
  §20 (Zero-Latency Contract — LangfuseTracer.emit_async() must not violate it)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/observability/base_tracer.py  (US-019)
  src/mhlabs_agents/shared/config/settings.py            (US-002 — LANGFUSE_* fields)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase4-langfuse-tracer

STEP 4 — Create src/mhlabs_agents/shared/observability/langfuse_tracer.py:
  class LangfuseTracer(BaseTracer):
      def __init__(self, public_key: str, secret_key: str, host: str, trace_level: str = "full") -> None: ...
      async def emit_async(self, event: TraceEvent) -> None:
          """
          One Langfuse Trace per invocation; one Generation per LLMCallRecord entry in
          event.metadata (populate this from AgentOutput's total_prompt_tokens/
          total_completion_tokens if per-call records aren't available yet — refine once
          BaseAgent (US-032) populates llm_call_records/skill_call_records properly); one Span
          per SkillCallRecord. This method itself must stay fast — any genuinely slow Langfuse
          SDK call happens inside the asyncio.gather() in CompositeTracer._emit_all(), which is
          already off the synchronous emit() hot path (§20) — do not add your own extra
          blocking/sync call here.
          """

STEP 5 — Add langfuse to requirements.txt (exact pin) and pyproject.toml (floor), §22.

STEP 6 — Verify (no live Langfuse account required for this smoke check — network calls inside
  emit_async() are allowed to fail silently in this test since CompositeTracer's gather() catches
  exceptions per §20; this just proves the class shape and non-blocking property together):
  python -c "
  import asyncio, time
  from datetime import datetime, timezone
  from mhlabs_agents.shared.observability.langfuse_tracer import LangfuseTracer
  from mhlabs_agents.shared.observability.tracer_composite import CompositeTracer
  from mhlabs_agents.shared.observability.base_tracer import TraceEvent

  async def run():
      tracer = CompositeTracer(tracers=[LangfuseTracer(public_key='pk', secret_key='sk', host='https://cloud.langfuse.com')])
      event = TraceEvent(trace_id='t1', thread_id='th1', agent_name='example_research',
                          event_type='invoke', status='success', started_at=datetime.now(timezone.utc))
      start = time.perf_counter()
      tracer.emit(event)
      elapsed_ms = (time.perf_counter() - start) * 1000
      assert elapsed_ms < 5
      print('LangfuseTracer wired, emit() still sub-5ms:', round(elapsed_ms, 3), 'ms')
      await tracer.flush()
  asyncio.run(run())
  "

STEP 7 — git add -A
          git commit -m "US-020: shared/observability/langfuse_tracer.py per SPEC.md §8, §20"
          git push origin feature/phase4-langfuse-tracer

ACCEPTANCE CRITERIA:
- LangfuseTracer.emit_async() failures (e.g. unreachable host, bad keys) never propagate past
  CompositeTracer._emit_all()'s return_exceptions=True gather — confirm this by observing the
  verify step completes without raising even against fake credentials.
- No hardcoded strings outside constants.py.
- requirements.txt/pyproject.toml agree on langfuse.
- ruff clean.
```
