from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict
import structlog

from mhlabs_agents.shared import constants

logger = structlog.get_logger(__name__)


class ToolRegistration(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    tool_type: str
    tool: BaseTool
    description: str
    source: str | None = None
    agent_scope: list[str] = []
    workflow_scope: list[str] = []
    enabled: bool = True
    tags: list[str] = []


class SharedToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolRegistration] = {}

    def is_registered(self, name: str) -> bool:
        return name in self._tools

    def register(self, registration: ToolRegistration) -> None:
        if registration.name in self._tools:
            raise ValueError(
                constants.ERR_TOOL_DUPLICATE.format(name=registration.name)
            )
        self._tools[registration.name] = registration
        logger.info(
            constants.LOG_TOOL_REGISTERED,
            tool_name=registration.name,
            tool_type=registration.tool_type,
            source=registration.source,
        )

    def register_many(self, registrations: list[ToolRegistration]) -> None:
        for registration in registrations:
            self.register(registration)

    def get(self, name: str) -> BaseTool:
        if name not in self._tools:
            raise ValueError(constants.ERR_TOOL_NOT_FOUND.format(name=name))
        registration = self._tools[name]
        if not registration.enabled:
            raise ValueError(constants.ERR_TOOL_NOT_FOUND.format(name=name))
        return registration.tool

    def get_all(self) -> list[BaseTool]:
        return [
            reg.tool for reg in self._tools.values() if reg.enabled
        ]

    def get_by_type(self, tool_type: str) -> list[BaseTool]:
        return [
            reg.tool
            for reg in self._tools.values()
            if reg.tool_type == tool_type and reg.enabled
        ]

    def get_for_agent(self, agent_name: str) -> list[BaseTool]:
        return [
            reg.tool
            for reg in self._tools.values()
            if (not reg.agent_scope or agent_name in reg.agent_scope)
            and reg.enabled
        ]

    def get_for_workflow(self, workflow_name: str) -> list[BaseTool]:
        return [
            reg.tool
            for reg in self._tools.values()
            if (not reg.workflow_scope or workflow_name in reg.workflow_scope)
            and reg.enabled
        ]

    def get_by_tags(self, tags: list[str]) -> list[BaseTool]:
        return [
            reg.tool
            for reg in self._tools.values()
            if any(tag in reg.tags for tag in tags) and reg.enabled
        ]

    def get_mcp_tools(self) -> list[BaseTool]:
        return self.get_by_type(constants.TOOL_TYPE_MCP)

    def get_langchain_tools(self) -> list[BaseTool]:
        return self.get_by_type(constants.TOOL_TYPE_LANGCHAIN)

    def get_workflow_tools(self) -> list[BaseTool]:
        return self.get_by_type(constants.TOOL_TYPE_WORKFLOW)

    def get_skill_tools(self) -> list[BaseTool]:
        return self.get_by_type(constants.TOOL_TYPE_SKILL)

    def enable(self, name: str) -> None:
        if name not in self._tools:
            raise ValueError(constants.ERR_TOOL_NOT_FOUND.format(name=name))
        self._tools[name].enabled = True

    def disable(self, name: str) -> None:
        if name not in self._tools:
            raise ValueError(constants.ERR_TOOL_NOT_FOUND.format(name=name))
        self._tools[name].enabled = False

    def list_all(self) -> list[ToolRegistration]:
        return list(self._tools.values())
