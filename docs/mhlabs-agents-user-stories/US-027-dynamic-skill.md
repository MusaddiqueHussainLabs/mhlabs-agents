# US-027 — `shared/skills/dynamic_skill.py`

```
You are implementing US-027: the RestrictedPython-sandboxed skill that wraps a SkillDocument —
this is the security-critical file in the whole repo, read the sandbox rules twice.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §11 (Skill System — DynamicSkill's ENTIRE paragraph: safe_globals allowlist, RestrictedPython
       guards, the `run` function requirement, SkillCompileError/SkillSecurityError)
  §12 (Dynamic Skills CRUD API — the SKILL_TOOL_CODE_BLOCKED_IMPORTS/_CALLS pre-filter that runs
       BEFORE this file's compile step, in SkillRepository — both layers matter, don't assume one
       makes the other redundant)
  §5  (ERR_SKILL_COMPILE, ERR_SKILL_SECURITY)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/skills/base_skill.py       (US-026)
  src/mhlabs_agents/shared/models/skill_document.py   (US-008)
  src/mhlabs_agents/shared/constants.py                (US-001)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase6-dynamic-skill

STEP 4 — Create src/mhlabs_agents/shared/skills/dynamic_skill.py:
  class DynamicSkill(BaseSkill):
      def __init__(self, doc: SkillDocument) -> None: ...
      # name/agent_name/tool_description/enabled proxy to self._doc's fields.
      def get_tool(self) -> BaseTool:
          """
          Caches the compiled tool on first call. If self._doc.tool_code is None, builds a no-op
          tool whose description directs the model to call load_skill (LABEL_LOAD_SKILL_TOOL)
          instead. Otherwise:
          1. RestrictedPython.compile_restricted(self._doc.tool_code, filename='<skill:{name}>', mode='exec')
          2. Build safe_globals["__builtins__"] as the EXACT allowlist from §11: print, len, str,
             int, float, bool, list, dict, tuple, set, range, sum, min, max, abs, round, sorted,
             reversed, enumerate, zip, map, filter, any, all — nothing else. No __import__, no
             open, no exec.
          3. Add RestrictedPython's own _getattr_/_write_/_getiter_/_iter_unpack_sequence_ guards
             to the namespace.
          4. exec(compiled_code, namespace) then require namespace.get('run') to exist, else raise
             SkillCompileError(ERR_SKILL_COMPILE.format(name=self.name, error="no run() function defined")).
          5. Wrap the resulting `run` callable as a LangChain @tool, catching any runtime exception
             from calling it and re-raising as SkillSecurityError(ERR_SKILL_SECURITY.format(...)).
          Compile-time failures (step 1) also raise SkillCompileError(ERR_SKILL_COMPILE...).
          """

STEP 5 — Add RestrictedPython to requirements.txt (exact pin) and pyproject.toml (floor), §22.

STEP 6 — Verify (three cases: happy path, compile failure, and a runtime sandbox violation):
  python -c "
  from mhlabs_agents.shared.models.skill_document import SkillDocument
  from mhlabs_agents.shared.skills.dynamic_skill import DynamicSkill

  good = SkillDocument(name='echo', display_name='Echo', agent_name='example_research',
                        tool_description='Echoes input.', tool_code='def run(x):\\n    return x')
  tool = DynamicSkill(good).get_tool()
  assert tool.invoke({'x': 'hello'}) == 'hello'
  print('happy path OK')

  broken = SkillDocument(name='broken', display_name='Broken', agent_name='example_research',
                          tool_description='d', tool_code='def run(x)\\n    return x')  # syntax error
  try:
      DynamicSkill(broken).get_tool()
      raise SystemExit('expected SkillCompileError, got none')
  except Exception as e:
      print('Correct compile-failure rejection:', type(e).__name__)

  no_run = SkillDocument(name='norun', display_name='NoRun', agent_name='example_research',
                          tool_description='d', tool_code='x = 1')
  try:
      DynamicSkill(no_run).get_tool()
      raise SystemExit('expected SkillCompileError (missing run), got none')
  except Exception as e:
      print('Correct missing-run rejection:', type(e).__name__)
  "

STEP 7 — git add -A
          git commit -m "US-027: shared/skills/dynamic_skill.py per SPEC.md §11, §12"
          git push origin feature/phase6-dynamic-skill

ACCEPTANCE CRITERIA:
- safe_globals["__builtins__"] contains EXACTLY the allowlisted names from §11 — no __import__,
  open, exec, or eval reachable from inside compiled tool_code, even indirectly.
- A tool_code source missing a top-level `run` function raises SkillCompileError, not a silent
  no-op or an AttributeError leaking out of get_tool().
- tool_code=None produces a working no-op tool directing the model to load_skill
  (LABEL_LOAD_SKILL_TOOL constant), not a crash.
- requirements.txt/pyproject.toml agree on restrictedpython.
- No hardcoded strings outside constants.py.
- ruff clean.
```
