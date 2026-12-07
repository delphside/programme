"""`turpin list [ENV]` (design §6, R40).

With no ENV, one line per environment in the profile, by name: its role, the machine it
runs on and its URL where it has one. That reads the profile alone: no host, tag or registry.

With ENV, the release records beside what ENV runs. One line per release tag, oldest first:
version, commit, when it was made, and a mark on the one whose images are the ones ENV runs
now. A tag with no record is history, and says so. The read is safe to repeat, so a blip
reading the host is retried.
"""

from __future__ import annotations

from .. import gitrepo, hosts, profile
from ..cli import Args, Context
from ..model import BusinessError, Reason, Result, TechnicalError
from .status import environment_of

USAGE = "usage: turpin list [ENV]\n"
MIN_ARGS, MAX_ARGS = 0, 1
ENV_ARG = 0      # the environment's name is checked as the front end reads the arguments
FLAGS: dict[str, str] = {}


def list_environments(prof) -> Result:
    """One aligned line for each environment of the profile, sorted by name."""
    envs = [prof.environments[name] for name in sorted(prof.environments)]
    if not envs:
        print("the profile has no environments")
        return Result.ok()
    name_w = max(len(e.name) for e in envs)
    role_w = max(len(e.role.value) for e in envs)
    host_w = max(len(e.machine) for e in envs)
    for e in envs:
        print(f"{e.name:<{name_w}}  role {e.role.value:<{role_w}}  host {e.machine:<{host_w}}  {e.url or ''}".rstrip())
    return Result.ok()


def run(args: Args, ctx: Context) -> Result:
    repo = profile.repo_dir()
    prof = profile.read_working_tree(repo)
    ctx.start_log(prof.application)
    if not args.positional:
        return list_environments(prof)
    name = args.positional[0]
    env = environment_of(prof, name)
    try:
        gitrepo.fetch_tags(repo)
    except TechnicalError as exc:
        ctx.log.event("fetch-tags-failed", reason=exc.result.reason)   # a stale view still lists
    deployed = hosts.host_status(env.machine, prof.application, name, log=ctx.log).deployed
    running = {k: str(v) for k, v in deployed.current.build.images.items()} if deployed.current else {}
    prefixes = (prof.tag_prefix, *prof.history_prefixes)
    for tag, version in sorted(gitrepo.release_tags(repo, prefixes).items(), key=lambda item: item[1]):
        try:
            record = gitrepo.record_of_tag(repo, tag)
        except BusinessError as exc:
            if exc.result.reason != Reason.RECORD_VERSION_UNKNOWN.value:
                raise
            print(f"{version}  (a record this tool does not read)")
            continue
        if record is None:
            print(f"{version}  (history: no record)")
            continue
        mark = f"  <- {name} runs this" if {k: str(v) for k, v in record.images.items()} == running else ""
        print(f"{record.version}  {record.commit[:12]}  {record.made}{mark}")
    return Result.ok()
