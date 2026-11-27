# US-021 — Platform observability wiring (`platform_observability=none` in this reference build)

```
You are implementing US-021: the platform_observability axis's wiring point. This reference
build's Copier selection is platform_observability=none (SPEC.md §4 default), so there is no
concrete backend file to write here — but the extension point and the factory-level assembly
logic must exist and be correct now, since factory.py (US-036) depends on it.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §4  (Copier Options — platform_observability choices: appinsights, aws_cloudwatch,
       gcp_cloud_monitoring, otel_prometheus, none)
  §8  (CompositeTracer backend families — "platform tracer" paragraph)
  §20 (Zero-Latency Contract — CompositeTracer(tracers=[]) must be a fully supported no-op)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/observability/base_tracer.py       (US-019)
  src/mhlabs_agents/shared/observability/tracer_composite.py (US-019)
  src/mhlabs_agents/shared/observability/langfuse_tracer.py  (US-020)
  src/mhlabs_agents/shared/config/settings.py                 (US-002)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase4-platform-tracer

STEP 4 — Create src/mhlabs_agents/shared/observability/build_tracer.py:
  def build_composite_tracer(settings: Settings) -> CompositeTracer:
      """
      Assembles the list of BaseTracer instances actually in effect for THIS build:
      - LangfuseTracer if settings.LANGFUSE_ENABLED (always true in this reference build, §4 default).
      - Nothing for platform_observability, since this reference build's selection is "none" —
        leave a clearly commented extension point here:
        # PLATFORM OBSERVABILITY EXTENSION POINT — Copier-time alternative backends
        # (appinsights / aws_cloudwatch / gcp_cloud_monitoring / otel_prometheus) each implement
        # BaseTracer the same way LangfuseTracer does (US-020) and get appended to this list
        # behind their own Settings flag. None of them are built in this reference run.
      Returns CompositeTracer(tracers=[...]) — which may legitimately be CompositeTracer(tracers=[])
      if even Langfuse were disabled; that configuration must work per §20.
      """

STEP 5 — Verify:
  python -c "
  import asyncio, time
  from datetime import datetime, timezone
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.observability.build_tracer import build_composite_tracer
  from mhlabs_agents.shared.observability.base_tracer import TraceEvent
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'x')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  os.environ.setdefault('LANGFUSE_ENABLED', 'false')  # forces the CompositeTracer(tracers=[]) no-op path
  settings = Settings()
  tracer = build_composite_tracer(settings)
  event = TraceEvent(trace_id='t1', thread_id='th1', agent_name='example_research',
                      event_type='invoke', status='success', started_at=datetime.now(timezone.utc))
  start = time.perf_counter()
  tracer.emit(event)
  elapsed_ms = (time.perf_counter() - start) * 1000
  assert elapsed_ms < 1, 'no-op CompositeTracer([]) must have essentially zero overhead'
  print('no-op tracer path OK —', round(elapsed_ms, 4), 'ms')
  asyncio.run(tracer.flush())
  "

STEP 6 — git add -A
          git commit -m "US-021: shared/observability/build_tracer.py — platform_observability wiring (none selected) per SPEC.md §8, §20"
          git push origin feature/phase4-platform-tracer

ACCEPTANCE CRITERIA:
- build_composite_tracer() correctly produces CompositeTracer(tracers=[]) when both axes are
  effectively disabled, and this configuration measurably has near-zero emit() overhead.
- The platform_observability extension point is documented in-line, not silently absent.
- No hardcoded strings outside constants.py.
- ruff clean.
```
