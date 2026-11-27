# US-013 — `shared/db/repositories/config_repository.py`

```
You are implementing US-013: the repository SharedPromptStore (US-031) and factory.py (US-036)
will use to read/write AgentConfigDocument.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (AgentConfigDocument fields)
  §19 (Configurable Prompts — SharedPromptStore reads/writes PromptConfig through this repository)
  §25 (SeederService — seed_agent_configs() will call into this repository's upsert)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/models/agent_config_document.py  (US-007)
  src/mhlabs_agents/shared/db/beanie_init.py                (US-011)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase3-config-repository

STEP 4 — Create src/mhlabs_agents/shared/db/repositories/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/db/repositories/config_repository.py:
  class ConfigRepository:
      async def get(self, agent_name: str) -> AgentConfigDocument | None: ...
      async def upsert(self, config: AgentConfigDocument) -> AgentConfigDocument: ...
          # used by SeederService (US-017) with the "skip if already exists" idempotency rule —
          # implement upsert as insert-if-missing, update-if-caller-explicitly-requests, but
          # by default this method must NOT silently overwrite an existing document (SeederService
          # decides whether to skip; this method just does what it's told).
      async def update_prompt_fragment(self, agent_name: str, key: str, value: str) -> None: ...
          # used by SharedPromptStore.update_fragment() (US-031) for hot-reload — a targeted
          # $set on prompt.{key}, not a full-document replace.
      async def list_all(self) -> list[AgentConfigDocument]: ...

STEP 6 — Verify (requires reachable MongoDB + init_beanie_db() to have run once, e.g. via the
  US-011 verification script first):
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository
  from mhlabs_agents.shared.models.agent_config_document import AgentConfigDocument, PromptConfig
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  async def run():
      settings = Settings()
      await init_beanie_db(settings)
      repo = ConfigRepository()
      cfg = AgentConfigDocument(agent_name='example_research', display_name='d', description='d',
                                  prompt=PromptConfig(base='base prompt'))
      await repo.upsert(cfg)
      fetched = await repo.get('example_research')
      assert fetched is not None
      await repo.update_prompt_fragment('example_research', 'constraints', 'be concise')
      updated = await repo.get('example_research')
      assert updated.prompt.constraints == 'be concise'
      print('config_repository.py OK')
  asyncio.run(run())
  "

STEP 7 — git add -A
          git commit -m "US-013: shared/db/repositories/config_repository.py per SPEC.md §6, §19"
          git push origin feature/phase3-config-repository

ACCEPTANCE CRITERIA:
- update_prompt_fragment() performs a targeted field update, not a full-document overwrite —
  this matters once SharedPromptStore's hot-reload (§19) depends on it not clobbering concurrent
  fields.
- upsert() does not silently overwrite an existing document unless the caller's intent is clear —
  document this behavior in the method's own docstring since SeederService's idempotency (§25)
  depends on it.
- No hardcoded strings outside constants.py.
- ruff clean.
```
