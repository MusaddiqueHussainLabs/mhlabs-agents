# US-003 — `shared/secrets/base_secrets_provider.py` + Azure Key Vault provider

```
You are implementing US-003: the secrets provider abstraction and its default concrete
implementation (azure_keyvault, per the reference build's Copier selections).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §8  (Shared Infrastructure Layer — BaseSecretsProvider contract + per-provider table)
  §28 (Real Services Contract — secrets provider is a hard dependency, no bypass)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py    (US-001 — SECRETS_PROVIDER_* constants)
  src/mhlabs_agents/shared/config/settings.py (US-002 — AZURE_KEY_VAULT_URL field)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase1-secrets-provider

STEP 4 — Create src/mhlabs_agents/shared/secrets/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/secrets/base_secrets_provider.py:
  class BaseSecretsProvider(ABC):
      async def load_all(self, secret_names: list[str]) -> None: ...   # abstract
      def get(self, secret_name: str) -> str: ...                       # raises on cache miss
      def get_optional(self, secret_name: str, default: str = "") -> str: ...
  Cache miss on get() must raise a SecretsCacheError using ERR_SECRETS_CACHE from constants.py.
  load_all() must fetch every secret concurrently (asyncio.gather) into an in-memory dict cache —
  per SPEC.md §8, get()/get_optional() must be O(1) after load_all(), never re-fetching.

STEP 6 — Create src/mhlabs_agents/shared/secrets/azure_keyvault_provider.py:
  class AzureKeyVaultProvider(BaseSecretsProvider):
      def __init__(self, vault_url: str) -> None: ...   # builds SecretClient with DefaultAzureCredential
  Wrap any Azure SDK failure in a SecretsLoadError using ERR_SECRETS_LOAD.format(secret=..., provider="azure_keyvault", error=...).
  Log via LOG_SECRETS_LOAD on success per-secret-name-list, LOG_SECRETS_LOAD_FAILED on failure.

STEP 7 — Add azure-identity and azure-keyvault-secrets to requirements.txt (exact pin — look up
  current latest stable versions on PyPI) and to pyproject.toml [project.dependencies] as a
  matching floor (>=), per SPEC.md §22. If these files don't exist yet, create minimal versions
  now (US-044 will finalize them) — do not skip pinning this dependency.

STEP 8 — Verify (no live Key Vault required — this just proves the class shape and error path):
  python -c "
  import asyncio
  from mhlabs_agents.shared.secrets.base_secrets_provider import BaseSecretsProvider
  from mhlabs_agents.shared.secrets.azure_keyvault_provider import AzureKeyVaultProvider
  assert issubclass(AzureKeyVaultProvider, BaseSecretsProvider)
  provider = AzureKeyVaultProvider('https://fake-vault.vault.azure.net/')
  try:
      provider.get('MONGODB-URI')
      raise SystemExit('expected SecretsCacheError, got none')
  except Exception as e:
      print('Correct cache-miss error:', str(e))
  "

STEP 9 — git add -A
          git commit -m "US-003: shared/secrets/base_secrets_provider.py + AzureKeyVaultProvider per SPEC.md §8"
          git push origin feature/phase1-secrets-provider

ACCEPTANCE CRITERIA:
- BaseSecretsProvider is a proper ABC; AzureKeyVaultProvider is its only concrete implementation
  in this reference build (other providers are Copier-time alternatives, not built here).
- get() before load_all() raises SecretsCacheError(ERR_SECRETS_CACHE), not a bare KeyError.
- load_all() loads concurrently, not sequentially.
- No hardcoded strings outside constants.py.
- requirements.txt and pyproject.toml agree on azure-identity/azure-keyvault-secrets (§22).
- ruff clean.
```
