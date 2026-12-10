#!/usr/bin/env python3
"""board-shipping.py — what reaches the image.

    board-shipping.py commit <sha>           # exit 0 if the commit reaches the image, 1 if not
    board-shipping.py range <base> <head>    # the same for the change between two commits
    board-shipping.py paths < path-list      # print the paths, of those given, that reach it
    board-shipping.py ships <sha>            # exit 0 if it reaches the image and is more than a version bump
    board-shipping.py version-bump --staged  # exit 0 if what is staged is only the app version moving
    board-shipping.py application-tooling < path-list   # print the paths, of those given, in the application's script folders
    board-shipping.py check                  # exit 0 if the profile holds what the others read
    board-shipping.py -C <dir> ...           # against the repository at <dir>

Where the technical profile sets `ships.carries_payload = true`, a move of the programme pin ships
only where it changes a file the payload carries (`shipping.carried`), and `paths` judges the staged
move so; without the key the pin is a path like any other and `ships.non_shipping` decides it.
Likewise the profile file: an edit to it ships only where the profile cut to the keys a host reads
(`shipping.HOST_READS`) differs between the two commits, or either cannot be read; an edit to board
keys alone ships nothing. Without the key the profile is a path like any other.

The rule is `programme/scripts/board/shipping.py`'s. This is the command the bash tooling
calls instead of keeping a copy of it: `shipping-paths.sh`'s functions, the
pre-commit hook, `deploy.sh`, `verify.sh` and CI (#421).

**Exit 65 is not an answer**: a commit, or either end of a range, that git does not know (a misspelt
SHA, or one a shallow clone did not fetch). The message on stderr names it. A caller that branches on
0 against anything else must stop on it, never read it as "no".

**Exit 70 is not an answer**: the technical profile, which holds what ships, is
missing or lacks a key (`profile.EXIT_PROFILE_ERROR`). A caller that branches on
0 against anything else must stop on it, never read it as "no".
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import profile, shipping  # noqa: E402
from board.cli import EX_DATAERR  # noqa: E402
from board.repo import (changed_paths, changed_paths_between,  # noqa: E402
                        is_commit, staged, version_lines)


def _unknown(*revs: str) -> str | None:
    """The first of `revs` that git does not know as a commit, or None where all are known."""
    return next((rev for rev in revs if not is_commit(rev)), None)


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "-C":
        os.chdir(argv[1])
        argv = argv[2:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    asked = args if (cmd == "range" and len(args) == 2) or (cmd in ("commit", "ships") and len(args) == 1) else []
    if (unknown := _unknown(*asked)) is not None:
        what = f"the range {args[0]}..{args[1]}, which includes " if cmd == "range" else ""
        print(f"board-shipping.py: {what}unknown commit {unknown}: git does not have it here "
              "(misspelt, or missing from a shallow clone), so it cannot say whether it reaches the image",
              file=sys.stderr)
        return EX_DATAERR
    if cmd == "commit" and len(args) == 1:
        return 0 if shipping.touches_image(changed_paths(args[0]), shipping.pin_move_ships(args[0] + "^", args[0]),
                                                  shipping.profile_ships(args[0] + "^", args[0])) else 1
    if cmd == "range" and len(args) == 2:
        return 0 if shipping.touches_image(changed_paths_between(*args), shipping.pin_move_ships(*args),
                                                  shipping.profile_ships(*args)) else 1
    if cmd == "ships" and len(args) == 1:
        return 0 if shipping.ships(changed_paths(args[0]), version_lines(args[0]),
                                   shipping.pin_move_ships(args[0] + "^", args[0]),
                                   shipping.profile_ships(args[0] + "^", args[0])) else 1
    if cmd == "version-bump" and args == ["--staged"]:
        return 0 if shipping.version_bump_only(*staged()) else 1
    if cmd == "check" and not args:
        shipping.reaches_image("")
        shipping.version_bump_only([], [])
        shipping.application_tooling([])
        return 0
    if cmd == "application-tooling" and not args:
        for path in shipping.application_tooling(line.strip() for line in sys.stdin):
            print(path)
        return 0
    if cmd == "paths" and not args:
        for path in shipping.image_paths((line.strip() for line in sys.stdin), shipping.staged_pin_ships(),
                                       shipping.staged_profile_ships()):
            print(path)
        return 0
    print(f"board-shipping.py: unknown or malformed command: {' '.join(argv)}\n{__doc__}",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(profile.run(main, sys.argv[1:]))
