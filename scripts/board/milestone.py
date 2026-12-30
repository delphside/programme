"""Whether a planned release and the commits agree on what ships.

**It joins the board to git.** The plan, an open milestone `plan-N`, says what
should ship. The commits say what did, by two facts each: the package they name
(`Delivers #N` where they land it finished, `Refs #N` otherwise, `refs.py`) and
whether they change a file that reaches the image (`shipping.py`). Neither half
is evidence on its own: a package is *referred to* for weeks while it is
designed, its code can ship before it is finished, and a trailer can be
forgotten. So the finding is always a disagreement.

**One comparison, asked by the gate and by the pre-flights** (`release.py`'s
milestone gate, `board-release.py plans`, `board-check.py`, `board-refs.py
landing`). A pre-flight that passes where the gate refuses is worse than none:
the release stops anyway, where stopping costs most.

**A parent's commits are never credit for its package.** Crediting the parent
was tried on 2026-09-10 and was wrong: a parent with two packages cannot say
which of them a commit belongs to (#375). A commit that ships and names only a
parent is said as a note.

Pure but for what it is handed: reading git and the board is the caller's.

Rules: docs/1.2 *What a release contains*. Design:
programme/records/2.5-changes/programme-tooling/117-generic-deliver-tool/
(§9 *The milestone gate*).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterable, Mapping, Sequence

from . import refs
from .model import (RELEASE, Issue, ParentProject, PullRequest, StandaloneProject,
                    WorkPackage, route_of)
from .vocabulary import ROUTE

_PLAN = re.compile(r"^plan-(\d+)$")
_PLANNED_AS = re.compile(r"\bPlanned as plan-(\d+)\b")

NOT_A_PACKAGE = "not-a-package"
NOT_DELIVERED = "not-delivered"
NOT_PLANNED = "not-planned"
SHIPS_NOTHING = "ships-nothing"
PART = "part"
NO_ROUTE = "no-route"
CONFIRMABLE = (NOT_DELIVERED, SHIPS_NOTHING, PART)


# --------------------------------------------------------------------------
# planned releases
# --------------------------------------------------------------------------


def is_plan(title: str | None) -> bool:
    return bool(_PLAN.match(title or ""))


def open_plans(milestones: Iterable[Mapping]) -> list[str]:
    """The open planned releases' titles, lowest number first."""
    return sorted((m["title"] for m in milestones if m.get("state") == "open" and is_plan(m["title"])),
                  key=lambda t: int(_PLAN.match(t).group(1)))


def planned_as(plan: str) -> str:
    """What a milestone's description says once it is renamed, so that its number is not used again."""
    return f"Planned as {plan}"


def next_plan(milestones: Iterable[Mapping]) -> str:
    """The next planned release's title: one more than every number used, in a title or, for one since
    renamed to its version, in its description."""
    used = [0]
    for m in milestones:
        if found := _PLAN.match(m["title"]):
            used.append(int(found.group(1)))
        used += [int(n) for n in _PLANNED_AS.findall(m.get("description") or "")]
    return f"plan-{max(used) + 1}"


# --------------------------------------------------------------------------
# what the commits say
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Said:
    """What a set of commits says about the issues it names."""

    delivered: frozenset[int]
    shipped: frozenset[int]                       # named by a commit that reaches the image
    ship_only: tuple[tuple[str, frozenset[int]], ...] = ()   # each shipping commit, and what it names
    misread: tuple[tuple[str, str], ...] = ()     # a commit, and its line that is nearly `Delivers #N`

    @property
    def named(self) -> frozenset[int]:
        return self.delivered | self.shipped


def said_by(commits: Iterable[tuple[str, str]], ships: Callable[[str], bool]) -> Said:
    """Read `commits` ((sha, message), those that count). `ships` is asked only of a commit that
    names an issue. A line that is nearly `Delivers #N` names its issue and does not deliver it, so that
    what it ships is found."""
    delivered: set[int] = set()
    shipped: set[int] = set()
    each, misread = [], []
    for sha, body in commits:
        misread += [(sha, line) for line in refs.misread(body)]
        named = refs.meant(body)
        if not named:
            continue
        delivered |= refs.delivers(body)
        if ships(sha):
            shipped |= named
            each.append((sha, frozenset(named)))
    return Said(frozenset(delivered), frozenset(shipped), tuple(each), tuple(misread))


# --------------------------------------------------------------------------
# the comparison
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    """One disagreement, and whether a person can say that it is right as it stands."""

    kind: str
    number: int
    text: str

    @property
    def confirmable(self) -> bool:
        return self.kind in CONFIRMABLE


def is_release_package(issue: Issue | None) -> bool:
    """A work package that a release delivers: a project that delivers, by Production Release."""
    return isinstance(issue, (StandaloneProject, WorkPackage)) and route_of(issue.field(ROUTE)) == RELEASE


def _no_route(issue: Issue | None) -> bool:
    """A project that delivers and does not say by which route."""
    return isinstance(issue, (StandaloneProject, WorkPackage)) and not route_of(issue.field(ROUTE))


def planned(issues: Sequence[Issue], plan: str) -> list[Issue]:
    """The open issues in the plan. A pull request can carry a milestone and ships nothing of its own."""
    return sorted((i for i in issues if i.raw.milestone == plan and i.raw.state == "OPEN"
                   and not isinstance(i, PullRequest)), key=lambda i: i.number)


def compare(plan: str, holds: Sequence[Issue], said: Said,
            board: Mapping[int, Issue]) -> list[Finding]:
    """Every disagreement between the plan's issues (`holds`) and what the commits say. `board` has each
    issue the commits name; a number that is no release package is another route's, or an issue the commit
    is only about, and is passed over."""
    out = []
    inside = {i.number for i in holds}
    for issue in holds:
        n = issue.number
        if _no_route(issue):
            out.append(Finding(NO_ROUTE, n, f"#{n} is in {plan} and has no Route: set its Route, or take it out"))
        elif not is_release_package(issue):
            what = ("a parent project: plan its work packages" if isinstance(issue, ParentProject)
                    else "not a Production Release work package")
            out.append(Finding(NOT_A_PACKAGE, n, f"#{n} is in {plan} and is {what}; take it out"))
        elif n not in said.delivered:
            some = "part of it ships, but no commit" if n in said.shipped else "no commit"
            out.append(Finding(NOT_DELIVERED, n, f"#{n} is planned and {some} says Delivers #{n}: move it to "
                                                 "another plan, or confirm that this build delivers it"))
        elif n not in said.shipped:
            out.append(Finding(SHIPS_NOTHING, n, f"#{n} is delivered and none of its commits changes a file that "
                                                 "ships: correct its route, or confirm it"))
    packages = {n for n in said.named if is_release_package(board.get(n))}
    for n in sorted((said.delivered & packages) - inside):
        where = board[n].raw.milestone
        if where == plan:                             # the plan holds open issues, so this one is closed
            out.append(Finding(NOT_PLANNED, n, f"#{n} is delivered by this build and is in {plan}, but it is closed: "
                                               "reopen it, as the production deploy settles it"))
            continue
        out.append(Finding(NOT_PLANNED, n, f"#{n} is delivered by this build and is not in {plan}"
                                           + (f" but in {where}" if where else "")
                                           + ": add it to the plan, or leave it out by a revert or an earlier commit"))
    for n in sorted((said.delivered & said.shipped) - packages - inside):
        issue = board.get(n)
        if _no_route(issue):
            out.append(Finding(NO_ROUTE, n, f"#{n} is delivered by this build and has no Route, so nothing says "
                                            "whether this release carries it: set its Route"))
    for n in sorted((said.shipped & packages) - said.delivered - inside):
        out.append(Finding(PART, n, f"part of #{n} ships, no commit delivers it and it is not in {plan}: deliver "
                                    "it, or confirm that the part may ship"))
    return out


def misread(said: Said) -> list[str]:
    """The lines a `Delivers #N` was meant by and that deliver nothing, as notes."""
    return [f"{sha[:12]}: `{line}` is not read: only `Delivers #N` alone on its line is" for sha, line in said.misread]


def parent_only(said: Said, board: Mapping[int, Issue]) -> list[str]:
    """The shipping commits that name a parent project and nothing else, as notes."""
    return [f"{sha[:12]} ships and names only {' '.join(f'#{n}' for n in sorted(named))}, a parent project"
            for sha, named in said.ship_only
            if all(isinstance(board.get(n), ParentProject) for n in named)]


def render(plan: str, holds: Sequence[Issue], said: Said, findings: Sequence[Finding],
           colour: bool = True) -> str:
    """One planned release against the commits: each package and whether it is delivered, then the
    disagreements. A plan is allowed to disagree until its release is made."""
    bold = (lambda s: f"\033[1m{s}\033[0m") if colour else (lambda s: s)
    dim = (lambda s: f"\033[2m{s}\033[0m") if colour else (lambda s: s)
    green = (lambda s: f"\033[32m{s}\033[0m") if colour else (lambda s: s)
    out = [f"{bold('PLAN')}  {dim(f'{plan} against main')}"]
    if not holds:
        out.append(f"  {dim('nothing is planned in it')}")
    for issue in holds:
        there = issue.number in said.delivered
        out.append(f"  {green('ok') if there else '--'} {bold(f'#{issue.number}')} {issue.title[:60]}  "
                   f"{dim('delivered' if there else 'not delivered yet')}")
    for f in findings:
        if f.kind != NOT_DELIVERED or f.number in said.shipped:
            out.append(f"  !! {f.text}")
    out += [f"  !! {line}" for line in misread(said)]
    return "\n".join(out)
