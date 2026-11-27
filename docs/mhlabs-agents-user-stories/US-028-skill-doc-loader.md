# US-028 — `shared/skills/skill_doc_loader.py`

```
You are implementing US-028: SkillDocLoader, fetching the full SKILL.md content for a skill
across all three doc_source backends, with retry and frontmatter validation.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §11 (SKILL.md Architecture — the ENTIRE subsection: principle, canonical map, frontmatter
       schema, and the SkillDocLoader three-backend table with retry column)
  §5  (SKILL_DOC_SOURCE_*, ERR_SKILL_DOC_LOAD_FAILED, ERR_SKILL_DOC_VALIDATION,
       LOG_SKILL_DOC_CACHE_HIT/MISS)
  §12 (invalidate_doc_cache() — the method this loader must expose for SkillRepository to call)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/models/skill_document.py                (US-008)
  src/mhlabs_agents/shared/storage/base_blob_storage_provider.py  (US-018)
  src/mhlabs_agents/shared/constants.py                            (US-001)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase6-skill-doc-loader

STEP 4 — Create src/mhlabs_agents/shared/skills/skill_doc_loader.py:
  class SkillDocLoader:
      def __init__(self, blob_storage_provider: BaseBlobStorageProvider, http_timeout_seconds: float = 10.0) -> None: ...

      async def load(self, doc: SkillDocument) -> str:
          """
          Dispatch on doc.doc_source:
          - SKILL_DOC_SOURCE_OBJECT_STORAGE -> blob_storage_provider.download(doc.doc_container, doc.doc_blob_path),
            retried 3x exponential backoff via tenacity on transient errors only (not on a clean
            404/not-found — that fails immediately).
          - SKILL_DOC_SOURCE_URL -> httpx.AsyncClient.get(doc.doc_url), retried 3x exponential
            backoff on network errors/5xx only.
          - SKILL_DOC_SOURCE_LOCAL_PATH -> Path(doc.local_doc_path).read_text(), NO retry — a
            missing local file is an immediate, hard SkillDocLoadError.
          Cache successful loads for doc.doc_cache_ttl_seconds; log LOG_SKILL_DOC_CACHE_HIT or
          LOG_SKILL_DOC_CACHE_MISS accordingly. After fetching, parse the YAML frontmatter and
          validate name/agent_name match doc.name/doc.agent_name — raise
          SkillDocValidationError(ERR_SKILL_DOC_VALIDATION...) on mismatch, per §11's frontmatter
          schema. Raise SkillDocLoadError(ERR_SKILL_DOC_LOAD_FAILED.format(name=doc.name,
          source=doc.doc_source, error=...)) after retries are exhausted.
          """

      def invalidate(self, skill_id: str) -> None:
          """Evicts this skill's cached content immediately — called by
          SkillRepository.invalidate_doc_cache() (US-015)."""

STEP 5 — Add pyyaml to requirements.txt (exact pin) and pyproject.toml (floor), §22, for
  frontmatter parsing (httpx/tenacity should already be present from earlier stories — verify,
  don't duplicate).

STEP 6 — Verify (local_path backend, which needs no network/storage mocking):
  python -c "
  import asyncio, tempfile, os
  from mhlabs_agents.shared.models.skill_document import SkillDocument
  from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader

  with tempfile.TemporaryDirectory() as tmp:
      path = os.path.join(tmp, 'SKILL.md')
      with open(path, 'w') as f:
          f.write('---\\nname: demo\\nagent_name: example_research\\nversion: 1\\nmcp_servers: []\\noutput_format: text\\n---\\n# Demo skill docs')
      doc = SkillDocument(name='demo', display_name='Demo', agent_name='example_research',
                            tool_description='d', doc_source='local_path', local_doc_path=path)
      loader = SkillDocLoader(blob_storage_provider=None)
      content = asyncio.run(loader.load(doc))
      assert 'Demo skill docs' in content
      print('skill_doc_loader.py OK — local_path backend + frontmatter validation pass')

      bad_doc = SkillDocument(name='mismatched', display_name='M', agent_name='example_research',
                                tool_description='d', doc_source='local_path', local_doc_path=path)
      try:
          asyncio.run(loader.load(bad_doc))
          raise SystemExit('expected SkillDocValidationError for name mismatch, got none')
      except Exception as e:
          print('Correct frontmatter-mismatch rejection:', type(e).__name__)
  "

STEP 7 — git add -A
          git commit -m "US-028: shared/skills/skill_doc_loader.py per SPEC.md §11, §12"
          git push origin feature/phase6-skill-doc-loader

ACCEPTANCE CRITERIA:
- All three doc_source backends are implemented and dispatch on the SKILL_DOC_SOURCE_* constants.
- local_path backend never retries (a missing local file fails immediately, per §11).
- Frontmatter name/agent_name mismatch raises SkillDocValidationError before the caller ever
  sees the loaded content — untrusted content is never returned silently.
- invalidate(skill_id) exists and is what SkillRepository.invalidate_doc_cache() (US-015) calls.
- requirements.txt/pyproject.toml agree on pyyaml (and httpx/tenacity if newly added here).
- No hardcoded strings outside constants.py.
- ruff clean.
```
