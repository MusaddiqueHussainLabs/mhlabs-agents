# US-004 — `shared/config/startup.py::resolve_secrets()`

```
You are implementing US-004: the mandatory, no-bypass secrets bootstrap called at the top of
every factory function.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §8  (BaseSecretsProvider — "mandatory in every environment, no bypass")
  §28 (Real Services Contract — Secrets provider row)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py                         (US-001)
  src/mhlabs_agents/shared/config/settings.py                    (US-002)
  src/mhlabs_agents/shared/secrets/base_secrets_provider.py      (US-003)
  src/mhlabs_agents/shared/secrets/azure_keyvault_provider.py    (US-003)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase1-startup-resolve-secrets

STEP 4 — Add to shared/constants.py (if not already present from US-001 — verify, don't duplicate):
  ERR_SECRETS_CONFIG_REQUIRED is already defined per §5. Confirm it reads:
  "Secrets provider configuration is required in every environment. No bypass exists."

STEP 5 — Create src/mhlabs_agents/shared/config/startup.py:
  class StartupError(Exception): ...

  _KV_SECRET_NAMES = [
      "MONGODB-URI", "ANTHROPIC-API-KEY", "AZURE-OPENAI-API-KEY", "AZURE-OPENAI-ENDPOINT",
      "AZURE-OPENAI-DEPLOYMENT-NAME", "LANGFUSE-PUBLIC-KEY", "LANGFUSE-SECRET-KEY",
      "AZURE-BLOB-CONNECTION-STRING",
  ]  # matches the reference build's selected providers (azure_keyvault, azure_blob,
     # anthropic + azure_openai, langfuse) — extend this list in the same commit any time a
     # new secret-backed field is added to Settings.

  async def resolve_secrets(settings: Settings, provider: BaseSecretsProvider | None = None) -> None:
      """
      Called unconditionally at the top of every factory function (SPEC.md §23), in every
      environment including local development. No ENVIRONMENT-based bypass exists — this is a
      hard, permanent design decision (§8, §28), not something to make configurable.
      """
      if not settings.AZURE_KEY_VAULT_URL:
          raise StartupError(ERR_SECRETS_CONFIG_REQUIRED)
      provider = provider or AzureKeyVaultProvider(settings.AZURE_KEY_VAULT_URL)
      await provider.load_all(_KV_SECRET_NAMES)
      settings.apply_secrets(provider)   # add Settings.apply_secrets() in US-002's file if not
                                          # already present — maps each secret name to its Settings
                                          # field per §21's mapping rule.

STEP 6 — If Settings.apply_secrets() doesn't already exist (check US-002's output), add it to
  shared/config/settings.py now: a method that takes a BaseSecretsProvider and calls
  provider.get_optional(name) for each of the mapped secret names, assigning each into the
  matching Settings attribute (MONGODB_URI, ANTHROPIC_API_KEY, AZURE_OPENAI_API_KEY,
  AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_DEPLOYMENT_NAME, LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY,
  AZURE_BLOB_CONNECTION_STRING). Every secret field must have a mapping entry (§21's rule) —
  if you add a new secret-backed Settings field later without updating this mapping, it silently
  stays empty, which is exactly the failure mode §21 warns about; don't let that happen here.

STEP 7 — Verify:
  python -c "
  import asyncio
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.config.startup import resolve_secrets, StartupError
  import os
  os.environ['AZURE_KEY_VAULT_URL'] = ''
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'x')
  os.environ.setdefault('ENVIRONMENT', 'development')
  settings = Settings()
  try:
      asyncio.run(resolve_secrets(settings))
      raise SystemExit('expected StartupError, got none')
  except StartupError as e:
      print('Correct error raised:', str(e))
  "

STEP 8 — git add -A
          git commit -m "US-004: shared/config/startup.py::resolve_secrets() per SPEC.md §8"
          git push origin feature/phase1-startup-resolve-secrets

ACCEPTANCE CRITERIA:
- resolve_secrets() has NO conditional on ENVIRONMENT anywhere — only checks AZURE_KEY_VAULT_URL,
  matching the "no bypass in any environment" rule in §8/§28.
- Empty AZURE_KEY_VAULT_URL raises StartupError(ERR_SECRETS_CONFIG_REQUIRED) regardless of
  ENVIRONMENT value.
- Every secret-backed Settings field from US-002 has a corresponding entry in apply_secrets()'s
  mapping — no silently-unmapped field.
- No hardcoded strings outside constants.py.
- ruff clean.
```
