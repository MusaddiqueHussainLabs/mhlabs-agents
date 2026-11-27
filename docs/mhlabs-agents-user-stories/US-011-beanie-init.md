# US-011 — `shared/db/beanie_init.py::init_beanie_db()`

```
You are implementing US-011: Beanie/MongoDB initialization for all six documents.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (MongoDB Collections — "Client construction uses pymongo.AsyncMongoClient... database
       selected by attribute access")
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/config/settings.py               (US-002)
  src/mhlabs_agents/shared/models/agent_config_document.py  (US-007)
  src/mhlabs_agents/shared/models/skill_document.py         (US-008)
  src/mhlabs_agents/shared/models/skill_version_document.py (US-008)
  src/mhlabs_agents/shared/models/workflow_document.py      (US-009)
  src/mhlabs_agents/shared/models/audit_log_document.py     (US-010)
  src/mhlabs_agents/shared/models/trace_document.py         (US-010)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase3-beanie-init

STEP 4 — Create src/mhlabs_agents/shared/db/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/db/beanie_init.py with (for now) just the
  Mongo/Beanie half — init_checkpointer() is added in US-012, same file:

  from pymongo import AsyncMongoClient
  from beanie import init_beanie

  async def init_beanie_db(settings: Settings) -> AsyncMongoClient:
      """
      pymongo.AsyncMongoClient (NOT motor.AsyncIOMotorClient) per SPEC.md §6.
      Database selected by ATTRIBUTE access: getattr(client, settings.MONGODB_DB_NAME) —
      never client["db_name"].
      """
      client = AsyncMongoClient(settings.MONGODB_URI)
      database = getattr(client, settings.MONGODB_DB_NAME)
      await init_beanie(
          database=database,
          document_models=[
              SkillDocument, SkillVersionDocument, AgentConfigDocument,
              WorkflowDocument, AuditLogDocument, TraceDocument,
          ],
      )
      return client

STEP 6 — Verify (requires a reachable MongoDB — use a local `mongod` or `docker run -d -p
  27017:27017 mongo:7` if you don't have one running):
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ.setdefault('ENVIRONMENT', 'development')
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  settings = Settings()
  client = asyncio.run(init_beanie_db(settings))
  print('init_beanie_db OK — connected to', settings.MONGODB_DB_NAME)
  "

STEP 7 — git add -A
          git commit -m "US-011: shared/db/beanie_init.py::init_beanie_db() per SPEC.md §6"
          git push origin feature/phase3-beanie-init

ACCEPTANCE CRITERIA:
- Uses pymongo.AsyncMongoClient, not motor — this is a hard, deliberate pattern choice (§6), do
  not "fix" it to motor even though motor is more commonly seen in older tutorials.
- Database selection uses getattr(client, settings.MONGODB_DB_NAME), never client["..."] indexing.
- All six document models are registered with init_beanie in one call.
- No hardcoded strings outside constants.py.
- ruff clean.
```
