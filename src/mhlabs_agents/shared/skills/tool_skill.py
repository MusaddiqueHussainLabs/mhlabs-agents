from langchain_core.tools import BaseTool

from mhlabs_agents.shared.skills.base_skill import BaseSkill


class ToolSkill(BaseSkill):
    """Wraps one plain LangChain tool (e.g. a function decorated with @tool) as a static skill."""

    def __init__(self, tool: BaseTool, agent_name: str) -> None:
        self._tool = tool
        self._agent_name = agent_name

    @property
    def name(self) -> str:
        return self._tool.name

    @property
    def agent_name(self) -> str:
        return self._agent_name

    @property
    def tool_description(self) -> str:
        return self._tool.description

    def get_tool(self) -> BaseTool:
        return self._tool
