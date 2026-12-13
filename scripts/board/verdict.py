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

or `source = "status"`, for checks a runner of the application's own posts as commit
statuses, each under its check's name. Every gate and report that asks the question
(Turpin's `ci-passed`, `board-release.py checks`, `repo.ci_red_on_main`) asks it here.

The answer for each required check is one of `success`, `failure` (any concluded
result but success, such as `cancelled` or `skipped`), `pending` (its run has not
finished) and `missing` (the source has no result for it). Only `success` passes.
"""

from __future__ import annotations

import fnmatch
from typing import Sequence

from . import profile, sources

SUCCESS, PENDING, MISSING = "success", "pending", "missing"
SOURCES = ("actions", "status")


def source() -> dict:
    """The profile's `[release.verdict]`: {source, event, branches}. Stops naming the key
    where it is missing or wrong, as the profile reader does; never a built-in default."""
    spec = profile.technical()
    kind = spec.string("release.verdict.source")
    if kind not in SOURCES:
        raise profile.ProfileError(f"release.verdict.source is {kind!r}: it is one of {', '.join(SOURCES)}")
    if kind == "status":
        return {"source": kind}
    branches = spec.strings("release.verdict.branches")
    if not branches:
        raise profile.ProfileError("release.verdict.branches is empty: name the branch whose push runs judge")
    return {"source": kind, "event": spec.string("release.verdict.event"), "branches": branches}


def conclusions(sha: str, required: Sequence[str]) -> dict[str, str]:
    """{check: conclusion} for each required check on `sha`, from the profile's source."""
    named = source()
    if named["source"] == "status":
        seen = sources.status_conclusions(sha)
    else:
        seen = _actions(sha, named["event"], named["branches"])
    return {name: seen.get(name, MISSING) for name in required}


def _actions(sha: str, event: str, branches: Sequence[str]) -> dict[str, str]:
    """The jobs of the newest run of each workflow on `sha` started by `event` on a branch
    `branches` matches, each at its latest attempt. Where two workflows have a job of one
    name, a result that is not success wins, so nothing passes on one half of a name."""
    out: dict[str, str] = {}
    done: set[str] = set()
    for run in sources.workflow_runs(sha, event):
        if run["workflow"] in done or not any(fnmatch.fnmatchcase(run["branch"] or "", b) for b in branches):
            continue
        done.add(run["workflow"])
        for name, conclusion in sources.run_jobs(run["id"]).items():
            if out.get(name, SUCCESS) == SUCCESS:
                out[name] = conclusion
    return out
