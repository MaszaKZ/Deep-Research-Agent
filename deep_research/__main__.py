"""Command line.

  python -m deep_research ask "your question"       plan, confirm, research, report
  python -m deep_research queries --n 10            add generated questions to queries.jsonl
  python -m deep_research run [--ids q01 q02]       run the agent on the question set
  python -m deep_research judge [--ids q01]         score the reports
  python -m deep_research agreement                 judge scores against human_scores.csv
  python -m deep_research judge-check [--run DIR]   does the judge notice a damaged report?
  python -m deep_research task "what to do" --dir FOLDER
                                                    carry out a task in a folder with a terminal;
                                                    commands that change things ask you first"""
import argparse
import atexit
import json
import re
import sys
from datetime import datetime

from . import config, damage, evals, llm
from .agent import Agent, format_plan
from .terminal import Terminal
from .tools import Workspace, write_text


def ask(args):
    mcp = outside_tools(args)   # first, so that a server that does not start leaves no empty run behind
    slug = re.sub(r"[^a-z0-9]+", "-", args.question.lower()).strip("-")[:40]
    folder = config.RUNS / f"{datetime.now():%Y%m%d-%H%M%S}-{slug}"
    llm.usage.reset(limit=args.max_usd)
    agent = Agent(args.question, Workspace(folder), max_steps=args.max_steps, mcp=mcp)
    plan = agent.make_plan()
    while not args.yes:
        print("\nResearch plan:\n" + format_plan(plan))
        answer = input("\nPress Enter to start, or type what to change: ").strip()
        if not answer:
            break
        plan = agent.make_plan(previous=plan, feedback=answer)
    print("\nResearching:")
    stopped = agent.research(plan)
    print(f"Stopped: {stopped}. Writing the report.")
    report = agent.write(plan)
    info = {"question": args.question, "stopped": stopped, "write_error": agent.write_error,
            "report_check": agent.checked,
            "report_cut": agent.report_cut, "digests_cut": agent.digests_cut,
            "notes_refused": agent.notes_refused, "steps": len(agent.memory.steps), "agent_model": config.AGENT_MODEL, **llm.usage.as_dict()}
    write_text(folder / "run.json", json.dumps(info, indent=1))
    print("\n" + report)
    print(f"\nSaved to {folder / 'report.md'}  ({info['steps']} steps, {info['calls']} model calls, "
          f"${info['cost_usd']})")


def outside_tools(args):
    """The tools of the MCP servers named in --mcp FILE, or None."""
    if not args.mcp:
        return None
    from .mcp_client import MCPTools
    try:
        tools = MCPTools(args.mcp, approve=ask_person)
    except RuntimeError as e:
        sys.exit(f"--mcp: {e}")
    atexit.register(tools.close)
    print("Tools from MCP servers: " + ", ".join(tools.names))
    return tools


def ask_person(command, why):
    """Put a command to the person at the keyboard. With nobody there, the answer is no."""
    if not sys.stdin or not sys.stdin.isatty():
        return "no"
    print(f"\n  The agent wants to run:  {command}\n  This needs your approval because {why}.")
    answer = input("  Run it? [y]es / [n]o / [a]lways for this program or tool: ").strip().lower()
    return {"y": "yes", "yes": "yes", "a": "always", "always": "always"}.get(answer, "no")


def task(args):
    mcp = outside_tools(args)
    slug = re.sub(r"[^a-z0-9]+", "-", args.task.lower()).strip("-")[:40]
    folder = config.RUNS / f"{datetime.now():%Y%m%d-%H%M%S}-task-{slug}"
    llm.usage.reset(limit=args.max_usd)
    terminal = Terminal(args.dir or folder / "work", approve=ask_person, allowed=args.allow or ())
    agent = Agent(args.task, Workspace(folder), max_steps=args.max_steps, terminal=terminal, mcp=mcp)
    print(f"Working folder: {terminal.workdir}")
    plan = agent.make_plan()
    while not args.yes:
        print("\nPlan:\n" + format_plan(plan))
        answer = input("\nPress Enter to start, or type what to change: ").strip()
        if not answer:
            break
        plan = agent.make_plan(previous=plan, feedback=answer)
    print("\nWorking:")
    stopped = agent.research(plan)
    print(f"Stopped: {stopped}. Writing the report.")
    report = agent.write(plan)
    write_text(folder / "commands.json", json.dumps(terminal.log, ensure_ascii=False, indent=1))
    count = lambda d: sum(1 for c in terminal.log if c["decision"] == d)
    info = {"task": args.task, "workdir": str(terminal.workdir), "stopped": stopped, "write_error": agent.write_error,
            "report_cut": agent.report_cut, "digests_cut": agent.digests_cut,
            "notes_refused": agent.notes_refused, "steps": len(agent.memory.steps), "agent_model": config.AGENT_MODEL,
            "commands": {"allowed": count("allow"), "asked": count("ask"), "refused": count("deny"),
                         "not_approved": sum(1 for c in terminal.log if c.get("answer") == "no")},
            **llm.usage.as_dict()}
    write_text(folder / "run.json", json.dumps(info, indent=1))
    print("\n" + report)
    print(f"\nSaved to {folder / 'report.md'}  ({info['steps']} steps, commands: {info['commands']}, ${info['cost_usd']})")


def judge_check(args):
    """Score one saved run's report next to damaged copies of it."""
    folders = [args.run] if args.run else sorted(
        (d for d in config.RUNS.iterdir() if (d / "report.md").exists() and (d / "run.json").exists()
         and "question" in json.loads((d / "run.json").read_text(encoding="utf-8"))),
        key=lambda d: d.stat().st_mtime)[-1:]
    if not folders:
        print("No finished run to check.")
        return
    folder = config.RUNS / folders[0] if not hasattr(folders[0], "exists") else folders[0]
    question = json.loads((folder / "run.json").read_text(encoding="utf-8"))["question"]
    report = (folder / "report.md").read_text(encoding="utf-8")
    llm.usage.reset(limit=config.JUDGE_MAX_USD)
    print(f"Run: {folder.name}")
    rows, _, _ = damage.check(question, report, Workspace(folder), support_k=args.support_k)
    text = damage.table(rows)
    config.RESULTS.mkdir(exist_ok=True)
    write_text(config.RESULTS / "judge_check.md", f"Run: {folder.name}\n\n{text}\n")
    print("\n" + text + f"\n\ncost ${llm.usage.cost:.4f}")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="deep_research", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("ask", help="research one question")
    a.add_argument("question")
    a.add_argument("--yes", action="store_true", help="start without confirming the plan")
    a.add_argument("--max-steps", type=int, default=config.MAX_STEPS)
    a.add_argument("--max-usd", type=float, default=config.MAX_USD)

    t = sub.add_parser("task", help="carry out a task in a folder with a terminal")
    t.add_argument("task")
    t.add_argument("--dir", help="the working folder (default: a new folder inside the run)")
    t.add_argument("--allow", nargs="*", metavar="PROGRAM",
                   help="programs that may run without asking, for example: python")
    t.add_argument("--yes", action="store_true", help="start without confirming the plan")
    t.add_argument("--max-steps", type=int, default=config.MAX_STEPS)
    t.add_argument("--max-usd", type=float, default=config.MAX_USD)

    for s in (a, t):
        s.add_argument("--mcp", metavar="FILE", help="a JSON file naming MCP servers whose tools the agent may use as well")

    q = sub.add_parser("queries", help="generate questions")
    q.add_argument("--n", type=int, default=10)

    for name, text in (("run", "run the agent on the question set"), ("judge", "score the reports"),
                       ("revise", "check saved reports against their sources, without researching again")):
        s = sub.add_parser(name, help=text)
        s.add_argument("--ids", nargs="*")
        s.add_argument("--limit", type=int)
    sub.choices["run"].add_argument("--redo", action="store_true", help="rerun questions that have a report")
    sub.choices["run"].add_argument("--budget", type=float, metavar="USD",
                                    help="stop the batch when it has spent this much in all")
    sub.choices["judge"].add_argument("--only", nargs="*", metavar="SYSTEM",
                                      help="score only these systems (e.g. agent); keep the others' scores")
    sub.choices["judge"].add_argument("--support-k", type=int, default=8,
                                      help="cited statements to check per report")
    sub.add_parser("agreement", help="judge scores against human_scores.csv")
    jc = sub.add_parser("judge-check", help="does the judge notice a damaged report?")
    jc.add_argument("--run", help="a folder name under runs/ (default: the latest finished run)")
    jc.add_argument("--support-k", type=int, default=8)

    args = p.parse_args(argv)
    if args.cmd == "ask":
        ask(args)
    elif args.cmd == "task":
        task(args)
    elif args.cmd == "queries":
        print(f"added {evals.generate_queries(args.n)} questions to {config.QUERIES}")
    elif args.cmd == "run":
        failed = evals.run_queries(evals.load_queries(args.ids, args.limit), redo=args.redo, budget=args.budget)
        if failed:
            print("failed: " + ", ".join(failed))
    elif args.cmd == "judge":
        print(evals.judge_queries(evals.load_queries(args.ids, args.limit), support_k=args.support_k,
                                  only=args.only))
    elif args.cmd == "revise":
        print(evals.revise_runs(evals.load_queries(args.ids, args.limit)))
    elif args.cmd == "agreement":
        print(evals.agreement())
    elif args.cmd == "judge-check":
        judge_check(args)


if __name__ == "__main__":
    main()
