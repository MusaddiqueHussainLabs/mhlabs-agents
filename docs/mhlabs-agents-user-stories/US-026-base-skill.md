# US-026 — `shared/skills/base_skill.py`

```
You are implementing US-026: the skill abstraction every static and dynamic skill implements.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §11 (Skill System — BaseSkill's abstract properties/methods)
  §15 (Example Agents — WebSearchSkill/DraftSummarySkill will subclass this in US-037/US-038)
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py   (US-001 — SKILL_TYPE_*)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase6-base-skill

STEP 4 — Create src/mhlabs_agents/shared/skills/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/skills/base_skill.py:
  class BaseSkill(ABC):
      @property
      @abstractmethod
      def name(self) -> str: ...
      @property
      @abstractmethod
      def agent_name(self) -> str: ...
      @property
      @abstractmethod
      def tool_description(self) -> str: ...
      @property
      def enabled(self) -> bool:
          return True
      @abstractmethod
      def get_tool(self) -> BaseTool: ...
      def get_content(self, raw_md: str) -> str:
          """Identity by default — post-processes a loaded SKILL.md before returning it to the
          model. Static skills rarely override this; DynamicSkill (US-027) may, based on
          SkillDocument.output_format."""
          return raw_md

STEP 6 — Verify:
  python -c "
  from mhlabs_agents.shared.skills.base_skill import BaseSkill
  from langchain_core.tools import tool as lc_tool

  class DummySkill(BaseSkill):
      @property
      def name(self): return 'dummy'
      @property
      def agent_name(self): return 'example_research'
      @property
      def tool_description(self): return 'A dummy skill.'
      def get_tool(self):
          @lc_tool
          def dummy() -> str:
              '''Dummy tool.'''
              return 'ok'
          return dummy

  s = DummySkill()
  assert s.enabled is True
  assert s.get_content('raw') == 'raw'
  print('base_skill.py OK')
  "

STEP 7 — git add -A
          git commit -m "US-026: shared/skills/base_skill.py per SPEC.md §11"
          git push origin feature/phase6-base-skill

ACCEPTANCE CRITERIA:
- BaseSkill is a proper ABC — name/agent_name/tool_description/get_tool are all abstract;
  enabled/get_content have concrete defaults per §11.
- No hardcoded strings outside constants.py.
- ruff clean.
```
