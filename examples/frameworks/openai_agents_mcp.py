"""An agent built with the OpenAI Agents SDK that gets its tools over MCP.

  .venv-frameworks/Scripts/python examples/frameworks/openai_agents_mcp.py

The agent is given no tools of its own. It is connected to this project's MCP server
(deep_research/mcp_server.py), which the SDK starts as a child process, and it finds
web_search, web_fetch and find_in_page there. The model is reached through OpenRouter's
chat completions API, and the SDK's tracing, which would upload the run to OpenAI, is off.
"""
import asyncio
import sys

from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
from agents.mcp import MCPServerStdio
from openai import AsyncOpenAI

import common


async def main():
    set_tracing_disabled(True)
    client = AsyncOpenAI(base_url=common.BASE_URL, api_key=common.key())
    params = {"command": sys.executable, "args": ["-m", "deep_research.mcp_server"], "cwd": str(common.ROOT)}
    async with MCPServerStdio(params=params, name="deep-research-tools", client_session_timeout_seconds=60) as server:
        agent = Agent(name="Researcher", instructions=common.INSTRUCTIONS, mcp_servers=[server],
                      model=OpenAIChatCompletionsModel(model=common.MODEL, openai_client=client))
        result = await Runner.run(agent, common.QUESTION, max_turns=common.MAX_TURNS)
    calls = [getattr(i.raw_item, "name", None) for i in result.new_items if i.type == "tool_call_item"]
    print("tool calls:", calls)
    print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
