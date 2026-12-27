#!/usr/bin/env python3
"""rules.py — the rule register: checks it, and fills every other statement of a rule from it.

    scripts/docs/rules.py --check   # exit 1 when the register is wrong or anything derived from it is stale
    scripts/docs/rules.py --write   # fill every block and skill description from the register
    scripts/docs/rules.py --list    # each rule with its trigger, its level and what enforces it

The register is `config/rules/rules.toml`, one table per rule, and
`config/rules/triggers.toml`, one table per time at which rules apply. The
fields are described at the head of each file. It is the master: a rule's
wording is changed there and nowhere else (delphside/programme#432).

A numbered document, a skill or `CLAUDE.md` holds a rule between two comments
that GitHub does not show, each on a line of its own:

    <!-- rule: ID -->                  one rule, at its home in a numbered document
    <!-- /rule -->

    <!-- rules when: TRIGGER -->       every rule of a trigger, each linked to its home,
    <!-- /rules -->                    in CLAUDE.md or a skill

A comment inside a code fence is an example and is left alone. A rule's home is
found from its block, so the register names no section. The `description` of a
skill that a trigger names is filled from that trigger.

**A gate, so it fails closed**: whatever cannot be read, a history cut short
included, is refused. Exit 0 is current, 1 is refused or stale, and 2 is a
usage error. `--write` writes nothing while the register itself is wrong.
`--root` names another checkout, for the tests.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

LEVELS = ("recall", "reminder", "check", "gate")
ENFORCED = ("check", "gate")
RULES, TRIGGERS = "config/rules/rules.toml", "config/rules/triggers.toml"
RULE_FIELDS = {"rule": str, "cases": list, "when": (str, list), "level": str,
               "enforced-by": list, "agreed": (date, str), "replaces": list}
TRIGGER_FIELDS = {"means": str, "skill": str, "description": str}
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*\Z")
OPEN = re.compile(r"<!-- (rule|rules when): (\S+) -->\Z")
CLOSE = {"rule": "<!-- /rule -->", "rules when": "<!-- /rules -->"}
FENCE = re.compile(r" *(```+|~~~+)")


class Refused(Exception):
    """The register, or a file it fills, is wrong: one line for each fault."""


def as_list(value) -> list:
    return value if isinstance(value, list) else [value]


def read_toml(path: Path) -> dict:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise Refused(f"{path.name}: cannot be read: {e}") from e
    if not data:
        raise Refused(f"{path.name}: holds nothing")
    return data


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading."""
    text = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", heading.strip()).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def shape_faults(name: str, table, fields: dict, needed: set) -> list[str]:
    if not ID.match(name):
        return [f"{name}: an id is lower-case words joined by hyphens"]
    if not isinstance(table, dict):
        return [f"{name}: is a value outside any table"]
    out = [f"{name}: no `{f}`" for f in sorted(needed - table.keys())]
    out += [f"{name}: unknown field `{f}`" for f in sorted(table.keys() - fields.keys())]
    for f, kind in fields.items():
        if f in table and (not isinstance(table[f], kind) or not table[f]
                           or isinstance(table[f], list)
                           and not all(isinstance(v, str) and v for v in table[f])):
            out.append(f"{name}: `{f}` is empty or of the wrong type")
    return out


class Register:
    def __init__(self, root: Path):
        self.root = root
        self.rules = read_toml(root / RULES)
        self.triggers = read_toml(root / TRIGGERS)
        faults = []
        for name, t in self.triggers.items():
            faults += shape_faults(name, t, TRIGGER_FIELDS, {"means"})
            if isinstance(t, dict) and "description" in t:
                if "skill" not in t:
                    faults.append(f"{name}: has a `description` and no `skill` to give it to")
                elif [o for o in self.triggers.values() if isinstance(o, dict) and "description" in o
                      and o.get("skill") == t["skill"]] != [t]:
                    faults.append(f"{name}: another trigger describes the skill `{t['skill']}` too")
        for name, r in self.rules.items():
            wrong = shape_faults(name, r, RULE_FIELDS, {"rule", "when", "level"})
            faults += wrong
            if not wrong:
                faults += self._rule_faults(name, r)
        if faults:
            raise Refused("\n".join(faults))

    def _rule_faults(self, name: str, r: dict) -> list[str]:
        out = [f"{name}: unknown trigger `{w}`" for w in as_list(r["when"]) if w not in self.triggers]
        if r["level"] not in LEVELS:
            out.append(f"{name}: unknown level `{r['level']}`")
        elif (r["level"] in ENFORCED) != ("enforced-by" in r):
            out.append(f"{name}: a check or a gate, and only those, has `enforced-by`")
        out += [f"{name}: `enforced-by` names `{e}`, which is no file here and no obligation"
                for e in r.get("enforced-by", []) if not self._enforcer(e)]
        out += [f"{name}: replaces `{old}`, which is still in the register"
                for old in r.get("replaces", []) if old in self.rules]
        out += [f"{name}: the text of a rule holds `<!--`"
                for text in (r["rule"], *r.get("cases", [])) if "<!--" in text]
        return out

    def _enforcer(self, name: str) -> bool:
        """A path in this repository, a board obligation's id, or a setting outside it."""
        if name.startswith("github:"):
            return bool(name[7:].strip())
        if "/" in name:
            return (self.root / name).is_file()
        source = self.root / "scripts/board/obligations.py"
        return source.is_file() and f'"{name}"' in source.read_text(encoding="utf-8")

    def of(self, trigger: str) -> list[str]:
        return [n for n, r in self.rules.items() if trigger in as_list(r["when"])]


def blocks(path: str, text: str):
    """Each block as (kind, name, first line inside, closing line, the heading it is under)."""
    lines, fence, heading, start = text.split("\n"), None, "", None
    for i, line in enumerate(lines):
        if m := FENCE.match(line):
            mark = m[1]
            if fence is None:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence):
                fence = None
            continue
        if fence:
            continue
        bare = line.strip()
        if start is None and (m := re.match(r"#+ (.+)", line)):
            heading = m[1]
        if m := OPEN.match(bare):
            if start:
                raise Refused(f"{path}:{i + 1}: a block opens inside another")
            start = (m[1], m[2], i + 1, heading)
        elif bare in CLOSE.values():
            if not start or bare != CLOSE[start[0]]:
                raise Refused(f"{path}:{i + 1}: `{bare}` closes no block")
            yield start[0], start[1], start[2], i, start[3]
            start = None
        elif re.match(r"<!-- /?rules?\b", bare):
            raise Refused(f"{path}:{i + 1}: `{bare}` is not a block's comment")
    if start:
        raise Refused(f"{path}:{start[2]}: the block `{start[1]}` has no closing comment")


def reused(root: Path, now: set[str]) -> list[str]:
    """The ids the file's history shows removed, that are in it again."""
    def git(*args):
        p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
        if p.returncode:
            raise Refused(f"the history of {RULES} cannot be read: {p.stderr.strip()}")
        return p.stdout
    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        raise Refused(f"the history of {RULES} is cut short, so a retired id cannot be seen: "
                      "run git fetch --unshallow")
    gone = set()
    log = git("log", "--reverse", "--first-parent", "-m", "-p", "--no-color", "--no-ext-diff",
              "--no-renames", "--format=commit %H", "HEAD", "--", RULES)
    for commit in re.split(r"^commit [0-9a-f]{40,}$", log, flags=re.M)[1:]:
        added = set(re.findall(r"^\+\[([^\[\]]+)\]\s*$", commit, re.M))
        removed = set(re.findall(r"^-\[([^\[\]]+)\]\s*$", commit, re.M))
        gone |= removed - added
    # An id that history removed and that is here now, committed again or not.
    return [f"{i}: this id was retired, and an id is never used again" for i in sorted(gone & now)]


class Derived:
    """The files the register fills, as they are and as they should be."""

    def __init__(self, reg: Register):
        self.reg, self.root = reg, reg.root
        files = [self.root / "CLAUDE.md", *sorted((self.root / "docs").glob("*.md")),
                 *sorted((self.root / ".claude/skills").glob("*/SKILL.md"))]
        self.text, self.blocks, self.home = {}, {}, {}
        faults = []
        for f in files:
            name = f.relative_to(self.root).as_posix()
            try:
                with open(f, encoding="utf-8", newline="") as h:
                    self.text[name] = h.read()
                self.blocks[name] = list(blocks(name, self.text[name]))
            except (OSError, UnicodeDecodeError) as e:
                faults.append(f"{name}: cannot be read: {e}")
            except Refused as e:
                faults.append(str(e))
        for name, found in self.blocks.items():
            for kind, key, _, _, heading in found:
                if kind == "rules when":
                    if key not in reg.triggers:
                        faults.append(f"{name}: a block names the unknown trigger `{key}`")
                    if name.startswith("docs/"):
                        faults.append(f"{name}: `rules when` is for CLAUDE.md and the skills; a document "
                                      "is a rule's home")
                elif key not in reg.rules:
                    faults.append(f"{name}: a block names the unknown rule `{key}`")
                elif not name.startswith("docs/"):
                    faults.append(f"{name}: `{key}` has its home in a numbered document only")
                elif key in self.home:
                    faults.append(f"{key}: two homes, {self.home[key][0]} and {name}")
                else:
                    self.home[key] = (name, heading)
        faults += [f"{r}: no home: no numbered document has its block" for r in reg.rules if r not in self.home]
        faults += self._unreached()
        faults += reused(self.root, set(reg.rules))
        if faults:
            raise Refused("\n".join(faults))

    def _unreached(self) -> list[str]:
        """Rules with nowhere to be shown, and skills that lack their trigger's block."""
        shown = {key: set() for key in self.reg.triggers}
        for name, found in self.blocks.items():
            for kind, key, *_ in found:
                if kind == "rules when" and key in shown:
                    shown[key].add(name)
        out = []
        for key, t in self.reg.triggers.items():
            if "skill" in t:
                skill = f".claude/skills/{t['skill']}/SKILL.md"
                if skill not in self.text:
                    out.append(f"{key}: names the skill `{t['skill']}`, which does not exist")
                elif self.reg.of(key) and skill not in shown[key]:
                    out.append(f"{key}: {skill} has no `rules when: {key}` block")
        out += [f"{n}: reaches Claude nowhere: no block shows the trigger {', '.join(as_list(r['when']))}"
                for n, r in self.reg.rules.items()
                if not any(shown.get(w) for w in as_list(r["when"]))]
        out += [f"{n}: is left to recall, and CLAUDE.md does not show it"
                for n, r in self.reg.rules.items() if r["level"] == "recall"
                and not any("CLAUDE.md" in shown.get(w, ()) for w in as_list(r["when"]))]
        return out

    def _body(self, name: str, kind: str, key: str) -> list[str]:
        if kind == "rule":
            r = self.reg.rules[key]
            cases = [f"- {c}" for c in r.get("cases", [])]
            return [f"**{r['rule']}**", *([""] + cases if cases else [])]
        up = "../" * name.count("/")
        out = []
        for i in self.reg.of(key):
            r, (doc, heading) = self.reg.rules[i], self.home[i]
            number = doc.removeprefix("docs/").split("-")[0]
            out.append(f"- **{r['rule']}** ([{number}]({up}{doc}#{slug(heading)}))")
            out += [f"  - {c}" for c in r.get("cases", [])]
        return out

    def wanted(self, name: str) -> str:
        text = self.text[name]
        lines = text.split("\n")
        for kind, key, first, last, _ in reversed(self.blocks[name]):
            pad = re.match(r" *", lines[first - 1])[0]
            lines[first:last] = [(pad + b) if b else b for b in self._body(name, kind, key)]
        text = "\n".join(lines)
        for t in self.reg.triggers.values():
            if "description" in t and name == f".claude/skills/{t['skill']}/SKILL.md":
                text, n = re.subn(r"\A(---\n(?:(?!---\n).*\n)*?description: ).*",
                                  lambda m: m[1] + t["description"], text, count=1)
                if not n:
                    raise Refused(f"{name}: no `description` in its front matter")
        return text

    def stale(self) -> dict[str, str]:
        return {n: w for n in self.text if (w := self.wanted(n)) != self.text[n]}


def listing(reg: Register) -> str:
    rows = ["| Rule | When | Level | Enforced by |", "| --- | --- | --- | --- |"]
    rows += [f"| `{n}` | {', '.join(as_list(r['when']))} | {r['level']} | "
             f"{', '.join(r.get('enforced-by', [])) or 'nothing'} |" for n, r in reg.rules.items()]
    count = {lv: sum(r["level"] == lv for r in reg.rules.values()) for lv in LEVELS}
    return "\n".join(rows) + f"\n\n{len(reg.rules)} rules: " + ", ".join(f"{v} {k}" for k, v in count.items())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    one = ap.add_mutually_exclusive_group(required=True)
    for flag in ("--check", "--write", "--list"):
        one.add_argument(flag, action="store_true")
    args = ap.parse_args(argv)
    try:
        reg = Register(args.root)
        if args.list:
            print(listing(reg))
            return 0
        stale = Derived(reg).stale()
        if args.write:
            for name, text in stale.items():
                with open(args.root / name, "w", encoding="utf-8", newline="") as h:
                    h.write(text)
                print(f"rules: filled {name}")
            return 0
    except (Refused, OSError) as e:
        print("\n".join(f"rules: {line}" for line in str(e).splitlines()), file=sys.stderr)
        return 1
    for name in stale:
        print(f"rules: {name}: differs from the register; change the rule in {RULES}, "
              "then run scripts/docs/rules.py --write", file=sys.stderr)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
