"""The MCP client against a real server process. No model and no network.

Needs the `mcp` package, so it is skipped in the agent's own environment:
  .venv-frameworks/Scripts/python -m pytest -q tests/test_mcp.py"""
import json
import sys

import pytest

pytest.importorskip("mcp")

from deep_research.mcp_client import MCPTools  # noqa: E402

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
    return "sent " + text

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
        assert set(tools.names) == {"t__look", "t__send"} and tools.only_reads("t__look")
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
