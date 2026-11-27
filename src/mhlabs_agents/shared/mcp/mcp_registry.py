from mhlabs_agents.shared.constants import ERR_MCP_SERVER_NOT_FOUND


class MCPServerNotFoundError(Exception):
    pass


class MCPServerRegistry:
    def __init__(self) -> None:
        self._servers: dict[str, dict] = {}

    def register(self, server_key: str, connection_config: dict) -> None:
        self._servers[server_key] = connection_config

    def get(self, server_key: str) -> dict:
        if server_key not in self._servers:
            raise MCPServerNotFoundError(ERR_MCP_SERVER_NOT_FOUND.format(key=server_key))
        return self._servers[server_key]

    def list_all(self) -> dict[str, dict]:
        return self._servers.copy()
