# US-002 — `shared/config/settings.py`

```
You are implementing US-002: the Settings class every component reads configuration from.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §21 (Settings & .env.example — full field list, always-present + conditional blocks)
  §5  (Constants — ENV_DEVELOPMENT/ENV_STAGING/ENV_PRODUCTION, VALID_ENVIRONMENTS)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase1-settings

STEP 4 — Create src/mhlabs_agents/shared/config/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/config/settings.py implementing
`Settings(BaseSettings)` per SPEC.md §21:
  - model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")
  - All "always-present fields" listed in §21's first paragraph.
  - For THIS reference build, assume the Copier defaults from SPEC.md §4 are the selections in
    effect (secrets_provider=azure_keyvault, object_storage_provider=azure_blob,
    checkpointer=mongodb, llm_providers=[anthropic, azure_openai], llm_routing=direct,
    llm_observability=langfuse, platform_observability=none) — add exactly the conditional
    fields §21's table lists for those selections. Do NOT add fields for unselected options
    (e.g. no AWS/GCP/Vault/MinIO/Redis/LiteLLM fields in this reference build — those exist only
    in the Copier-templated form built later, US-042).
  - `ENVIRONMENT: str` must validate against `VALID_ENVIRONMENTS` (shared/constants.py) — raise
    a clear ValueError if not one of development/staging/production.

STEP 6 — Verify:
  python -c "
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents')
  os.environ.setdefault('ENVIRONMENT', 'development')
  from mhlabs_agents.shared.config.settings import Settings
  s = Settings()
  assert s.ENVIRONMENT == 'development'
  assert s.STREAM_MODE == 'updates'
  print('Settings OK —', s.MONGODB_DB_NAME)
  "

STEP 7 — git add -A
          git commit -m "US-002: shared/config/settings.py per SPEC.md §21"
          git push origin feature/phase1-settings

ACCEPTANCE CRITERIA:
- Settings loads from .env via pydantic-settings, case_sensitive=True, extra="ignore".
- Only fields for the reference build's Copier selections are present (see STEP 5) — no dead
  fields for providers not in use.
- ENVIRONMENT is validated against VALID_ENVIRONMENTS from constants.py, not a hardcoded list.
- No hardcoded strings outside constants.py (field default values like "" are fine; user-facing
  error text is not).
- ruff clean.
```
