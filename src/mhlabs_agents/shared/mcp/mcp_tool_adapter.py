from typing import Any

from langchain_core.tools import BaseTool


async def load_mcp_tools(session: Any) -> list[BaseTool]:
    """
    Load tools from an MCP server session using langchain-mcp-adapters.
    This is a thin wrapper around the adapter library's tool-loading call,
    kept separate so mcp_client_factory.py stays free of adapter-specific plumbing.
    """
    from langchain_mcp_adapters import get_tools

    return await get_tools(session)
