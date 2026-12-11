"""Which commands the agent may run: allow, ask the person, or refuse.

The agent proposes a shell command as text. Before anything runs, the command
is split into its parts (at ; | && and the like) and each part is judged:

- refuse: commands that reach outside the working folder to change things, take
  over the machine, talk to the network, read secrets, or start another shell
  that would hide what is run. The person is not asked; the agent is told no.
- allow: commands that only read, on paths inside the working folder.
- ask: everything else, which includes running a program. The person sees the
  command and the agent's reason, and says yes, no, or always for that program.

The command is read the way the shell that will run it reads it. That matters:
the Windows shell does not treat single quotes as quotes, does treat ; , and =
as spaces, and has an escape character (^) that can spell a program's name in
pieces. A filter that read a Windows command line by POSIX rules would pass
commands it believes are quoted text.

This is a filter on text, not a sandbox. A program the person approves (a
Python script, say) can do whatever that person's account can do. What the
filter gives is that nothing runs unseen, and that the common ways of doing
damage are stopped before the question is even put.
"""
import fnmatch
import os
import re
import shlex
from pathlib import Path

ALLOW, ASK, DENY = "allow", "ask", "deny"
WINDOWS = os.name == "nt"

# Programs that only show things. LISTERS show names, not contents.
LISTERS = {"ls", "dir", "tree", "echo", "pwd", "cd", "chdir", "where", "which", "du", "stat", "file", "rem", "true"}
READ_ONLY = LISTERS | {"cat", "type", "head", "tail", "wc", "grep", "egrep", "findstr", "find", "sort", "uniq",
                       "cut", "more", "less", "diff"}
GIT_READS = {"status", "log", "diff", "show"}
GIT_BRANCH_FLAGS = {"-a", "-r", "-v", "-vv", "--list", "--show-current", "--all", "--remotes"}
PIP_READS = {"list", "show", "freeze", "--version"}
INLINE_CODE = {"-c", "-e", "-m", "--eval", "--command", "-command", "-encodedcommand"}
_SHELL = "a shell or launcher inside the command would hide what is run"
_WEB = "the web is reached with web_fetch, not from the shell"
REFUSED = {
    "sudo": "it asks for administrator rights", "su": "it switches user", "runas": "it switches user",
    "shutdown": "it turns the machine off", "reboot": "it restarts the machine", "halt": "it stops the machine",
    "poweroff": "it turns the machine off", "format": "it erases a disk", "diskpart": "it changes disks",
    "fdisk": "it changes disks", "dd": "it writes raw to disks", "reg": "it edits the registry",
    "regedit": "it edits the registry", "sc": "it changes system services", "net": "it changes accounts and shares",
    "net1": "it changes accounts and shares", "netsh": "it changes network settings",
    "bcdedit": "it changes how the machine starts", "takeown": "it changes file ownership",
    "icacls": "it changes file permissions", "cacls": "it changes file permissions",
    "chown": "it changes file ownership", "chmod": "it changes file permissions",
    "schtasks": "it schedules programs to run later", "crontab": "it schedules programs to run later",
    "at": "it schedules programs to run later", "systemctl": "it changes system services",
    "service": "it changes system services", "launchctl": "it changes system services",
    "setx": "it changes environment variables for good", "mklink": "it makes a link that can point outside the folder",
    "subst": "it remaps drives", "ln": "it makes a link that can point outside the folder",
    "ssh": "it opens a connection to another machine", "scp": "it copies files to another machine",
    "sftp": "it copies files to another machine", "ftp": "it copies files to another machine",
    "nc": "it opens raw network connections", "ncat": "it opens raw network connections",
    "netcat": "it opens raw network connections", "telnet": "it opens raw network connections",
    "curl": _WEB, "wget": _WEB, "invoke-webrequest": _WEB, "iwr": _WEB, "certutil": _WEB, "bitsadmin": _WEB,
    "powershell": _SHELL, "pwsh": _SHELL, "cmd": _SHELL, "bash": _SHELL, "sh": _SHELL, "zsh": _SHELL, "wsl": _SHELL,
    "start": _SHELL, "call": _SHELL, "forfiles": _SHELL, "wmic": _SHELL, "mshta": _SHELL, "rundll32": _SHELL,
    "regsvr32": _SHELL, "wscript": _SHELL, "cscript": _SHELL, "msiexec": _SHELL, "xargs": _SHELL,
    "nohup": _SHELL, "env": "it prints environment variables, which can hold secrets, or runs another program",
    "eval": "it runs text as a command", "exec": "it replaces the shell", "source": "it runs a file as shell commands",
    "printenv": "it prints environment variables, which can hold secrets",
}
DELETERS = {"rm", "del", "erase", "rmdir", "rd"}
MOVERS = {"cd", "chdir", "pushd"}
SECRET_NAME = re.compile(r"(key|token|secret|passw|credential)", re.I)
SECRET_FILES = [".ssh", ".aws", ".gnupg", ".env", ".env.local", ".netrc", ".git-credentials", "id_rsa",
                "id_rsa.pub", "id_ed25519", "credentials"]
SECRET_PATH = re.compile(r"(^|[\\/])(\.ssh|\.aws|\.gnupg|\.env(\.\w+)?|\.netrc|\.git-credentials|id_rsa\w*|id_ed25519\w*|credentials)($|[\\/])", re.I)
VARIABLE = re.compile(r"%(\w+)%|!(\w+)!|\$\{?(\w+)\}?|\$env:(\w+)", re.I)
WORST = {ALLOW: 0, ASK: 1, DENY: 2}


def scrubbed_env(env=None):
    """The environment a command is given: nothing whose name suggests a secret."""
    return {k: v for k, v in (os.environ if env is None else env).items() if not SECRET_NAME.search(k)}


def _windows_tokens(command):
    """Words and operators as cmd.exe sees them: only double quotes quote; ; , = count as
    spaces; & | ( ) separate commands; < and > are redirections."""
    command = re.sub(r"\d?>&\d", " ", command)   # 2>&1 joins two streams; it names no file
    tokens, word, quoted = [], "", False
    for ch in command:
        redirect = bool(word) and set(word) <= set("<>")
        if ch == '"':
            quoted = not quoted
            if redirect:
                tokens.append(word)
                word = ""
            word += ch
        elif quoted:
            word += ch
        elif ch in "&|()":
            if word:
                tokens.append(word)
            tokens.append(ch)
            word = ""
        elif ch in "<>":
            if redirect:
                word += ch
            else:
                if word and not word.isdigit():   # in 2> the digit belongs to the redirection
                    tokens.append(word)
                word = ch
        elif ch in " \t;,=":
            if word:
                tokens.append(word)
            word = ""
        else:
            if redirect:
                tokens.append(word)
                word = ""
            word += ch
    if quoted:
        raise ValueError("a quotation mark is not closed")
    if word:
        tokens.append(word)
    return tokens


def split(command, windows=WINDOWS):
    """The command as the shell will see it: a list of parts (at ; | & and the like), each a
    list of words. A redirection is a word made of < and >, and the word after it is its file."""
    if windows:
        tokens = _windows_tokens(command)
    else:
        lexer = shlex.shlex(command, posix=False, punctuation_chars=";|&<>()")
        lexer.whitespace_split = True
        tokens = list(lexer)
    parts, current = [], []
    for token in tokens:
        if set(token) <= set(";|&()"):
            if current:
                parts.append(current)
            current = []
        else:
            current.append(token)
    if current:
        parts.append(current)
    return parts


def _is_redirect(word):
    return bool(word) and set(word) <= set("<>")


def program_of(words, windows=WINDOWS):
    """The program a part runs, lower-cased, without folder, quotes or .exe; and the words after it."""
    kept, skip = [], False
    for w in words:                      # a redirection and its file are not arguments
        if skip:
            skip = False
        elif _is_redirect(w):
            skip = True
        else:
            kept.append(w)
    while not windows and kept and re.fullmatch(r"\w+=.*", kept[0]):  # VAR=value before the program (POSIX)
        kept = kept[1:]
    if not kept:
        return "", []
    name = re.split(r"[\\/]", kept[0].replace('"', "").replace("'", ""))[-1].lower()
    return re.sub(r"\.(exe|cmd|bat|com)$", "", name), kept[1:]


def _is_flag(word, windows=WINDOWS):
    return word.startswith("-") or (windows and re.fullmatch(r"/[A-Za-z?]{1,2}(:.*)?", word) is not None)


def outside(word, workdir, windows=WINDOWS):
    """Does this word name a path that is not inside the working folder?"""
    w = word.strip("\"'")
    if not w or _is_flag(w, windows) or w in {".", "./", ".\\"}:
        return False
    if w.startswith("~") or VARIABLE.search(w):
        return True
    if re.match(r"^[A-Za-z]:(?![\\/])", w):   # c: or c:name is relative to that drive's own current folder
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


def _names_a_secret(word):
    w = word.strip("\"'")
    if SECRET_PATH.search(w):
        return True
    for piece in re.split(r"[\\/]", w.lower()):   # a pattern that would match a secret file
        if any(c in piece for c in "*?[") and any(fnmatch.fnmatchcase(n, piece) for n in SECRET_FILES):
            return True
    return False


def _part(words, workdir, allowed, own, windows):
    """(decision, why, program) for one part of a command line."""
    program, rest = program_of(words, windows)
    if not program:
        return ALLOW, "", ""
    if "%" in program or "$" in program or "!" in program:
        return DENY, f"`{words[0]}` hides which program is run behind a variable", program
    if program in REFUSED or program.startswith("mkfs"):
        return DENY, f"`{program}` is not run: {REFUSED.get(program, 'it erases a disk')}", program
    if program == "set" and not rest:
        return DENY, "`set` alone prints environment variables, which can hold secrets", program
    if program == "git" and rest[:1] in (["push"], ["remote"], ["config"], ["clone"], ["fetch"], ["pull"]):
        return DENY, f"`git {rest[0]}` is not run: it reaches or reconfigures things outside this folder", program
    for w in words:
        for found in VARIABLE.finditer(w):
            if SECRET_NAME.search(next(g for g in found.groups() if g)):
                return DENY, f"`{w}` reads a variable that can hold a secret", program
    redirected = any(_is_redirect(w) for w in words)
    if program not in LISTERS or redirected:
        for w in words[1:]:
            if _names_a_secret(w):
                return DENY, f"`{w}` names, or would match, a place where secrets are kept", program
    away = [w for w in words[1:] if not _is_redirect(w) and outside(w, workdir, windows)]
    written = [words[i + 1].strip("\"'") for i, w in enumerate(words[:-1]) if _is_redirect(w) and ">" in w]
    writes = any(_is_redirect(w) and ">" in w for w in words)
    reads_only = (program in READ_ONLY
                  or (program == "git" and rest[:1] and rest[0] in GIT_READS
                      and not any(a.startswith(("--output", "-o")) for a in rest))
                  or (program == "git" and rest[:1] == ["branch"] and all(a in GIT_BRANCH_FLAGS for a in rest[1:]))
                  or (program == "pip" and rest[:1] and rest[0] in PIP_READS)
                  or (program in {"python", "py", "python3"} and rest in (["--version"], ["-V"])))
    if program in MOVERS and away:
        return DENY, f"`{program}` would leave the working folder, and what follows would act out there", program
    if program in DELETERS:
        flags = "".join(w.lower() for w in rest if _is_flag(w, windows))
        targets = [w.strip("\"'").rstrip("\\/") for w in rest if not _is_flag(w, windows)]
        sweeping = any(t in {".", "*", "*.*", "~", ""} or t.endswith(("/*", "\\*")) for t in targets)
        if away or sweeping:
            return DENY, f"`{program}` here would delete outside the working folder or everything in it", program
        if "r" in flags or "s" in flags or program in {"rmdir", "rd"}:
            return ASK, "it deletes a folder and what is in it", program
        return ASK, "it deletes files", program
    if away and (writes or not reads_only):
        return DENY, f"`{away[0]}` is outside the working folder, and this command could change it", program
    if away:
        return ASK, f"it reads `{away[0]}`, which is outside the working folder", program
    for t in written:                       # > or >> onto a file that was here before the agent
        if t.lower() in {"nul", "/dev/null"}:
            continue
        try:
            target = (Path(workdir) / t).resolve()
        except (OSError, ValueError):
            return DENY, f"`{t}` is not a usable file name", program
        if target.exists() and target not in own:
            return ASK, f"it writes over `{t}`, a file that was here before the agent started", program
    if reads_only and program == "find" and any(w in {"-delete", "-exec", "-execdir", "-ok", "-fprint"} for w in rest):
        return ASK, "`find` is asked to act on what it finds", program
    if reads_only:
        return ALLOW, "", program
    if program in allowed:
        # Approving a program in advance approves running its files, not code written on the line.
        if any(w.lower() in INLINE_CODE for w in rest):
            return ASK, f"it runs `{program}` with code or a module given on the command line", program
        return ALLOW, "", program
    return ASK, f"it runs `{program}`", program


def classify_full(command, workdir, allowed=(), own=(), windows=WINDOWS):
    """(decision, why, program): `program` is the one the decision is about."""
    if not isinstance(command, str) or not command.strip():
        return DENY, "the command is empty", ""
    if "\n" in command.strip() or "\r" in command.strip():
        return DENY, "a command is one line; put a longer program in a file with write_file and run that", ""
    if "`" in command or "$(" in command or "<(" in command:
        return DENY, "a command inside a command would hide what is run; run the inner command first", ""
    if windows and "^" in command:
        return DENY, "the ^ escape character can spell a command in pieces; write the command plainly", ""
    try:
        parts = split(command, windows)
    except ValueError as e:
        return DENY, f"the command could not be read ({e})", ""
    allowed = {a.lower() for a in allowed}
    own = {Path(o).resolve() for o in own}
    decision, why, program = ALLOW, "", ""
    for words in parts:
        d, w, prog = _part(words, workdir, allowed, own, windows)
        if WORST[d] > WORST[decision]:
            decision, why, program = d, w, prog
    return decision, why, program


def classify(command, workdir, allowed=(), own=(), windows=WINDOWS):
    """(decision, why) for a command line. `allowed` names programs the person has approved;
    `own` lists files the agent itself created, which it may write over without asking."""
    return classify_full(command, workdir, allowed, own, windows)[:2]
