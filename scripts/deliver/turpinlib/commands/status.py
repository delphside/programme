"""`turpin status ENV [--resync]`: what an environment runs, read from its host (design §6).

The state, the run folder's `state` and whether it lags, whether a request is running or died
part-way, the workload, the build `current` is, with each deploy's branch and work packages where it names them
(`branch B, work package #N`), the digests the containers run against it (a `jobs`
workload's images on the host), the release record those digests match, and the host files against the
payload's (a check). The read is safe to repeat, so a blip is retried. `--resync` has the host take the
lock and bring the run folder into step with `state.json` first, writing nothing else.
"""

from __future__ import annotations

from .. import gitrepo, hosts, profile
from ..cli import Args, Context
from ..model import BusinessError, Reason, Result, TechnicalError, Workload
from ..runlog import expected_gates

USAGE = "usage: turpin status ENV [--resync]\n"
MIN_ARGS = MAX_ARGS = 1
ENV_ARG = 0      # the environment's name is checked as the front end reads the arguments
FLAGS: dict[str, str] = {"--resync": "switch"}
# What `state.json` says while a deploy or rollback changes the host, or after a restore that failed: it holds jobs
# off, and only `turpin rollback` ends it.
MID_CHANGE = ("changing", "failed: the restore did not complete")
PREPARING = "preparing"
RUNNING = "running"


def environment_of(prof, name: str):
    """The profile's environment `name`, or a business error naming the profile."""
    if name not in prof.environments:
        raise BusinessError.make(Reason.ENVIRONMENT_UNKNOWN, f"the profile has no environment {name}: name one of "
                                 f"{', '.join(sorted(prof.environments)) or 'none'}", metadata={"environment": name})
    return prof.environments[name]


def matching_record(repo, prof, images: dict[str, str], log) -> str | None:
    """The version of the release record whose images are `images`, the last tag's if
    several; a tag with no record, or one this tool cannot read, is passed over."""
    found = None
    try:
        gitrepo.fetch_tags(repo)
    except TechnicalError as exc:
        log.event("fetch-tags-failed", reason=exc.result.reason)   # a stale view is all the record needs
    for prefix in (prof.tag_prefix, *prof.history_prefixes):
        for tag in gitrepo.tags(repo, prefix):
            try:
                record = gitrepo.record_of_tag(repo, tag)
            except BusinessError:
                continue
            if record is not None and {k: str(v) for k, v in record.images.items()} == images:
                found = str(record.version)
    return found


def source_text(deploy) -> str:
    """A deploy's source (design §6, *A build's source*): `branch B` or `branches B1, B2`, and `work package #N`
    or `work packages #N1, #N2`, joined by `, `; empty where it has neither."""
    parts = []
    for one, many, names in (("branch", "branches", deploy.branches),
                             ("work package", "work packages", deploy.work_packages)):
        if names:
            parts.append(f"{one if len(names) == 1 else many} {', '.join(names)}")
    return ", ".join(parts)


def deploy_line(label: str, deploy) -> str:
    """One deploy the host holds: its number, commit, version, release record, `smoke` and source."""
    record = f" record {deploy.record.version}" if deploy.record is not None else ""
    smoke = f"smoke passed {deploy.deployed}" if deploy.deployed else "smoke not passed"
    source = source_text(deploy)
    return (f"{label}: deploy {deploy.number} commit {deploy.build.commit} version {deploy.version or '-'}"
            f"{record} {smoke}{f' ({source})' if source else ''}")


def request_lines(name: str, status: hosts.HostStatus) -> list[str]:
    """What the host's state says is to be done, each condition that holds (design §11, *The run folder*). A live
    request overrides the rest: a change under way lags by design."""
    deployed = status.deployed
    if status.request_live:
        return [f"a request is running on the host: {name} is changing, and its run folder lags by design"]
    state = deployed.state or ""
    died = deployed.outcome == RUNNING
    lines = []
    if died:
        lines.append(f"request {deployed.request_id} died part-way or could not record its outcome: "
                     f"judge what the host holds from the state above")
    if state.startswith(MID_CHANGE):
        lines.append(f"the host is mid-change (state: {state}): run turpin rollback {name}")
    if state.startswith(PREPARING) and died:
        lines.append(f"a new deploy of {name} brings the run folder into step first")
    elif status.run_lags:
        lines.append(f"the run folder lags state.json ({', '.join(status.run_lags)}): run turpin status {name} --resync")
    return lines


def run(args: Args, ctx: Context) -> Result:
    repo = profile.repo_dir()
    prof = profile.read_working_tree(repo)
    ctx.start_log(prof.application, expected_gates("status"))
    name = args.positional[0]
    env = environment_of(prof, name)
    status = hosts.host_status(env.machine, prof.application, name, log=ctx.log, resync="--resync" in args.switches)
    deployed = status.deployed
    print(f"environment: {name} ({env.role.value})")
    print(f"workload: {status.workload or prof.workload.value}")
    print(f"state: {deployed.state or 'none (no turpin deploy yet)'}")
    print(f"run folder state: {status.run_state or 'none'}")
    if deployed.pending is not None:
        print(deploy_line("pending", deployed.pending))
    elif status.pending_number is not None:
        print(f"pending: deploy {status.pending_number} (folder not written)")
    if deployed.request_id is not None:
        print(f"last request: {deployed.request_id} {deployed.outcome}")
    for line in request_lines(name, status):
        print(line)
    current = deployed.current
    if current is None:
        print("current: none")
        return Result.ok()
    images = {k: str(v) for k, v in current.build.images.items()}
    print(deploy_line("current", current))
    if deployed.previous is not None:
        print(deploy_line("previous", deployed.previous))
    for image, digest in images.items():
        print(f"image {image} {digest}")
    running = sorted(status.running)
    # a `jobs` workload runs no container: its images are on the host or they are not
    label = "images on the host" if status.workload == Workload.JOBS.value else "running"
    if running == sorted(images.values()):
        print(f"{label}: the current digests")
    else:
        print(f"{label}: DIFFERS from the current digests ({' '.join(running)})")
    print(f"record: {matching_record(repo, prof, images, ctx.log) or 'none matches'}")
    for dest, state in status.host_files:
        print(f"host file {dest}: {state}")
    return Result.ok()
