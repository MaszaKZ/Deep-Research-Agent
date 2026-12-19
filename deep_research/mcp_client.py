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
import json
import os
import re
import sys
import tempfile
import threading
from pathlib import Path

from . import config
from .tools import _schema

OURS = ("reason", "notes", "plan_step", "looking_for")   # inputs the loop takes for itself


class MCPTools:
    def __init__(self, path, approve=None):
        """`approve(call, why)` returns "yes", "no" or "always", as for terminal commands."""
        try:
            servers = json.loads(Path(path).read_text(encoding="utf-8"))["mcpServers"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise RuntimeError(f"{path} does not name MCP servers ({e.__class__.__name__}: {e})")
        self.approve = approve or (lambda call, why: "no")
        self.schemas, self._tools, self._always = [], {}, set()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._stops, self._tasks = [], []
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
        ready = self._loop.create_future()
        # What the server prints beside its answers stays out of the person's terminal.
        said = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
        self._tasks.append(asyncio.run_coroutine_threadsafe(self._hold(spec, ready, said), self._loop))

        async def wait():
            return await asyncio.wait_for(asyncio.shield(ready), config.MCP_SECONDS)
        try:
            session, tools = asyncio.run_coroutine_threadsafe(wait(), self._loop).result()
        except Exception as e:
            said.seek(0)
            last = ([line.strip() for line in said if line.strip()] or [f"{e.__class__.__name__}: {e}"])[-1]
            raise RuntimeError(f"the MCP server {name!r} did not start ({last[:300]})")
        for t in tools:
            self._offer(name, session, t)

    async def _hold(self, spec, ready, said):
        """Keep one server's connection open until close(). The protocol's library wants a
        connection opened and closed by the same task, so each server has a task of its own."""
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
            env = {k: re.sub(r"\$\{(\w+)\}", lambda m: os.environ.get(m[1], ""), str(v))
                   for k, v in (spec.get("env") or {}).items()}
            # "python" means the one running this, so a server finds the same packages.
            command = sys.executable if spec["command"] == "python" else spec["command"]
            params = StdioServerParameters(command=command, args=[str(a) for a in spec.get("args", [])],
                                           env=env, cwd=spec.get("cwd"))
            async with stdio_client(params, errlog=said) as (read, write), ClientSession(read, write) as session:
                await session.initialize()
                stop = asyncio.Event()
                self._stops.append(stop)
                ready.set_result((session, (await session.list_tools()).tools))
                await stop.wait()
        except Exception as e:
            if not ready.done():
                ready.set_exception(e)

    def _offer(self, server, session, tool):
        name = re.sub(r"[^\w-]", "_", f"{server}__{tool.name}")[:64]
        schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {}
        hints = getattr(tool, "annotations", None)
        reads = getattr(hints, "readOnlyHint", None) or getattr(hints, "read_only_hint", None)
        # An input with a name the loop uses for itself is offered under another and changed back.
        renamed = {f"tool_{p}": p for p in (schema.get("properties") or {}) if p in OURS}
        back = {p: new for new, p in renamed.items()}
        self._tools[name] = {"session": session, "tool": tool.name, "reads": bool(reads), "renamed": renamed}
        declared = _schema(name, (tool.description or tool.name)[:1000],
                           {back.get(p, p): v for p, v in (schema.get("properties") or {}).items()},
                           [back.get(p, p) for p in schema.get("required") or []])
        for key in ("$defs", "definitions"):   # what a property may refer to
            if key in schema:
                declared["parameters"][key] = schema[key]
        self.schemas.append(declared)

    def close(self):
        for stop in self._stops:
            self._loop.call_soon_threadsafe(stop.set)
        for task in self._tasks:
            try:
                task.result(timeout=10)
            except Exception:   # a server that will not stop is ended with this program
                task.cancel()
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=10)

    # -- calling -----------------------------------------------------------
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
        try:
            out = asyncio.run_coroutine_threadsafe(
                asyncio.wait_for(t["session"].call_tool(t["tool"], args), config.MCP_SECONDS), self._loop).result()
        except Exception as e:
            return False, f"{name} could not be reached ({e.__class__.__name__}: {str(e)[:200]})."
        text = "\n".join(c.text for c in out.content if getattr(c, "text", None)).strip()
        if getattr(out, "isError", False) or getattr(out, "is_error", False):
            return False, f"{name} could not use that input: {text[:1000]}"
        return (True, text) if text else (False, f"{name} returned no text.")
