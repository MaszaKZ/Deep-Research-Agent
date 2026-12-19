"""An example MCP server: search this project's own result files, which no web search can reach.

  python -m deep_research ask "What did this project's experiments find about ...?" --mcp examples/mcp/mcp.json

Run it from the project folder with a Python that has the `mcp` package."""
import re
from pathlib import Path

try:
    from mcp.server.mcpserver import MCPServer            # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer   # mcp 1.x
from mcp.types import ToolAnnotations

RESULTS = Path(__file__).resolve().parents[2] / "results"
server = MCPServer("project-results", log_level="WARNING")
reads = ToolAnnotations(readOnlyHint=True)


@server.tool(annotations=reads)
def search(words: str) -> str:
    """Search the written results of this project's experiments (models compared, design changes
    tried, what they cost). Returns the matching paragraphs, best first, each with its file."""
    wanted = set(re.findall(r"\w+", words.lower()))
    found = []
    for f in sorted(RESULTS.rglob("*.md")):
        for part in re.split(r"\n\s*\n", f.read_text(encoding="utf-8")):
            score = len(wanted & set(re.findall(r"\w+", part.lower())))
            if score:
                found.append((score, f.name, part.strip()))
    found.sort(key=lambda x: -x[0])
    return "\n\n".join(f"({name}) {part[:1200]}" for _, name, part in found[:8]) or "Nothing matches these words."


@server.tool(annotations=reads)
def read(file: str) -> str:
    """Read one result file whole, by the name search gives, such as models.md."""
    names = {f.name: f for f in RESULTS.rglob("*.md")}
    return names[file].read_text(encoding="utf-8") if file in names else "No such file. There are: " + ", ".join(names)


if __name__ == "__main__":
    server.run()
