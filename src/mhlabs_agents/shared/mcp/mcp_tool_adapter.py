from typing import Any

from langchain_core.tools import BaseTool


async def load_mcp_tools(client: Any) -> list[BaseTool]:
    """Load tools from a MultiServerMCPClient (kept separate so the factory stays adapter-free)."""
    return await client.get_tools()
