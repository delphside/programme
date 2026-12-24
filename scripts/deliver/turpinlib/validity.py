"""Which releases are valid (design §9, *Valid releases*).

A release is *live* while production runs it or a later one that contains it, and *valid* where it contains
every live release and is not withdrawn. Which are live follows from the commit production runs, so validity is
worked out each time: a release that an emergency overtook is valid again once the emergency is rolled back.

Only *withdrawn* is recorded: a release taken out of production, or to be replaced or abandoned. The record is
an annotated tag on `origin`, `withdrawn/VERSION`, at the release's commit, its message saying why; the
release's own tag and record are never changed.

A release is *contained* in a commit where any of its tags is that commit or lies behind it: one
version may have two, a rebase having replaced the commit that one of them names.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping

from . import gitrepo, settings
from .deployed import now
from .model import Outcome, Profile, ProgrammeError, Reason, Result, Version
from .runlog import RunLog


def prefixes_of(prof: Profile) -> tuple[str, ...]:
    return tuple(p for p in (prof.tag_prefix, *prof.history_prefixes) if p)


def _versions(repo: Path, prof: Profile, *which: str) -> set[Version]:
    """The versions with a release tag that `git tag WHICH` lists."""
    listed = set(gitrepo.git(repo, "tag", *which).split())
    return {version for tag, version in gitrepo.release_tags(repo, prefixes_of(prof)).items() if tag in listed}


def contained(repo: Path, prof: Profile, commit: str) -> set[Version]:
    """The releases `commit` contains."""
    return _versions(repo, prof, "--merged", commit)


def withdrawn(repo: Path) -> set[Version]:
    """The releases recorded as withdrawn."""
    found = (gitrepo.tag_version(tag, (settings.WITHDRAWN_TAGS,)) for tag in gitrepo.tags(repo, settings.WITHDRAWN_TAGS))
    return {version for version in found if version is not None}


def valid(repo: Path, prof: Profile, running: str | None) -> set[Version]:
    """The valid releases while production runs the commit `running` (None where it runs nothing, so nothing is
    live): those that contain it, and so every live release, and are not withdrawn."""
    holds = _versions(repo, prof, *([] if running is None else ["--contains", running]))
    return holds - withdrawn(repo)


def left_out(repo: Path, prof: Profile, commit: str, below: Version, running: str | None) -> list[Version]:
    """The valid releases lower than `below` that `commit` does not contain, lowest first."""
    return sorted(v for v in valid(repo, prof, running) - contained(repo, prof, commit) if v < below)


def taken_out(repo: Path, prof: Profile, before: str | None, after: str) -> list[Version]:
    """The releases that leave production as it goes from commit `before` (None where it ran nothing) to
    `after`, and are not recorded as withdrawn yet."""
    if before is None:
        return []
    return sorted(contained(repo, prof, before) - contained(repo, prof, after) - withdrawn(repo))


def record(repo: Path, prof: Profile, version: Version, why: str) -> None:
    """Record `version` as withdrawn: its tag, made and pushed as a release's is (`gitrepo.push_tag`)."""
    tags: Mapping[str, Version] = gitrepo.release_tags(repo, prefixes_of(prof))
    tag = next(tag for tag, named in tags.items() if named == version)
    commit = gitrepo.git(repo, "rev-parse", f"{tag}^{{commit}}").strip()
    message = f"withdrawn: {version}\ndeclared: {now()}\nreason: {' '.join(why.split())}"
    gitrepo.push_tag(repo, f"{settings.WITHDRAWN_TAGS}{version}", commit, message)


def by_hand(versions: Iterable[Version] = ()) -> str:
    """What records it where this run could not."""
    return " and ".join(f"turpin withdraw {v} REASON" for v in versions) or "turpin withdraw VERSION REASON"


NOT_RECORDED = ("where the rollback ran, record each release it took out of production as withdrawn with "
                "turpin withdraw VERSION REASON")      # an interruption, or an outcome not seen


def after_change(repo: Path, prof: Profile, log: RunLog, before: str | None, after: str, why: str) -> Result | None:
    """Record the releases taken out of production when it went from `before` to `after`. The change stands
    whatever happens here, so a failure is a warning naming the command that records them."""
    left: list[Version] = []
    unfetched = ""
    try:
        if before is None or (all(gitrepo.commit_present(repo, c) for c in (before, after))
                              and gitrepo.is_ancestor(repo, before, after)):
            return None     # production went forward: nothing left it
        left = would_take_out(repo, prof, before, after) or []      # so that a stop in the fetch names them
        try:
            gitrepo.fetch_tags(repo)        # what another checkout released, recorded or undid
        except ProgrammeError as exc:
            unfetched = f"the tags could not be fetched: {exc.result.message.rstrip('.')}"
        for commit in (before, after):
            if not gitrepo.commit_present(repo, commit):
                return _warning(log, f"commit {commit[:12]} is not in this checkout", left)
        left = taken_out(repo, prof, before, after)
        if unfetched:
            return _warning(log, unfetched, left)
        while left:
            record(repo, prof, left[0], why)
            log.event("release-withdrawn", version=str(left[0]), why=why)
            print(f"{left[0]} is withdrawn: {why}")
            left.pop(0)
    except ProgrammeError as exc:
        return _warning(log, exc.result.message.rstrip("."), left)
    except OSError as exc:
        return _warning(log, f"git could not run: {exc.strerror or exc}", left)
    except KeyboardInterrupt:
        raise KeyboardInterrupt(f"interrupted while recording which releases are withdrawn: production's change "
                                f"stands; run {by_hand(left)}"
                                + ("" if left else " for each release it took out of production, if any")) from None
    return None


def would_take_out(repo: Path, prof: Profile, before: str | None, after: str) -> list[Version] | None:
    """What `after_change` would record, worked out before the change so that an interruption after it can name
    the releases; None where git could not say."""
    try:
        return taken_out(repo, prof, before, after)
    except ProgrammeError:
        return None


def note(versions: list[Version] | None, only_where: str = "") -> str:
    """What a deploy that ended before it recorded them says of the releases it takes out of production, or "" where there are none."""
    if versions is not None and not versions:
        return ""
    which = ", ".join(map(str, versions)) if versions else "each release it took out of production"
    return f"{which} not recorded as withdrawn: {only_where}run {by_hand(versions or [])}"


def unknown(log: RunLog, why: str) -> Result:
    """The warning where what production ran, or runs now, is not known."""
    return _warning(log, why, [])


def _warning(log: RunLog, why: str, left: list[Version]) -> Result:
    log.event("check-failed", name="release-withdrawn", reason=Reason.WITHDRAWN_NOT_RECORDED.value)
    which = ", ".join(map(str, left)) if left else "any release this took out of production"
    return Result(Outcome.WARNING, reason=Reason.WITHDRAWN_NOT_RECORDED.value,
                  message=f"could not record {which} as withdrawn ({why}): run {by_hand(left)}")
