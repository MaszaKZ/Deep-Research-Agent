"""Which commands the agent may run: allow, ask the person, or refuse.

The agent proposes a shell command as text. Before anything runs, the command
is split into its parts (at ; | && and the like) and each part is judged:

- refuse: commands that reach outside the working folder to change things, take
  over the machine, talk to the network, read secrets, or start another shell
  that would hide what is run. The person is not asked; the agent is told no.
- allow: commands that only read, on paths inside the working folder.
- ask: everything else, which includes running a program. The person sees the
  command and the agent's reason, and says yes, no, or always for that program.

This is a filter on text, not a sandbox. A program the person approves (a
Python script, say) can do whatever that person's account can do. What the
filter gives is that nothing runs unseen, and that the common ways of doing
damage are stopped before the question is even put.
"""
import os
import re
import shlex
from pathlib import Path

ALLOW, ASK, DENY = "allow", "ask", "deny"

READ_ONLY = {"ls", "dir", "cat", "type", "head", "tail", "wc", "grep", "egrep", "findstr", "find", "sort",
             "uniq", "cut", "echo", "pwd", "cd", "tree", "more", "less", "file", "stat", "du", "diff", "date",
             "where", "which", "rem", "true"}
READ_ONLY_FORMS = {"git": {"status", "log", "diff", "show", "branch"},
                   "pip": {"list", "show", "freeze", "--version"},
                   "python": {"--version", "-V"}}
REFUSED = {
    "sudo": "it asks for administrator rights", "su": "it switches user", "runas": "it switches user",
    "shutdown": "it turns the machine off", "reboot": "it restarts the machine", "halt": "it stops the machine",
    "poweroff": "it turns the machine off", "format": "it erases a disk", "diskpart": "it changes disks",
    "fdisk": "it changes disks", "dd": "it writes raw to disks", "reg": "it edits the registry",
    "regedit": "it edits the registry", "sc": "it changes system services", "net": "it changes accounts and shares",
    "netsh": "it changes network settings", "bcdedit": "it changes how the machine starts",
    "takeown": "it changes file ownership", "icacls": "it changes file permissions",
    "chown": "it changes file ownership", "chmod": "it changes file permissions",
    "schtasks": "it schedules programs to run later", "crontab": "it schedules programs to run later",
    "at": "it schedules programs to run later", "systemctl": "it changes system services",
    "service": "it changes system services", "launchctl": "it changes system services",
    "ssh": "it opens a connection to another machine", "scp": "it copies files to another machine",
    "sftp": "it copies files to another machine", "ftp": "it copies files to another machine",
    "nc": "it opens raw network connections", "ncat": "it opens raw network connections",
    "netcat": "it opens raw network connections", "telnet": "it opens raw network connections",
    "curl": "the web is reached with web_fetch, not from the shell",
    "wget": "the web is reached with web_fetch, not from the shell",
    "invoke-webrequest": "the web is reached with web_fetch, not from the shell",
    "iwr": "the web is reached with web_fetch, not from the shell",
    "powershell": "a shell inside the command would hide what is run", "pwsh": "a shell inside the command would hide what is run",
    "cmd": "a shell inside the command would hide what is run", "bash": "a shell inside the command would hide what is run",
    "sh": "a shell inside the command would hide what is run", "zsh": "a shell inside the command would hide what is run",
    "wsl": "a shell inside the command would hide what is run", "eval": "it runs text as a command",
    "exec": "it replaces the shell", "source": "it runs a file as shell commands",
    "printenv": "it prints environment variables, which can hold secrets",
    "env": "it prints environment variables, which can hold secrets",
    "mkfs": "it erases a disk",
}
DELETERS = {"rm", "del", "erase", "rmdir", "rd"}
SECRET_NAME = re.compile(r"(key|token|secret|passw|credential)", re.I)
SECRET_PATH = re.compile(r"(^|[\\/])(\.ssh|\.aws|\.gnupg|\.env(\.\w+)?|\.netrc|\.git-credentials|id_rsa\w*|id_ed25519\w*|credentials)($|[\\/])", re.I)
VARIABLE = re.compile(r"%(\w+)%|\$\{?(\w+)\}?|\$env:(\w+)", re.I)
WORST = {ALLOW: 0, ASK: 1, DENY: 2}


def scrubbed_env(env=None):
    """The environment a command is given: nothing whose name suggests a secret."""
    return {k: v for k, v in (os.environ if env is None else env).items() if not SECRET_NAME.search(k)}


def split(command):
    """The command as a list of parts, each a list of words; and whether it uses substitution."""
    lexer = shlex.shlex(command, posix=False, punctuation_chars=";|&<>()")
    lexer.whitespace_split = True
    parts, current = [], []
    for token in lexer:
        if set(token) <= set(";|&()"):
            if current:
                parts.append(current)
            current = []
        else:
            current.append(token)
    if current:
        parts.append(current)
    return parts


def program_of(words):
    """The program a part runs, lower-cased, without folder or .exe; and the words after it."""
    words = [w for w in words if not set(w) <= set("<>")]
    while words and re.fullmatch(r"\w+=.*", words[0]):  # VAR=value before the program
        words = words[1:]
    if not words:
        return "", []
    name = re.split(r"[\\/]", words[0].strip("\"'"))[-1].lower()
    return re.sub(r"\.(exe|cmd|bat|com)$", "", name), words[1:]


def _is_flag(word):
    return word.startswith("-") or (os.name == "nt" and re.fullmatch(r"/[A-Za-z?]{1,2}(:.*)?", word) is not None)


def outside(word, workdir):
    """Does this word name a path that is not inside the working folder?"""
    w = word.strip("\"'")
    if not w or _is_flag(w) or w in {".", "./", ".\\"}:
        return False
    if w.startswith("~") or VARIABLE.search(w):
        return True
    looks_like_path = bool(re.match(r"^([A-Za-z]:|[\\/])", w)) or ".." in re.split(r"[\\/]", w)
    if not looks_like_path:
        return False
    try:
        base = Path(workdir).resolve()
        target = (base / w).resolve() if not Path(w).is_absolute() else Path(w).resolve()
        return base != target and base not in target.parents
    except (OSError, ValueError):
        return True


def _part(words, workdir, allowed):
    program, rest = program_of(words)
    if not program:
        return ALLOW, ""
    if program in REFUSED or program.startswith("mkfs"):
        return DENY, f"`{program}` is not run: {REFUSED.get(program, 'it erases a disk')}"
    if program == "set" and not rest:
        return DENY, "`set` alone prints environment variables, which can hold secrets"
    if program == "git" and rest[:1] in (["push"], ["remote"], ["config"], ["clone"], ["fetch"], ["pull"]):
        return DENY, f"`git {rest[0]}` is not run: it reaches or reconfigures things outside this folder"
    for w in words:
        if SECRET_PATH.search(w.strip("\"'")):
            return DENY, f"`{w}` names a place where secrets are kept"
        for found in VARIABLE.finditer(w):
            if SECRET_NAME.search(next(g for g in found.groups() if g)):
                return DENY, f"`{w}` reads a variable that can hold a secret"
    away = [w for w in words[1:] if outside(w, workdir)]
    writes = any(set(w) <= set("<>") and ">" in w for w in words)
    reads_only = program in READ_ONLY or (rest[:1] and rest[0] in READ_ONLY_FORMS.get(program, ()))
    if program in DELETERS:
        flags = "".join(w.lower() for w in rest if _is_flag(w))
        targets = [w.strip("\"'") for w in rest if not _is_flag(w)]
        sweeping = any(t in {".", "*", "*.*", "/", "\\", "~"} or t.endswith(("/*", "\\*")) for t in targets)
        if away or sweeping:
            return DENY, f"`{program}` here would delete outside the working folder or everything in it"
        if "r" in flags or "s" in flags or program in {"rmdir", "rd"}:
            return ASK, "it deletes a folder and what is in it"
        return ASK, "it deletes files"
    if away and (writes or not reads_only):
        return DENY, f"`{away[0]}` is outside the working folder, and this command could change it"
    if away:
        return ASK, f"it reads `{away[0]}`, which is outside the working folder"
    if reads_only and program == "find" and any(w in {"-delete", "-exec", "-execdir", "-ok"} for w in rest):
        return ASK, "`find` is asked to act on what it finds"
    if reads_only or program in allowed:
        return ALLOW, ""
    return ASK, f"it runs `{program}`"


def classify(command, workdir, allowed=()):
    """(decision, why) for a command line. `allowed` names programs the person has approved."""
    if not isinstance(command, str) or not command.strip():
        return DENY, "the command is empty"
    if "\n" in command.strip() or "\r" in command.strip():
        return DENY, "a command is one line; put a longer program in a file with write_file and run that"
    if "`" in command or "$(" in command or "<(" in command:
        return DENY, "a command inside a command would hide what is run; run the inner command first"
    try:
        parts = split(command)
    except ValueError as e:
        return DENY, f"the command could not be read ({e})"
    allowed = {a.lower() for a in allowed}
    decision, why = ALLOW, ""
    for words in parts:
        d, w = _part(words, workdir, allowed)
        if WORST[d] > WORST[decision]:
            decision, why = d, w
    return decision, why
