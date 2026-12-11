"""What the three framework examples share: one question, one model, and this project's own
web tools, so that the only thing that differs between them is the framework."""
import os
import sys
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from deep_research import config          # noqa: E402
from deep_research.tools import Tools, Workspace   # noqa: E402

BASE_URL = "https://openrouter.ai/api/v1"
MODEL = os.environ.get("DR_EXAMPLE_MODEL", "openai/gpt-6-luna")
QUESTION = ("What is the Model Context Protocol, who introduced it and when, and what are its three "
            "core server primitives? Answer in one short paragraph and list the addresses of the pages you read.")
INSTRUCTIONS = ("You answer a question by searching the web and reading pages. A search result is only a "
                "title and a snippet, so read at least one page before answering. State only what a page "
                "you read says, and list the pages you read.")
MAX_TURNS = 8


def key():
    return os.environ["OPENROUTER_API_KEY"]


def tools(name):
    """This project's search and fetch, saving pages under runs/."""
    return Tools(Workspace(config.RUNS / f"{datetime.now():%Y%m%d-%H%M%S}-{name}"))


def spent():
    """Dollars used on the key so far, as OpenRouter reports it."""
    r = requests.get(f"{BASE_URL}/key", headers={"Authorization": f"Bearer {key()}"}, timeout=30)
    return float(r.json()["data"]["usage"])
