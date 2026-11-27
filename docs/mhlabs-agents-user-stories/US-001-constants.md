# US-001 — `shared/constants.py`

```
You are implementing US-001: create the constants module every other module in this
repo depends on. This is the first story in the backlog — shared/ does not exist yet.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §5  (Constants File — the full required contents)
  §1  (Goals & Principles — constants-first rule)
Read CLAUDE.md completely, in particular rule 3 (Constants first).

STEP 2 — Read these existing files before making any change:
  None — this is the first story. Confirm the repo root has SPEC.md and CLAUDE.md and nothing
  under src/ yet.

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase1-constants

STEP 4 — Create src/mhlabs_agents/shared/__init__.py (empty file, just makes shared/ a package).

STEP 5 — Create src/mhlabs_agents/shared/constants.py with EXACTLY the content specified
in SPEC.md §5 — every constant listed there, grouped under the same section comments
(Invocation status, Stream event types, LangGraph streaming config, LLM providers, Secrets
providers, Object storage providers, SKILL.md document source backends, Memory/checkpointer
backends, Environments, Tool types, Skill constants, Skill CRUD audit actions, Dynamic skill
sandbox limits, Workflow/routing constants, Activity schema, Example domain, Prompt fragment
keys, Audit log field keys, Error message templates, Log event names, UI/prompt labels).
Do not omit any constant in §5. Do not invent constants not listed there — if you believe one
is missing, stop and ask rather than adding it silently.

STEP 6 — Verify (no tests/ directory exists in this repo, and main.py doesn't exist yet either —
use a plain import smoke check):
  python -c "
  from mhlabs_agents.shared import constants as c
  assert c.STATUS_SUCCESS == 'success'
  assert c.LLM_PROVIDER_LITELLM_ROUTER == 'litellm_router'
  assert c.SKILL_TOOL_CODE_MAX_LENGTH == 4000
  assert 'os' in c.SKILL_TOOL_CODE_BLOCKED_IMPORTS
  assert c.ROUTING_STRATEGY_FORCED == 'forced'
  assert c.PROMPT_KEY_ROUTING == 'routing_instructions'
  assert c.AUDIT_TRACE_ID == 'trace_id'
  assert c.LABEL_WORKFLOW_TOOL_PREFIX == 'run_workflow_'
  print('constants.py OK —', len([n for n in dir(c) if n.isupper()]), 'constants defined')
  "

STEP 7 — git add -A
          git commit -m "US-001: shared/constants.py per SPEC.md §5"
          git push origin feature/phase1-constants

ACCEPTANCE CRITERIA:
- shared/constants.py contains every constant listed in SPEC.md §5, nothing more, nothing less.
- No other file in the repo defines a string literal that should instead be a constant reference
  here (this is the very first file, so this mostly means: don't leave placeholder strings in
  this file itself).
- File has no imports beyond stdlib `frozenset` usage (no external dependencies).
- ruff clean.
```
