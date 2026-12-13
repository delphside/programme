"""`turpin list [ENV]` (design §6, R40).

The release records beside what the environments run. One line per released version, oldest first,
however many tags carry it:
version, commit, when it was made, and a mark on the one whose images an environment runs now.
A version none of whose tags has a record is history, and says so. The read is safe to repeat, so a blip reading a
host is retried.

With ENV, the mark is `<- ENV runs this`, and the lines end with ENV's `runs no listed release` line where it
runs none. With no ENV, each environment of the profile is read
once and the mark names every one that runs the release: `<- runs on: preview, rehearsal`. After
the release lines, an environment that runs no listed release says so, with its commit and the build's
branch and work package where it names them (`rehearsal: runs no listed release (commit XXXXXXXXXXXX, branch B,
work package #N)`), one with nothing deployed says so, and one whose host cannot be read is listed with the
error and ends the command done with errors (exit 3): the others are still listed.
"""

from __future__ import annotations

from .. import gitrepo, hosts, profile, remote
from ..cli import Args, Context
from ..model import BusinessError, ProgrammeError, Reason, Result, TechnicalError
from .status import environment_of, source_text

USAGE = "usage: turpin list [ENV]\n"
MIN_ARGS, MAX_ARGS = 0, 1
ENV_ARG = 0      # the environment's name is checked as the front end reads the arguments
FLAGS: dict[str, str] = {}


def images_of(deployed) -> dict[str, str]:
    """The digests an environment's `current` build runs, by image; empty where nothing is deployed."""
    return {k: str(v) for k, v in deployed.current.build.images.items()} if deployed.current else {}


UNREAD = "unread"     # _record's answer where a tag holds a record of a version this tool does not read


def _record(repo, tags: list[str]):
    """The record of a version carried by `tags`, in prefix order: the first tag's record that this
    tool reads; else `UNREAD` where a tag holds a record it does not read; else None."""
    unread = False
    for tag in tags:
        try:
            record = gitrepo.record_of_tag(repo, tag)
        except BusinessError as exc:
            if exc.result.reason != Reason.RECORD_VERSION_UNKNOWN.value:
                raise
            unread = True
            continue
        if record is not None:
            return record
    return UNREAD if unread else None


def print_releases(repo, prof, running: dict[str, dict[str, str]], mark) -> set[str]:
    """One line per released version, oldest first, however many tags carry it (#348): its record
    is read from its tags in prefix order, the release prefix first, and an environment is matched
    against that record alone. `running` is each environment's
    digests; `mark(names)` gives the text after a release run by those environments. Returns the
    environments that run one."""
    matched: set[str] = set()
    prefixes = (prof.tag_prefix, *prof.history_prefixes)
    by_version: dict = {}
    for tag, version in gitrepo.release_tags(repo, prefixes).items():     # in prefix order
        by_version.setdefault(version, []).append(tag)
    for version in sorted(by_version):
        record = _record(repo, by_version[version])
        if record == UNREAD:
            print(f"{version}  (a record this tool does not read)")
            continue
        if record is None:
            print(f"{version}  (history: no record)")
            continue
        images = {k: str(v) for k, v in record.images.items()}
        names = sorted(name for name, digests in running.items() if digests == images)
        matched.update(names)
        print(f"{record.version}  {record.commit[:12]}  {record.made}{mark(names)}")
    return matched


def no_release_line(name: str, current) -> str:
    """An environment that runs no listed release: its commit, and the build's source where it names one."""
    source = source_text(current)
    return f"{name}: runs no listed release (commit {current.build.commit[:12]}{f', {source}' if source else ''})"


def fetch_tags(repo, ctx: Context) -> None:
    try:
        gitrepo.fetch_tags(repo)
    except TechnicalError as exc:
        ctx.log.event("fetch-tags-failed", reason=exc.result.reason)   # a stale view still lists


def list_all(repo, prof, ctx: Context) -> Result:
    """Every release with the environments that run it, each environment's host read once."""
    fetch_tags(repo, ctx)
    running: dict[str, dict[str, str]] = {}
    currents: dict = {}
    unread: dict[str, ProgrammeError] = {}
    for name in sorted(prof.environments):
        try:
            deployed = hosts.host_status(prof.environments[name].machine, prof.application, name, log=ctx.log).deployed
        except ProgrammeError as exc:      # any failure reading one host, an unexpected one included
            unread[name] = exc
            continue
        running[name] = images_of(deployed)
        currents[name] = deployed.current
    matched = print_releases(repo, prof, running, lambda names: f"  <- runs on: {', '.join(names)}" if names else "")
    for name in sorted(prof.environments):
        if name in unread:
            print(f"{name}: its host could not be read: {unread[name].result.message}")
        elif name not in matched:
            current = currents[name]
            print(no_release_line(name, current) if current else f"{name}: nothing deployed")
    if unread:
        return remote.done_with_errors(
            Reason.LIST_HOST_UNREADABLE,
            f"{len(unread)} of {len(prof.environments)} environments could not be read: "
            "rerun turpin list, or turpin status ENV for one", list(unread.values()))
    return Result.ok()


def run(args: Args, ctx: Context) -> Result:
    repo = profile.repo_dir()
    prof = profile.read_working_tree(repo)
    ctx.start_log(prof.application)
    if not args.positional:
        return list_all(repo, prof, ctx)
    name = args.positional[0]
    env = environment_of(prof, name)
    fetch_tags(repo, ctx)
    deployed = hosts.host_status(env.machine, prof.application, name, log=ctx.log).deployed
    matched = print_releases(repo, prof, {name: images_of(deployed)},
                             lambda names: f"  <- {name} runs this" if names else "")
    if deployed.current and name not in matched:
        print(no_release_line(name, deployed.current))
    return Result.ok()
