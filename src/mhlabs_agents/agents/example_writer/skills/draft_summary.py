from langchain_core.tools import tool

from mhlabs_agents.shared.constants import AGENT_EXAMPLE_WRITER, SKILL_DRAFT_SUMMARY
from mhlabs_agents.shared.skills.base_skill import BaseSkill


class DraftSummarySkill(BaseSkill):
    """
    Example draft summary skill — STUB implementation.
    Replace with a real drafting/summarization implementation.
    Echoes its input back prefixed with 'DRAFT: ' so the pipeline is fully exercisable
    without a second real capability being built.
    """

    @property
    def name(self) -> str:
        return SKILL_DRAFT_SUMMARY

    @property
    def agent_name(self) -> str:
        return AGENT_EXAMPLE_WRITER

    @property
    def tool_description(self) -> str:
        return "Draft a written summary from a set of research findings."

    def get_tool(self):
        @tool
        def draft_summary(content: str) -> str:
            """
            STUB — replace with a real drafting/summarization implementation.
            Echoes its input back prefixed with 'DRAFT: '.
            """
            return f"DRAFT: {content}"

        return draft_summary
