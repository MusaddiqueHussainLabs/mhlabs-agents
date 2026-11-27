from typing import Any

import structlog
from langchain.agents.middleware.types import AgentMiddleware, AgentState, ToolCallRequest
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.runtime import Runtime

from mhlabs_agents.shared.constants import (
    ERR_SKILL_NOT_ENABLED,
    ERR_SKILL_NOT_FOUND,
    LABEL_LOAD_SKILL_DESCRIPTION,
    LABEL_LOAD_SKILL_TOOL,
    LABEL_SKILLS_LOAD_HINT,
    LABEL_SKILLS_SECTION_HEADER,
    LOG_SKILL_LOAD,
)
from mhlabs_agents.shared.skills.skill_doc_loader import (
    SkillDocLoadError,
    SkillDocLoader,
)
from mhlabs_agents.shared.skills.skill_registry import (
    SkillNotFoundError,
    SkillRegistry,
)

logger = structlog.get_logger(__name__)

# Stable id so before_model's addendum is upserted in place (add_messages reducer,
# §11) instead of accumulating a fresh system message every turn.
SKILLS_ADDENDUM_MESSAGE_ID = "skill-middleware-skills-addendum"


class SkillMiddleware(AgentMiddleware):
    """
    Genuine langchain.agents.middleware.AgentMiddleware subclass driving this repo's
    DB-driven, versioned, audited skill system (SPEC.md §11) rather than
    deepagents.SkillsMiddleware's file/state-backed primitives.

    Three hooks, each doing exactly one job:
    - before_model: injects the skills addendum for this turn's model call.
    - wrap_tool_call: intercepts load_skill calls; everything else passes through.
    - after_model: records which skills were actually loaded this round.
    """

    def __init__(
        self,
        registry: SkillRegistry,
        doc_loader: SkillDocLoader,
        state_ref: dict[str, Any],
    ) -> None:
        self._registry = registry
        self._doc_loader = doc_loader
        self._state_ref = state_ref
        # tool_call_id -> skill name, populated by wrap_tool_call, drained by after_model.
        self._loaded_by_tool_call_id: dict[str, str] = {}
        self.tools: list[BaseTool] = [self._build_load_skill_tool()]

    def _build_load_skill_tool(self) -> BaseTool:
        """
        Build the single load_skill tool this middleware registers. Its body never
        actually runs — every call is intercepted and fully handled by wrap_tool_call.
        """

        @tool
        async def load_skill(name: str) -> str:
            """
            Load the full documentation for a named skill.

            Args:
                name: The skill name to load.
            """
            raise NotImplementedError(
                "load_skill is handled by SkillMiddleware.awrap_tool_call, not invoked directly."
            )

        load_skill.description = LABEL_LOAD_SKILL_DESCRIPTION
        return load_skill

    def _build_skills_section(self, skills: list[Any]) -> str:
        """Build the skills-addendum string injected into the model's context each turn."""
        if not skills:
            return f"{LABEL_SKILLS_SECTION_HEADER}\n(No skills available)\n\n{LABEL_SKILLS_LOAD_HINT}"

        bullets = "\n".join(f"- **{skill.name}**: {skill.tool_description}" for skill in skills)
        return f"{LABEL_SKILLS_SECTION_HEADER}\n{bullets}\n\n{LABEL_SKILLS_LOAD_HINT}"

    async def abefore_model(
        self,
        state: AgentState[Any],
        runtime: Runtime[Any],
    ) -> dict[str, Any] | None:
        """
        Build the skills-addendum string from the currently enabled skills and inject
        it as a stable-id message this turn's model call will see (§11).
        """
        enabled_skills = self._registry.get_enabled()
        skills_section = self._build_skills_section(enabled_skills)
        addendum = SystemMessage(content=skills_section, id=SKILLS_ADDENDUM_MESSAGE_ID)
        skill_names = [skill.name for skill in enabled_skills]

        self._state_ref["skills_injected"] = skill_names

        return {
            "messages": [addendum],
            "skills_injected": skill_names,
        }

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Any,
    ) -> ToolMessage:
        """
        Intercept calls to the single load_skill tool this middleware registers.
        Any other tool call is passed straight through to handler(request) unmodified.
        """
        if request.tool_call.get("name") != LABEL_LOAD_SKILL_TOOL:
            return await handler(request)

        tool_call_id = request.tool_call["id"]
        name = request.tool_call.get("args", {}).get("name", "")

        try:
            skill = self._registry.get(name)
        except SkillNotFoundError:
            error_msg = ERR_SKILL_NOT_FOUND.format(name=name, agent=self._registry._agent_name)
            logger.warning(
                LOG_SKILL_LOAD, skill_event="skill_not_found", skill_name=name, error=error_msg
            )
            return ToolMessage(content=error_msg, tool_call_id=tool_call_id, name=LABEL_LOAD_SKILL_TOOL)

        if not skill.enabled:
            error_msg = ERR_SKILL_NOT_ENABLED.format(name=name, agent=self._registry._agent_name)
            logger.warning(
                LOG_SKILL_LOAD, skill_event="skill_not_enabled", skill_name=name, error=error_msg
            )
            return ToolMessage(content=error_msg, tool_call_id=tool_call_id, name=LABEL_LOAD_SKILL_TOOL)

        try:
            from mhlabs_agents.shared.skills.dynamic_skill import DynamicSkill

            if isinstance(skill, DynamicSkill):
                raw_md = await self._doc_loader.load(skill._doc)
            else:
                raw_md = f"# {skill.name}\n\n{skill.tool_description}"

            processed_content = skill.get_content(raw_md)
            self._loaded_by_tool_call_id[tool_call_id] = skill.name

            logger.info(
                LOG_SKILL_LOAD,
                skill_event="skill_loaded",
                skill_name=name,
                agent_name=self._registry._agent_name,
            )

            return ToolMessage(
                content=processed_content, tool_call_id=tool_call_id, name=LABEL_LOAD_SKILL_TOOL
            )

        except SkillDocLoadError as e:
            logger.error(
                LOG_SKILL_LOAD, skill_event="skill_doc_load_failed", skill_name=name, error=str(e)
            )
            return ToolMessage(content=str(e), tool_call_id=tool_call_id, name=LABEL_LOAD_SKILL_TOOL)

    async def aafter_model(
        self,
        state: AgentState[Any],
        runtime: Runtime[Any],
    ) -> dict[str, Any] | None:
        """
        Inspect this round's tool messages for successful load_skill results (recorded
        by wrap_tool_call) and fold the newly loaded skill names into skills_loaded —
        this is the bookkeeping step that makes AgentOutput.skills_loaded (§7) and the
        AUDIT_SKILLS_LOADED audit field accurate without wrap_tool_call needing to know
        how to merge state updates.
        """
        if not self._loaded_by_tool_call_id:
            return None

        existing = list(state.get("skills_loaded", []))
        newly_loaded: list[str] = []

        for message in state.get("messages", []):
            tool_call_id = getattr(message, "tool_call_id", None)
            if not tool_call_id or tool_call_id not in self._loaded_by_tool_call_id:
                continue
            skill_name = self._loaded_by_tool_call_id.pop(tool_call_id)
            if skill_name not in existing and skill_name not in newly_loaded:
                newly_loaded.append(skill_name)

        if not newly_loaded:
            return None

        updated = existing + newly_loaded
        self._state_ref["skills_loaded"] = updated

        return {"skills_loaded": updated}
