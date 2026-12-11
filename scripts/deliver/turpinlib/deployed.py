"""The production tag: `deployed/production`, an annotated tag on the commit production runs (design §9,
*The production tag*).

A production deploy whose `post-deploy` check passed, and a production rollback, move it. A failure to
move it is a warning that says the tag was left where it was and gives the git commands that move it by
hand once the application's verification passes. This module owns the message's form and that warning's
wording, and the messages of an interruption; `gitrepo.move_tag` does the git and owns the texts of its own
failures (`put_back_mend`, what `origin` still holds), which this module repeats in a message.
"""

from __future__ import annotations

import shlex
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from . import gitrepo, settings
from .model import Digest, Outcome, ProgrammeError, Reason, Result
from .runlog import RunLog

DEPLOY = "deploy"
ROLLBACK = "rollback"


def message_of(action: str, commit: str, version: str, images: Mapping[str, Digest], when: str) -> str:
    """The tag's message, one `key: value` per line: what was done, when (UTC, ISO 8601), the version where
    there is one, the commit and each image's digest."""
    lines = [f"action: {action}", f"deployed: {when}"]
    if version:
        lines.append(f"version: {version}")
    lines.append(f"commit: {commit}")
    lines.extend(f"image {name}: {digest}" for name, digest in sorted(images.items()))
    return "\n".join(lines)


def now() -> str:
    """The time as the message gives it: UTC, ISO 8601, to the second."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


COMMIT_UNKNOWN = "COMMIT"      # stands for a commit that could not be read, in the hand commands


def by_hand(commit: str, message: str) -> str:
    """The git commands that make the tag as the tool does, for a person to run from the checkout. The
    `-F -` takes the message from `printf`, so no editor opens."""
    printing = "printf '%s\\n' " + " ".join(shlex.quote(line) for line in message.split("\n"))
    return (f"{printing} | git tag -f -a -F - {settings.DEPLOYED_TAG} {commit} && "
            f"git push --force --no-follow-tags origin refs/tags/{settings.DEPLOYED_TAG}")


def warning(why: str, commit: str, message: str, env: str = "", *, may_have_moved: bool = False) -> Result:
    """The tag was left where it was: say why, and how to move it by hand. Where the commit is
    `COMMIT_UNKNOWN`, `env` names the `turpin status` that shows it. Where `may_have_moved`, a push that
    failed may have landed, and the warning says the tag may have been left where it was."""
    find = (f" (replace {COMMIT_UNKNOWN}, in both places, by the commit turpin status {env} shows, and add its "
            "version and image digests to the message as `version: …` and `image NAME: …` lines)"
            if commit == COMMIT_UNKNOWN else "")
    left = "may have been left where it was" if may_have_moved else "was left where it was"
    text = (f"{settings.DEPLOYED_TAG} {left} ({why}); once the application's verification passes, "
            f"move it from the application's checkout with: {by_hand(commit, message)}{find}")
    return Result(Outcome.WARNING, reason=Reason.DEPLOYED_TAG_NOT_MOVED.value, message=text)


def not_moved(action: str, why: str, env: str) -> Result:
    """The warning where the commit production runs is not known to this run."""
    return warning(why, COMMIT_UNKNOWN, message_of(action, COMMIT_UNKNOWN, "", {}, now()), env)


def interrupted(told: str, action: str, why: str, commit: str, version: str, images: Mapping[str, Digest]) -> str:
    """An interruption's message with the tag's note: the tag was not moved, and the hand commands."""
    return f"{told}; " + warning(why, commit, message_of(action, commit, version, images, now())).message


def move(repo: Path, log: RunLog, action: str, commit: str, version: str, images: Mapping[str, Digest],
         *, held_back: str = "") -> Result | None:
    """Move the tag to `commit`, or return the warning. `held_back` is why the check did not pass, where it
    did not: then nothing is moved. A Ctrl+C is raised again, saying what to do."""
    message = message_of(action, commit, version, images, now())
    if held_back:
        log.event("tag-held-back", tag=settings.DEPLOYED_TAG, commit=commit, why=held_back)
        return warning(held_back, commit, message)
    try:
        try:
            if not gitrepo.commit_present(repo, commit):
                return warning(f"commit {commit[:12]} is not in this checkout: run git fetch origin", commit, message)
        except ProgrammeError:
            pass        # the move below meets the same failure and says so
        gitrepo.move_tag(repo, settings.DEPLOYED_TAG, commit, message)
    except KeyboardInterrupt as stopped:
        done = "the deploy is live" if action == DEPLOY else "the rollback is done"
        put_back = ("; " + gitrepo.put_back_mend(settings.DEPLOYED_TAG) if isinstance(stopped, gitrepo.TagNotPutBack)
                    else "")
        lacks = ("where origin lacks the new tag" if put_back else "where origin lacks the new tag (the local tag is put back)")
        raise KeyboardInterrupt(
            f"interrupted while moving {settings.DEPLOYED_TAG}: {done}; git ls-remote origin "
            f"refs/tags/{settings.DEPLOYED_TAG} shows where the tag is, and {lacks} move it, once the application's "
            f"verification passes, with: {by_hand(commit, message)}{put_back}"
        ) from None
    except ProgrammeError as exc:
        log.event("check-failed", name="deployed-tag", reason=exc.result.reason)
        return warning(exc.result.message.rstrip("."), commit, message,
                       may_have_moved=bool(exc.result.metadata.get(gitrepo.ORIGIN_UNREAD)))
    except OSError as exc:
        log.event("check-failed", name="deployed-tag", reason=Reason.GIT_FAILED.value)
        return warning(f"git could not run: {exc.strerror or exc}", commit, message)
    log.event("deployed-tag", tag=settings.DEPLOYED_TAG, commit=commit)
    return None
