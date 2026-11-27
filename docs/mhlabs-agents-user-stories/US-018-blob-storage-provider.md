# US-018 — `shared/storage/base_blob_storage_provider.py` + Azure Blob provider

```
You are implementing US-018: the object storage abstraction SkillDocLoader (US-028) will use to
fetch SKILL.md content.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §8  (BaseBlobStorageProvider contract + per-provider table)
  §11 (SkillDocLoader — object_storage backend usage)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py     (US-001 — OBJECT_STORAGE_*)
  src/mhlabs_agents/shared/config/settings.py (US-002 — AZURE_BLOB_* fields)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase4-blob-storage-provider

STEP 4 — Create src/mhlabs_agents/shared/storage/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/storage/base_blob_storage_provider.py:
  class BaseBlobStorageProvider(ABC):
      async def upload(self, container: str, path: str, content: bytes) -> None: ...
      async def download(self, container: str, path: str) -> bytes: ...
      def get_url(self, container: str, path: str) -> str: ...

STEP 6 — Create src/mhlabs_agents/shared/storage/azure_blob_provider.py:
  class AzureBlobProvider(BaseBlobStorageProvider):
      def __init__(self, account_url: str, connection_string: str = "", use_managed_identity: bool = False) -> None: ...
          # use DefaultAzureCredential when use_managed_identity, else connection_string.
  Wrap SDK failures appropriately (reuse or add an error template in constants.py if none fits —
  if you add one, add it to shared/constants.py first, per CLAUDE.md rule 3).

STEP 7 — Add azure-storage-blob to requirements.txt (exact pin) and pyproject.toml (floor), §22.

STEP 8 — Verify (no live Azure Storage account required — this proves the class shape only):
  python -c "
  from mhlabs_agents.shared.storage.base_blob_storage_provider import BaseBlobStorageProvider
  from mhlabs_agents.shared.storage.azure_blob_provider import AzureBlobProvider
  assert issubclass(AzureBlobProvider, BaseBlobStorageProvider)
  provider = AzureBlobProvider(account_url='https://fakeaccount.blob.core.windows.net/')
  url = provider.get_url('skill-docs', 'example_research/web_search/SKILL.md')
  assert 'skill-docs' in url
  print('blob storage provider OK —', url)
  "

STEP 9 — git add -A
          git commit -m "US-018: shared/storage/base_blob_storage_provider.py + AzureBlobProvider per SPEC.md §8"
          git push origin feature/phase4-blob-storage-provider

ACCEPTANCE CRITERIA:
- BaseBlobStorageProvider is a proper ABC; AzureBlobProvider is the only concrete implementation
  built in this reference run (other providers are Copier-time alternatives).
- get_url() works without any network call (pure string construction).
- No hardcoded strings outside constants.py.
- requirements.txt/pyproject.toml agree on azure-storage-blob.
- ruff clean.
```
