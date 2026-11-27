# US-009 — `shared/models/workflow_document.py`

```
You are implementing US-009: the registered-workflow metadata document, including the nested
WorkflowNodeConfig model.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §6  (MongoDB Collections — WorkflowDocument + WorkflowNodeConfig, full field list + indexes)
  §13 (WorkflowState/BaseWorkflow — node_order, can_run_parallel, conditional_edges usage)
  §16 (Example Workflow Spec — the concrete node_order this document will hold once seeded)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001 — WORKFLOW_MODE_*)
  src/mhlabs_agents/shared/models/agent_config_document.py  (US-007 — LLMConfig, reused
                                                                       as WorkflowDocument.llm_override)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase2-workflow-document

STEP 4 — Create src/mhlabs_agents/shared/models/workflow_document.py:
  WorkflowNodeConfig(BaseModel): node_name, agent_name, enabled=True, timeout_seconds=60,
  retry_on_failure=False, max_retries=1.
  WorkflowDocument(Document): workflow_name (unique indexed), display_name, description,
  enabled=True, is_builtin=False, agent_names, nodes: list[WorkflowNodeConfig], node_order,
  conditional_edges: list[dict], can_run_parallel=False, default_mode=WORKFLOW_MODE_SEQUENTIAL,
  llm_override: LLMConfig | None, tool_name, tags, version, created_at, updated_at, and the three
  IndexModel entries from §6 (workflow_name unique, enabled, is_builtin).

STEP 5 — Verify:
  python -c "
  from mhlabs_agents.shared.models.workflow_document import WorkflowDocument, WorkflowNodeConfig
  wf = WorkflowDocument(
      workflow_name='example_workflow', display_name='Example Workflow', description='d',
      agent_names=['example_research', 'example_writer'],
      nodes=[
          WorkflowNodeConfig(node_name='example_research_node', agent_name='example_research'),
          WorkflowNodeConfig(node_name='example_writer_node', agent_name='example_writer'),
      ],
      node_order=['example_research_node', 'example_writer_node', 'aggregator_node'],
  )
  assert wf.default_mode == 'sequential'
  assert wf.can_run_parallel is False
  print('workflow_document.py OK —', wf.node_order)
  "

STEP 6 — git add -A
          git commit -m "US-009: shared/models/workflow_document.py per SPEC.md §6, §13"
          git push origin feature/phase2-workflow-document

ACCEPTANCE CRITERIA:
- WorkflowNodeConfig is a nested BaseModel (not a Document) inside WorkflowDocument.nodes.
- is_builtin mirrors SkillDocument's rule (builtins can only be disabled, never deleted) —
  add a one-line comment saying so, since the enforcement itself lives in workflow_repository.py
  (US-016), not here.
- default_mode uses WORKFLOW_MODE_SEQUENTIAL constant, not a literal "sequential" string.
- No hardcoded strings outside constants.py.
- ruff clean.
```
