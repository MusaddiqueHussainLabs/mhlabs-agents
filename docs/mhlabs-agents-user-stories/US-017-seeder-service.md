# US-017 — `shared/db/seeder.py::SeederService`

```
You are implementing US-017: the idempotent MongoDB seeding mechanism every environment
(local dev, CI, staging) bootstraps from — including the required-field guard that prevents
the real production bug this pattern is modeled on (a seeding script that once omitted
AgentConfigDocument.agent_name/display_name/description, which have no defaults).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §25 (SeederService — MongoDB Seeding — the ENTIRE section: SeedReport, SeederService interface,
       required-field seed table for agent_configs, seeded SkillDocument defaults, seeded
       WorkflowDocument)
  §15 (Example Agents + Supervisor Agent — seed configuration values per agent table)
  §5  (ERR_SEED_MISSING_REQUIRED_FIELD)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/db/repositories/config_repository.py    (US-013)
  src/mhlabs_agents/shared/db/repositories/skill_repository.py    (US-015)
  src/mhlabs_agents/shared/db/repositories/workflow_repository.py (US-016)
  src/mhlabs_agents/shared/models/agent_config_document.py        (US-007)
  src/mhlabs_agents/shared/models/skill_document.py               (US-008)
  src/mhlabs_agents/shared/models/workflow_document.py            (US-009)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase3-seeder-service

STEP 4 — Create src/mhlabs_agents/shared/db/seeder.py:
  SeedReport(BaseModel): collection, inserted=0, skipped_existing=0, errors: list[str] = [].

  class SeederService:
      def __init__(self, config_repository, skill_repository, workflow_repository) -> None: ...

      async def seed_agent_configs(self, actor: str = "system") -> SeedReport:
          """
          Upserts AgentConfigDocument for example_research/example_writer/supervisor using the
          EXACT required-field table + seed-config table from SPEC.md §25/§15 — agent_name,
          display_name, description are explicit, non-optional call arguments. If any of the
          three is missing/falsy for a given row, raise
          SeedMissingRequiredFieldError(ERR_SEED_MISSING_REQUIRED_FIELD.format(
              collection="agent_configs", key=agent_name, field=<name>)) IMMEDIATELY —
          do not fall back to a blank string. Each agent also gets prompt.base populated from
          its own module's # DEFAULT constant (a plain string constant is fine for now since
          agents/ doesn't exist yet — use inline placeholder base prompt text per agent, clearly
          marked "# SEED DEFAULT — replace once agents/*/agent.py define their own # DEFAULT
          constant in US-037/US-038/US-040", and revisit this call site in those later stories to
          import the real constant instead).
          Idempotent: an existing agent_name is left untouched, counted in skipped_existing.
          """

      async def seed_skills(self, actor: str = "system") -> SeedReport:
          """Upserts web_search (agent_name=example_research) and draft_summary
          (agent_name=example_writer), both is_builtin=True, tool_code=None, per §25."""

      async def seed_workflows(self, actor: str = "system") -> SeedReport:
          """Upserts example_workflow per §25's exact field values."""

      async def seed_all(self, actor: str = "system") -> list[SeedReport]:
          """Runs the three above in order, returns all three SeedReports."""

STEP 5 — Verify (requires reachable MongoDB, init_beanie_db() already run):
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository
  from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository
  from mhlabs_agents.shared.db.repositories.workflow_repository import WorkflowRepository
  from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
  from mhlabs_agents.shared.db.seeder import SeederService
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  async def run():
      await init_beanie_db(Settings())
      audit = AuditRepository()
      seeder = SeederService(ConfigRepository(), SkillRepository(audit), WorkflowRepository(audit))
      reports = await seeder.seed_all()
      for r in reports:
          print(r.collection, 'inserted:', r.inserted, 'skipped:', r.skipped_existing)
      reports2 = await seeder.seed_all()
      assert reports2[0].skipped_existing >= 1, 'second run should skip already-seeded agent_configs'
      print('seeder.py OK — idempotent on second run')
  asyncio.run(run())
  "

STEP 6 — git add -A
          git commit -m "US-017: shared/db/seeder.py::SeederService per SPEC.md §25"
          git push origin feature/phase3-seeder-service

ACCEPTANCE CRITERIA:
- seed_agent_configs() raises SeedMissingRequiredFieldError immediately if agent_name/
  display_name/description would be empty for any row — this is the load-bearing lesson from
  §25's real-bug history; do not weaken it to a warning.
- Running seed_all() twice against the same database is a no-op the second time (all three
  SeedReports show skipped_existing, inserted=0).
- Seeded WorkflowDocument's node_order/agent_names match §25/§16 exactly.
- No hardcoded strings outside constants.py.
- ruff clean.
```
