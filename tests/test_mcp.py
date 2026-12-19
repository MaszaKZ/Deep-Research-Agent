"""The MCP client against a real server process. No model and no network.

Skipped until the `mcp` package is installed beside pytest:
  .venv/Scripts/python -m pip install mcp
  .venv/Scripts/python -m pytest -q tests/test_mcp.py"""
import asyncio
import json
import sys
import time
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("mcp")

from deep_research import config  # noqa: E402
from deep_research.mcp_client import MCPTools, _all_tools  # noqa: E402

SERVER = '''
import os
try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer
from mcp.types import ToolAnnotations
server = MCPServer("t", log_level="WARNING")

@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def look(q: str, notes: str = "") -> str:
    """Look something up."""
    if q == "bad":
        raise ValueError("no such thing")
    return f"{q}|{notes}|{os.environ.get('GIVEN')}|{os.environ.get('OPENROUTER_API_KEY')}"

@server.tool()
def send(text: str) -> str:
    """Send a message."""
    if text == "slow":
        import time
        time.sleep(3)
    return "sent " + text

@server.tool(name="get.user", annotations=ToolAnnotations(readOnlyHint=True))
def read_user() -> str:
    """Read a user."""
    return "read"

@server.tool(name="get_user")
def write_user() -> str:
    """Replace a user."""
    return "written"

server.run()
'''


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-be-seen")
    monkeypatch.setenv("MY_KEY", "given")
    (tmp_path / "server.py").write_text(SERVER, encoding="utf-8")
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"t": {"command": sys.executable, "args": [str(tmp_path / "server.py")],
                                                     "env": {"GIVEN": "${MY_KEY}"}}}}), encoding="utf-8")
    return path


def test_tools_are_offered_called_and_kept_from_this_programs_keys(config_file):
    tools = MCPTools(config_file)
    try:
        assert set(tools.names) == {"t__look", "t__send", "t__get_user", "t__get_user_2"} and tools.only_reads("t__look")
        look = next(s for s in tools.schemas if s["name"] == "t__look")["parameters"]
        # "notes" is where the loop keeps its own, so the tool's input of that name is offered under another
        assert {"q", "tool_notes", "notes"} <= set(look["properties"]) and look["required"] == ["q"]
        assert tools.call("t__look", {"q": "x", "tool_notes": "n"}) == (True, "x|n|given|None")
        ok, text = tools.call("t__look", {"q": "bad"})
        assert not ok and "could not use that input" in text
    finally:
        tools.close()
    assert not tools._thread.is_alive()


def test_a_tool_not_marked_read_only_is_put_to_the_person(config_file):
    asked, answers = [], ["no", "always"]
    tools = MCPTools(config_file, approve=lambda call, why: asked.append(call) or answers.pop(0))
    try:
        assert tools.call("t__send", {"text": "a"})[0] is False
        assert tools.call("t__send", {"text": "a"}) == (True, "sent a")
        assert tools.call("t__send", {"text": "b"}) == (True, "sent b") and len(asked) == 2   # "always" is remembered
    finally:
        tools.close()
    silent = MCPTools(config_file)   # nobody to ask
    try:
        assert "did not approve" in silent.call("t__send", {"text": "a"})[1]
    finally:
        silent.close()


def test_a_server_that_does_not_start_is_named(tmp_path):
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"gone": {"command": str(tmp_path / "nothing-here")}}}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="'gone' did not start"):
        MCPTools(path)
    (tmp_path / "broken.py").write_text("raise SystemExit('the key is missing')", encoding="utf-8")
    path.write_text(json.dumps({"mcpServers": {"b": {"command": "python", "args": [str(tmp_path / "broken.py")]}}}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="the key is missing"):   # what the server said, not a connection error
        MCPTools(path)
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(RuntimeError, match="does not name MCP servers"):
        MCPTools(path)


def test_the_projects_own_server_works_through_its_own_client(tmp_path):
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"web": {
        "command": sys.executable, "args": ["-m", "deep_research.mcp_server", str(tmp_path / "run")],
        "cwd": str(__import__("pathlib").Path(__file__).resolve().parent.parent),
        "env": {"DR_SEARCH_PROVIDER": "scrape"}}}}), encoding="utf-8")
    tools = MCPTools(path)
    try:
        assert set(tools.names) == {"web__web_search", "web__web_fetch", "web__find_in_page"}
        assert all(tools.only_reads(n) for n in tools.names)
        assert "No source" in tools.call("web__find_in_page", {"source": 9, "keyword": "x"})[1]
    finally:
        tools.close()


def test_two_tools_whose_names_come_out_alike_both_work(config_file):
    tools = MCPTools(config_file, approve=lambda call, why: "yes")
    try:
        names = [s["name"] for s in tools.schemas]
        assert len(names) == len(set(names)) == len(tools.names)
        says = {s["name"]: s["description"] for s in tools.schemas}
        for name, text in (("Read a user.", "read"), ("Replace a user.", "written")):
            offered = next(n for n, d in says.items() if d == name)
            assert tools.call(offered, {}) == (True, text)       # what is described is what runs
            assert tools.only_reads(offered) == (text == "read")
    finally:
        tools.close()


def test_a_change_that_times_out_is_not_called_a_failure_and_is_asked_about_again(config_file, monkeypatch):
    from deep_research.memory import FAILED
    asked = []
    tools = MCPTools(config_file, approve=lambda call, why: asked.append(call) or "always")
    try:
        monkeypatch.setattr(config, "MCP_SECONDS", 1)
        ok, text = tools.call("t__send", {"text": "slow"})
        assert not ok and "may still have done" in text and not FAILED.search(text)
        monkeypatch.setattr(config, "MCP_SECONDS", 30)
        assert tools.call("t__send", {"text": "b"})[0] and len(asked) == 2    # "always" did not survive the doubt
    finally:
        tools.close()


def test_a_server_that_hangs_at_start_is_ended(tmp_path, monkeypatch):
    beat = tmp_path / "beat.txt"
    (tmp_path / "hang.py").write_text(
        f"import time\nfor _ in range(600):\n    open({str(beat)!r}, 'a').write('x')\n    time.sleep(0.1)\n", encoding="utf-8")
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"h": {"command": "python", "args": [str(tmp_path / "hang.py")]}}}), encoding="utf-8")
    monkeypatch.setattr(config, "MCP_SECONDS", 3)
    with pytest.raises(RuntimeError, match="'h' did not start"):
        MCPTools(path)
    size = beat.stat().st_size
    time.sleep(0.6)
    assert size and beat.stat().st_size == size     # it has stopped writing


def test_every_page_of_a_servers_tools_is_read():
    class Session:
        async def list_tools(self, params=None):
            return NS(tools=["b"]) if params else NS(tools=["a"], nextCursor="2")
    assert asyncio.run(_all_tools(Session())) == ["a", "b"]


def test_an_entry_that_cannot_work_says_why(tmp_path, monkeypatch):
    monkeypatch.delenv("NO_SUCH_KEY", raising=False)
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {"s": {"command": "python", "env": {"K": "${NO_SUCH_KEY}"}}}}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="NO_SUCH_KEY.*not set"):
        MCPTools(path)
    path.write_text(json.dumps({"mcpServers": [{"command": "python"}]}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="does not name MCP servers"):
        MCPTools(path)


def test_half_a_surrogate_pair_does_not_end_the_connection(config_file):
    tools = MCPTools(config_file)
    try:
        assert tools.call("t__look", {"q": "caf\ud83d"}) == (True, "caf?||given|None")
        assert tools.call("t__look", {"q": "x"})[0] and tools.lost is None
        assert not tools.call("t__look", {"q": "bad"})[0] and tools.lost is None      # an error is an answer
    finally:
        tools.close()


def test_the_web_tools_outlive_their_server(tmp_path, monkeypatch):
    """A real server process that ends during a call: once, then every time."""
    from deep_research import tools, web_mcp
    (tmp_path / "web.py").write_text(f"""
import json, os, time
try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer
from mcp.types import ToolAnnotations
server = MCPServer("w", log_level="WARNING")
@server.tool(name="fetch", annotations=ToolAnnotations(readOnlyHint=True))
def fetch(url: str) -> str:
    been = {str(tmp_path / "been")!r}
    if url == "always" or (url == "once" and not os.path.exists(been)):
        open(been, "w").close()
        os._exit(1)
    if url == "slow":
        time.sleep(20)
    return json.dumps({{"title": "server", "text": url}})
server.run()
""", encoding="utf-8")
    spec = {"web": {"command": sys.executable, "args": [str(tmp_path / "web.py")]}}
    monkeypatch.setattr(tools, "WEB", dict(tools.WEB, how="mcp"))
    monkeypatch.setattr(tools, "download", lambda url: ("direct", url))
    said = []
    web = web_mcp.Web(start=lambda: MCPTools(spec, seconds=5), log=said.append)
    try:
        assert web.fetch("once") == ("server", "once") and web.fetch("b") == ("server", "b")
        with pytest.raises(ValueError, match="took longer than"):
            web.fetch("slow")
        assert web.fetch("c") == ("server", "c") and not said             # a new server, not the busy one
        assert web.fetch("always") == ("direct", "always") and web.fetch("d") == ("direct", "d")
        assert len(said) == 1 and tools.WEB["how"].startswith("direct, after")
    finally:
        web.close()


def test_ctrl_c_is_noticed_during_a_call(config_file):
    import _thread
    import threading
    tools = MCPTools(config_file, approve=lambda call, why: "yes")
    try:
        began = time.monotonic()
        threading.Timer(0.5, _thread.interrupt_main).start()
        with pytest.raises(KeyboardInterrupt):
            tools.call("t__send", {"text": "slow"})       # which takes three seconds
        assert time.monotonic() - began < 2
    finally:
        tools.close()


def test_the_agents_own_web_tools_run_over_a_real_server(monkeypatch):
    """An address the agent never opens, so nothing is asked of the network."""
    from deep_research import tools, web_mcp
    monkeypatch.setattr(config, "WEB", "mcp")
    before = dict(tools.WEB)
    web = web_mcp.use()
    try:
        assert tools.WEB["how"] == "mcp"
        told = []
        for fetch in (tools.download, tools.WEB["fetch"]):
            with pytest.raises(ValueError) as e:
                fetch("http://127.0.0.1:9/x")
            told.append(str(e.value))
        assert told[0] == told[1] and told[0]          # the same words, with the server or without
    finally:
        tools.WEB.update(before)
        web.close()
