"""Web search and fetch over the Model Context Protocol, for the agent's own use.

The agent starts this file as a server and asks it for two things: the results of a search and
the text of a page. What the agent does with them (numbering sources, having a page read,
searching a saved one) stays in tools.py, so it works the same with the server or without.

  Web()                            the client: start the server; .search and .fetch to use it
  python -m deep_research.web_mcp  the server, started by the client

A search can cost money, and the agent's spending cap counts it. So each search is told what is
left to spend and says what it spent.

(mcp_server.py is for other programs: the same tools as the model sees them, with paging.)"""
import json
import os
import sys
from pathlib import Path

from . import config, llm, tools

PASSED_ON = ("OPENROUTER_API_KEY", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE")
COUNTED = ("calls", "prompt_tokens", "completion_tokens", "cached_tokens", "cost")


# -- the server ------------------------------------------------------------------
def search(query, page, max_usd):
    """{hits or error, spent}. max_usd: what is left to spend; below 0 means no limit."""
    llm.usage.reset(limit=None if max_usd < 0 else max_usd)
    try:
        out = {"hits": tools.search(query, page)}
    except ValueError as e:
        out = {"error": str(e)}
    u = llm.usage
    return {**out, "spent": {**{k: getattr(u, k) for k in COUNTED}, "searches": u.searches,
                             "search_error": u.search_error, "cost_estimated": u.cost_estimated}}


def fetch(url):
    """{title, text} or {error}."""
    try:
        title, text = tools.download(url)
    except ValueError as e:
        return {"error": str(e)}
    return {"title": title, "text": text}


def serve():
    try:
        from mcp.server.mcpserver import MCPServer            # mcp 2.x
    except ImportError:
        from mcp.server.fastmcp import FastMCP as MCPServer   # mcp 1.x
    from mcp.types import ToolAnnotations
    server = MCPServer("web", log_level="WARNING")
    reads = ToolAnnotations(readOnlyHint=True)

    @server.tool(name="search", annotations=reads)
    def _search(query: str, page: int = 1, max_usd: float = -1) -> str:
        """Search the web. Returns JSON: hits (title, url, snippet) or error, and what it spent."""
        return json.dumps(search(query, page, max_usd))

    @server.tool(name="fetch", annotations=reads)
    def _fetch(url: str) -> str:
        """Read a web page or PDF. Returns JSON: title and text, or error."""
        return json.dumps(fetch(url))
    server.run()


# -- the client --------------------------------------------------------------------
class Web:
    def __init__(self, mcp=None):
        if mcp is None:
            from .mcp_client import MCPTools
            env = {k: "${%s}" % k for k in os.environ if k in PASSED_ON or k.startswith("DR_")}
            mcp = MCPTools({"web": {"command": sys.executable, "args": ["-m", "deep_research.web_mcp"],
                                    "env": {**env, "PYTHONPATH": str(Path(__file__).resolve().parent.parent)}}},
                           seconds=config.WEB_SECONDS)
        self.mcp = mcp
        self.close = mcp.close

    def _ask(self, tool, args):
        ok, text = self.mcp.call(f"web__{tool}", args)
        if not ok:
            raise ValueError(text)
        out = json.loads(text)
        spent = out.get("spent") or {}
        for k in COUNTED:
            setattr(llm.usage, k, getattr(llm.usage, k) + (spent.get(k) or 0))
        for how, n in (spent.get("searches") or {}).items():
            llm.usage.searches[how] = llm.usage.searches.get(how, 0) + n
        llm.usage.search_error = spent.get("search_error") or llm.usage.search_error
        llm.usage.cost_estimated = llm.usage.cost_estimated or bool(spent.get("cost_estimated"))
        if "error" in out:
            raise ValueError(out["error"])
        return out

    def search(self, query, page=1):
        """The same as tools.search."""
        u = llm.usage
        return self._ask("search", {"query": query, "page": page,
                                    "max_usd": -1 if u.limit is None else max(0.0, u.limit - u.cost)})["hits"]

    def fetch(self, url):
        """The same as tools.download."""
        out = self._ask("fetch", {"url": url})
        return out["title"], out["text"]


def use(log=print):
    """Have the agent's web tools go through the server from now on. Returns the Web to close, or
    None when they are called directly: asked for with DR_WEB=direct, or the server cannot run."""
    if config.WEB != "mcp":
        return None
    try:
        import mcp  # noqa: F401
        web = Web()
    except (ImportError, RuntimeError) as e:
        why = "the mcp package is not installed" if isinstance(e, ImportError) else str(e)
        log(f"Web search and fetch are called directly, not over MCP: {why}.")
        return None
    tools.WEB.update(search=web.search, fetch=web.fetch, how="mcp")
    return web


if __name__ == "__main__":
    serve()
