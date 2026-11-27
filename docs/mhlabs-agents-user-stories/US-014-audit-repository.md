# US-014 — `shared/db/repositories/audit_repository.py`

```
You are implementing US-014: the repository every other repository (SkillRepository,
config/workflow repos) and BaseAgent/BaseWorkflow write audit_logs entries through.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (AuditLogDocument — both write paths, field-by-field)
  §12 (SkillRepository — "every mutating call... writes to audit_logs")
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/models/audit_log_document.py  (US-010)
  src/mhlabs_agents/shared/db/beanie_init.py             (US-011)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase3-audit-repository

STEP 4 — Create src/mhlabs_agents/shared/db/repositories/audit_repository.py:
  class AuditRepository:
      async def log_crud(
          self, actor: str, action: str, resource_type: str, resource_id: str,
          before: dict | None = None, after: dict | None = None, metadata: dict | None = None,
      ) -> AuditLogDocument: ...
          # Path (b) — used by SkillRepository (US-015), config/workflow repositories.

      async def log_invocation(
          self, agent_name: str, trace_id: str, thread_id: str, request_type: str,
          status: str, duration_ms: int, skill_names_called: list[str] | None = None,
          tool_calls_made: int = 0, messages_count: int = 0, error_type: str | None = None,
          error_message: str | None = None, invocation_id: str | None = None,
          agent_version: str | None = None, package_version: str | None = None,
          llm_model: str | None = None, environment: str | None = None,
      ) -> AuditLogDocument: ...
          # Path (a) — used by BaseAgent.invoke()/BaseWorkflow.invoke() (US-032, US-033).

      async def list_for_resource(self, resource_type: str, resource_id: str) -> list[AuditLogDocument]: ...
      async def list_for_thread(self, thread_id: str) -> list[AuditLogDocument]: ...

STEP 5 — Verify (requires reachable MongoDB with init_beanie_db() already run once):
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  async def run():
      settings = Settings()
      await init_beanie_db(settings)
      repo = AuditRepository()
      await repo.log_crud(actor='system', action='skill.create', resource_type='skill', resource_id='s1')
      await repo.log_invocation(agent_name='example_research', trace_id='t1', thread_id='th1',
                                  request_type='invoke', status='success', duration_ms=120)
      crud_entries = await repo.list_for_resource('skill', 's1')
      assert len(crud_entries) == 1
      print('audit_repository.py OK')
  asyncio.run(run())
  "

STEP 6 — git add -A
          git commit -m "US-014: shared/db/repositories/audit_repository.py per SPEC.md §6"
          git push origin feature/phase3-audit-repository

ACCEPTANCE CRITERIA:
- log_crud() and log_invocation() never populate the other path's fields (e.g. log_crud() must
  not set agent_name/status/duration_ms — those stay null on a CRUD-audit record).
- Both methods return the persisted AuditLogDocument (not None), so callers can log its _id if needed.
- No hardcoded strings outside constants.py.
- ruff clean.
```
