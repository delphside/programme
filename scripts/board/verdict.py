"""A commit's CI verdict: each required check's conclusion, from the one source the
application's technical profile names (delphside/programme#348).

**A gate names the source it depends on.** One commit has many runs, and they do not
test the same thing: a branch push skips the jobs it skips, a pull request's run tests
the commit merged into its base rather than the commit alone, and a tag push runs the
commit again for nothing. So "did CI pass for this commit" has no answer until a source
is named, and an "any green run" answer passes a commit on another tree's result. The
profile names it once, in `[release.verdict]`:

    source = "actions"             # a GitHub Actions run of the commit
    event = "push"                 # the run's event
    branches = ["main", "release/*"]   # the branch it was pushed to (fnmatch patterns)

or `source = "status"` with `poster = "<login>"`, for checks a CI runner the
application runs itself posts as commit statuses, each under its check's name; a status
another poster sets on the commit does not count. A tag push's `head_branch` is the tag's
name, so a pattern matches tags as well as branches: `release/*` would take a tag named
`release/x`; an empty pattern, or one that matches any name (`*`, `**`), is refused,
and so is a pull request event, whose run tests a merge rather than the commit. Every gate and report that asks the question
(Turpin's `ci-passed`, `board-release.py checks`, `repo.ci_red_on_main`) asks it here.

The answer for each required check is one of `success`, `failure` (any concluded
result but success, such as `cancelled` or `skipped`), `pending` (its run has not
finished) and `missing` (the source has no result for it). Only `success` passes.
Where one name has several results (a matrix's jobs, or two workflows), the worst
stands: a failure, then pending, then success.
"""

from __future__ import annotations

import fnmatch
from typing import Sequence

from . import profile, sources

SUCCESS, PENDING, MISSING = "success", "pending", "missing"
SOURCES = ("actions", "status")
# Names no profile would list: a pattern matching either matches any branch or tag.
_PROBES = ("zz-verdict-probe-branch", "v0.0.0-verdict-probe")
# Events whose runs test a merge result rather than the commit.
_MERGE_EVENTS = ("pull_request", "pull_request_target")


def worst(results) -> str:
    """The one result standing for several of one name: a failure (any concluded result
    but success), then pending, then success. `missing` where there are none."""
    results = list(results)
    if not results:
        return MISSING
    return max(results, key=lambda r: 0 if r == SUCCESS else 1 if r == PENDING else 2)


def source() -> dict:
    """The profile's `[release.verdict]`: {source, event, branches} or {source, poster}.
    Stops naming the key where it is missing or wrong, as the profile reader does; never
    a built-in default."""
    spec = profile.technical()
    kind = spec.string("release.verdict.source")
    if kind not in SOURCES:
        raise profile.ProfileError(f"{spec.source}: `release.verdict.source` is {kind!r}: "
                                   f"it is one of {', '.join(SOURCES)}")
    if kind == "status":
        return {"source": kind, "poster": spec.string("release.verdict.poster")}
    branches = spec.strings("release.verdict.branches")
    if not branches or any(not b.strip() or any(fnmatch.fnmatchcase(p, b) for p in _PROBES) for b in branches):
        raise profile.ProfileError(f"{spec.source}: `release.verdict.branches` is {branches!r}: name the "
                                   "branches whose runs judge; an empty pattern, or one that matches "
                                   "a name no profile would list (such as `*`), is refused")
    event = spec.string("release.verdict.event")
    if event in _MERGE_EVENTS:
        raise profile.ProfileError(f"{spec.source}: `release.verdict.event` is {event!r}: a pull "
                                   "request's run tests the commit merged into its base, not the commit")
    return {"source": kind, "event": event, "branches": branches}


def conclusions(sha: str, required: Sequence[str]) -> dict[str, str]:
    """{check: conclusion} for each required check on `sha`, from the profile's source."""
    named = source()
    sha = sources.full_sha(sha)
    if named["source"] == "status":
        seen = sources.status_conclusions(sha, named["poster"])
    else:
        seen = _actions(sha, named["event"], named["branches"])
    return {name: seen.get(name, MISSING) for name in required}


def _actions(sha: str, event: str, branches: Sequence[str]) -> dict[str, str]:
    """The jobs of the newest run of each workflow on `sha` started by `event` on a branch
    `branches` matches, each at its latest attempt. Where two workflows have a job of one
    name, the worst stands, so nothing passes on one half of a name."""
    seen: dict[str, list[str]] = {}
    done: set[str] = set()
    for run in sources.workflow_runs(sha, event):
        if run["workflow"] in done or not any(fnmatch.fnmatchcase(run["branch"] or "", b) for b in branches):
            continue
        done.add(run["workflow"])
        for name, conclusion in sources.run_jobs(run["id"]):
            seen.setdefault(name, []).append(conclusion)
    return {name: worst(results) for name, results in seen.items()}
