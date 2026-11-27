# US-012 — `shared/db/beanie_init.py::init_checkpointer()`

```
You are implementing US-012: the LangGraph thread-checkpoint backend dispatch, added to the
same file as US-011.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §17 (Checkpointer Backend — three-way dispatch, naming note on MongoDBSaver vs
       AsyncMongoDBSaver, lifecycle note on __aenter__/__aexit__)
  §5  (Constants — MEMORY_BACKEND_*, ENV_DEVELOPMENT)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/db/beanie_init.py                (US-011)
  src/mhlabs_agents/shared/models/agent_config_document.py  (US-007 — MemoryConfig)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase3-checkpointer

STEP 4 — Add to shared/db/beanie_init.py:

  class CheckpointerInitError(Exception): ...

  async def init_checkpointer(settings: Settings, config: MemoryConfig) -> BaseCheckpointSaver:
      """
      §17 three-way dispatch. This reference build only wires the mongodb branch (the Copier
      default) and the in_memory branch (used automatically in development) — the redis branch
      is a Copier-time alternative documented but not built here; leave a clearly commented stub
      raising NotImplementedError if config.backend == MEMORY_BACKEND_REDIS so the branch shape
      is visible without pretending it works.
      """
      if config.backend == MEMORY_BACKEND_IN_MEMORY or settings.ENVIRONMENT == ENV_DEVELOPMENT:
          return InMemorySaver()
      if config.backend == MEMORY_BACKEND_REDIS:
          raise NotImplementedError("redis checkpointer is a Copier-time alternative; not wired in this reference build")
      try:
          from langgraph.checkpoint.mongodb import MongoDBSaver   # verify this is still the
              # correct import path/class name for the pinned langgraph-checkpoint-mongodb
              # version — SPEC.md §17 notes some versions expose AsyncMongoDBSaver instead.
          return MongoDBSaver.from_conn_string(
              conn_string=settings.MONGODB_URI, db_name=settings.MONGODB_DB_NAME,
          )
      except Exception as e:
          raise CheckpointerInitError(ERR_CHECKPOINTER_INIT.format(error=str(e))) from e

STEP 5 — Add langgraph-checkpoint, langgraph-checkpoint-mongodb to requirements.txt (exact pin)
  and pyproject.toml (floor), per §22, if not already present from an earlier story.

STEP 6 — Verify:
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.models.agent_config_document import MemoryConfig
  from mhlabs_agents.shared.db.beanie_init import init_checkpointer
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'x')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  settings = Settings()
  saver = asyncio.run(init_checkpointer(settings, MemoryConfig()))
  print('init_checkpointer OK — development always yields InMemorySaver:', type(saver).__name__)
  "

STEP 7 — git add -A
          git commit -m "US-012: shared/db/beanie_init.py::init_checkpointer() per SPEC.md §17"
          git push origin feature/phase3-checkpointer

ACCEPTANCE CRITERIA:
- ENVIRONMENT=development always yields InMemorySaver, regardless of config.backend — either
  condition alone is sufficient, per §17.
- MongoDB connection failure wraps in CheckpointerInitError(ERR_CHECKPOINTER_INIT), never a bare
  exception leaking a raw driver traceback.
- The redis branch exists and is clearly marked unimplemented rather than silently missing.
- No hardcoded strings outside constants.py.
- ruff clean.
```
