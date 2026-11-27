# US-016 — `shared/db/repositories/workflow_repository.py`

```
You are implementing US-016: the persistence side of WorkflowRegistry (built later, US-035).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §14 (WorkflowToolAdapter + WorkflowRegistry — "upserts a WorkflowDocument")
  §6  (WorkflowDocument fields)
  §16 (Example Workflow Spec — the concrete document this repository will persist once seeded)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/models/workflow_document.py         (US-009)
  src/mhlabs_agents/shared/db/repositories/audit_repository.py (US-014)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase3-workflow-repository

STEP 4 — Create src/mhlabs_agents/shared/db/repositories/workflow_repository.py:
  class WorkflowRepository:
      def __init__(self, audit_repository: AuditRepository) -> None: ...
      async def upsert(self, workflow_doc: WorkflowDocument) -> WorkflowDocument: ...
          # used by WorkflowRegistry.register() (US-035) AND by SeederService (US-017) — same
          # "don't silently overwrite unless asked" contract as ConfigRepository.upsert() (US-013).
      async def get(self, workflow_name: str) -> WorkflowDocument | None: ...
      async def list_all(self, enabled_only: bool = False) -> list[WorkflowDocument]: ...
      async def disable(self, workflow_name: str, actor: str) -> None: ...
          # writes an audit_logs entry (resource_type="workflow") — is_builtin workflows can only
          # be disabled, never deleted, mirroring SkillRepository's rule (§6, §9's note on
          # WorkflowDocument.is_builtin).
      async def delete(self, workflow_name: str, actor: str) -> None: ...
          # raises WorkflowIsBuiltinError(ERR_WORKFLOW_DELETE_BUILTIN) if is_builtin=True.

STEP 5 — Verify (requires reachable MongoDB, init_beanie_db() already run):
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
  from mhlabs_agents.shared.db.repositories.workflow_repository import WorkflowRepository
  from mhlabs_agents.shared.models.workflow_document import WorkflowDocument
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  async def run():
      await init_beanie_db(Settings())
      repo = WorkflowRepository(AuditRepository())
      await repo.upsert(WorkflowDocument(workflow_name='example_workflow', display_name='d',
                                           description='d', is_builtin=True))
      try:
          await repo.delete('example_workflow', actor='system')
          raise SystemExit('expected WorkflowIsBuiltinError, got none')
      except Exception as e:
          print('Correct builtin-delete rejection:', type(e).__name__)
      print('workflow_repository.py OK')
  asyncio.run(run())
  "

STEP 6 — git add -A
          git commit -m "US-016: shared/db/repositories/workflow_repository.py per SPEC.md §14"
          git push origin feature/phase3-workflow-repository

ACCEPTANCE CRITERIA:
- delete() on an is_builtin=True document raises WorkflowIsBuiltinError without mutating anything.
- disable() writes an audit_logs entry via AuditRepository, resource_type="workflow".
- No hardcoded strings outside constants.py.
- ruff clean.
```
