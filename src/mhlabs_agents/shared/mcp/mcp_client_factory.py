from typing import Any

import structlog
from langchain_core.tools import BaseTool
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from mhlabs_agents.shared.constants import ERR_MCP_CLIENT_INIT, LOG_MCP_CLIENT_INIT, LOG_MCP_CLIENT_INIT_FAILED
from mhlabs_agents.shared.mcp.mcp_registry import MCPServerRegistry

logger = structlog.get_logger(__name__)


class MCPClientInitError(Exception):
    pass


class MCPClientFactory:
    def __init__(self, registry: MCPServerRegistry, connection_retries: int = 3) -> None:
        self._registry = registry
        self._connection_retries = connection_retries

    async def create_for_agent(self, agent_name: str) -> tuple[Any | None, list[BaseTool]]:
        """
        Returns (None, []) if no MCP servers are registered. Otherwise connects to ALL registered
        servers through langchain-mcp-adapters' MultiServerMCPClient (3x exponential backoff) and
        returns (client, tools); final failure raises MCPClientInitError at build() time.
        """
        servers = self._registry.list_all()
        if not servers:
            logger.info(LOG_MCP_CLIENT_INIT, agent=agent_name, registered_servers=0, status="no_servers_registered")
            return (None, [])
        try:
            from langchain_mcp_adapters.client import MultiServerMCPClient

            client = MultiServerMCPClient(servers)
            tools: list[BaseTool] = []
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(self._connection_retries),
                wait=wait_exponential(multiplier=1, min=1, max=10),
                retry=retry_if_exception_type(Exception),
                reraise=True,
            ):
                with attempt:
                    tools = await client.get_tools()
            logger.info(LOG_MCP_CLIENT_INIT, agent=agent_name, registered_servers=len(servers), status="connected")
            return (client, tools)
        except Exception as e:
            logger.warning(LOG_MCP_CLIENT_INIT_FAILED, agent=agent_name, error=str(e), registered_servers=len(servers))
            raise MCPClientInitError(ERR_MCP_CLIENT_INIT.format(agent=agent_name, error=str(e))) from e
