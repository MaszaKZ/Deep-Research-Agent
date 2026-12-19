"""Tools from outside, over the Model Context Protocol.

A file in the form other MCP clients use names the servers to start:

  {"mcpServers": {"docs": {"command": "python", "args": ["-m", "docs_server"],
                           "env": {"DOCS_KEY": "${DOCS_KEY}"}}}}

Each server is a program on this computer that the agent talks to over standard input and
output. Its tools are offered to the model as <server>__<tool>. A server is given only the
environment variables its entry names (and the few the protocol's library always passes), so it
does not see this program's keys. A tool that its server does not mark as read-only is put to
the person first; with nobody to ask, it is not run.

Needs the `mcp` package, which the rest of the agent does not."""
import asyncio
import concurrent.futures
import json
import os
import re
import sys
import tempfile
import threading
from pathlib import Path

from . import config
from .tools import _schema

OURS = ("reason", "notes", "looking_for")   # inputs the loop takes for itself


class MCPTools:
    def __init__(self, path, approve=None, seconds=None):
        """`path` is the file, or its "mcpServers" as a dict. `approve(call, why)` returns "yes",
        "no" or "always", as for terminal commands. `seconds`: how long a call may take."""
        self.seconds = seconds
        self.lost = None   # after a call: "closed" if the server is gone, "late" if it did not answer in time
        try:
            servers = path if isinstance(path, dict) else json.loads(Path(path).read_text(encoding="utf-8"))["mcpServers"]
            if not isinstance(servers, dict) or not all(isinstance(s, dict) for s in servers.values()):
                raise TypeError("mcpServers must map each server's name to its entry")
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise RuntimeError(f"{path} does not name MCP servers ({e.__class__.__name__}: {e})")
        self.approve = approve or (lambda call, why: "no")
        self.schemas, self._tools, self._always = [], {}, set()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._running = []   # for each server: its task, whether it is ready, and how to stop it
        try:
            for name, spec in servers.items():
                self._start(name, spec)
        except BaseException:
            self.close()
            raise

    @property
    def names(self):
        return self._tools.keys()

    def only_reads(self, name):
        return self._tools[name]["reads"]

    # -- starting and stopping ---------------------------------------------
    def _start(self, name, spec):
        # What the server prints beside its answers stays out of the person's terminal.
        said = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")

        async def begin():
            ready, stop = self._loop.create_future(), asyncio.Event()
            task = self._loop.create_task(self._hold(spec, ready, stop, said))
            self._running.append({"task": task, "ready": ready, "stop": stop})
            return await asyncio.wait_for(asyncio.shield(ready), config.MCP_SECONDS)
        try:
            session, tools = asyncio.run_coroutine_threadsafe(begin(), self._loop).result()
        except Exception as e:
            said.seek(0)
            last = ([line.strip() for line in said if line.strip()] or [f"{e.__class__.__name__}: {e}"])[-1]
            raise RuntimeError(f"the MCP server {name!r} did not start ({last[:300]})")
        for t in tools:
            self._offer(name, session, t)

    async def _hold(self, spec, ready, stop, said):
        """Keep one server's connection open until close(). The protocol's library wants a
        connection opened and closed by the same task, so each server has a task of its own."""
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
            env = {k: re.sub(r"\$\{(\w+)\}", _variable, str(v)) for k, v in (spec.get("env") or {}).items()}
            # "python" means the one running this, so a server finds the same packages.
            command = sys.executable if spec["command"] == "python" else spec["command"]
            params = StdioServerParameters(command=command, args=[str(a) for a in spec.get("args", [])],
                                           env=env, cwd=spec.get("cwd"))
            async with stdio_client(params, errlog=said) as (read, write), ClientSession(read, write) as session:
                await session.initialize()
                ready.set_result((session, await _all_tools(session)))
                await stop.wait()
        except Exception as e:
            if not ready.done():
                ready.set_exception(e)

    def _offer(self, server, session, tool):
        # The model API takes 64 of these characters; two tools must not come out with one name.
        whole = re.sub(r"[^A-Za-z0-9_-]", "_", f"{server}__{tool.name}")
        name, n = whole[:64], 1
        while name in self._tools:
            n += 1
            name = f"{whole[:64 - len(f'_{n}')]}_{n}"
        schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {}
        hints = getattr(tool, "annotations", None)
        reads = getattr(hints, "readOnlyHint", None) or getattr(hints, "read_only_hint", None)
        # An input with a name the loop uses for itself is offered under another and changed back.
        properties, renamed = schema.get("properties") or {}, {}
        for p in properties:
            if p in OURS:
                new = f"tool_{p}"
                while new in properties:
                    new = f"tool_{new}"
                renamed[new] = p
        back = {p: new for new, p in renamed.items()}
        self._tools[name] = {"session": session, "tool": tool.name, "reads": bool(reads), "renamed": renamed}
        declared = _schema(name, (tool.description or tool.name)[:1000],
                           {back.get(p, p): v for p, v in properties.items()},
                           [back.get(p, p) for p in schema.get("required") or []])
        for key in ("$defs", "definitions"):   # what a property may refer to
            if key in schema:
                declared["parameters"][key] = schema[key]
        self.schemas.append(declared)

    def close(self):
        async def end():
            for s in self._running:
                if s["ready"].done():
                    s["stop"].set()
                else:
                    s["task"].cancel()   # it never came up; cancelling still ends its process
            tasks = [s["task"] for s in self._running]
            if tasks:
                _, left = await asyncio.wait(tasks, timeout=15)
                for task in left:
                    task.cancel()
                if left:
                    await asyncio.wait(left, timeout=5)
        if not self._thread.is_alive():
            return
        try:
            asyncio.run_coroutine_threadsafe(end(), self._loop).result(timeout=25)
        except Exception:
            pass   # a server that will not stop is ended with this program
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=10)

    # -- calling -----------------------------------------------------------
    def _wait(self, coroutine):
        """What it returns. Waits in short turns: on Windows, Ctrl+C is not noticed during a long one."""
        future = asyncio.run_coroutine_threadsafe(coroutine, self._loop)
        try:
            while True:
                try:
                    return future.result(timeout=0.2)
                except concurrent.futures.TimeoutError:
                    if future.done():   # the call itself ran out of time, or ended just now
                        return future.result()
        except KeyboardInterrupt:
            future.cancel()
            raise

    def call(self, name, args):
        """(did it work, text for the model). A failure is something to read, never an exception."""
        t = self._tools[name]
        args = {t["renamed"].get(k, k): v for k, v in args.items()}
        if not t["reads"] and name not in self._always:
            answer = str(self.approve(f"{name} {json.dumps(args, ensure_ascii=False)}",
                                      "its server does not say that it only reads")).strip().lower()
            if answer == "always":
                self._always.add(name)
            elif answer != "yes":
                return False, f"Not run: the person did not approve {name}. Do not try it another way."
        self.lost = None
        try:
            out = self._wait(asyncio.wait_for(t["session"].call_tool(t["tool"], _sendable(args)),
                                              self.seconds or config.MCP_SECONDS))
        except Exception as e:
            self.lost = _how_lost(e)
            if t["reads"]:
                return False, f"{name} could not be reached ({e.__class__.__name__}: {str(e)[:200]})."
            # Not worded as a failure to reach it: that invites a second try, and the first may have worked.
            self._always.discard(name)   # so a second try is put to the person
            late = isinstance(e, (TimeoutError, asyncio.TimeoutError))
            return False, (f"{name} " + (f"did not answer within {self.seconds or config.MCP_SECONDS} seconds" if late else
                                         f"stopped answering ({e.__class__.__name__}: {str(e)[:200]})")
                           + ". It may still have done what was asked. Check before asking for it again.")
        text = "\n".join(c.text for c in out.content if getattr(c, "text", None)).strip()
        if getattr(out, "isError", False) or getattr(out, "is_error", False):
            return False, f"{name} could not use that input: {text[:1000]}"
        if not text:
            data = getattr(out, "structuredContent", None) or getattr(out, "structured_content", None)
            text = json.dumps(data, ensure_ascii=False) if data else ""
        return (True, text) if text else (False, f"{name} returned no text.")


def _sendable(value):
    """The same input with nothing in it that cannot be sent. A model's reply can contain half of a
    surrogate pair, and one of those ends the whole connection."""
    if isinstance(value, str):
        return value.encode("utf-8", "replace").decode("utf-8")
    if isinstance(value, dict):
        return {_sendable(k): _sendable(v) for k, v in value.items()}
    return [_sendable(v) for v in value] if isinstance(value, (list, tuple)) else value


def _how_lost(error):
    """"late", "closed", or None when the server is there and answered with an error."""
    code = getattr(getattr(error, "error", None), "code", None)
    if isinstance(error, (TimeoutError, asyncio.TimeoutError)) or code == -32001:
        return "late"
    return "closed" if code in (None, -32000) else None


def _variable(match):
    if match[1] not in os.environ:
        raise RuntimeError(f"its entry uses ${{{match[1]}}}, which is not set")
    return os.environ[match[1]]


async def _all_tools(session):
    """Every tool a server has. A server may give its list a page at a time."""
    page = await session.list_tools()
    tools = list(page.tools)
    for _ in range(100):
        cursor = getattr(page, "nextCursor", None) or getattr(page, "next_cursor", None)
        if not cursor:
            break
        from mcp.types import PaginatedRequestParams
        page = await session.list_tools(params=PaginatedRequestParams(cursor=cursor))
        tools += page.tools
    return tools
