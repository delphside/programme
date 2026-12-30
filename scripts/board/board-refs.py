#!/usr/bin/env python3
"""board-refs.py — which issue a commit, a message or a branch names.

    board-refs.py named < message-file      # issues a message names, one per line
    board-refs.py branch <name>              # the issue a branch is for, or nothing
    board-refs.py count <rev> <N>            # commits in <rev> naming #N
    board-refs.py numbers <rev>              # every issue named in <rev>, ascending
    board-refs.py commits <rev> <N>          # the commits in <rev> naming #N
    board-refs.py landing <base> <head>      # what these commits ship and do not deliver, and the reverse
    board-refs.py -C <dir> ...               # against the repository at <dir>

<rev> is anything `git log` takes: a ref, or a range like A..B. Merge commits
count: a trailer on a merge is one somebody wrote.

`landing` is a check, for before a branch lands: `main` is not rewritten, so a
forgotten `Delivers #N` is fixed here or confirmed at the release. It prints a
line for each finding, or `ok`, and exits 0 with either; 1 where git cannot read
the commits. In a repository with no technical profile, the programme's own, nothing
ships and it says so. A package can land in
parts, and a tooling or document package ships nothing, so a person judges each.

The rule itself is `programme/scripts/board/refs.py`'s: `Refs #N`, `Delivers #N`
or `Closes #N`, capitalised. This is the command the bash tooling calls instead of keeping a
copy of it (#421). For these an unknown <rev> answers as though nothing names
anything, and exits 0.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import milestone, profile, refs, shipping  # noqa: E402
from board.repo import effective_messages, messages  # noqa: E402
from board.sources import Unavailable  # noqa: E402


def landing(base: str, head: str) -> list[str]:
    """The findings for the commits of `base..head`, by the release gate's own sets."""
    commits = effective_messages(f"{base}..{head}")
    said = milestone.said_by(commits, shipping.commit_ships)
    return (milestone.misread(said)
            + [f"#{n} ships and no commit delivers it: say `Delivers #{n}` where this lands it finished"
             for n in sorted(said.shipped - said.delivered)]
            + [f"#{n} is delivered and ships nothing: right only for a tooling or document package"
               for n in sorted(said.delivered - said.shipped)])


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "-C":
        os.chdir(argv[1])
        argv = argv[2:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    if cmd == "named" and not args:
        for n in sorted(refs.named(sys.stdin.read())):
            print(n)
    elif cmd == "branch" and len(args) == 1:
        issue = refs.branch_issue(args[0])
        if issue is not None:
            print(issue)
    elif cmd == "count" and len(args) == 2:
        print(sum(1 for _, body in messages(args[0]) if int(args[1]) in refs.named(body)))
    elif cmd == "numbers" and len(args) == 1:
        for n in sorted(set().union(*(refs.named(b) for _, b in messages(args[0])))):
            print(n)
    elif cmd == "commits" and len(args) == 2:
        for sha, body in messages(args[0]):
            if int(args[1]) in refs.named(body):
                print(sha)
    elif cmd == "landing" and len(args) == 2:
        if not profile.technical_path().is_file():
            print("ok landing: no technical profile here, so nothing ships in a release")
            return 0
        try:
            found = landing(*args)
        except Unavailable as exc:
            print(f"board-refs.py: {exc}", file=sys.stderr)
            return 1
        for line in found or ["ok landing: what ships is delivered"]:
            print(line)
    else:
        print(f"board-refs.py: unknown or malformed command: {' '.join(argv)}\n{__doc__}",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(profile.run(main, sys.argv[1:]))
