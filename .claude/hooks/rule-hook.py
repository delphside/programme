#!/usr/bin/env python3
"""rule-hook.py — shows Claude the rules of a step at the moment it takes the step.

Claude Code runs it before each shell, agent and connector call (PreToolUse),
and at the session's start after a summary (SessionStart, source `compact`).
delphside/programme#432 `design.md` is its design, `test-design.md` its tests.

**It refuses once, so the rules are read before the act.** The first call of an
agent that fires a trigger of `config/rules/triggers.toml` is refused, and told
that trigger's rules from `config/rules/rules.toml`. The same call then
goes through, and so does every later one that fires only triggers already
shown. The main thread and each subagent count apart. A summary of the main
thread makes its triggers due again. It judges no text.

The rules are the refusal's added context, not its reason. Where two hooks refuse
one call, as `comment-check.sh` may, Claude Code passes on one's reason and the
added context of both (tried on 2.1.358, 2026-12-27).

**What fires a trigger** is the list `fires-on` in its entry, which the head of
`triggers.toml` describes. A command counts where the shell would run it: words
in quotes, a comment or a heredoc start none. `git commit` also fires each
trigger whose `paths` match a changed file of the repository it commits to,
staged or not, or a file the same call names, which it may be about to change:
a file changed by a shell command loads no path rule.

**It never stops the work.** Whatever fails, a missing register included, lets
the call through with a note that says so, once for each agent. It exits 0
always, because Claude Code reads exit 2 as a refusal. It stops itself after
`RULE_HOOK_SECONDS` (5), and makes no network call.

Its state is a folder for each session under `RULE_HOOK_STATE` (the system's
temporary folder), private to the user, with one empty file for each trigger an
agent has been shown: calls made side by side cannot lose each other's mark, and
no text of a call is kept.
"""

import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[2] / "config" / "rules"
MAIN = "main"
OPEN, CLOSE = ["("], [")"]
# Claude Code shows only the head of a hook's output over about 10,000 characters.
MOST = 8000
ANSI = re.compile(r"\$'((?:[^'\\]|\\.)*)'", re.S)
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([^\s'\"<>|;&()]+)\1")
# Words that stand before a command and run it, each with the pattern of what it takes first.
BEFORE = re.compile(
    r"(?:(?:if|then|elif|else|while|until|do|time|exec|command|nohup|!|\{) "
    r"|(?:bash|sh|python3?) (?=[^-\s])|xargs (?:-[aEILnPs] \S+ |-\S+ )*|nice (?:-n \S+ |-\S+ )*"
    r"|[A-Za-z_]\w*=\S* "
    r"|env (?:-u \S+ |-\S+ )*|sudo (?:-[ugh] \S+ |-\S+ )*|timeout (?:-[sk] \S+ |-\S+ )*\S+ )+")


class Late(Exception):
    """The hook's own deadline was reached."""


# --- reading a shell command -------------------------------------------------

def commands(text):
    """Each simple command the shell would run in `text`, as its list of words; `OPEN` and `CLOSE`
    stand round what runs in a shell of its own, whose `cd` ends with it.

    It reads only what tells a command from text that mentions one, and never
    fails: what it cannot read becomes a word."""
    found = []
    i = 0
    while i < len(text):        # again after a bracket that closes nothing
        i = scan(text, i, found)
    return found


def subshell(text, i, found):
    """Read what a bracket before `i` opens, and say where it ends."""
    found.append(OPEN)
    i = scan(text, i, found)
    found.append(CLOSE)
    return i


def scan(text, i, found):
    """Read commands from `i` into `found`, to the bracket that closes this level or the end, and
    say where that is. `$(…)` and `(…)` are each read by a scan of their own, so a quote, a comment
    or a heredoc inside one is over when it is."""
    words, word, heredocs = [], None, []

    def end_word():
        nonlocal word
        if word is not None:
            words.append(word)
        word = None

    def end_command():
        end_word()
        if words:
            found.append(words[:])
        words.clear()

    while i < len(text):
        c = text[i]
        if c == "\\":
            if text[i + 1:i + 2] != "\n":
                word = (word or "") + text[i + 1:i + 2]
            i += 2
        elif m := ANSI.match(text, i):
            word, i = (word or "") + m[1], m.end()
        elif c == "'":
            end = text.find("'", i + 1)
            end = len(text) if end < 0 else end
            word = (word or "") + text[i + 1:end]
            i = end + 1
        elif c == '"':
            word, i = word or "", i + 1
            while i < len(text) and text[i] != '"':
                if text[i] == "\\":
                    word += text[i + 1:i + 2]
                    i += 2
                elif text.startswith("$(", i):
                    i = subshell(text, i + 2, found)
                    word += "$()"
                else:
                    word += text[i]
                    i += 1
            i += 1
        elif text.startswith("$(", i):
            i = subshell(text, i + 2, found)
            word = (word or "") + "$()"
        elif c == "`":
            end = text.find("`", i + 1)
            end = len(text) if end < 0 else end
            found += [OPEN, *commands(text[i + 1:end]), CLOSE]
            word, i = (word or "") + "$()", end + 1
        elif c == "#" and word is None:
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
        elif text.startswith("<<<", i):
            end_word()
            i += 3
        elif m := HEREDOC.match(text, i):
            end_word()
            heredocs.append(m[2].replace("\\", ""))
            i = m.end()
        elif c == "\n":
            end_command()
            i += 1
            for mark in heredocs:
                close = re.compile(rf"^[ \t]*{re.escape(mark)}[ \t]*$", re.M).search(text, i)
                i = close.end() if close else len(text)
            heredocs = []
        elif c == "(":
            end_command()
            i = subshell(text, i + 1, found)
        elif c == ")":
            end_command()
            return i + 1
        elif c in ";&|":
            # `2>&1` and `&>` are redirections, not the end of a command.
            if c == "&" and (text[i - 1:i] in ("<", ">") or text[i + 1:i + 2] == ">"):
                end_word()
            else:
                end_command()
            i += 1
        elif c in " \t\r<>":
            end_word()
            i += 1
        else:
            word = (word or "") + c
            i += 1
    end_command()
    return i


def line_of(words):
    """A command's words as one line to match: what only comes before it is dropped, its program's
    folder too, and a word that holds text is cut at its first space."""
    line = " ".join(w if w == w.split(None, 1)[:1][0] else w.split(None, 1)[0] + "…"
                    for w in words if w.strip())
    line = BEFORE.sub("", line + " ", count=1).strip() if BEFORE.match(line + " ") else line
    program, space, rest = line.partition(" ")
    return program.rpartition("/")[2] + space + rest


# --- which triggers a call fires ---------------------------------------------

class Call:
    def __init__(self, data):
        self.tool = str(data.get("tool_name") or "")
        given = data.get("tool_input")
        given = given if isinstance(given, dict) else {}
        self.folder = Path(str(data.get("cwd") or os.getcwd()))
        self.lines, self.commits = [], []
        if self.tool == "Bash":
            self.text = str(given.get("command") or "")
            outer = []
            for words in commands(self.text):
                if words is OPEN:
                    outer.append(self.folder)
                    continue
                if words is CLOSE:
                    self.folder = outer.pop()
                    continue
                line = line_of(words)
                if m := re.match(r"cd (\S+)", line):
                    self.folder = self.folder / os.path.expanduser(m[1])
                self.lines.append((line, self.folder))
        else:
            self.text = json.dumps(given, ensure_ascii=False)
        self._held = None

    def held(self):
        """The call's text, and that of each file its `--input` or `@FILE` names, where it can be read."""
        if self._held is None:
            self._held = self.text
            for line, folder in self.lines:
                for name in re.findall(r"--input[ =](\S+)|[ =]@(\S+)", line):
                    path = folder / (name[0] or name[1])
                    try:
                        if path.exists() and not path.is_dir():
                            with open(path, encoding="utf-8", errors="replace") as h:
                                self._held += "\n" + h.read(1_000_000)
                    except OSError:
                        pass        # the call's own text still tells
        return self._held


def fired(call, triggers):
    """The ids of the triggers this call fires, in the register's order."""
    seen = {}

    def fires(name):
        if name not in seen:
            seen[name] = False      # an entry that leads back to itself fires nothing
            seen[name] = any(noticed(e) for e in triggers[name].get("fires-on", []))
        return seen[name]

    def noticed(entry):
        if "tool" in entry:
            on = re.fullmatch(entry["tool"], call.tool)
        elif "command" in entry:
            on = any(re.match(entry["command"], line) for line, _ in call.lines)
        else:
            on = fires(entry["trigger"])
        return bool(on) and ("holds" not in entry or bool(re.search(entry["holds"], call.held())))

    out = {name for name in triggers if fires(name)}
    by_path = {name: [glob(p) for p in t["paths"]] for name, t in triggers.items() if "paths" in t}
    if by_path:
        for line, folder in call.lines:
            if m := re.match(r"git((?: -[Cc] \S+| --\S+)*) commit(?: |$)", line):
                for where in re.findall(r"-C (\S+)", m[1]):
                    folder = folder / os.path.expanduser(where)
                files = changed(folder) + [w for named, _ in call.lines for w in named.split(" ")]
                out |= {n for n, globs in by_path.items() if any(g.fullmatch(f) for g in globs for f in files)}
    return [name for name in triggers if name in out]


def glob(pattern):
    """A path pattern as Claude Code's path rules read it: `**/` is any folders, `*` stays in one.
    rules.py refuses the forms this does not know, braces and brackets."""
    parts = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(parts.get(p) or re.escape(p) for p in re.split(r"(\*\*/|\*\*|\*|\?)", pattern)))


def changed(folder):
    """Each changed or new file of the repository, from its top; none where it is no repository."""
    run = subprocess.run(["git", "--no-optional-locks", "-C", str(folder), "status", "--porcelain", "-z",
                          "--untracked-files=all", "--no-renames"], capture_output=True, text=True, errors="replace")
    return [entry[3:] for entry in run.stdout.split("\0") if entry] if run.returncode == 0 else []


# --- what this agent has been shown ------------------------------------------

class Shown:
    def __init__(self, data):
        def safe(value):
            return re.sub(r"[^\w-]", "_", str(value))[:100]
        root = Path(os.environ.get("RULE_HOOK_STATE") or tempfile.gettempdir()) / f"rule-hook-{os.getuid()}"
        self.folder = root / safe(data.get("session_id") or os.getppid())
        self.agent = safe(data.get("agent_id") or MAIN)
        self.root = root

    def has(self, name):
        return (self.folder / self.agent / name).exists()

    def first(self, name):
        """Mark it as shown to this agent: true the first time only."""
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = os.lstat(self.root)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError(f"{self.root} is not a private folder of this user")
        (self.folder / self.agent).mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            os.close(os.open(self.folder / self.agent / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            return False
        return True

    def forget(self):
        if (self.folder / MAIN).exists():
            shutil.rmtree(self.folder / MAIN)


# --- what is said ------------------------------------------------------------

def read(name):
    with open(CONFIG / name, "rb") as h:
        return tomllib.load(h)


WHY = "The rule hook held this call once, so that the rules for this step are read before it."


def told(names, triggers, rules):
    out = []
    for name in names:
        t = triggers[name]
        out.append(f"\nThese rules apply {t['means']}.")
        if "skill" in t:
            out.append(f"The `{t['skill']}` skill holds the procedure: load it where you have not.")
        for r in rules.values():
            if name in (r["when"] if isinstance(r["when"], list) else [r["when"]]):
                out.append(f"- {r['rule']}")
                out += [f"  - {case}" for case in r.get("cases", [])]
    return "\n".join(out)


def say(event="PreToolUse", **fields):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, **fields}}))


def late(*_):
    raise Late("it reached its own time limit")


def main():
    shown, event = None, "PreToolUse"
    try:
        signal.signal(signal.SIGALRM, late)
        signal.setitimer(signal.ITIMER_REAL, float(os.environ.get("RULE_HOOK_SECONDS") or 5))
        data = json.load(sys.stdin)
        shown = Shown(data)
        event = data.get("hook_event_name") or event
        if event == "SessionStart":
            if data.get("source") == "compact":
                shown.forget()
            return
        triggers = read("triggers.toml")
        names = fired(Call(data), triggers)
        if names:
            rules = read("rules.toml")
            said = {n: told([n], triggers, rules) for n in names}
            # From here the deadline is off: a trigger marked and not shown would be lost.
            signal.setitimer(signal.ITIMER_REAL, 0)
            due, more, size = [], False, 0
            for n in names:
                if shown.has(n):
                    continue
                if due and size + len(said[n]) > MOST:
                    more = True
                elif shown.first(n):
                    due.append(said[n])
                    size += len(said[n])
            if due:
                then = ("Make the same call again for the rest of its rules." if more
                        else "The same call will now go through.")
                say(permissionDecision="deny", permissionDecisionReason=f"{WHY} They are in this hook's added context.",
                    additionalContext="\n".join(
                        [f"{WHY} Read them, and change the call where they ask. {then}", *due]))
    except Exception as e:      # whatever it is, the call goes through and the session is told
        signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            again = shown is not None and not shown.first("a-failure-was-told")
        except OSError:
            again = False
        if not again:
            say(event, additionalContext="The rule hook failed, so this call was let through with no rules shown "
                f"({type(e).__name__}: {e}). The rules are in {CONFIG}/rules.toml.")


if __name__ == "__main__":
    main()
    sys.exit(0)
