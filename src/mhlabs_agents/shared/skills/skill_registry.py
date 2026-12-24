import asyncio

import structlog

from mhlabs_agents.shared.constants import ERR_SKILL_NOT_FOUND, LOG_SKILL_LOAD
from mhlabs_agents.shared.models.agent_config_document import SkillFeatureFlag
from mhlabs_agents.shared.skills.base_skill import BaseSkill
from mhlabs_agents.shared.skills.dynamic_skill import DynamicSkill
from mhlabs_agents.shared.skills.skill_doc_loader import SkillDocLoader
from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository

logger = structlog.get_logger(__name__)


class SkillNotFoundError(Exception):
    """Raised when a skill is not found in the registry."""

    pass


class SkillRegistry:
    """Per-agent skill registry that merges DB-driven dynamic skills with static skills and applies feature-flag overrides."""

    def __init__(
        self,
        agent_name: str,
        skill_repository: SkillRepository,
        doc_loader: SkillDocLoader,
        dynamic_skills_enabled: bool = True,
    ) -> None:
        self._dynamic_skills_enabled = dynamic_skills_enabled
        self._agent_name = agent_name
        self._skill_repository = skill_repository
        self._doc_loader = doc_loader
        self._skills: dict[str, BaseSkill] = {}  # skill_name -> BaseSkill
        self._skill_flags: dict[str, SkillFeatureFlag] = {}  # skill_name -> SkillFeatureFlag
        self._static_skills: list[BaseSkill] = []  # for reload()

    async def load(
        self, skill_flags: list[SkillFeatureFlag], static_skills: list[BaseSkill]
    ) -> None:
        """
        Load skills by merging DB-driven dynamic skills with static skills and applying feature-flag overrides.

        Steps:
        1. Fetch DB skills for this agent (enabled_only=True, excluding is_builtin=True).
        2. Wrap each DB skill as DynamicSkill.
        3. Merge with static_skills — on name collision, static wins (with warning log).
        4. Apply skill_flags overrides.
        5. Concurrently pre-warm doc_loader.load() for every dynamic skill's document
           (soft failure — one skill's doc failure does not block the whole load).
        """
        # Step 1: Fetch DB skills for this agent, excluding builtins
        db_skill_docs = []
        if self._dynamic_skills_enabled:
            db_skill_docs = await self._skill_repository.list(
                agent_name=self._agent_name,
                enabled_only=True,
            )
            db_skill_docs = [doc for doc in db_skill_docs if not doc.is_builtin]

        # Step 2: Wrap each as DynamicSkill
        dynamic_skills = [DynamicSkill(doc) for doc in db_skill_docs]

        # Step 3: Merge with static_skills (static wins on collision)
        merged_skills: dict[str, BaseSkill] = {}

        # Add dynamic skills first
        for skill in dynamic_skills:
            merged_skills[skill.name] = skill

        # Add static skills, overwriting dynamic on collision
        for skill in static_skills:
            if skill.name in merged_skills:
                logger.warning(
                    LOG_SKILL_LOAD,
                    event="skill_collision",
                    skill_name=skill.name,
                    agent_name=self._agent_name,
                    message="Static skill overrides dynamic skill",
                )
            merged_skills[skill.name] = skill

        # Step 4: Build skill_flags lookup map
        skill_flags_map = {flag.skill_name: flag for flag in skill_flags}

        # Step 5: Pre-warm doc_loader for dynamic skills (soft failure per skill)
        async def warm_single_doc(skill: BaseSkill) -> None:
            if not isinstance(skill, DynamicSkill):
                return

            try:
                await self._doc_loader.load(skill._doc)
            except Exception as e:
                logger.error(
                    LOG_SKILL_LOAD,
                    event="skill_doc_warm_failed",
                    skill_name=skill.name,
                    agent_name=self._agent_name,
                    error=str(e),
                )

        await asyncio.gather(
            *(warm_single_doc(skill) for skill in merged_skills.values()),
            return_exceptions=True,
        )

        self._skills = merged_skills
        self._skill_flags = skill_flags_map
        self._static_skills = static_skills

    def get_enabled(self) -> list[BaseSkill]:
        """Return all enabled skills, respecting both skill.enabled and SkillFeatureFlag.enabled."""
        result = []
        for skill in self._skills.values():
            flag = self._skill_flags.get(skill.name)

            # If feature flag exists and says disabled, skip
            if flag and not flag.enabled:
                continue

            # Otherwise check the skill's own enabled property
            if not skill.enabled:
                continue

            result.append(skill)

        return result

    def get(self, name: str) -> BaseSkill:
        """Get a skill by name. Raises SkillNotFoundError if not found."""
        if name not in self._skills:
            raise SkillNotFoundError(
                ERR_SKILL_NOT_FOUND.format(name=name, agent=self._agent_name)
            )
        return self._skills[name]

    def get_all(self) -> list[BaseSkill]:
        """Return all skills (enabled and disabled)."""
        return list(self._skills.values())

    async def reload(self, skill_flags: list[SkillFeatureFlag]) -> None:
        """Re-run load() with the same static_skills from the previous load."""
        await self.load(skill_flags, self._static_skills)
