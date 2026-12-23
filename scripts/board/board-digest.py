#!/usr/bin/env python3
"""board-digest.py — D54's weekly digest.

    programme/scripts/board/board-digest.py                      # since the last report stopped, printed
    programme/scripts/board/board-digest.py --since <tag>        # since a tag, sha, date or UTC time
    programme/scripts/board/board-digest.py --write              # <PROGRAMME_DIR>/records/2.4-weekly-digest/PRG_WD_<year>_W<week>.md

The brake's two measures, what landed, what was deleted, and anything decided
that the owner might have decided differently. #382 asked for an issue comment
a week; since 2026-09-27 it is a report file, the `weekly-digest` activity in
the programme's docs/1.4, whose report docs/1.11 defines, under CLAUDE.md's rule for reports the programme produces on a
cadence. Owner: the file, not the comment, so the series outlives #382.

`--write` writes that report, the companion file, which holds the evidence;
`<code>_PAGE.md`, the one page the owner reads, with its headings for Claude to
fill in (docs/1.11 *What the digest is*); and next week's draft, where there is
none. A page Claude has written on is left as it is, and a line on stderr says so.
Without `--write`, the page is printed first and then the companion file.

The companion file's counts and lists are derived from git and the board. The
page is Claude's to write. Its last part is a judgement about someone else's
preferences, so `--decided` supplies it and an empty one says it was not written
rather than that there was nothing.

A digest starts where the last report, the one before this ISO week's, says it
stopped reading, its `Read to` line: that moment for issues and pull requests,
that commit for the running application's commits. It stops at the moment its
own run started, and at the last commit of `origin/main`, and says so on the
same line. Where there is no last report it starts seven days ago. It says so
and exits 2, writing nothing, where the last report has no such line and no
`--since` is given, where `--since` is nothing it knows or not in the past, where
the checkout does not hold the commits to read, where the application's issues
cannot be read and, with `--write`, where no merged pull requests can be.

`--write` also checks, after it has written, for an open pull request of the
programme's repository (`programme.repository`) that changes or names, on its
`Claims:` line (`board/claims.py`), the report it wrote. That
pull request's notes are not in the written file until it merges. The check
prints one `WARN` line to stderr for each such pull request, and a hint to
re-run in the safe order, which docs/1.11 *Notes between digests* gives.
It says so on stderr when it cannot read the pull requests. The check only
reports: the file is written and the exit status is 0 either way.
Without `--write` it reads no pull requests for this.

The registers (records/2.7) are read from, and the digests written to, the live
checkout (`PROGRAMME_DIR`), both through `records.py`.

Design: programme/records/2.5-changes/programme-tooling/383-one-board-model/
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import profile, records, repo  # noqa: E402
from board.claims import against  # noqa: E402
from board.digest import (ReadTo, build, draft, elsewhere, notes_for_write, read_to, render, report_before,  # noqa: E402
                          page, page_code, report_code, resolve, understood, unfilled, window_start,
                          without_section)
from board.sources import (Unavailable, changed_files, fetch, merged_pull_requests, open_pull_requests,  # noqa: E402
                           open_pulls, removed_files, stamp, visibility)


def claiming(report: str) -> list[str]:
    """The lines to warn with: one for each open pull request of the programme's
    repository that changes or names `report` (a path in that repository), then
    a hint; or one line saying the pull requests could not be read."""
    repository = profile.programme_file().string("programme.repository")
    try:
        pulls = open_pulls(repository)
    except Unavailable as exc:
        return [f"board-digest: WARN could not check for open pull requests in {repository} claiming "
                f"{report}, so its notes may not be in this report: {exc}"]
    lines = [f"board-digest: WARN {pull.ref} {pull.title} names or changes {report}: "
             "its notes are not in this report until it merges"
             for pull, _ in against([report], pulls)]
    if lines:
        lines.append(f"board-digest: WARN once they have merged, git restore {report}, "
                     "pull main into the live checkout and run --write again (docs/1.11)")
    return lines


def starts(last: Path | None, own: str, now: datetime) -> tuple[str, str]:
    """Where a digest given no `--since` starts, from the `last` report: the
    moment, and the commit it names of the application `own`, "" where it names
    none. Unavailable where the report does not say."""
    if last is None:
        return stamp(now - timedelta(days=7)), ""
    stopped = read_to(last.read_text())
    if stopped is None:
        form = ReadTo("YYYY-MM-DDTHH:MM:SSZ", own, "<sha>").line()
        raise Unavailable(f"{last.name} does not say where it stopped reading: add the line under its heading, "
                          f"in the form {form!r}, or give --since")
    return stopped.moment, stopped.commit if stopped.repository == own else ""


def commits(since: str, read: str) -> tuple[str, str]:
    """The commits of the application's `main` this digest reads, after the
    first up to the second. The first is `read`, where the last report names it,
    and else the last before `since`. Unavailable where the checkout does not
    hold them: git would then list no commits, which reads as a week with none."""
    tip = repo._git("rev-parse", "--verify", "--quiet", "origin/main").strip()
    if not tip:
        raise Unavailable("this checkout has no origin/main: run git fetch origin main")
    if read:
        base = repo._git("rev-parse", "--verify", "--quiet", f"{read}^{{commit}}").strip()
        if not base or repo._git("merge-base", base, tip).strip() != base:
            raise Unavailable(f"the last report read to {read}, which this checkout's origin/main does not hold: "
                              "run git fetch origin main, with --unshallow where the checkout is shallow")
        return base, tip
    base = resolve(since)
    # A shallow checkout can hold a tag's commit and not those between it and `main`.
    if not base or not repo._git("merge-base", base, tip).strip():
        raise Unavailable(f"this checkout does not hold main's commits from before {since}: run "
                          "git fetch --unshallow origin where it is shallow, and else give --since a commit")
    return base, tip


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since",
                    help="tag, sha, YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ, UTC where no zone is given "
                         "(default: where the last report stopped reading)")
    ap.add_argument("--decided", action="append", metavar="TEXT",
                    help="a judgement call the owner might have made "
                         "differently; repeatable")
    ap.add_argument("--write", action="store_true",
                    help="write it to records/2.4-weekly-digest/ in the live checkout for this ISO week")
    args = ap.parse_args(argv)

    # Before the board is fetched: no point asking GitHub for a digest that has
    # nowhere to go. Both need the live checkout.
    reports = records.weekly_digests() if args.write else None
    registers_file = records.improvement_registers()

    # Where this digest stops, set before anything is read: what happens while it
    # reads is the next one's, never neither's.
    now = datetime.now(timezone.utc)
    own = profile.repository_name()
    last = report_before(records.weekly_digests(), report_code(now.date()))
    given = understood(args.since) if args.since is not None else None
    if given == "":
        ap.error(f"--since {args.since}: not a day, a time, or a tag or sha this checkout holds")

    try:
        since, read = (given, "") if given else starts(last, own, now)
        base, tip = commits(since, read)
        stops = ReadTo(stamp(now), own, tip)
        if window_start(since) >= stops.moment:
            raise Unavailable(f"the start, {since}, is not in the past")
        # Pull requests are excluded: the share is about issues on the board.
        # Bodies and pull requests: what is waiting on the owner reads both.
        open_snapshot = fetch("OPEN", with_bodies=True, with_pull_requests=True)
        # Bodies, for each closed issue's lessons learnt.
        closed = fetch("CLOSED", with_bodies=True, with_pull_requests=False)
    except Unavailable as exc:
        print(f"cannot say: {exc}", file=sys.stderr)
        return 2

    # Whether each repository is private, read once for everything below.
    seen = visibility([own, *profile.watched_repositories()])
    private = [r for r, is_private in seen.items() if is_private is not False]
    # The week's review rounds. A search that does not answer is reported in
    # the digest, not read as a week with no reviews. It is not written: the next
    # one starts from its `Read to` line, so this week's would be in neither.
    try:
        merged = merged_pull_requests(window_start(since), seen, until=stops.moment)
    except Unavailable as exc:
        if args.write:
            print(f"cannot say: {exc}", file=sys.stderr)
            return 2
        merged = None
    # What the other repositories' merged pull requests removed: one read each.
    removed, removed_unread = removed_files(elsewhere(merged or ()))
    # The files of the pull requests with no record of their own, which may owe
    # none (docs/1.1): a read each, for those only. One unread stays unrecorded.
    changed, changed_unread = changed_files(without_section([p for p in merged or () if not p.private]))

    # Pull requests waiting on the owner in the programme's and every other
    # repository the programme file names. This application's are in the snapshot.
    other_prs, unread = {}, []
    for repository in profile.watched_repositories():
        if repository == own:
            continue
        try:
            other_prs[repository] = open_pull_requests(repository)
        except Unavailable:
            unread.append(repository)

    registers = registers_file.read_text()
    digest = build(open_snapshot, closed, since=since, base=base, stops=stops,
                   last=last.read_text() if last else "", registers=registers,
                   merged_prs=merged, other_prs=other_prs, unread=unread,
                   removed=removed, removed_unread=removed_unread, changed=changed,
                   changed_unread=changed_unread,
                   private_repositories=private,
                   unread_repositories=merged.unread if merged is not None else ())

    if args.write:
        # Named for the ISO week it closes, like a capacity plan names its month.
        today = now.date()
        code = report_code(today)
        path = reports / f"{code}.md"
        notes = notes_for_write(path.read_text() if path.exists() else None)
        if notes is None:
            print(f"board-digest: {path.relative_to(records.live())} is written; to regenerate "
                  "one still in review, first undo it as docs/1.11 'Notes between digests' says", file=sys.stderr)
            return 1
        text = render(digest, notes)
        path.parent.mkdir(parents=True, exist_ok=True)
        heading, rest = text.split("\n", 1)
        path.write_text(f"{heading}\n\n`{code}`, the evidence for [the page]({page_code(code)}.md).\n{rest}\n")
        ppath = reports / f"{page_code(code)}.md"
        started = page(digest, code, args.decided) + "\n"
        if ppath.exists() and not unfilled(ppath.read_text(), started, page(digest, code)):
            print(f"board-digest: {ppath.relative_to(records.live())} is already there and left as it is: "
                  "correct its dates and figures by hand"
                  + (", and add what --decided gave" if args.decided else ""), file=sys.stderr)
        else:
            ppath.write_text(started)
            print(ppath.relative_to(records.live()))
        # And next week's draft, for the notes (the programme's docs/1.11).
        ncode = report_code(today + timedelta(days=7))
        npath = reports / f"{ncode}.md"
        if not npath.exists():
            npath.write_text(draft(ncode, today.isoformat()))
        print(path.relative_to(records.live()))
        print(npath.relative_to(records.live()))
        for line in claiming(path.relative_to(records.live()).as_posix()):
            print(line, file=sys.stderr)
        return 0

    print(page(digest, report_code(now.date()), args.decided))
    print()
    print(render(digest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
