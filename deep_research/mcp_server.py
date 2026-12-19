"""The agent's web tools, served over the Model Context Protocol.

  python -m deep_research.mcp_server [FOLDER]

Any MCP client (an agent built with another framework, a desktop assistant)
can then use the same web_search, web_fetch and find_in_page this project's
own loop uses, with the same paging and the same saved pages. It speaks MCP
over standard input and output. Fetched pages are saved under FOLDER
(default: a new folder under runs/).

Needs the `mcp` package (version 1 or 2), which the agent itself does not.
"""
import sys
from datetime import datetime

from . import config, llm
from .tools import Tools, Workspace


def build(folder=None):
    try:
        from mcp.server.mcpserver import MCPServer   # mcp 2.x
    except ImportError:
        from mcp.server.fastmcp import FastMCP as MCPServer   # mcp 1.x, the same class under its old name

    # Searches made through this server may be paid (the search API), so it has a spending cap
    # of its own: once reached, searches fall back to free scraping.
    llm.usage.reset(limit=config.MAX_USD)
    tools = Tools(Workspace(folder or config.RUNS / f"{datetime.now():%Y%m%d-%H%M%S}-mcp"))
    server = MCPServer("deep-research-tools", log_level="WARNING",
                     instructions="Search the web, read pages one page at a time, and search a page already "
                                  "read by keyword. A search result is only a title and a snippet: fetch the "
                                  "page before relying on it.")

    from mcp.types import ToolAnnotations
    reads = ToolAnnotations(readOnlyHint=True)   # a client need not ask a person before each call

    @server.tool(annotations=reads)
    def web_search(query: str, page: int = 1) -> str:
        """Search the web. Returns titles, links and short snippets only; a snippet is not the page.
        Ask for page 2, 3 ... to see more results."""
        return tools.call("web_search", {"query": query, "page": page})

    @server.tool(annotations=reads)
    def web_fetch(url: str, page: int = 1) -> str:
        """Read a web page or PDF. It is saved as a numbered source and one page of its text is
        returned; ask for page 2, 3 ... to read on."""
        return tools.call("web_fetch", {"url": url, "page": page})

    @server.tool(annotations=reads)
    def find_in_page(source: int, keyword: str) -> str:
        """Search a source already fetched (by its number) for a keyword. Returns the lines that
        contain it with the lines around them."""
        return tools.call("find_in_page", {"source": source, "keyword": keyword})

    return server


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None).run()
