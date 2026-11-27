# US-024 — `shared/mcp/mcp_registry.py`, `mcp_client_factory.py`, `mcp_tool_adapter.py`

```
You are implementing US-024: MCP server registry and per-agent MCP client construction
(mcp_enabled=true, this reference build's Copier default).

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §9  (Tool Registry — "MCP server tools" row: registered by BaseAgent.build(), source=server_key)
  §28 (Real Services Contract — MCP servers row: soft dependency, retried 3x exponential backoff,
       registered server's connection failure raises loud at build() time)
  §10 (BaseAgent.build() step 3 — mcp_client_factory.create_for_agent(agent_name))
Read CLAUDE.md completely. Also recall the known gotcha (documented in this project family's
research): langchain-mcp-adapters + AsyncExitStack requires care with anyio TaskGroups — a
client's session bundle must be entered and exited within the same task context; do not open a
session in one coroutine and close it from an unrelated one.

STEP 2 — Read these existing files before making any change:
  src/mhlabs_agents/shared/constants.py       (US-001 — TOOL_TYPE_MCP, ERR_MCP_*)
  src/mhlabs_agents/shared/config/settings.py  (US-002)

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase5-mcp

STEP 4 — Create src/mhlabs_agents/shared/mcp/__init__.py (empty).

STEP 5 — Create src/mhlabs_agents/shared/mcp/mcp_registry.py:
  class MCPServerRegistry:
      def __init__(self) -> None: ...
      def register(self, server_key: str, connection_config: dict) -> None: ...
      def get(self, server_key: str) -> dict: ...   # raises MCPServerNotFoundError(ERR_MCP_SERVER_NOT_FOUND)
      def list_all(self) -> dict[str, dict]: ...
  This reference build registers zero real MCP servers by default (the example domain's
  web_search/draft_summary skills are static stubs, not MCP-backed, per §15) — the registry
  itself must still work correctly with zero registered servers.

STEP 6 — Create src/mhlabs_agents/shared/mcp/mcp_client_factory.py:
  class MCPClientFactory:
      def __init__(self, registry: MCPServerRegistry, connection_retries: int = 3) -> None: ...
      async def create_for_agent(self, agent_name: str) -> tuple[Any | None, list[BaseTool]]:
          """
          Returns (None, []) if no MCP servers are registered/overridden for this agent — the
          soft-dependency default (§28). If server(s) ARE registered for this agent, connect with
          tenacity 3x exponential backoff; a connection failure after retries raises
          MCPClientInitError(ERR_MCP_CLIENT_INIT.format(agent=..., error=...)) — loud, at build()
          time, not silently swallowed. Be careful with AsyncExitStack/anyio TaskGroup lifetime —
          the session bundle must be entered and exited in the same task context that will use it.
          """

STEP 7 — Create src/mhlabs_agents/shared/mcp/mcp_tool_adapter.py:
  Thin helper wrapping langchain-mcp-adapters' tool-loading call so mcp_client_factory.py stays
  free of adapter-library-specific plumbing (single responsibility, §24).

STEP 8 — Add langchain-mcp-adapters, mcp, tenacity (if not already added in US-004) to
  requirements.txt (exact pin) and pyproject.toml (floor), §22.

STEP 9 — Verify (zero registered servers — the common/default path for this reference build):
  python -c "
  import asyncio
  from mhlabs_agents.shared.mcp.mcp_registry import MCPServerRegistry
  from mhlabs_agents.shared.mcp.mcp_client_factory import MCPClientFactory
  async def run():
      registry = MCPServerRegistry()
      factory = MCPClientFactory(registry)
      session, tools = await factory.create_for_agent('example_research')
      assert session is None and tools == []
      print('mcp_client_factory OK — zero-server soft-dependency path returns (None, [])')
  asyncio.run(run())
  "

STEP 10 — git add -A
           git commit -m "US-024: shared/mcp/mcp_registry.py, mcp_client_factory.py, mcp_tool_adapter.py per SPEC.md §9, §28"
           git push origin feature/phase5-mcp

ACCEPTANCE CRITERIA:
- With zero registered MCP servers, create_for_agent() returns (None, []) without error — this
  is the default path this reference build exercises (§28's soft-dependency rule).
- A registered server's connection failure retries 3x with exponential backoff via tenacity,
  then raises MCPClientInitError loudly — never silently returns (None, []) in that case.
- requirements.txt/pyproject.toml agree on langchain-mcp-adapters/mcp/tenacity.
- No hardcoded strings outside constants.py.
- ruff clean.
```
