from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel

from mhlabs_agents.shared.agents.base_agent import BaseAgent
from mhlabs_agents.shared.models.pydantic_io import AgentTextResult
from mhlabs_agents.shared.skills.tool_skill import ToolSkill


class GenericAgent(BaseAgent):
    """
    A BaseAgent configured entirely by constructor arguments, so consumers can declare an agent
    with an AgentSpec instead of writing a subclass.
    """

    def __init__(
        self,
        *args: Any,
        agent_name: str,
        result_model: type[BaseModel] | None = None,
        tools: Sequence[BaseTool] = (),
        **kwargs: Any,
    ) -> None:
        self._generic_agent_name = agent_name
        self._generic_result_model = result_model or AgentTextResult
        self._generic_tools = list(tools)
        super().__init__(*args, **kwargs)

    @property
    def agent_name(self) -> str:
        return self._generic_agent_name

    def _result_model(self) -> type[BaseModel]:
        return self._generic_result_model

    def _build_static_skills(self, mcp_tools: list[BaseTool]) -> list:
        return [ToolSkill(tool, self.agent_name) for tool in self._generic_tools]
