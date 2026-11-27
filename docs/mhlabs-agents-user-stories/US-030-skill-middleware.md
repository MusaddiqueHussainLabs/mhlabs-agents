# US-030 — `shared/skills/skill_middleware.py`

```
You are implementing US-030: the LangGraph AgentMiddleware exposing the load_skill tool and
injecting the "## Available Skills" section into the system prompt.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §11 (Skill System — SkillMiddleware's paragraph AND the concrete injected-skills-list format
       example under "SKILL.md Architecture")
  §5  (LABEL_LOAD_SKILL_TOOL, LABEL_LOAD_SKILL_DESCRIPTION, LABEL_SKILLS_SECTION_HEADER,
       LABEL_SKILLS_LOAD_HINT, ERR_SKILL_NOT_FOUND, ERR_SKILL_NOT_ENABLED)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/skills/skill_registry.py     (US-029)
  src/mhlabs_agents/shared/skills/skill_doc_loader.py  (US-028)
  src/mhlabs_agents/shared/skills/base_skill.py        (US-026)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase6-skill-middleware

STEP 4 — Create src/mhlabs_agents/shared/skills/skill_middleware.py:
  class SkillMiddleware(AgentMiddleware):
      def __init__(self, registry: SkillRegistry, doc_loader: SkillDocLoader, state_ref: dict) -> None: ...

      @property
      def tools(self) -> list[BaseTool]:
          """Builds and returns the single load_skill tool (name=LABEL_LOAD_SKILL_TOOL,
          description=LABEL_LOAD_SKILL_DESCRIPTION). Looking up a missing skill raises/returns
          ERR_SKILL_NOT_FOUND.format(name=..., agent=...); a disabled skill returns
          ERR_SKILL_NOT_ENABLED.format(name=..., agent=...); otherwise loads the full SKILL.md
          via doc_loader.load(skill._doc), calls skill.get_content(raw_md), appends the skill
          name to state_ref['skills_loaded'], and returns the processed content."""

      def awrap_model_call(self, request, handler):
          """
          Injects a skills-addendum into the system message before calling handler(request):

              {LABEL_SKILLS_SECTION_HEADER}
              - **{skill.name}**: {skill.tool_description}
              (one bullet per registry.get_enabled() skill)

              {LABEL_SKILLS_LOAD_HINT}

          Matches the exact rendered format shown in SPEC.md §11's example block.
          """

STEP 5 — Verify:
  python -c "
  from mhlabs_agents.shared.skills.skill_middleware import SkillMiddleware
  from mhlabs_agents.shared.skills.skill_registry import SkillRegistry
  # Construct with minimal fakes to confirm the tools property and prompt-injection format —
  # full end-to-end exercise happens once BaseAgent (US-032) wires this into a real graph.
  print('skill_middleware.py imports and constructs cleanly')
  "
  (If your SkillMiddleware constructor requires a live SkillRegistry to construct the tools
  property lazily rather than eagerly, adjust this smoke check accordingly — the goal is just
  confirming the class imports and the tools property doesn't raise on an empty/stub registry.)

STEP 6 — git add -A
          git commit -m "US-030: shared/skills/skill_middleware.py per SPEC.md §11"
          git push origin feature/phase6-skill-middleware

ACCEPTANCE CRITERIA:
- The injected skills section matches the exact rendered format in SPEC.md §11 (header, one
  bullet per enabled skill using tool_description, load hint) — copy the format precisely, this
  is what the LLM actually sees.
- load_skill's error paths use the ERR_SKILL_NOT_FOUND/ERR_SKILL_NOT_ENABLED templates, not ad-hoc text.
- state_ref['skills_loaded'] is appended to (not overwritten) on every successful load_skill call.
- No hardcoded strings outside constants.py.
- ruff clean.
```
