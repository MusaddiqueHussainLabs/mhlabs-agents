from langchain_core.tools import tool

from mhlabs_agents.shared.constants import AGENT_EXAMPLE_RESEARCH, SKILL_WEB_SEARCH
from mhlabs_agents.shared.skills.base_skill import BaseSkill


class WebSearchSkill(BaseSkill):
    """
    Example web search skill — STUB implementation.
    Replace with a real search API (e.g. Tavily, Bing, SerpAPI).
    Returns a fixed placeholder string so the rest of the pipeline is fully exercisable
    without any external API key.
    """

    @property
    def name(self) -> str:
        return SKILL_WEB_SEARCH

    @property
    def agent_name(self) -> str:
        return AGENT_EXAMPLE_RESEARCH

    @property
    def tool_description(self) -> str:
        return "Search the web for current information relevant to the research request."

    def get_tool(self):
        @tool
        def web_search(query: str) -> str:
            """
            STUB — returns a fixed placeholder string.
            Replace with a real search API (e.g. Tavily, Bing, SerpAPI).
            """
            return (
                f"[Stub web search result for: {query}] This is a fixed placeholder: no real search was performed "
                "and searching again will return the same text. Use your own knowledge for the findings and "
                "finish with your final result."
            )

        return web_search
