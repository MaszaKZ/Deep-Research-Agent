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
# agent so that it does not grade its own writing. The agent's model was google/gemini-3.8-flash
# until 2026-12-19. On three questions this one cost half as much; its accuracy score was a little
# lower and its other scores about the same (results/models.md).
AGENT_MODEL = os.environ.get("DR_AGENT_MODEL", "deepseek/deepseek-v4.1-flash")
SUMMARY_MODEL = os.environ.get("DR_SUMMARY_MODEL", AGENT_MODEL)
# Chosen with `judge-check` on one report (results/judge_models.md): it reacted to a scrambled
# order and a missing half more than openai/gpt-4.1 did, at a lower price. It is also harsher
# on an undamaged report, and no judge has been compared with a person's scores.
JUDGE_MODEL = os.environ.get("DR_JUDGE_MODEL", "openai/gpt-6.1-terra")

# The loop stops at whichever comes first: the model says it is done, the step
# cap, or the spending cap (dollars per run, as OpenRouter reports cost).
MAX_STEPS = int(os.environ.get("DR_MAX_STEPS", "20"))
MAX_USD = float(os.environ.get("DR_MAX_USD", "0.30"))
# Cap on one `judge` command, in dollars.
JUDGE_MAX_USD = float(os.environ.get("DR_JUDGE_MAX_USD", "1.00"))

# Search backends of the ddgs package, tried in order until one answers. Each
# free backend fails some of the time, so there are several and two rounds.
# Search goes first to a search API reached with the same key as the models: OpenRouter's web
# plugin, which runs the search and returns each result's link, title and text as data. If
# that fails, or with "scrape", results are scraped from public search pages instead: free,
# but each backend refuses a good share of requests, so they are tried in turn, the ones that
# answered most often in testing first.
SEARCH_PROVIDER = os.environ.get("DR_SEARCH_PROVIDER", "api")
SEARCH_MODEL = os.environ.get("DR_SEARCH_MODEL", "openai/gpt-6-luna")   # the plugin needs a model; its reply is not used
SEARCH_ENGINE = os.environ.get("DR_SEARCH_ENGINE", "parallel")
SEARCH_MODE = os.environ.get("DR_SEARCH_MODE", "fast")   # the engine's cheapest tier; its default costs five times as much
SEARCH_BACKENDS = os.environ.get("DR_SEARCH_BACKENDS", "yahoo,google,bing,duckduckgo").split(",")
# What a call is charged if the reply does not say what it cost (dollars per token).
FALLBACK_USD_IN = float(os.environ.get("DR_FALLBACK_USD_IN", "1e-6"))
FALLBACK_USD_OUT = float(os.environ.get("DR_FALLBACK_USD_OUT", "5e-6"))
SEARCH_TIMEOUT = int(os.environ.get("DR_SEARCH_TIMEOUT", "8"))           # seconds per scraped backend
SEARCH_ROUNDS = 2
SEARCH_RESULTS = int(os.environ.get("DR_SEARCH_RESULTS", "8"))

# A fetched document is shown to the model one page at a time.
PAGE_CHARS = int(os.environ.get("DR_PAGE_CHARS", "6000"))
# With a reader (see agent.py), a fetch returns a digest of the whole document instead of
# its first page. The reader sees at most this many characters of it.
READER_TOKENS = int(os.environ.get("DR_READER_TOKENS", "3000"))   # room for a digest, reasoning included
READER_CHARS = int(os.environ.get("DR_READER_CHARS", "20000"))
USE_READER = os.environ.get("DR_READER", "1") == "1"
# Pages one web_fetch may read.
FETCH_BATCH = int(os.environ.get("DR_FETCH_BATCH", "3"))
# A "finish" is not accepted while a plan step has fewer sources read for it than this
# (counted by program from the plan step each fetch names), unless steps are running out.
# Off (0) by default. With 2, runs read three times the sources and cost three times as much,
# and no score moved (results/iteration2.md). It also counts labels, not evidence.
MIN_SOURCES_PER_STEP = int(os.environ.get("DR_MIN_SOURCES_PER_STEP", "0"))
# How many times a "finish" is checked against the plan before it is accepted.
# Off (0) by default: in five runs it sent the agent back once (results/iteration1.md).
FINISH_REVIEWS = int(os.environ.get("DR_FINISH_REVIEWS", "0"))
# After this many searches in a row with no page read, the agent is told to read one.
SEARCH_STREAK = int(os.environ.get("DR_SEARCH_STREAK", "3"))

# Before a report is kept, each cited line is checked against the text of its sources.
# Off by default: in its first trial it cost more than the research itself and, on long pages,
# took out detail that the page does give (see results/writing_check.md).
REPORT_TOKENS = int(os.environ.get("DR_REPORT_TOKENS", "12000"))   # room for the report, reasoning included
CHECK_REPORT = os.environ.get("DR_CHECK_REPORT", "0") == "1"
CHECK_CHARS = int(os.environ.get("DR_CHECK_CHARS", "30000"))   # source text shown per check
CHECK_LINES = int(os.environ.get("DR_CHECK_LINES", "6"))       # draft lines per check
# How much source text the judge sees for one statement in the support check.
SUPPORT_CHARS = int(os.environ.get("DR_SUPPORT_CHARS", "12000"))
FETCH_MAX_BYTES = 8_000_000
FETCH_TIMEOUT = 20   # seconds without any data
FETCH_SECONDS = 45   # seconds for a whole download

# How long a server of outside tools (mcp_client.py) may take to start, or to answer a call.
MCP_SECONDS = int(os.environ.get("DR_MCP_SECONDS", "60"))

# Memory: the most recent steps stay word for word; older ones are summarised
# in groups of CHUNK_STEPS, in order.
# The terminal (task mode): how long a command may run, how much of its output is shown
# (all of it is saved to a file), and how large a file the agent may write.
COMMAND_SECONDS = int(os.environ.get("DR_COMMAND_SECONDS", "60"))
COMMAND_CHARS = int(os.environ.get("DR_COMMAND_CHARS", "4000"))
WRITE_CHARS = int(os.environ.get("DR_WRITE_CHARS", "200000"))

KEEP_RECENT = int(os.environ.get("DR_KEEP_RECENT", "6"))
CHUNK_STEPS = int(os.environ.get("DR_CHUNK_STEPS", "5"))
# Room for one summary, reasoning included; the summary itself is at most 120 words. A model that
# reasons at length (deepseek-v4.1-flash) can spend it all and return nothing: it did so with 600,
# and on two of three summaries with 3000. It is a ceiling, so room that is not used is not paid for.
SUMMARY_TOKENS = int(os.environ.get("DR_SUMMARY_TOKENS", "6000"))
