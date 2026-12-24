from langchain_core.tools import BaseTool

from mhlabs_agents.shared.agents.base_agent import BaseAgent
from mhlabs_agents.shared.constants import AGENT_EXAMPLE_RESEARCH
from mhlabs_agents.shared.models.pydantic_io import ExampleResearchResult
from mhlabs_agents.agents.example_research.skills.web_search import WebSearchSkill

# DEFAULT — overridden by AgentConfigDocument.prompt once seeded (SeederService, US-017)
DEFAULT_SYSTEM_PROMPT = (
    "You are a research agent. Given a request, use your available skills to gather findings "
    "and sources, then produce a concise summary."
)


class ExampleResearchAgent(BaseAgent):
    """First concrete BaseAgent subclass proving the entire shared/ layer works end-to-end."""

    @property
    def agent_name(self) -> str:
        return AGENT_EXAMPLE_RESEARCH

    def _result_model(self):
        return ExampleResearchResult

    def _build_static_skills(self, mcp_tools: list[BaseTool]) -> list:
        return [WebSearchSkill()]
