"""Run the three framework examples in turn and report what each cost.

  python examples/frameworks/run_all.py [langgraph] [agents] [crewai]

Each example runs in the environment that has its framework. Cost is the change in the usage
OpenRouter reports for the key, so nothing else should be using the key at the same time.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import common

HERE = Path(__file__).parent
python = lambda env: str(common.ROOT / env / ("Scripts" if os.name == "nt" else "bin") / "python")
EXAMPLES = {"langgraph": (".venv-frameworks", "langgraph_agent.py"),
            "agents": (".venv-frameworks", "openai_agents_mcp.py"),
            "crewai": (".venv-crewai", "crewai_crew.py")}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(EXAMPLES):
        env, script = EXAMPLES[name]
        before, started = common.spent(), time.time()
        done = subprocess.run([python(env), str(HERE / script)], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)
        seconds = time.time() - started
        time.sleep(3)   # the usage figure trails the calls a little
        print(f"===== {name}: exit {done.returncode}, {seconds:.0f}s, ${common.spent() - before:.4f}")
        print(done.stdout.strip()[-1800:] or done.stderr.strip()[-1500:])
