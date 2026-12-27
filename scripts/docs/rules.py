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

An example is written as inline code, as here in backticks: `<!-- rule: ID -->`.
Anywhere else, a code fence included, such a comment is read as real. A rule's
home is found from its block, so the register names no section. The
`description` of a skill that a trigger names is filled from that trigger. Every
other Markdown file is searched too, and a block there is refused; `records/`
and `applications/` are left out, as records of their time.

A retired id may come back only as the rule it was: with the wording it had
when it was removed, which is what a revert restores.

**A gate, so it fails closed**: a register, a file or a history it cannot read
stops it, except a past version of the register, which counts as the one before
it, since refusing it would block for good. `--write` changes nothing while
anything is refused. `--root` names another checkout, for the tests.

    0   current, or written
    1   refused: the register or a block is wrong, or a filled place is stale
    2   could not judge: a file, git or its history cannot be read
    64  usage error
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tomllib
from argparse import RawDescriptionHelpFormatter
from datetime import date
from functools import cached_property
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from anchors import outline  # noqa: E402
from board.cli import EX_BUSINESS, EX_PERMANENT, Parser  # noqa: E402

LEVELS = ("recall", "reminder", "check", "gate")
ENFORCED = ("check", "gate")
RULES, TRIGGERS = "config/rules/rules.toml", "config/rules/triggers.toml"
OBLIGATIONS = "scripts/board/obligations.py"
RULE_FIELDS = {"rule": str, "cases": list, "when": (str, list), "level": str,
               "enforced-by": list, "agreed": date, "replaces": list}
TRIGGER_FIELDS = {"means": str, "skill": str, "description": str}
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*\Z")
OPEN = re.compile(r"<!-- (rule|rules when): (\S+) -->\Z")
CLOSE = {"rule": "<!-- /rule -->", "rules when": "<!-- /rules -->"}
COMMENT = re.compile(r"<!--\s*/?\s*rules?\b")
CODE = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")
HOME = re.compile(r"docs/(\d+\.\d+)-[^/]+\.md\Z")
SHOWN = re.compile(r"CLAUDE\.md\Z|\.claude/skills/([^/]+)/SKILL\.md\Z")
ENFORCER = re.compile(r"scripts/.+\.(py|sh)\Z|\.github/workflows/[^/]+\.ya?ml\Z")


class Refused(Exception):
    """The register, or a file it fills, is wrong: one line for each fault."""


class Unjudged(Exception):
    """Something the judgment needs cannot be read."""


def as_list(value) -> list:
    return value if isinstance(value, list) else [value]


def read(path: Path) -> str:
    try:
        with open(path, encoding="utf-8", newline="") as h:
            return h.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Unjudged(f"{path}: cannot be read: {e}") from e


def read_toml(path: Path) -> dict:
    try:
        data = tomllib.loads(read(path))
    except tomllib.TOMLDecodeError as e:
        raise Refused(f"{path.name}: is not TOML: {e}") from e
    if not data:
        raise Refused(f"{path.name}: holds nothing")
    return data


def text_fault(value) -> str | None:
    """Why this text would not survive being written into a document."""
    if not isinstance(value, str) or not value or value != value.strip():
        return "is empty, of the wrong type, or has space at an end"
    if len(value.splitlines()) > 1:
        return "has a line break"
    return next((f"holds `{bad}`" for bad in ("<!--", "```", "~~~") if bad in value), None)


def shape_faults(name: str, table, fields: dict, needed: set) -> list[str]:
    if not ID.match(name):
        return [f"{name}: an id is lower-case words joined by hyphens"]
    if not isinstance(table, dict):
        return [f"{name}: is a value outside any table"]
    out = [f"{name}: no `{f}`" for f in sorted(needed - table.keys())]
    out += [f"{name}: unknown field `{f}`" for f in sorted(table.keys() - fields.keys())]
    for f, kind in fields.items():
        if f not in table:
            continue
        if not isinstance(table[f], kind) or table[f] == []:
            out.append(f"{name}: `{f}` is empty or of the wrong type")
        elif kind is not date:
            out += [f"{name}: `{f}` {why}" for v in as_list(table[f]) if (why := text_fault(v))]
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
        out += [f"{name}: `enforced-by` names `{e}`, which is no script or workflow here and no obligation"
                for e in r.get("enforced-by", []) if not self._enforcer(e)]
        out += [f"{name}: replaces `{old}`, which is still in the register"
                for old in r.get("replaces", []) if old in self.rules]
        return out

    def _enforcer(self, name: str) -> bool:
        """A script or workflow of this repository, a board obligation's id, or a
        GitHub setting, whose name nothing here can check."""
        if name.startswith("github:"):
            return bool(name[7:].strip())
        if "/" in name:
            path = self.root / name
            return ".." not in name and path.is_file() and bool(
                ENFORCER.match(name) or name.startswith(("scripts/", ".githooks/")) and read(path).startswith("#!"))
        return name in self.obligations

    @cached_property
    def obligations(self) -> set[str]:
        """The ids in obligations.py, read without running it."""
        try:
            tree = ast.parse(read(self.root / OBLIGATIONS))
        except SyntaxError as e:
            raise Unjudged(f"{OBLIGATIONS}: cannot be read: {e}") from e
        return {n.args[0].value for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Obligation"
                and n.args and isinstance(n.args[0], ast.Constant)}

    def of(self, trigger: str) -> list[str]:
        return [n for n, r in self.rules.items() if trigger in as_list(r["when"])]


def blocks(path: str, text: str):
    """Each block as (kind, name, first line inside, closing line)."""
    start = None
    for i, line in enumerate(text.split("\n")):
        bare = line.strip()
        if m := OPEN.match(bare):
            if start:
                raise Refused(f"{path}:{i + 1}: a block opens inside another")
            start = (m[1], m[2], i + 1)
        elif bare in CLOSE.values():
            if not start or bare != CLOSE[start[0]]:
                raise Refused(f"{path}:{i + 1}: `{bare}` closes no block")
            yield *start, i
            start = None
        elif COMMENT.search(CODE.sub("", line)):
            raise Refused(f"{path}:{i + 1}: `{bare}` is not a block's comment on a line of its own")
    if start:
        raise Refused(f"{path}:{start[2]}: the block `{start[1]}` has no closing comment")


def described(name: str, text: str, description: str) -> str:
    """A skill's text with this `description`, which must stand on one line of its front matter."""
    front, end, rest = text.partition("\n---\n")
    lines = front.split("\n")
    at = [i for i, line in enumerate(lines) if re.match(r"[\"']?description\b", line)]
    if not end or lines[0] != "---" or len(at) != 1 \
            or not all(re.match(r"[\w-]+:", after) for after in lines[at[0] + 1:at[0] + 2]):
        raise Refused(f"{name}: its front matter needs one `description`, on one line")
    lines[at[0]] = f"description: {json.dumps(description, ensure_ascii=False)}"
    return "\n".join(lines) + end + rest


def git(root: Path, *args, stdin: str | None = None) -> str:
    p = subprocess.run(["git", "-C", str(root), *args], input=stdin, capture_output=True, encoding="utf-8")
    if p.returncode:
        raise Unjudged(f"git {args[0]} failed: {p.stderr.strip()}")
    return p.stdout


def wordings(text: str) -> dict[str, str | None]:
    """The wording of every rule in a register, by id."""
    return {i: r["rule"] if isinstance(r, dict) and isinstance(r.get("rule"), str) else None
            for i, r in tomllib.loads(text).items()}


def past_registers(root: Path):
    """(commit, its parents, the register's wordings there, or None where it cannot be read), oldest
    first, for each commit that changed the register and each merge. The parents are the nearest such
    commits, not always git's own."""
    if git(root, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise Unjudged(f"the history of {RULES} is cut short, so a retired id cannot be seen: "
                      "run git fetch --unshallow")
    log = [line.split() for line in git(root, "rev-list", "--reverse", "--topo-order", "--full-history",
                                        "--parents", "HEAD", "--", RULES).splitlines()]
    blobs = git(root, "cat-file", "--batch-check", stdin="".join(f"{c[0]}:{RULES}\n" for c in log)).splitlines()
    read = {}
    for (commit, *parents), line in zip(log, blobs, strict=True):
        blob = line.split()[0]
        if blob not in read:
            try:
                read[blob] = {} if line.endswith(" missing") else wordings(git(root, "cat-file", "blob", blob))
            except (tomllib.TOMLDecodeError, UnicodeDecodeError):
                read[blob] = None
        yield commit, parents, read[blob]


def history_faults(root: Path, rules: dict) -> list[str]:
    """Retired ids used again for another rule, and `replaces` that names no rule there has been.

    Each commit has its own retired ids, each with the wordings it had: those of its parents, and
    whatever a parent held and it does not. An id it holds is retired there too, unless a parent
    held it live or it has a wording it had: a merge that kept it, or a revert. A register that
    cannot be read counts as the one before it, since refusing it would block for good."""
    def carried(retired: dict, now: dict, parents: list) -> dict:
        return {i: old for i, old in retired.items() if i not in now
                or now[i] not in old and not any(i in held and i not in gone for held, gone in parents)}

    at, ever = {}, set()
    state = ({}, {})
    for commit, parents, now in past_registers(root):
        before = [at[p] for p in parents]
        if now is None:
            now = before[0][0] if before else {}
        retired = {}
        for held, gone in before:
            for i, old in [*gone.items(), *((i, {held[i]}) for i in held.keys() - now.keys() - gone.keys())]:
                retired[i] = retired.get(i, set()) | old
        state = at[commit] = (now, carried(retired, now, before))
        ever |= now.keys()
    now = {i: r["rule"] for i, r in rules.items()}
    return [f"{i}: this id was retired, and comes back only with the wording it had"
            for i in sorted(carried(state[1], now, [state]).keys() & now.keys())] + \
        [f"{i}: replaces `{old}`, which has never been in the register"
         for i, r in rules.items() for old in r.get("replaces", []) if old not in ever]


class Derived:
    """The files the register fills, as they are and as they should be."""

    def __init__(self, reg: Register):
        self.reg, self.root = reg, reg.root
        names = git(self.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md")
        files = [self.root / n for n in sorted(set(names.split("\0")) - {""})
                 if not n.startswith(("records/", "applications/")) and (self.root / n).is_file()]
        self.text, self.blocks, self.home = {}, {}, {}
        faults = []
        for f in files:
            name = f.relative_to(self.root).as_posix()
            try:
                self.text[name] = read(f)
                self.blocks[name] = list(blocks(name, self.text[name]))
            except Refused as e:
                faults.append(str(e))
        for name, found in self.blocks.items():
            for kind, key, first, _ in found:
                if kind == "rules when":
                    if key not in reg.triggers:
                        faults.append(f"{name}: a block names the unknown trigger `{key}`")
                    if not SHOWN.match(name):
                        faults.append(f"{name}: `rules when` is for CLAUDE.md and the skills")
                elif key not in reg.rules:
                    faults.append(f"{name}: a block names the unknown rule `{key}`")
                elif not HOME.match(name):
                    faults.append(f"{name}: `{key}` has its home in a numbered document only")
                elif key in self.home:
                    faults.append(f"{key}: two homes, {self.home[key][0]} and {name}")
                else:
                    anchors = outline(self.text[name])
                    above = [a for i, a in anchors if i < first]
                    self.home[key] = (name, above[-1] if above else "")
                    if [a for _, a in anchors].count(self.home[key][1]) != 1:
                        faults.append(f"{name}: `{key}` is under no heading, or one whose name another has, "
                                      "so nothing can link to it")
        faults += [f"{r}: no home: no numbered document has its block" for r in reg.rules if r not in self.home]
        faults += self._unreached()
        faults += history_faults(self.root, reg.rules)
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
            text, cases = self._said(key, "")
            return [text, *(["", *(f"- {c}" for c in cases)] if cases else [])]
        up, out = "../" * name.count("/"), []
        for i in self.reg.of(key):
            doc, anchor = self.home[i]
            text, cases = self._said(i, f" ([{HOME.match(doc)[1]}]({up}{doc}#{anchor}))")
            out += [f"- {text}", *(f"  - {c}" for c in cases)]
        return out

    def _said(self, key: str, link: str) -> tuple[str, list[str]]:
        """A rule's sentence with its link, and its cases: one alone follows it as a sentence."""
        r = self.reg.rules[key]
        cases = r.get("cases", [])
        alone = f" {cases[0]}" if len(cases) == 1 else ""
        return f"**{r['rule']}**{alone}{link}", cases if len(cases) > 1 else []

    def wanted(self, name: str) -> str:
        lines = self.text[name].split("\n")
        for kind, key, first, last in reversed(self.blocks[name]):
            pad = re.match(r"[ \t]*", lines[first - 1])[0]
            lines[first:last] = [(pad + b) if b else b for b in self._body(name, kind, key)]
        text = "\n".join(lines)
        for t in self.reg.triggers.values():
            if "description" in t and name == f".claude/skills/{t['skill']}/SKILL.md":
                text = described(name, text, t["description"])
        return text

    def stale(self) -> dict[str, str]:
        return {n: w for n in self.text if (w := self.wanted(n)) != self.text[n]}


def listing(reg: Register) -> str:
    rows = ["| Rule | When | Level | Enforced by |", "| --- | --- | --- | --- |"]
    rows += [f"| `{n}` | {', '.join(as_list(r['when']))} | {r['level']} | "
             f"{', '.join(r.get('enforced-by', [])) or 'nothing'} |" for n, r in reg.rules.items()]
    count = {lv: sum(r["level"] == lv for r in reg.rules.values()) for lv in LEVELS}
    return "\n".join(rows) + f"\n\n{len(reg.rules)} rules: " + ", ".join(f"{v} {k}" for k, v in count.items())


def replace(path: Path, text: str) -> None:
    """The file is the old text or the new, never half of it."""
    spare = path.with_name(path.name + ".rules-tmp")
    try:
        with open(spare, "w", encoding="utf-8", newline="") as h:
            h.write(text)
        spare.chmod(path.stat().st_mode & 0o777)
        os.replace(spare, path)
    finally:
        spare.unlink(missing_ok=True)


def main(argv=None) -> int:
    ap = Parser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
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
                replace(args.root / name, text)
                print(f"rules: filled {name}")
            return 0
    except (Refused, Unjudged, OSError, UnicodeDecodeError) as e:
        print("\n".join(f"rules: {line}" for line in str(e).splitlines()), file=sys.stderr)
        return EX_BUSINESS if isinstance(e, Refused) else EX_PERMANENT
    for name in stale:
        print(f"rules: {name}: differs from the register; change the rule in {RULES}, or a skill's "
              f"description in {TRIGGERS}, then run scripts/docs/rules.py --write", file=sys.stderr)
    return EX_BUSINESS if stale else 0


if __name__ == "__main__":
    sys.exit(main())
