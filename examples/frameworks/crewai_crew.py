"""A crew of two agents built with CrewAI: one researches, one writes.

  .venv-crewai/Scripts/python examples/frameworks/crewai_crew.py

CrewAI's unit is a role with a goal, not a loop: each agent is described the way a job is, each
task names the agent that does it, and the crew runs the tasks in order, handing the first task's
result to the second. CrewAI pins older versions of packages the other examples need, so it has
an environment of its own.
"""
import os

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")   # before crewai is imported
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

from crewai import LLM, Agent, Crew, Process, Task   # noqa: E402
from crewai.tools import tool                        # noqa: E402

import common                                        # noqa: E402

web = common.tools("crewai")
calls = []


@tool("web_search")
def web_search(query: str) -> str:
    """Search the web. Returns titles, links and short snippets only."""
    calls.append("web_search")
    return web.call("web_search", {"query": query})


@tool("web_fetch")
def web_fetch(url: str) -> str:
    """Read a web page. Returns the first page of its text."""
    calls.append("web_fetch")
    return web.call("web_fetch", {"url": url})


def main():
    llm = LLM(model=f"openrouter/{common.MODEL}", api_key=common.key(), temperature=0)
    researcher = Agent(role="Web researcher", goal="Find what reliable pages say on the question",
                       backstory=common.INSTRUCTIONS, tools=[web_search, web_fetch], llm=llm,
                       max_iter=common.MAX_TURNS, verbose=False)
    writer = Agent(role="Writer", goal="Turn research notes into a short, accurate answer",
                   backstory="You write only what the notes you are given support.", llm=llm,
                   max_iter=3, verbose=False)
    research = Task(description=f"Research this question on the web: {common.QUESTION}",
                    expected_output="Notes of what the pages say, each with the address of its page.",
                    agent=researcher)
    write = Task(description=f"Using the research notes, answer: {common.QUESTION}",
                 expected_output="One short paragraph, then the addresses of the pages read.",
                 agent=writer, context=[research])
    crew = Crew(agents=[researcher, writer], tasks=[research, write], process=Process.sequential, verbose=False)
    result = crew.kickoff()
    print("tool calls:", calls)
    print(result.raw)


if __name__ == "__main__":
    main()
