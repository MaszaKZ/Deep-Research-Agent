"""Web search and fetch over the Model Context Protocol, for the agent's own use.

The agent starts this file as a server and asks it for two things: the results of a search and
the text of a page. What the agent does with them (numbering sources, having a page read,
searching a saved one) stays in tools.py, so it works the same with the server or without.

  Web()                            the client: start the server; .search and .fetch to use it
  python -m deep_research.web_mcp  the server, started by the client

A search can cost money, and the agent's spending cap counts it. So each search is told what is
left to spend and says what it spent.

A server that stops is started again and asked once more. If that does not help, the tools are
called directly from then on, and the run's record says so.

(mcp_server.py is for other programs: the same tools as the model sees them, with paging.)"""
import json
import os
import sys
from pathlib import Path

from . import config, llm, tools

PASSED_ON = ("OPENROUTER_API_KEY", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",   # in either case
             "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE")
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
def start():
    """The server, running, and the connection to it."""
    from .mcp_client import MCPTools
    env = {k: "${%s}" % k for k in os.environ if k.upper() in PASSED_ON or k.startswith("DR_")}
    return MCPTools({"web": {"command": sys.executable, "args": ["-m", "deep_research.web_mcp"],
                             "env": {**env, "PYTHONPATH": str(Path(__file__).resolve().parent.parent)}}},
                    seconds=config.WEB_SECONDS)


class Web:
    def __init__(self, mcp=None, start=start, log=print):
        self._start, self._log = start, log
        self.mcp = mcp or start()
        self.direct = False   # whether the server was given up

    def close(self):
        if self.mcp is not None:
            self.mcp.close()
            self.mcp = None

    def _give_up(self, why):
        self.close()
        self.direct = True
        tools.WEB["how"] = "direct, after the MCP server was lost"
        self._log(f"Web search and fetch are called directly from here on, not over MCP: {why}.")

    def _answer(self, tool, args):
        """The server's answer as text, or None once the server was given up. Raises ValueError with
        a reason for the model when there is a server and it could not do this."""
        for _ in range(2):
            if self.direct:
                return None
            if self.mcp is None:   # it was lost on an earlier request, or a moment ago
                try:
                    self.mcp = self._start()
                except RuntimeError as e:
                    self._give_up(str(e))
                    return None
            ok, text = self.mcp.call(f"web__{tool}", args)
            lost = None if ok else getattr(self.mcp, "lost", None)
            if ok:
                return text
            if lost is None:
                raise ValueError(text.rstrip("."))
            self.close()   # also when it is only late: what it is still doing must not mix with the next request
            if tool == "search" and config.SEARCH_PROVIDER == "api" and args["max_usd"] != 0:
                # It may have been paid for, and nobody is left to say. So an estimate counts.
                llm._charge({}, 0, 0, floor=config.SEARCH_USD)
                llm.usage.searches["failed"] = llm.usage.searches.get("failed", 0) + 1
            if lost == "late":
                raise ValueError(f"took longer than {config.WEB_SECONDS} seconds")
        self._give_up("it stopped twice on one request")
        return None

    def _ask(self, tool, args):
        text = self._answer(tool, args)
        if text is None:
            return None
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
        out = self._ask("search", {"query": query, "page": page,
                                   "max_usd": -1 if u.limit is None else max(0.0, u.limit - u.cost)})
        return tools.search(query, page) if out is None else out["hits"]

    def fetch(self, url):
        """The same as tools.download."""
        out = self._ask("fetch", {"url": url})
        return tools.download(url) if out is None else (out["title"], out["text"])


def use(log=print):
    """Have the agent's web tools go through the server from now on. Returns the Web to close, or
    None when they are called directly: asked for with DR_WEB=direct, or the server cannot run."""
    if config.WEB != "mcp":
        return None
    try:
        import mcp  # noqa: F401
        web = Web(log=log)
    except (ImportError, RuntimeError) as e:
        why = "the mcp package is not installed" if isinstance(e, ImportError) else str(e)
        log(f"Web search and fetch are called directly, not over MCP: {why}.")
        return None
    tools.WEB.update(search=web.search, fetch=web.fetch, how="mcp")
    return web


if __name__ == "__main__":
    serve()
