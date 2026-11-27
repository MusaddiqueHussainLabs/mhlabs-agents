# US-008 — `shared/models/skill_document.py` + `skill_version_document.py`

```
You are implementing US-008: the skill catalog document and its immutable version-history
document.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (MongoDB Collections — SkillDocument, SkillVersionDocument, full field lists + indexes,
       and the skill_id vs skill_name reconciliation note)
  §11 (SKILL.md Architecture — doc_source/doc_container/doc_blob_path/doc_url/local_doc_path,
       frontmatter schema)
  §12 (Dynamic Skills CRUD API — tool_code security constraints referenced from SkillDocument)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001 — SKILL_TYPE_*, SKILL_DOC_SOURCE_*,
                                                     SKILL_TOOL_CODE_MAX_LENGTH,
                                                     SKILL_TOOL_CODE_BLOCKED_IMPORTS)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase2-skill-documents

STEP 4 — Create src/mhlabs_agents/shared/models/skill_document.py:
  SkillDocument(Document) with the full field list from §6 (name, display_name, agent_name,
  category, tool_description, tool_code, skill_type, is_builtin, enabled, version, doc_source,
  doc_container, doc_blob_path, doc_url, local_doc_path, doc_cache_ttl_seconds, mcp_server_keys,
  has_mcp_tools, output_format, parallel_safe, tags, requires_confirmation, timeout_seconds,
  max_retries, created_by, updated_by, created_at, updated_at) and the five IndexModel entries.
  Add a Pydantic field_validator on tool_code enforcing len(tool_code) <=
  SKILL_TOOL_CODE_MAX_LENGTH at the model level (defense in depth — SkillRepository, built in
  US-015, enforces this too at the CRUD boundary; both layers matter).

STEP 5 — Create src/mhlabs_agents/shared/models/skill_version_document.py:
  SkillVersionDocument(Document) with skill_id, skill_name, version, snapshot, change_summary,
  changed_by, changed_at, and the three IndexModel entries from §6 — index on
  (skill_id, version DESC) unique, plus skill_name and changed_at DESC.

STEP 6 — Verify:
  python -c "
  from mhlabs_agents.shared.models.skill_document import SkillDocument
  from mhlabs_agents.shared.models.skill_version_document import SkillVersionDocument
  s = SkillDocument(name='web_search', display_name='Web Search', agent_name='example_research',
                     tool_description='Search the web.')
  assert s.doc_source == 'object_storage'
  assert s.enabled is True
  v = SkillVersionDocument(skill_id='abc123', skill_name='web_search', version=1, snapshot=s.model_dump())
  print('skill_document + skill_version_document OK')
  try:
      SkillDocument(name='x', display_name='X', agent_name='a', tool_description='d',
                     tool_code='a' * 5000)
      raise SystemExit('expected validation error for oversized tool_code, got none')
  except Exception as e:
      print('Correct oversize rejection:', type(e).__name__)
  "

STEP 7 — git add -A
          git commit -m "US-008: shared/models/skill_document.py + skill_version_document.py per SPEC.md §6, §11, §12"
          git push origin feature/phase2-skill-documents

ACCEPTANCE CRITERIA:
- SkillDocument's field-level validator rejects tool_code longer than SKILL_TOOL_CODE_MAX_LENGTH
  (4000) at model-construction time, independent of SkillRepository (built later).
- SkillVersionDocument indexes skill_id (not skill_name) as the unique-with-version key, per
  §6's reconciliation note.
- doc_source defaults to SKILL_DOC_SOURCE_OBJECT_STORAGE, using the constant, not a literal string.
- No hardcoded strings outside constants.py.
- ruff clean.
```
