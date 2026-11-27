# US-029 — `shared/skills/skill_registry.py`

```
You are implementing US-029: the per-agent registry that merges DB-driven dynamic skills with
code-defined static skills and applies feature-flag overrides.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §11 (Skill System — SkillRegistry's ENTIRE paragraph: load()/get_enabled()/get()/get_all()/reload())
  §6  (SkillFeatureFlag fields)
  §10 (BaseAgent.build() step 5 — "registry.load(skill_flags, static_skills)")
Read CLAUDE.md completely.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/skills/base_skill.py                    (US-026)
  src/mhlabs_agents/shared/skills/dynamic_skill.py                (US-027)
  src/mhlabs_agents/shared/skills/skill_doc_loader.py             (US-028)
  src/mhlabs_agents/shared/db/repositories/skill_repository.py   (US-015)
  src/mhlabs_agents/shared/models/agent_config_document.py       (US-007 — SkillFeatureFlag)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase6-skill-registry

STEP 4 — Create src/mhlabs_agents/shared/skills/skill_registry.py:
  class SkillRegistry:
      def __init__(self, agent_name: str, skill_repository: SkillRepository, doc_loader: SkillDocLoader) -> None: ...

      async def load(self, skill_flags: list[SkillFeatureFlag], static_skills: list[BaseSkill]) -> None:
          """
          1. Fetch DB skills for self.agent_name via skill_repository.list(agent_name=...,
             enabled_only=True), EXCLUDING is_builtin=True documents (builtins ship as static
             skills in code, not as DB rows an agent re-discovers at runtime — avoids double
             registration).
          2. Wrap each as DynamicSkill.
          3. Merge with static_skills — ON NAME COLLISION, STATIC WINS (this is a hard rule, not
             a toss-up — log a warning when a collision is detected, and note in a code comment
             why static intentionally wins).
          4. Apply skill_flags overrides (enabled/timeout/max_retries/requires_confirmation) on
             top of the merged set.
          5. Concurrently (asyncio.gather) pre-warm doc_loader.load() for every DYNAMIC skill's
             document — this is a warm-cache optimization, not required for correctness, so a
             single skill's pre-warm failure must be caught and logged, not allowed to fail the
             whole load() call (a broken doc shouldn't block the agent from building with its
             other skills — see SPEC.md §28's per-skill soft-dependency rule).
          """

      def get_enabled(self) -> list[BaseSkill]: ...
      def get(self, name: str) -> BaseSkill: ...   # raises SkillNotFoundError(ERR_SKILL_NOT_FOUND)
      def get_all(self) -> list[BaseSkill]: ...
      async def reload(self, skill_flags: list[SkillFeatureFlag]) -> None:
          """Re-runs load() with the same static_skills captured from the last load() call."""

STEP 5 — Verify:
  python -c "
  import asyncio
  from mhlabs_agents.shared.skills.skill_registry import SkillRegistry
  from mhlabs_agents.shared.skills.base_skill import BaseSkill
  from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository
  from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
  from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader
  from mhlabs_agents.shared.config.settings import Settings
  from mhlabs_agents.shared.db.beanie_init import init_beanie_db
  from langchain_core.tools import tool as lc_tool
  import os
  os.environ.setdefault('MONGODB_URI', 'mongodb://localhost:27017')
  os.environ.setdefault('MONGODB_DB_NAME', 'mhlabs_agents_dev')
  os.environ['ENVIRONMENT'] = 'development'
  os.environ.setdefault('AZURE_KEY_VAULT_URL', '')

  class StaticStub(BaseSkill):
      @property
      def name(self): return 'web_search'
      @property
      def agent_name(self): return 'example_research'
      @property
      def tool_description(self): return 'Static web search stub.'
      def get_tool(self):
          @lc_tool
          def web_search(q: str) -> str:
              '''Search.'''
              return 'stub result'
          return web_search

  async def run():
      await init_beanie_db(Settings())
      registry = SkillRegistry('example_research', SkillRepository(AuditRepository()), SkillDocLoader(None))
      await registry.load(skill_flags=[], static_skills=[StaticStub()])
      enabled = registry.get_enabled()
      assert any(s.name == 'web_search' for s in enabled)
      print('skill_registry.py OK — static skill present:', [s.name for s in enabled])
  asyncio.run(run())
  "

STEP 6 — git add -A
          git commit -m "US-029: shared/skills/skill_registry.py per SPEC.md §11"
          git push origin feature/phase6-skill-registry

ACCEPTANCE CRITERIA:
- Static skills win on name collision with DB-driven dynamic skills — verified, not assumed.
- Builtin SkillDocuments (is_builtin=True) are excluded from the DB fetch — they only ever exist
  in code as static skills for this reference build's example domain.
- A single dynamic skill's doc pre-warm failure during load() does not raise out of load() itself.
- No hardcoded strings outside constants.py.
- ruff clean.
```
