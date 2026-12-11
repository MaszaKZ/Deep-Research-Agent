"""Settings. Every one can be overridden with an environment variable."""
import os
from pathlib import Path

ROOT = Path(os.environ.get("DR_HOME") or Path.cwd())
RUNS = ROOT / "runs"
RESULTS = ROOT / "results"
REFERENCES = ROOT / "references"
QUERIES = ROOT / "queries.jsonl"
HUMAN_SCORES = ROOT / "human_scores.csv"

# Model names as OpenRouter lists them. The judge is a different model from the
# agent so that it does not grade its own writing.
AGENT_MODEL = os.environ.get("DR_AGENT_MODEL", "google/gemini-3.8-flash")
SUMMARY_MODEL = os.environ.get("DR_SUMMARY_MODEL", AGENT_MODEL)
# Chosen with `judge-check`: of the models tried, this one's scores fell furthest on
# deliberately damaged reports (results/judge_models.md). openai/gpt-4.1 barely reacted.
JUDGE_MODEL = os.environ.get("DR_JUDGE_MODEL", "openai/gpt-6.1-terra")

# The loop stops at whichever comes first: the model says it is done, the step
# cap, or the spending cap (dollars per run, as OpenRouter reports cost).
MAX_STEPS = int(os.environ.get("DR_MAX_STEPS", "20"))
MAX_USD = float(os.environ.get("DR_MAX_USD", "0.30"))
# Cap on one `judge` command, in dollars.
JUDGE_MAX_USD = float(os.environ.get("DR_JUDGE_MAX_USD", "1.00"))

# Search backends of the ddgs package, tried in order until one answers. Each
# free backend fails some of the time, so there are several and two rounds.
SEARCH_BACKENDS = os.environ.get("DR_SEARCH_BACKENDS", "duckduckgo,bing,yahoo,google").split(",")
SEARCH_ROUNDS = 2
SEARCH_RESULTS = int(os.environ.get("DR_SEARCH_RESULTS", "8"))

# A fetched document is shown to the model one page at a time.
PAGE_CHARS = int(os.environ.get("DR_PAGE_CHARS", "6000"))
# With a reader (see agent.py), a fetch returns a digest of the whole document instead of
# its first page. The reader sees at most this many characters of it.
READER_CHARS = int(os.environ.get("DR_READER_CHARS", "20000"))
USE_READER = os.environ.get("DR_READER", "1") == "1"
# Pages one web_fetch may read.
FETCH_BATCH = int(os.environ.get("DR_FETCH_BATCH", "3"))
# A "finish" is not accepted while a plan step has fewer sources read for it than this
# (counted by program from the plan step each fetch names), unless steps are running out.
MIN_SOURCES_PER_STEP = int(os.environ.get("DR_MIN_SOURCES_PER_STEP", "2"))
# How many times a "finish" is checked against the plan before it is accepted.
FINISH_REVIEWS = int(os.environ.get("DR_FINISH_REVIEWS", "1"))

# Before a report is kept, each cited line is checked against the text of its sources.
# Off by default: in its first trial it cost more than the research itself and, on long pages,
# took out detail that the page does give (see results/writing_check.md).
CHECK_REPORT = os.environ.get("DR_CHECK_REPORT", "0") == "1"
CHECK_CHARS = int(os.environ.get("DR_CHECK_CHARS", "30000"))   # source text shown per check
CHECK_LINES = int(os.environ.get("DR_CHECK_LINES", "6"))       # draft lines per check
# How much source text the judge sees for one statement in the support check.
SUPPORT_CHARS = int(os.environ.get("DR_SUPPORT_CHARS", "12000"))
FETCH_MAX_BYTES = 8_000_000
FETCH_TIMEOUT = 20   # seconds without any data
FETCH_SECONDS = 45   # seconds for a whole download

# Memory: the most recent steps stay word for word; older ones are summarised
# in groups of CHUNK_STEPS, in order.
# The terminal (task mode): how long a command may run, how much of its output is shown
# (all of it is saved to a file), and how large a file the agent may write.
COMMAND_SECONDS = int(os.environ.get("DR_COMMAND_SECONDS", "60"))
COMMAND_CHARS = int(os.environ.get("DR_COMMAND_CHARS", "4000"))
WRITE_CHARS = int(os.environ.get("DR_WRITE_CHARS", "200000"))

KEEP_RECENT = int(os.environ.get("DR_KEEP_RECENT", "6"))
CHUNK_STEPS = int(os.environ.get("DR_CHUNK_STEPS", "5"))
