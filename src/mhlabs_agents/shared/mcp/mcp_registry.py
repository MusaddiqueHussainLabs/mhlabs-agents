import json

from mhlabs_agents.shared.constants import ERR_MCP_CONFIG_INVALID, ERR_MCP_SERVER_NOT_FOUND


class MCPServerNotFoundError(Exception):
    pass


class MCPConfigError(Exception):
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

    def load_from_file(self, path: str) -> int:
        """Register every server in a JSON file {server_key: connection_config}. Returns the count."""
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
                raise ValueError("expected a JSON object of {server_key: {connection config}}")
        except Exception as e:
            raise MCPConfigError(ERR_MCP_CONFIG_INVALID.format(path=path, error=e)) from e
        for key, cfg in data.items():
            self.register(key, cfg)
        return len(data)
