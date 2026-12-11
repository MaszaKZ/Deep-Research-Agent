"""A tool-calling agent built with LangGraph's ready-made ReAct graph.

  .venv-frameworks/Scripts/python examples/frameworks/langgraph_agent.py

The loop this project writes by hand in deep_research/agent.py (ask the model, run the tool it
calls, add the result to the history, repeat) is here one call: create_react_agent builds a graph
of two nodes, the model and the tools, with an edge back from the tools to the model.
"""
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

import common

web = common.tools("langgraph")


@tool
def web_search(query: str) -> str:
    """Search the web. Returns titles, links and short snippets only."""
    return web.call("web_search", {"query": query})


@tool
def web_fetch(url: str) -> str:
    """Read a web page. Returns the first page of its text."""
    return web.call("web_fetch", {"url": url})


def main():
    model = ChatOpenAI(model=common.MODEL, base_url=common.BASE_URL, api_key=common.key(), temperature=0)
    agent = create_react_agent(model, [web_search, web_fetch], prompt=common.INSTRUCTIONS)
    state = agent.invoke({"messages": [("user", common.QUESTION)]},
                         config={"recursion_limit": 2 * common.MAX_TURNS + 1})
    calls = [c["name"] for m in state["messages"] for c in (getattr(m, "tool_calls", None) or [])]
    print("tool calls:", calls)
    print(state["messages"][-1].content)


if __name__ == "__main__":
    main()
