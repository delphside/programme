"""The facts that live in git and in the running environments.

`sources.py` talks to GitHub; this talks to the checkout and to `/health`.
Both feed the same model, because *where is this change* is answered by
commits and *what is live* by the machines, and neither is on the board.

**Everything here is derived, nothing is recorded.** A change's state comes
from whether a `Refs #N` commit exists and where it sits, so there is no field
to keep up to date and nothing that can drift. The cost is that the view is
only as good as the convention: a change with neither a `Refs #N` trailer nor
an `<N>-*` branch reads as not started. That is deliberate — papering over a
missing trailer would remove the one signal that the convention had slipped.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass, field

from . import profile, refs
from .sources import Unavailable, _blip, run_detached

# **`Refs #N` does not imply anything specific; `Closes #N` does.** Owner,
# 2026-09-18. Commits and pull requests say `Refs #N`, never `Closes #N` (the
# programme's CLAUDE.md and docs/1.2 §2.5, owner 2026-10-26): no merge closes
# an issue, and the deploy settles its milestone. Older commits still carry
# `Closes`, which `state_of` reads as the stronger evidence.
#
# So a `Refs` is evidence that work touched an issue and nothing more. Reading
# the two as the same thing made an incidental mention of #10 in an old commit
# report the Bot client harness as *released* while it sat at Scope, and then
# reported the contradiction as though the board were at fault.
#
# **Case-sensitive, like `issue-mentions.sh`.** All 890 trailers in the history
# are capitalised, so matching case-insensitively does not tolerate drift, it
# admits prose -- which is #320 again, in the one place that had been fixed
# everywhere else. Measured 2026-09-21, exactly two commits were matched on
# their prose and both said something the trailer would not have:
#
#     76d9ad1  "#391 no `Refs #N` - fixed, it now refs #301"
#     7d43285  "That closes #311 Q1."
#
# The first credited #301, the parent whose delivery-2 package is the very
# case #375 exists for. The second is worse: a prose `closes` read as a
# *closing* trailer, the strongest evidence `state_of` has, so a sentence
# about a question in #311 was the reason #311 read as closed by a commit.


def has_release(root=None) -> bool:
    """Whether the technical profile has a `[release]` table. An application that does
    not (it has made no release, or ships none through tags) has no release tags, no
    deploy announcements and no CI status to read: each of those reads answers as it
    would for a repository that has never released, and says nothing."""
    return profile.technical(root).has_table("release")


# Turpin's moving production tag (`turpin`'s `settings.DEPLOYED_TAG`; a test holds the two equal): no release
# tag, so a prefix it begins with, which would list it as one, is refused where prefixes are read.
DEPLOYED_TAG = "deployed/production"


def _clear_of_deployed_tag(key: str, prefix: str) -> str:
    if not prefix or DEPLOYED_TAG.startswith(prefix):
        raise profile.ProfileError(f"{key} must be a prefix that {DEPLOYED_TAG} does not start with, "
                                   "and not empty")
    return prefix


def _tag_prefix() -> str:
    """Releases are tagged `<prefix><version>`; the prefix is the technical profile's."""
    return _clear_of_deployed_tag("release.tag_prefix", profile.technical().string("release.tag_prefix"))


def _history_prefixes() -> list[str]:
    """Earlier tag prefixes (`release.history_prefixes`), read for history only.

    Optional: an application that never changed its prefix has none. A tag with
    one of these is a release made before the prefix changed. It counts as
    shipped and as the last release, and it is never what the board takes as the
    current prefix (`_tag_prefix`), which alone names the releases made now.
    """
    tech = profile.technical()
    if not has_release() or "history_prefixes" not in tech.data["release"]:
        return []
    return [_clear_of_deployed_tag("release.history_prefixes", prefix)
            for prefix in tech.strings("release.history_prefixes")]


def release_tags() -> list[str]:
    """Tags of releases made under the current prefix, newest first; none without a `[release]` table."""
    if not has_release():
        return []
    return [t for t in _git("tag", "--list", f"{_tag_prefix()}*",
                            "--sort=-creatordate").split() if t]


def history_tags() -> list[str]:
    """Tags under an earlier prefix, newest first."""
    out: list[str] = []
    for prefix in _history_prefixes():
        out += [t for t in _git("tag", "--list", f"{prefix}*",
                                "--sort=-creatordate").split() if t]
    return out


def _all_release_refs() -> list[str]:
    if not has_release():
        return []
    return [f"refs/tags/{p}*" for p in [_tag_prefix(), *_history_prefixes()]]


def _bump_files() -> list[str]:
    return profile.technical().strings("versions.bump.files")


def _git(*args: str) -> str:
    try:
        out = run_detached(["git", *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout if out.returncode == 0 else ""


@dataclass
class Scope:
    """What a range of commits says about each issue, kept apart by strength."""

    closes: dict[int, list[str]] = field(default_factory=dict)
    refs: dict[int, list[str]] = field(default_factory=dict)

    def __contains__(self, number: int) -> bool:
        return number in self.closes or number in self.refs

    def count(self, number: int) -> int:
        return len(self.closes.get(number, [])) + len(self.refs.get(number, []))


@dataclass
class Commits:
    """Which commits name which issue, how strongly, and where they sit."""

    off_main: Scope = field(default_factory=Scope)
    unreleased: Scope = field(default_factory=Scope)
    released: Scope = field(default_factory=Scope)
    unreleased_total: int = 0
    last_tag: str | None = None

    def shipped_milestones(self) -> frozenset[str]:
        """Milestones a release tag (`release.tag_prefix`) exists for: demonstrably released.

        A release is tagged when it is made (the programme's docs/1.2 *Making the
        release*), and making it checks its milestone against what its record
        lists, so the milestone, not the commit, is the delivery evidence for
        anything taking the release route. A tag means made, which may be before
        it is deployed.
        """
        tags = {t.removeprefix(_tag_prefix()) for t in release_tags()}
        for prefix in _history_prefixes():
            tags |= {t.removeprefix(prefix) for t in
                     _git("tag", "--list", f"{prefix}*").split() if t}
        return frozenset(tags)

    def state_of(self, number: int, live_at_merge: bool,
                 milestone: str | None = None,
                 shipped: frozenset[str] = frozenset()) -> str:
        """Where this change is. One rule, used by every block of R3.

        Two things decide it, and neither is a field anybody maintains.

        **How strongly a commit names the issue.** `Closes` completes it;
        `Refs` only says work touched it. An open issue whose only evidence is
        a `Refs` has not been delivered by that commit and must not read as
        though it had.

        **`live_at_merge`, from the Route and not the type.** A Repository
        Change reaches its users the moment it merges, so *awaiting release*
        is wrong for it. Reading this off the type made nine closed changes
        pile up under "done, not yet released" when all of them were out.

        Order is newest-work-first: asking "is it released" before "is work
        happening" made an issue with old commits and a live branch read as
        released, the one state that stops anybody looking at it again.
        """
        if number in self.off_main:
            return "in progress"
        if number in self.unreleased.closes:
            return "closed by a commit on main"
        if number in self.unreleased.refs:
            return "merged" if live_at_merge else "merged, awaiting release"
        if number in self.released.closes:
            return "released"
        # **The milestone is the delivery evidence, with or without commits.**
        # Making a release tags it and checks its milestone against what its record
        # lists (the programme's docs/1.2 *Making the release*). A package split out
        # of its parent after the work landed has no commits of its own and is still
        # shipped -- #362 read as `not started` at Post-deployment on milestone 0.8.0,
        # which R7 caught by disagreeing with `status.sh`.
        if milestone and milestone in shipped:
            return f"released in {milestone}"
        if number in self.released.refs:
            # Named by a commit already in production. On its own that is not
            # delivery: `Refs` permits a passing mention.
            return f"mentioned before {self.last_tag or 'the last release'}"
        return "not started"


def last_release_at() -> float | None:
    """When the most recent release tag was created, as a unix time.

    The clock a shipped-but-still-open project is measured against: a project
    that shipped and was still open when the *next* release went out has been
    overtaken, whatever its phase says.
    """
    refs = _all_release_refs()
    if not refs:
        return None
    out = _git("for-each-ref", "--sort=-creatordate",
               "--format=%(creatordate:unix)", *refs)
    first = out.split("\n")[0].strip() if out else ""
    try:
        return float(first)
    except ValueError:
        return None


# **A change document is not a delivery.** A project's own design, impact and
# test notes -- the programme's docs/1.2: *"a workstream's note lives on
# `main` for the life of the workstream"* -- land on `main` while the project is
# still in design. A commit touching nothing else has therefore delivered nothing
# to anybody, and counting it as delivery evidence reported #291 as *merged,
# awaiting release* on the day its design note was written, and then reported the
# contradiction against the board. 131 of the history's 1191 commits touch only
# this path.
#
# **Since #485 the notes are not in this repository**: they are in the live
# programme checkout (`records.change_documents()`), whose commits this `git log`
# never sees. What is left to recognise is the *history* of this repository, whose
# commits before the move touched `docs/changes/`, so the old prefix stays: it
# names paths in old commits, it is not read from the filesystem.
NOTES = "docs/changes/"


def _delivers(paths: list[str]) -> bool:
    """Did this commit change a programme asset, or only a project's notes?

    An empty list is *unknown*, not *nothing*: `--name-only` prints no paths
    for a merge commit, and the milestone check counts merges on purpose.
    """
    return not paths or any(not p.startswith(NOTES) for p in paths)


def _scope(rev: list[str], no_merges: bool = True,
           notes_count: bool = True, effective: bool = False) -> Scope:
    """What the commits in `rev` say about each issue.

    `no_merges` is a caller's decision rather than this function's, because the
    two callers want opposite answers and both are right. `commits()` counts
    work, and a merge commit is not work -- counting it would report the
    branch's commits twice. The milestone check asks *does anything on main
    claim this issue*, and a merge is a trailer somebody wrote: #362's only
    `Refs` in the whole history is on `1cac857`, a merge into a release branch,
    and dropping it would call a shipped package unbuilt.

    `notes_count` is the same shape of decision. *Where has this change got to*
    must not count a change document; *does anything on main claim this issue*
    must, because that is the question `issue-mentions.sh` answers for
    `deploy.sh`'s gate and the two disagreeing is worse than either being
    wrong.

    `effective` leaves out the commits `reverted_in` finds, as the release gate
    does (`named_in_range`), so a `Refs` that was reverted reads as unbuilt in
    the pre-flight exactly as it does at the gate.
    """
    scope = Scope()
    args = ["log", "--format=%x1e%H%x1f%B%x1f", "--name-only"]
    if no_merges:
        args.insert(1, "--no-merges")
    text = _git(*args, *rev)
    entries = [e.split("\x1f", 2) for e in text.split("\x1e") if e.count("\x1f") >= 2]
    skip = (reverted_in([(sha.strip(), body) for sha, body, _ in entries])
            if effective else frozenset())
    for sha, body, names in entries:
        if sha.strip() in skip:
            continue
        if not notes_count:
            paths = [line for line in names.splitlines() if line.strip()]
            if not _delivers(paths):
                continue
        closing = refs.closes(body)
        for number in closing:
            scope.closes.setdefault(number, []).append(sha.strip())
        # A commit that closes an issue is not also merely referencing it.
        for number in refs.named(body) - closing:
            scope.refs.setdefault(number, []).append(sha.strip())
    return scope


def is_commit(rev: str) -> bool:
    """Whether git knows `rev` as a commit here. A shallow clone lacks the commits it did not fetch."""
    return bool(_git("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").strip())


def changed_paths(sha: str) -> list[str]:
    """The paths one commit changed, against its first parent for a merge.

    An unknown commit gives an empty list; a command that answers a question asks `is_commit` first.
    """
    return [p for p in _git("show", "--name-only", "--format=", sha).splitlines() if p.strip()]


def pin_move(base: str, head: str, path: str = "programme") -> tuple[str, str] | None:
    """The programme pin (the submodule at `path`) as it was at `base` and `head`, where the two
    differ and both hold one; None otherwise (not moved, added or removed)."""
    def pinned(rev: str) -> str:
        found = _git("ls-tree", rev, path).split()
        return found[2] if len(found) >= 3 and found[0] == "160000" else ""
    old, new = pinned(base), pinned(head)
    return (old, new) if old and new and old != new else None


def staged_pin_move(path: str = "programme") -> tuple[str, str] | None:
    """The pin at HEAD and as staged, where the two differ and both hold one; None otherwise."""
    head = _git("ls-tree", "HEAD", path).split()
    index = _git("ls-files", "-s", path).split()
    old = head[2] if len(head) >= 3 and head[0] == "160000" else ""
    new = index[1] if len(index) >= 2 and index[0] == "160000" else ""
    return (old, new) if old and new and old != new else None


def file_at(rev: str, path: str) -> str | None:
    """A file as it was at commit `rev`, or None where it cannot be read there."""
    return _git("show", f"{rev}:{path}") if _git("cat-file", "-t", f"{rev}:{path}").strip() == "blob" else None


def staged_file(path: str) -> str | None:
    """A file as staged, or None where it cannot be read."""
    return _git("show", f":{path}") if _git("ls-files", "--stage", path).strip() else None


def programme_paths_between(old: str, new: str, path: str = "programme") -> list[str] | None:
    """The paths that differ between two commits of the submodule at `path`, or None where it cannot
    say (the submodule is not checked out, or lacks one of the commits)."""
    try:
        out = run_detached(["git", "-C", path, "diff", "--name-only", old, new],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return [p for p in out.stdout.splitlines() if p.strip()] if out.returncode == 0 else None


def version_lines(sha: str) -> list[str]:
    """One commit's changed lines in the version files (`versions.bump.files`), `+`/`-` only."""
    return [line for line in _git("show", "-U0", "--format=", sha, "--",
                                  *_bump_files()).splitlines()
            if line[:1] in "+-" and not line.startswith(("+++", "---"))]


def staged() -> tuple[list[str], list[str]]:
    """The staged paths, and the staged changed lines in the version files."""
    files = [p for p in _git("diff", "--cached", "--name-only").splitlines() if p.strip()]
    lines = [line for line in _git("diff", "--cached", "-U0", "--",
                                   *_bump_files()).splitlines()
             if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    return files, lines


def changed_paths_between(base: str, head: str) -> list[str]:
    """The paths that differ between two commits, as one change."""
    return [p for p in _git("diff", "--name-only", base, head).splitlines() if p.strip()]


def messages(rev: str) -> list[tuple[str, str]]:
    """(sha, message) for every commit `git log <rev>` lists, merges included.

    `rev` is anything `git log` takes: a ref, or a range like `A..B`. An unknown
    one gives an empty list, which callers read as "nothing names it", the safe
    direction for a gate: it warns rather than settling an issue silently.
    """
    text = _git("log", "--format=%x1e%H%x1f%B", rev)
    out = []
    for entry in text.split("\x1e"):
        if "\x1f" in entry:
            sha, body = entry.split("\x1f", 1)
            out.append((sha.strip(), body))
    return out


def mentions_on(ref: str = "origin/main") -> Scope:
    """Every trailer reachable from `ref`, merges included.

    The milestone check's question, and the same one `issue-mentions.sh`
    answers for `deploy.sh`'s gate: both read `board/refs.py`, so the trailers
    and their case are one definition rather than two kept equal (#421). Merges
    are counted by both. The pre-flight and the gate disagreeing
    is worse than either being wrong on its own -- the pre-flight would pass
    and the deploy would then refuse, with nothing saying why.

    **Reverts count as the gate counts them** (`reverted_in`): a commit a later
    one reverts, and the revert, name nothing.

    **`origin/main`, where `verify.sh` asked `HEAD`.** Built means built on
    main; a commit sitting on a branch is `in progress`, which is a different
    row of the same report. `verify.sh` asserts the two are equal anyway, one
    check earlier.
    """
    return _scope([ref], no_merges=False, effective=True)


def commits(main: str = "origin/main") -> Commits:
    got = Commits()

    # The newest release under the current prefix, else the newest under an
    # earlier one: the first cycle after a prefix change has only history.
    tags = release_tags() or history_tags()
    got.last_tag = tags[0] if tags else None

    got.off_main = _scope(["--all", f"^{main}"], notes_count=False)
    # Anything already in the last production tag is out, whatever the board
    # says. The board is a plan; the tag is what happened. What sits between
    # the tag and `main` is the other half, and the two must be asked
    # separately -- `released` walks all history reachable from the tag, so on
    # its own it cannot tell shipped-long-ago from shipped-and-since-changed.
    if got.last_tag:
        got.released = _scope([got.last_tag], notes_count=False)
        got.unreleased = _scope([f"{got.last_tag}..{main}"],
                                notes_count=False)
    else:
        got.unreleased = _scope([main], notes_count=False)
        count = _git("rev-list", "--no-merges", "--count",
                     f"{got.last_tag}..{main}").strip()
        got.unreleased_total = int(count) if count.isdigit() else 0
    return got


def branches() -> dict[int, list[str]]:
    """`<N>-short-name` branches, the fallback for a branch with no commits yet."""
    out: dict[int, list[str]] = {}
    for line in _git("branch", "-r", "--format=%(refname:short)").splitlines():
        name = line.strip().removeprefix("origin/")
        m = re.match(r"(\d+)-", name)
        if m:
            out.setdefault(int(m.group(1)), []).append(name)
    return out


def behind_main(version: str | None, main: str = "origin/main") -> str:
    """How far behind `main` a running environment is, in **changes**.

    Merges are excluded and reported separately. Counting them made this
    disagree with the release preview, which has always used `--no-merges`:
    two numbers for the same range a few rows apart, and no way to tell from
    the report which was wrong.
    """
    if not version or "+" not in version:
        return ""
    sha = version.split("+", 1)[1]
    if not _git("rev-parse", "-q", "--verify", f"{sha}^{{commit}}").strip():
        return "unknown commit"
    changes = _git("rev-list", "--count", "--no-merges", f"{sha}..{main}").strip()
    merges = _git("rev-list", "--count", "--merges", f"{sha}..{main}").strip()
    if not changes:
        return ""
    suffix = f" (+{merges} merges)" if merges and merges != "0" else ""
    if changes == "0":
        return f"up to date with main{suffix}"
    return f"{changes} change{'' if changes == '1' else 's'} behind main{suffix}"


@dataclass(frozen=True)
class RunningOn:
    """Where an environment's commit sits, for a reader asking what it runs.

    **"Up to date with main" was true and misleading.** Preview ran a project
    branch's tip, which had everything on `main` and more, so it counted
    nothing behind and said "up to date with main" -- while running a pull
    request that was not on `main` at all (#420, 2026-09-26). A commit that is
    not on `main` is described by the branch it is on.
    """

    on_main: bool
    branch: str | None = None      # a remote branch holding the commit
    at_tip: bool = False           # that branch's newest commit is this one


def running_on(version: str | None, main: str = "origin/main") -> RunningOn | None:
    """None when the version carries no commit or the commit is not here."""
    if not version or "+" not in version:
        return None
    sha = version.split("+", 1)[1]
    full = _git("rev-parse", "-q", "--verify", f"{sha}^{{commit}}").strip()
    if not full:
        return None
    if run_detached(["git", "merge-base", "--is-ancestor", full, main],
                    capture_output=True).returncode == 0:
        return RunningOn(on_main=True)
    main_name = main.removeprefix("origin/")
    at_tip = [line.strip().removeprefix("origin/") for line in
              _git("for-each-ref", "--points-at", full, "--format=%(refname:short)",
                   "refs/remotes/origin").splitlines()]
    at_tip = [b for b in at_tip if b and b not in (main_name, "HEAD", "origin")]
    if at_tip:
        return RunningOn(on_main=False, branch=sorted(at_tip)[0], at_tip=True)
    holding = [line.strip().removeprefix("origin/") for line in
               _git("branch", "-r", "--contains", full,
                    "--format=%(refname:short)").splitlines()]
    holding = [b for b in holding if b and b not in (main_name, "HEAD", "origin")]
    return RunningOn(on_main=False, branch=sorted(holding)[0] if holding else None)


def ci_red_on_main() -> str | None:
    """The `push:main` run's conclusion, if it concluded and failed.

    Delegates to the technical profile's `release.ci_status` command (Tile Lite
    Elite's `ci-status.sh`) rather than asking GitHub again: that script
    is already the release gate `deploy.sh` trusts, and a second opinion about
    whether CI passed is exactly the duplication this model exists to remove.

    A run still in progress, or none at all, is **not** a failure -- "concluded"
    has to appear before this says anything, because an absent answer must not
    read as a red one any more than as a green one.
    """
    root = profile.app_root()
    if not has_release(root):
        return None
    command = shlex.split(profile.technical(root).string("release.ci_status"))
    script = root / command[0]
    if not script.exists():
        return None
    try:
        out = run_detached([str(script), *command[1:]], cwd=root,
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode == 0:
        return None
    text = (out.stdout or "") + (out.stderr or "")
    if "concluded" not in text:
        return None
    for line in text.splitlines():
        if "concluded" in line:
            return line.strip()
    return None


def live_version(url: str, timeout: float = 5.0) -> str | None:
    """The version an environment reports (`versions.deployed`: its `/health` and
    `app_version`), or None if it did not answer.

    None means *did not answer*, never *not deployed*: an unreachable host and
    an empty one are different facts and the report must not merge them.
    """
    spec = profile.technical()
    path, field_name = spec.string("versions.deployed.path"), spec.string("versions.deployed.field")
    try:
        with urllib.request.urlopen(f"{url}{path}", timeout=timeout) as response:
            return (json.loads(response.read().decode()) or {}).get(field_name)
    except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
        return None


# --------------------------------------------------------------------------
# a release's range: which commits name which issue, and which tags lie in it
# --------------------------------------------------------------------------
#
# Moved from `scripts/deliver/turpin` (`refs_in`, `refs_effective`,
# `local_tags_in_range`), which kept the board's Refs rule and the revert rule in
# bash. A release gate that cannot read git must refuse, so these raise
# `Unavailable` where `_git` would return nothing: an unreadable range read as
# "no commit names anything" refuses by accident, and read as "nothing is
# reverted" it would pass by accident.

_REVERT = re.compile(r"This reverts commit ([0-9a-f]{7,40})")


def _git_must(*args: str) -> str:
    try:
        out = run_detached(["git", *args], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"git {args[0]} did not answer: {exc}", transient=_blip(exc)) from exc
    if out.returncode != 0:
        raise Unavailable(f"git {' '.join(args)} failed: {out.stderr.strip()[:200]}",
                          transient=_blip(stderr=out.stderr))
    return out.stdout


def range_messages(rev: str) -> list[tuple[str, str]]:
    """(sha, message) of every commit in `rev` (a ref or `A..B`), newest first,
    merges included. Raises `Unavailable` if git cannot list it."""
    text = _git_must("log", "--format=%x1e%H%x1f%B", rev)
    out = []
    for entry in text.split("\x1e"):
        if "\x1f" in entry:
            sha, body = entry.split("\x1f", 1)
            out.append((sha.strip(), body))
    return out


def reverted_in(commits: list[tuple[str, str]]) -> frozenset[str]:
    """The commits of a range that count for nothing: those a later commit in
    the range reverts, and the reverting commits themselves.

    A revert says `This reverts commit <sha>.` (a short sha too). Reverts count
    by parity: a revert that is itself reverted is undone, so a revert of a
    revert keeps the change and a third leaves it out. A revert of a commit
    outside the range has no effect. The sha, or a prefix of it, is matched against
    the range's own shas. A cherry-picked revert names the
    original's sha, which is not in the range, so it is not matched (design
    §7's stated limit). `commits` is newest first.
    """
    in_range = {sha for sha, _ in commits}
    revert_of: dict[str, str] = {}
    for sha, body in commits:
        m = _REVERT.search(body)
        if not m:
            continue
        named = m.group(1)
        # The sha a revert names, or a prefix of it, against the range's own
        # shas: no question to git, and a commit outside the range matches
        # nothing. A prefix that fits two commits cannot be told apart, so the
        # range is refused rather than read as not-a-revert.
        hits = [c for c in in_range if c.startswith(named)]
        if len(hits) > 1:
            raise Unavailable(f"a revert names {named}, which is the start of {len(hits)} commits "
                              f"in the range ({', '.join(sorted(h[:12] for h in hits))}); "
                              "cannot tell which it reverts")
        if hits:
            revert_of[sha] = hits[0]
    # Newest first, so every reverting commit is decided before what it reverts.
    undone: dict[str, bool] = {}
    for sha, _ in commits:
        undone[sha] = any(not undone.get(r, False) for r, t in revert_of.items() if t == sha)
    skip = {sha for sha, _ in commits
            if undone[sha] or (sha in revert_of and not undone[sha])}
    return frozenset(skip)


def named_in_range(rev: str, effective: bool = True) -> Counter:
    """How many commits in `rev` name each issue (`Refs #N` or `Closes #N`).

    `effective` leaves out the commits `reverted_in` finds, so a change that was
    undone is not evidence. Merges are counted: a trailer on a merge is one
    somebody wrote.
    """
    commits = range_messages(rev)
    skip = reverted_in(commits) if effective else frozenset()
    count: Counter = Counter()
    for sha, body in commits:
        if sha in skip:
            continue
        count.update(refs.named(body))
    return count


def tags_in_range(rev: str, prefixes: list[str]) -> list[str]:
    """Release tags, of any prefix, whose commit lies in `rev`."""
    inside = set(_git_must("rev-list", rev).split())
    found = []
    for prefix in prefixes:
        for tag in _git_must("tag", "--list", f"{prefix}*").split():
            if _git_must("rev-parse", f"{tag}^{{commit}}").strip() in inside:
                found.append(tag)
    return found


def tag_version(tag: str, prefixes: list[str]) -> str:
    """The bare version a release tag names, under whichever prefix it has."""
    for prefix in prefixes:
        if tag.startswith(prefix):
            return tag.removeprefix(prefix)
    return tag


class RecordVersionUnknown(Unavailable):
    """A release record of a version this tool does not read."""


def tag_record(tag: str) -> dict | None:
    """The record an annotated release tag carries as its message, or None for a
    release made before the tool (no JSON message: history only). A record of a
    version this tool does not know raises `RecordVersionUnknown` (an `Unavailable`):
    a reader refuses it."""
    message = _git_must("tag", "--list", tag, "--format=%(contents)")
    try:
        record = json.loads(message)
    except json.JSONDecodeError:
        return None
    if not isinstance(record, dict) or "record" not in record:
        return None
    if record["record"] != 1:
        raise RecordVersionUnknown(f"tag {tag} holds record version {record['record']}, "
                                   f"which this tool does not read")
    return record


def origin_slug() -> str | None:
    """`owner/name` from the origin remote, or None if it is not a GitHub URL."""
    url = _git("remote", "get-url", "origin").strip()
    if "github.com" not in url:
        return None
    slug = re.sub(r"^.*github\.com[:/]", "", url)
    return slug.removesuffix(".git") or None
