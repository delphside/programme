"""What a milestone still owes before it ships.

Moved from `verify.sh`'s `check_approach`. It asked GitHub for the milestone's
open projects, then for each one's body, then for its sub-issues to tell a
parent from a package -- three questions the model answers from one snapshot.

**A release question, not a per-issue one.** `board-check.py`'s obligations ask
whether *this* delivery owes a test approach at *its* step. This asks whether
the tests the projects in *this release* said they would run have been run, which
is the question a person has before deploying and is scoped by milestone.

**A parent owes nothing here.** Its packages own the test approach -- D51 -- so
naming it would be a finding nobody can clear.

**It is also the release's board half** (delphside/programme#117): the gates
`turpin release` takes from the board, what the release carries, what settling
it does, and the GitHub steps after the tag. `scripts/board/board-release.py` is
the command over them. The rules are the board model's (`milestone.py`'s, `repo.py`'s)
and `turpin` keeps none.

Design: programme/records/2.5-changes/programme-tooling/383-one-board-model/ and
programme/records/2.5-changes/programme-tooling/117-generic-deliver-tool/
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Sequence

from . import milestone as plans
from . import profile, refs, repo, shipping, sources, verdict
from .model import (PROJECT_STATE, Issue, ParentProject, PullRequest,
                    StandaloneProject, WorkPackage, classify)
from .sources import Unavailable
from .vocabulary import PROJ_POST_DEPLOYMENT

DELIVERING = (StandaloneProject, WorkPackage)

# Both halves, as the documents name them. `verify.sh` matched on the substring
# so a project writing either the long or the short form was read either way,
# and that latitude is kept: the skill says to write "None." rather than remove
# a heading, and both spellings are in use.
PREVIEW = "Functional user tests"
REHEARSAL = "Technical tests"


@dataclass(frozen=True)
class Outstanding:
    number: int
    title: str
    preview: int
    rehearsal: int
    missing_headings: bool


def outstanding(issues: Sequence[Issue], milestone: str) -> tuple[Outstanding, ...]:
    """Projects in `milestone` with tests they said they would run, unrun.

    A parent is skipped rather than reported. A project with neither heading is
    reported with `missing_headings`, because a delivery that never said what it
    would test is a different fault from one that said and has not.
    """
    out = []
    for issue in issues:
        # Type before milestone: a Decision carries no milestone attribute at
        # all, so asking it first is an AttributeError rather than a mismatch.
        if isinstance(issue, ParentProject):
            continue
        if not isinstance(issue, DELIVERING):
            continue
        if issue.milestone != milestone:
            continue
        preview_un = issue.unticked_in(PREVIEW)
        rehearsal_un = issue.unticked_in(REHEARSAL)
        has_either = issue.has_heading(PREVIEW) or issue.has_heading(REHEARSAL)
        if not has_either:
            out.append(Outstanding(issue.number, issue.title, 0, 0, True))
        elif preview_un or rehearsal_un:
            out.append(Outstanding(issue.number, issue.title,
                                   preview_un, rehearsal_un, False))
    return tuple(out)


def render(found: Sequence[Outstanding], milestone: str,
           colour: bool = True) -> str:
    bold = (lambda s: f"\033[1m{s}\033[0m") if colour else (lambda s: s)
    dim = (lambda s: f"\033[2m{s}\033[0m") if colour else (lambda s: s)
    red = (lambda s: f"\033[31m{s}\033[0m") if colour else (lambda s: s)
    green = (lambda s: f"\033[32m{s}\033[0m") if colour else (lambda s: s)

    out = [f"{bold('TESTS PROMISED')}  {dim(f'milestone {milestone}')}"]
    if not found:
        out.append(f"  {green('ok')} {dim('nothing outstanding')}")
        return "\n".join(out)
    for o in found:
        if o.missing_headings:
            out.append(f"  {red('!!')} {bold(f'#{o.number}')} {o.title[:46]}  "
                       f"{dim('no test approach headings')}")
        else:
            out.append(f"  {red('!!')} {bold(f'#{o.number}')} {o.title[:46]}  "
                       f"{dim(f'{o.preview} on Preview, {o.rehearsal} on Rehearsal')}")
    return "\n".join(out)


# --------------------------------------------------------------------------
# the gates (`board-release.py gate`)
# --------------------------------------------------------------------------

POST_DEPLOYMENT = PROJ_POST_DEPLOYMENT


def compact(value) -> str:
    """JSON the way `jq -c` writes it, for the messages the gates always had."""
    return json.dumps(value, separators=(",", ":"))


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


@dataclass(frozen=True)
class GateRequest:
    """What the controller knows that the board does not: the commit, its range
    in git, the releases in it that are valid, and the flags.

    `plan` is the planned release to make, or None for the only one open.
    `milestone_set_aside` is the controller's decision (whether the profile
    allows it is its to know); the gate then carries the plan's packages as they
    stand and judges nothing about them.
    """

    version: str
    sha: str
    range: str
    carry_from: str | None
    prefixes: tuple[str, ...]
    emergency: bool
    milestone_set_aside: bool
    plan: str | None = None
    valid: tuple[str, ...] = ()                 # the tags of the valid releases the commit contains
    confirmed: tuple[tuple[int, str], ...] = ()  # (package, why its difference may stand)

    @classmethod
    def parse(cls, data: dict) -> "GateRequest":
        try:
            return cls(version=data["version"], sha=data["sha"], range=data["range"],
                       carry_from=data.get("carry_from"),
                       prefixes=tuple(data["prefixes"]),
                       emergency=bool(data.get("emergency", False)),
                       milestone_set_aside=bool(data.get("milestone_set_aside", False)),
                       plan=data.get("plan"), valid=tuple(data.get("valid", ())),
                       confirmed=tuple((int(n), str(why)) for n, why in data.get("confirmed", ())))
        except (KeyError, TypeError, ValueError) as exc:
            raise profile.ProfileError(f"the gate request is malformed: {exc!r}") from None


@dataclass
class Verdict:
    name: str
    passed: bool
    message: str
    reported: bool = False   # a check: passes, but says something the person must see


@dataclass
class GateResult:
    gates: list[Verdict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    carries: dict = field(default_factory=lambda: {"work_packages": [], "issues": [], "releases": []})
    plan: str | None = None                                 # the planned release this makes
    unconfirmed: list[tuple[int, str]] = field(default_factory=list)   # (package, finding) a person could confirm

    @property
    def passed(self) -> bool:
        return all(g.passed for g in self.gates)

    def as_json(self) -> dict:
        return {"passed": self.passed,
                "gates": [{"name": g.name, "result": ("refused" if not g.passed else "reported" if g.reported else "passed"),
                           "message": g.message} for g in self.gates],
                "notes": self.notes, "carries": self.carries, "plan": self.plan,
                "unconfirmed": [list(u) for u in self.unconfirmed]}


def _delivered(issue: Issue) -> bool:
    return isinstance(issue, DELIVERING)


def _items(issues: Sequence[Issue], milestone: str) -> list[Issue]:
    """The open issues in a milestone that ship: parents and pull requests aside."""
    return [i for i in issues
            if i.raw.milestone == milestone
            and not isinstance(i, (ParentProject, PullRequest))]


def _split(items: Sequence[Issue]) -> tuple[list[int], list[int]]:
    """(work packages, other issues), by number: a project that delivers is a
    work package, anything else is an issue."""
    return (sorted(i.number for i in items if _delivered(i)),
            sorted(i.number for i in items if not _delivered(i)))


def tests_passed(issues: Sequence[Issue], plan: str, emergency: bool) -> Verdict:
    """Every work package in the planned release has its tests ticked (`outstanding`).
    A gate; with `emergency` a check, reported and not refused."""
    found = outstanding(issues, plan)
    if not found:
        return Verdict("tests-passed", True, f"every work package in {plan} has its tests ticked")
    lines = []
    for o in found:
        what = ("no Functional user tests or Technical tests heading" if o.missing_headings
                else f"{o.preview} unticked under {PREVIEW}, {o.rehearsal} under {REHEARSAL}")
        lines.append(f"#{o.number} {o.title[:46]}: {what}")
    text = "; ".join(lines)
    if emergency:
        return Verdict("tests-passed", True, f"emergency: not every test is ticked: {text}", reported=True)
    return Verdict("tests-passed", False, f"tests not passed in {plan}: {text}")


def _named(commits) -> set[int]:
    return {n for _, body in commits for n in refs.meant(body)}


def _delivered_by(commits) -> set[int]:
    return {n for _, body in commits for n in refs.delivers(body)}


def _earlier(req: GateRequest, issues: Sequence[Issue]) -> tuple[list[dict], list[dict]]:
    """The valid releases made but not deployed whose tags lie in the range, each
    with what it carried that this release also carries; and the parts their records
    list. Production gains them too."""
    if not req.carry_from:
        return [], []
    kept = repo.effective_messages(req.range)
    ev = _named(kept)
    out, parts = [], []
    for tag in repo.tags_in_range(f"{req.carry_from}..{req.sha}", list(req.prefixes)):
        version = repo.tag_version(tag, list(req.prefixes))
        if version == req.version or tag not in req.valid:
            continue
        record = repo.tag_record(tag)
        if record is not None:
            # What the commits it holds said, and no commit says now: reverted since, and not landed again.
            # A commit made and reverted after it takes nothing from it.
            held = repo.effective_messages(f"{req.carry_from}..{tag}")
            unnamed = _named(held) - ev
            gone = unnamed | (_delivered_by(held) - _delivered_by(kept))
            all_wp, all_is = list(record["carries"]["work_packages"]), list(record["carries"]["issues"])
            wp, other = [n for n in all_wp if n not in gone], [n for n in all_is if n not in gone]
            parts += [p for p in record["carries"].get("parts") or () if isinstance(p, dict) and p["number"] not in unnamed]
        else:
            # A release made before the tool has no record: its milestone's open
            # items stand for it, carried only where an unreverted commit in the
            # range names them (or the parent that holds them).
            items = _items(issues, version)
            all_wp, all_is = _split(items)
            named = {i.number for i in items
                     if i.number in ev or (i.parent is not None and i.parent in ev)}
            wp, other = [n for n in all_wp if n in named], [n for n in all_is if n in named]
        dropped = sorted(set(all_wp + all_is) - set(wp + other))
        out.append({"version": version, "work_packages": wp, "issues": other, "dropped": dropped,
                    **({"plan": record["plan"]} if record and record.get("plan") else {})})
    return sorted(out, key=lambda r: _version_key(r["version"])), parts


def choose_plan(named: str | None, found: Sequence[str]) -> tuple[str | None, str]:
    """The planned release to make of those open (`found`), or None and why there is none to make."""
    listed = f"open: {', '.join(found)}" if found else "none is open"
    if named is not None:
        return (named, "") if named in found else (None, f"{named} is not an open planned release ({listed})")
    if len(found) == 1:
        return found[0], ""
    return None, ("no planned release is open: open one with board-release.py plan-new and put this build's "
                  "work packages in it" if not found else f"several planned releases are open: name one with --plan ({listed})")


def _board_of(numbers, issues: Sequence[Issue]) -> dict[int, Issue]:
    """The named issues by number: the open ones as read, the rest (closed, say) asked for. A number that is
    not an issue is absent."""
    board = {i.number: i for i in issues}
    unknown = sorted(n for n in numbers if n not in board)
    if unknown:
        board.update({n: classify(raw) for n, raw in sources.issues_in_full(unknown).items()})
    return board


def _carry(req: GateRequest, issues: Sequence[Issue], own: Sequence[Issue], result: GateResult,
           parts: Sequence[dict] = ()) -> None:
    """Fill what the record carries: this release's own packages and parts, and those of the earlier releases
    production also gains."""
    earlier, earlier_parts = _earlier(req, issues)
    wp = sorted({i.number for i in own} | {n for r in earlier for n in r["work_packages"]})
    other = sorted({n for r in earlier for n in r["issues"]})
    for r in earlier:                # carried after all, by this release or by another in the range
        r["dropped"] = [n for n in r["dropped"] if n not in wp and n not in other]
    result.notes += [f"#{n} is in {r['version']} but not carried by {req.version}"
                     for r in earlier for n in r["dropped"]]
    result.carries = {"work_packages": wp, "issues": other, "releases": earlier}
    # an earlier release's part stops being one when its package is carried; this release's own may be a fix to
    # a package an earlier release carries
    parts = {p["number"]: p for p in (*(e for e in earlier_parts if e["number"] not in wp), *parts)}
    if parts:
        result.carries["parts"] = [parts[n] for n in sorted(parts)]


def milestone_gate(req: GateRequest, issues: Sequence[Issue], result: GateResult, taken: str = "") -> None:
    """The plan, the `Delivers` lines and the files that ship agree (design §9, *The milestone gate*).
    `taken` says why the plan cannot take the version's name, where it cannot."""
    plan = result.plan
    holds = plans.planned(issues, plan) if plan else []
    if req.milestone_set_aside:
        _carry(req, issues, [i for i in holds if plans.is_release_package(i)], result)
        result.gates.append(Verdict("milestone", False, taken) if taken else
                            Verdict("milestone", True, "set aside: the plan's work packages are carried as they stand"))
        return

    said = plans.said_by(repo.effective_messages(req.range, req.valid, shipping.commit_ships), shipping.commit_ships)
    board = _board_of(said.named, issues)
    findings = plans.compare(plan, holds, said, board)
    result.notes += plans.parent_only(said, board) + plans.misread(said)

    why = dict(req.confirmed)
    answered = [f for f in findings if f.confirmable and why.get(f.number)]
    left = [f for f in findings if f not in answered]
    result.notes += [f"#{n} was confirmed but needs no confirmation" for n in
                     sorted(set(why) - {f.number for f in findings if f.confirmable})]
    if left or taken:
        # nothing is asked where no answer would let the release be made
        result.unconfirmed = [] if taken else [(f.number, f.text) for f in left if f.confirmable]
        result.gates.append(Verdict("milestone", False, "; ".join(filter(None, [taken, *(f.text for f in left)]))))
        return

    answer = lambda *kinds: [{"number": f.number, "reason": why[f.number]}  # noqa: E731
                             for f in answered if f.kind in kinds]
    _carry(req, issues, holds, result, answer(plans.PART))
    confirmed = answer(plans.NOT_DELIVERED, plans.SHIPS_NOTHING)
    if confirmed:
        result.carries["confirmed"] = confirmed
    versions = [r["version"] for r in result.carries["releases"]]
    result.gates.append(Verdict(
        "milestone", True,
        f"{plan} is what ships: work packages {compact(result.carries['work_packages'])}"
        + (f" (earlier releases in the range: {compact(versions)})" if versions else "")))


def gate(req: GateRequest) -> GateResult:
    """The release's board gates: tests passed, then the milestone. Raises
    `Unavailable` when the board or git cannot be read, which refuses."""
    result = GateResult()
    milestones = sources.milestones()
    found = plans.open_plans(milestones)
    result.plan, why = choose_plan(req.plan, found)
    nothing_planned = req.milestone_set_aside and req.plan is None and not found
    if result.plan is None and not nothing_planned:
        result.gates.append(Verdict("milestone", False, why))
        return result
    taken = ""
    if result.plan is not None and any(m["title"] == req.version for m in milestones):
        taken = (f"a milestone {req.version} exists already, so {result.plan} cannot take its name when "
                 f"the release is made: move what is in {req.version} elsewhere and delete it")
    issues = [classify(raw) for raw in
              sources.fetch("OPEN", with_bodies=True, with_pull_requests=False).issues]
    if result.plan is None:
        result.gates.append(Verdict("tests-passed", True, "no planned release: no work package to read"))
    else:
        result.gates.append(tests_passed(issues, result.plan, req.emergency))
    milestone_gate(req, issues, result, taken)
    return result


def against_main(issues: Sequence[Issue], main: str = "origin/main") -> list[tuple[str, list, plans.Said, list]]:
    """Each open planned release against `main`, as the gate would judge a release of its tip:
    (plan, what it holds, what the commits say, the findings). The range starts at what production runs, by
    the tag `deployed/production`, or at the newest release tag where there is none. A release tag after
    that counts as valid, as turpin counts it, where it contains what production runs and is not recorded
    as withdrawn."""
    found = plans.open_plans(sources.milestones())
    if not found:
        return []
    prefixes = repo.release_prefixes()
    start = repo.production_start()
    rev = f"{start}..{main}" if start else main
    holds_production = repo.tags_containing(start) if start else None
    valid = tuple(t for t in repo.tags_in_range(rev, prefixes)
                  if (holds_production is None or t in holds_production)
                  and not repo.is_withdrawn(repo.tag_version(t, prefixes)))
    said = plans.said_by(repo.effective_messages(rev, valid, shipping.commit_ships), shipping.commit_ships)
    board = _board_of(said.named, issues)
    out = []
    for plan in found:
        holds = plans.planned(issues, plan)
        out.append((plan, holds, said, plans.compare(plan, holds, said, board)))
    return out


# --------------------------------------------------------------------------
# the checks and the GitHub steps (`checks`, `plan-new`, `name`, `publish`)
# --------------------------------------------------------------------------


def checks(sha: str, required: Sequence[str]) -> tuple[bool, dict[str, str], list[str]]:
    """(all green, each required check's conclusion, the ones that are not), read from
    the source the profile names (`verdict.py`). A required check with no result is `missing`."""
    got = verdict.conclusions(sha, required)
    bad = [f"check {name} is {c} on {sha[:12]}" for name, c in got.items() if c != "success"]
    return not bad, got, bad


def render_plans(found, colour: bool = True) -> str:
    """`against_main`'s answer, for a person."""
    if not found:
        return "PLAN  no planned release is open"
    return "\n\n".join(plans.render(*each, colour=colour) for each in found)


def open_plan() -> str:
    """Open the next planned release and return its name."""
    title = plans.next_plan(sources.milestones())
    sources.create_milestone(title)
    return title


def name_plan(plan: str, version: str) -> dict:
    """Give a planned release its version: the milestone is renamed and its description keeps the plan's
    name. Skipped where the version has a milestone; a failure is named, and a rerun finishes it."""
    step = f"milestone {plan} to {version}"
    try:
        found = {m["title"]: m for m in sources.milestones()}
        if version in found:
            return {"named": False, "failed": [step] if plan in found else []}
        if plan not in found:
            return {"named": False, "failed": [step]}
        said = (found[plan].get("description") or "").strip()
        sources.rename_milestone(found[plan]["number"], version,
                                 f"{said}\n\n{plans.planned_as(plan)}".strip())
    except Unavailable:
        return {"named": False, "failed": [step]}
    return {"named": True, "failed": []}


def publish(tag: str, notes_start_tag: str | None = None, retrospective: str | None = None,
            version: str | None = None, commit: str | None = None) -> dict:
    """The retrospective issue (where the rehearsal was skipped), then the GitHub
    Release; each is skipped where it exists, and a failure is named."""
    out: dict = {"retrospective": "not asked", "release": None, "failed": []}
    if retrospective is not None:
        title = f"Retrospective: {version} released with rehearsal skipped"
        try:
            exists = sources.issue_titled(title)
        except Unavailable:
            exists = None
            out["retrospective"] = "unread"
            out["failed"].append("retrospective issue (cannot read the issues)")
        if exists is False:
            body = (f"Release {version} ({commit}) was made with --skip-rehearsal. "
                    f"Reason: {retrospective}. Skipped: rehearsal of this commit and the smoke test "
                    f"the release gate reads. turpin: rehearsal skipped for {version}")
            try:
                sources.create_issue(title, body)
                out["retrospective"] = "raised"
            except Unavailable:
                out["retrospective"] = "failed"
                out["failed"].append("retrospective issue")
        elif exists:
            out["retrospective"] = "exists"
    try:
        if sources.release_exists(tag):
            out["release"] = "exists"
        else:
            sources.create_release(tag, notes_start_tag)
            out["release"] = "created"
    except Unavailable:
        out["failed"].append("GitHub Release")
    return out


# --------------------------------------------------------------------------
# settling (`board-release.py settle`, design §12)
# --------------------------------------------------------------------------


def _comment_once(number: int, text: str, accept: str) -> bool:
    """Say `text` on an issue unless it has been said. `accept` is the plain
    announcement an earlier deploy may already have made (with or without its
    `(deployed to production)`). Returns whether a comment was added."""
    accept = accept or text
    existing = sources.comment_bodies(number)
    if any(b in (accept, accept + " (deployed to production)", text) for b in existing):
        return False
    sources.add_comment(number, text)
    return True


def settle(record: dict, announcement: str, tag: str) -> dict:
    """Do what the record lists, skipping what is done: a work package to
    Post-deployment, an issue closed, each with the announcement once; an item
    an earlier release held that this one drops, out of its milestone; the
    milestones closed, the plan's renamed first where making the release could not.
    Returns `{settled, done, left}`, and `why` when the issues could not be read; a rerun is harmless."""
    version = record["version"]
    carries = record["carries"]
    releases = carries.get("releases") or []
    comment = f"{announcement}{version}"
    held_by = {n: r["version"] for r in releases for n in r["work_packages"] + r["issues"]}
    done: list[str] = []
    left: list[str] = []

    def words(n: int) -> tuple[str, str]:
        earlier = held_by.get(n)
        if earlier:
            return f"{announcement}{earlier}, deployed with {tag}", f"{announcement}{earlier}"
        return f"{comment} (deployed to production)", comment

    titles = [version] + [r["version"] for r in releases]
    try:
        found = {m["title"]: m for m in sources.milestones()}
    except Unavailable:
        left += [f"milestone {t}" for t in titles]
        found = {}
    for title, plan in [(version, record.get("plan")), *((r["version"], r.get("plan")) for r in releases)]:
        if plan in found:      # the release was made and its milestone not renamed
            named = name_plan(plan, title)
            left += named["failed"]
            if named["named"]:
                found[title] = found.pop(plan)
                done.append(f"milestone {plan} to {title}")

    plan_of = {r["version"]: r["plan"] for r in releases if r.get("plan")}
    dropped = [(r["version"], n) for r in releases for n in r.get("dropped") or []]
    wanted = list(carries["work_packages"]) + list(carries["issues"]) + [n for _, n in dropped]
    why = ""
    try:
        read = {n: classify(raw) for n, raw in sources.issues_in_full(wanted).items()}
    except Unavailable as exc:
        read, why = {}, str(exc)

    for n in carries["work_packages"]:
        issue = read.get(n)
        if issue is None:
            left.append(f"#{n}")
            continue
        if issue.field(PROJECT_STATE) != POST_DEPLOYMENT:
            try:
                sources.set_field(n, PROJECT_STATE, POST_DEPLOYMENT)
                done.append(f"#{n} state")
            except Unavailable:
                left.append(f"#{n} state")
                continue
        try:
            if _comment_once(n, *words(n)):
                done.append(f"#{n} comment")
        except Unavailable:
            left.append(f"#{n} comment")

    for n in carries["issues"]:
        issue = read.get(n)
        if issue is None:
            left.append(f"#{n}")
            continue
        try:
            if _comment_once(n, *words(n)):
                done.append(f"#{n} comment")
        except Unavailable:
            left.append(f"#{n} comment")
            continue
        if issue.state != "CLOSED":
            try:
                sources.close_issue(n)
                done.append(f"#{n} close")
            except Unavailable:
                left.append(f"#{n} close")

    # Items an earlier release held that this one does not carry: out of that
    # release's milestone, state untouched.
    for held, n in dropped:
        issue = read.get(n)
        if issue is None:
            left.append(f"#{n}")
            continue
        plan = plan_of.get(held)
        # its plan's own name where it was not renamed, or this version's where this release was made from it too
        if issue.raw.milestone not in (held, plan or held, version if plan and plan == record.get("plan") else held):
            continue
        try:
            if _comment_once(n, f"{announcement}{version} without this (not shipped): it was in "
                                f"release {held}, which {tag} supersedes, but {tag} does not carry "
                                "it, so it is taken out of its milestone", ""):
                done.append(f"#{n} comment")
        except Unavailable:
            left.append(f"#{n} comment")
            continue
        try:
            sources.set_milestone(n, None)
            done.append(f"#{n} milestone")
        except Unavailable:
            left.append(f"#{n} milestone")

    for title in titles:
        m = found.get(title)
        if m is None or m.get("state") == "closed":
            continue
        try:
            sources.close_milestone(m["number"])
            done.append(f"milestone {title}")
        except Unavailable:
            left.append(f"milestone {title}")
    out = {"settled": not left, "done": done, "left": left}
    if why:
        out["why"] = why     # why the issues could not be read, said once
    return out
