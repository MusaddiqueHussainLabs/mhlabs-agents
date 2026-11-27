from typing import Any

import structlog
from langchain_core.tools import BaseTool
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from mhlabs_agents.shared.constants import ERR_MCP_CLIENT_INIT, LOG_MCP_CLIENT_INIT, LOG_MCP_CLIENT_INIT_FAILED
from mhlabs_agents.shared.mcp.mcp_tool_adapter import load_mcp_tools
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
        Returns (None, []) if no MCP servers are registered for this agent — the
        soft-dependency default. If server(s) ARE registered for this agent, connect with
        tenacity 3x exponential backoff; a connection failure after retries raises
        MCPClientInitError — loud, at build() time, not silently swallowed.

        The returned session bundle (if not None) must be entered and exited within the
        same task context — typically managed by BaseAgent.build() and BaseAgent.close().
        """
        servers = self._registry.list_all()
        if not servers:
            logger.info(
                LOG_MCP_CLIENT_INIT,
                agent=agent_name,
                registered_servers=0,
                status="no_servers_registered",
            )
            return (None, [])

        try:
            session_bundle = await self._connect_with_retries(agent_name, servers)
            logger.info(
                LOG_MCP_CLIENT_INIT,
                agent=agent_name,
                registered_servers=len(servers),
                status="connected",
            )

            tools = await load_mcp_tools(session_bundle)
            return (session_bundle, tools)
        except Exception as e:
            logger.info(
                LOG_MCP_CLIENT_INIT_FAILED,
                agent=agent_name,
                error=str(e),
                registered_servers=len(servers),
            )
            raise MCPClientInitError(
                ERR_MCP_CLIENT_INIT.format(agent=agent_name, error=str(e))
            ) from e

    async def _connect_with_retries(self, agent_name: str, servers: dict[str, dict]) -> Any:
        """
        Connect to MCP servers with 3x exponential backoff via tenacity.
        Returns the session/session-bundle that the caller is responsible for managing.
        Raises exception on final failure after retries exhausted (caught and wrapped by create_for_agent).
        """
        if not servers:
            return None

        try:
            from mcp import ClientSession
            from mcp.client.stdio import StdioClientTransport
        except ImportError:
            try:
                from mcp.client.session import ClientSession
                from mcp.client.stdio import StdioClientTransport
            except ImportError as e:
                raise ImportError("Failed to import MCP client components. Ensure 'mcp' package is installed.") from e

        async_retrying = AsyncRetrying(
            stop=stop_after_attempt(self._connection_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type(Exception),
            reraise=True,
        )

        session = None
        async for attempt in async_retrying:
            with attempt:
                server_key = list(servers.keys())[0]
                connection_config = servers[server_key]

                transport = StdioClientTransport(
                    command=connection_config.get("command"),
                    args=connection_config.get("args", []),
                    env=connection_config.get("env"),
                )
                session = ClientSession(transport)
                await session.__aenter__()
                return session

        return session
