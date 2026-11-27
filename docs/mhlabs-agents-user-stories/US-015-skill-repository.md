# US-015 — `shared/db/repositories/skill_repository.py`

```
You are implementing US-015: the full Dynamic Skills CRUD API, including the tool_code security
pre-filter, pagination, versioning/rollback, and doc-cache invalidation.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §12 (Dynamic Skills CRUD API — the FULL SkillRepository method surface, and the security
       constraints paragraph immediately above the code block: SKILL_TOOL_CODE_MAX_LENGTH,
       SKILL_TOOL_CODE_BLOCKED_IMPORTS, SKILL_TOOL_CODE_BLOCKED_CALLS pre-filter)
  §6  (SkillDocument, SkillVersionDocument fields)
  §5  (SKILL_ACTION_* constants, ERR_SKILL_* templates)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/models/skill_document.py          (US-008)
  src/mhlabs_agents/shared/models/skill_version_document.py  (US-008)
  src/mhlabs_agents/shared/db/repositories/audit_repository.py (US-014)
  src/mhlabs_agents/shared/constants.py                       (US-001)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase3-skill-repository

STEP 4 — Create src/mhlabs_agents/shared/db/repositories/skill_repository.py
  implementing the FULL method surface from §12, in this order:
  - A private _validate_tool_code(tool_code: str | None, skill_name: str) -> None helper:
    raises SkillToolCodeTooLongError(ERR_SKILL_TOOL_CODE_TOO_LONG...) if over
    SKILL_TOOL_CODE_MAX_LENGTH; raises SkillToolCodeBlockedError(ERR_SKILL_TOOL_CODE_BLOCKED...)
    if the source text contains any SKILL_TOOL_CODE_BLOCKED_IMPORTS as an import target (scan for
    `import {name}` / `from {name} import`) or any SKILL_TOOL_CODE_BLOCKED_CALLS as a call
    (scan for `{name}(`). Skip entirely if tool_code is None.
  - __init__(self, audit_repository: AuditRepository) -> None
  - create(skill, actor) — calls _validate_tool_code first, raises SkillDuplicateError
    (ERR_SKILL_DUPLICATE) on (name, agent_name) collision, writes audit_logs (SKILL_ACTION_CREATE).
  - get(skill_id) — by Mongo _id.
  - get_by_name(name, agent_name) — by natural key.
  - list(agent_name=None, enabled_only=False, skip=0, limit=50) — paginated.
  - update(skill_id, updates, actor, change_summary=None) — validates tool_code in `updates` if
    present, snapshots current state to SkillVersionDocument BEFORE applying, bumps version,
    writes audit_logs (SKILL_ACTION_UPDATE) with before/after.
  - delete(skill_id, actor, soft=True) — raises SkillIsBuiltinError(ERR_SKILL_IS_BUILTIN) if
    is_builtin; soft sets enabled=False + a deleted flag; hard delete only for non-builtins;
    writes audit_logs (SKILL_ACTION_DELETE).
  - toggle_enabled(skill_id, enabled, actor) — writes audit_logs
    (SKILL_ACTION_ENABLE/SKILL_ACTION_DISABLE based on the new value).
  - enable(skill_id, actor) / disable(skill_id, actor) — thin wrappers over toggle_enabled().
  - list_versions(skill_id) — newest first.
  - rollback_to_version(skill_id, version, actor) — raises SkillVersionNotFoundError
    (ERR_SKILL_VERSION_NOT_FOUND) if missing; snapshots CURRENT state as a new version first;
    overwrites from the snapshot; writes audit_logs (SKILL_ACTION_ROLLBACK).
  - invalidate_doc_cache(skill_id, doc_loader) — accepts a duck-typed object with an
    `invalidate(skill_id)` method; SkillDocLoader (US-028) will implement that method.

STEP 5 — Verify (requires reachable MongoDB, init_beanie_db() already run):
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
  from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository
  from mhlabs_agents.shared.models.skill_document import SkillDocument
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  async def run():
      await init_beanie_db(Settings())
      repo = SkillRepository(AuditRepository())
      s = await repo.create(SkillDocument(name='demo_skill', display_name='Demo', agent_name='example_research',
                                            tool_description='d', tool_code='def run(x):\\n    return x'), actor='system')
      updated = await repo.update(str(s.id), {'tool_description': 'updated'}, actor='system', change_summary='tweak')
      versions = await repo.list_versions(str(s.id))
      assert len(versions) == 1
      rolled_back = await repo.rollback_to_version(str(s.id), 1, actor='system')
      assert rolled_back.tool_description == 'd'
      try:
          await repo.create(SkillDocument(name='bad', display_name='Bad', agent_name='a', tool_description='d',
                                            tool_code='import os\\ndef run():\\n    return os.getcwd()'), actor='system')
          raise SystemExit('expected blocked-import rejection, got none')
      except Exception as e:
          print('Correct blocked-import rejection:', type(e).__name__)
      print('skill_repository.py OK')
  asyncio.run(run())
  "

STEP 6 — git add -A
          git commit -m "US-015: shared/db/repositories/skill_repository.py per SPEC.md §12"
          git push origin feature/phase3-skill-repository

ACCEPTANCE CRITERIA:
- _validate_tool_code() runs before compile-time sandboxing even exists (US-027 adds
  RestrictedPython) — this is the static pre-filter layer, independent of the sandbox.
- Every mutating method writes exactly one audit_logs entry with the correct SKILL_ACTION_*.
- update()/rollback_to_version() both snapshot BEFORE mutating, never after.
- delete() on a builtin raises SkillIsBuiltinError without touching the database.
- list() supports skip/limit pagination, not just agent_name/enabled_only filtering.
- No hardcoded strings outside constants.py.
- ruff clean.
```
