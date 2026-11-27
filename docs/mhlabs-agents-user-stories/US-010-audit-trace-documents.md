# US-010 — `shared/models/audit_log_document.py` + `trace_document.py`

```
You are implementing US-010: the dual-purpose audit log document (invocation audit + CRUD audit)
and the trace document, including the SkillCallRecord/LLMCallRecord nested models.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (MongoDB Collections — AuditLogDocument's two write paths explained field-by-field;
       TraceDocument, SkillCallRecord, LLMCallRecord)
  §20 (Observability Zero-Latency Contract — what a TraceEvent/TraceDocument records, PHI guard)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001 — STATUS_*, ENV_*, AUDIT_*, SKILL_ACTION_*)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase2-audit-trace-documents

STEP 4 — Create src/mhlabs_agents/shared/models/audit_log_document.py:
  AuditLogDocument(Document) with BOTH field groups from §6, clearly comment-separated:
  Path (a) invocation-audit fields (invocation_id, trace_id, thread_id, agent_name, request_type,
  skill_names_called, tool_calls_made, messages_count, status, error_type, error_message,
  duration_ms, agent_version, package_version, llm_model, environment) and
  Path (b) CRUD-audit fields (actor, action, resource_type, resource_id, before, after), plus
  metadata and created_at, plus the six IndexModel entries from §6 (action, resource_type+
  resource_id compound, created_at DESC, trace_id, thread_id, invocation_id).

STEP 5 — Create src/mhlabs_agents/shared/models/trace_document.py:
  SkillCallRecord(BaseModel): skill_name, tool_name, input_tokens, output_tokens, duration_ms,
  status=STATUS_SUCCESS, error, doc_version.
  LLMCallRecord(BaseModel): model, prompt_tokens, completion_tokens, total_tokens, duration_ms,
  finish_reason, langfuse_generation_id.
  TraceDocument(Document): trace_id (indexed), thread_id (indexed), agent_name, event_type,
  status, error, total_tokens, duration_ms, graph_steps, skill_call_records: list[SkillCallRecord],
  llm_call_records: list[LLMCallRecord], metadata, started_at, completed_at, and the four
  IndexModel entries from §6 (trace_id UNIQUE, thread_id, started_at DESC, agent_name+status compound).

STEP 6 — Verify:
  python -c "
  from datetime import datetime, timezone
  from mhlabs_agents.shared.models.audit_log_document import AuditLogDocument
  from mhlabs_agents.shared.models.trace_document import TraceDocument, SkillCallRecord, LLMCallRecord
  invocation_audit = AuditLogDocument(agent_name='example_research', status='success', duration_ms=120)
  assert invocation_audit.resource_type is None
  crud_audit = AuditLogDocument(actor='system', action='skill.create', resource_type='skill', resource_id='abc')
  assert crud_audit.agent_name is None
  trace = TraceDocument(
      trace_id='t1', thread_id='th1', agent_name='example_research', event_type='invoke',
      status='success', started_at=datetime.now(timezone.utc),
      skill_call_records=[SkillCallRecord(skill_name='web_search', tool_name='web_search')],
      llm_call_records=[LLMCallRecord(model='azure_openai:gpt-4o', total_tokens=42)],
  )
  print('audit_log_document + trace_document OK')
  "

STEP 7 — git add -A
          git commit -m "US-010: shared/models/audit_log_document.py + trace_document.py per SPEC.md §6, §20"
          git push origin feature/phase2-audit-trace-documents

ACCEPTANCE CRITERIA:
- AuditLogDocument's two field groups are both present, both fully optional (a document written
  by an invocation leaves CRUD fields null and vice versa — do not make any field required across
  both paths).
- TraceDocument.trace_id has a UNIQUE index (not just indexed) per §6.
- SkillCallRecord/LLMCallRecord are plain BaseModels nested inside TraceDocument, not separate
  Documents/collections.
- No hardcoded strings outside constants.py (status defaults must reference STATUS_SUCCESS, etc.).
- ruff clean.
```
