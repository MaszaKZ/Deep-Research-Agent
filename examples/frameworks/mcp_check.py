"""Connect to this project's MCP server as a client, list its tools, and call one.
Costs nothing: the server is started with scraped search (DR_SEARCH_PROVIDER=scrape), so no
model and no paid search API is involved.

  .venv-frameworks/Scripts/python examples/frameworks/mcp_check.py
"""
import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


async def main():
    env = dict(os.environ, DR_SEARCH_PROVIDER="scrape")
    params = StdioServerParameters(command=sys.executable, args=["-m", "deep_research.mcp_server"], cwd=str(ROOT), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            print("tools:", [t.name for t in tools])
            result = await session.call_tool("web_search", {"query": "Model Context Protocol specification"})
            print(result.content[0].text[:600])


if __name__ == "__main__":
    asyncio.run(main())
