# US-031 — `shared/prompts/shared_prompt_store.py`

```
You are implementing US-031: the MongoDB-backed, hot-reloadable prompt store — the ONLY place
prompt text is resolved from, per this repo's constants-first/prompts-from-MongoDB rules.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §19 (Configurable Prompts — the ENTIRE section, including the FULL SharedPromptStore method
       surface with hot-reload: get_prompt_config, get_fragment, build_system_prompt,
       update_fragment, invalidate, invalidate_all)
  §5  (PROMPT_KEY_*, ERR_AGENT_CONFIG_NOT_FOUND, ERR_PROMPT_FRAGMENT_NOT_FOUND,
       LOG_SHARED_PROMPT_LOAD, LOG_SHARED_PROMPT_HOT_RELOAD)
Read CLAUDE.md completely, in particular rule 4 (Prompts from MongoDB).

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/db/repositories/config_repository.py  (US-013)
  src/mhlabs_agents/shared/models/agent_config_document.py       (US-007 — PromptConfig)
  src/mhlabs_agents/shared/constants.py                           (US-001)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase7-shared-prompt-store

STEP 4 — Create src/mhlabs_agents/shared/prompts/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/prompts/shared_prompt_store.py implementing,
  EXACTLY per §19, an in-memory cache (dict[agent_name, PromptConfig]) plus:
  - get_prompt_config(agent_name) — cached fetch via config_repository.get(); raises
    AgentConfigNotFoundError(ERR_AGENT_CONFIG_NOT_FOUND) if unseeded.
  - get_fragment(agent_name, key) — getattr(prompt_config, key); raises
    PromptFragmentNotFoundError(ERR_PROMPT_FRAGMENT_NOT_FOUND) if key not in VALID_PROMPT_KEYS.
  - build_system_prompt(agent_name) — assembles base + constraints + tools_intro +
    context_preamble + output_contract, IN THAT EXACT ORDER (§19).
  - update_fragment(agent_name, key, value, actor) — HOT-RELOAD: calls
    config_repository.update_prompt_fragment() (US-013), invalidates this agent's cache entry,
    logs LOG_SHARED_PROMPT_HOT_RELOAD. The NEXT build_system_prompt() call picks up the change
    without a process restart — verify this explicitly in STEP 6.
  - invalidate(agent_name) — drop one cache entry.
  - invalidate_all() — drop every cache entry.

STEP 6 — Verify (requires reachable MongoDB, init_beanie_db() already run; seed one
  AgentConfigDocument first):
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository
  from mhlabs_agents.shared.models.agent_config_document import AgentConfigDocument, PromptConfig
  from mhlabs_agents.shared.prompts.shared_prompt_store import SharedPromptStore
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')
  async def run():
      await init_beanie_db(Settings())
      repo = ConfigRepository()
      await repo.upsert(AgentConfigDocument(agent_name='example_research', display_name='d',
                                              description='d', prompt=PromptConfig(base='Base prompt.')))
      store = SharedPromptStore(repo)
      first = await store.build_system_prompt('example_research')
      assert 'Base prompt.' in first
      await store.update_fragment('example_research', 'constraints', 'Never make things up.', actor='system')
      second = await store.build_system_prompt('example_research')
      assert 'Never make things up.' in second, 'hot-reload should reflect immediately, no restart'
      print('shared_prompt_store.py OK — hot-reload confirmed without process restart')
  asyncio.run(run())
  "

STEP 7 — git add -A
          git commit -m "US-031: shared/prompts/shared_prompt_store.py per SPEC.md §19"
          git push origin feature/phase7-shared-prompt-store

ACCEPTANCE CRITERIA:
- update_fragment() immediately invalidates the cache — the very next build_system_prompt() call
  reflects the change, confirmed by the verification script above.
- build_system_prompt() assembles fragments in the exact order specified in §19.
- get_fragment() validates its key argument against VALID_PROMPT_KEYS, not PromptConfig's
  __fields__ directly (keeps the constant as the single source of truth for valid keys).
- No hardcoded strings outside constants.py.
- ruff clean.
```
