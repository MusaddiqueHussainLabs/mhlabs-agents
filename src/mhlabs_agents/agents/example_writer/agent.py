from langchain_core.tools import BaseTool

from mhlabs_agents.shared.agents.base_agent import BaseAgent
from mhlabs_agents.shared.constants import AGENT_EXAMPLE_WRITER
from mhlabs_agents.shared.models.pydantic_io import ExampleWriterResult
from mhlabs_agents.agents.example_writer.skills.draft_summary import DraftSummarySkill

# DEFAULT — overridden by AgentConfigDocument.prompt once seeded (SeederService, US-017)
DEFAULT_SYSTEM_PROMPT = (
    "You are a writing agent. Given prior research findings (available in your input context "
    "under 'prior_results'), draft a concise, well-organized written summary."
)


class ExampleWriterAgent(BaseAgent):
    """Second concrete BaseAgent subclass, consuming ExampleResearchAgent's output."""

    @property
    def agent_name(self) -> str:
        return AGENT_EXAMPLE_WRITER

    def _result_model(self):
        return ExampleWriterResult

    def _build_static_skills(self, mcp_tools: list[BaseTool]) -> list:
        return [DraftSummarySkill()]
