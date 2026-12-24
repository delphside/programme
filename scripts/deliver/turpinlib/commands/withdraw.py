"""`turpin withdraw VERSION REASON`: record a release as withdrawn, because it is to be replaced or
abandoned (design §9, *Valid releases*). It is then not deployed, and a later release need not contain it, unless production runs it. A rollback or
a deploy that takes a release out of production records it itself. Safe to rerun."""

from __future__ import annotations

from .. import gitrepo, profile, validity
from ..cli import Args, Context
from ..model import BusinessError, Reason, Result, Version, read_input
from ..runlog import expected_gates

USAGE = "usage: turpin withdraw VERSION REASON\n"
MIN_ARGS = MAX_ARGS = 2
FLAGS: dict[str, str] = {}


def run(args: Args, ctx: Context) -> Result:
    repo = profile.repo_dir()
    prof = profile.read_working_tree(repo)
    ctx.start_log(prof.application, expected_gates("withdraw"))
    version = read_input("VERSION", Version.parse, args.positional[0].removeprefix("v"))
    why = args.positional[1]
    if not why.strip():
        raise BusinessError.make(Reason.WITHDRAW_NEEDS_REASON, "withdraw: say why the release is to be replaced or abandoned")
    gitrepo.fetch_tags(repo)
    if gitrepo.tag_for_version(repo, prof, str(version)) is None:
        raise BusinessError.make(Reason.TAG_NOT_FOUND, f"withdraw: there is no tag for {version}: name a released "
                                 f"version", metadata={"version": str(version)})
    if version in validity.withdrawn(repo):
        print(f"{version} is already withdrawn: nothing changed")
        return Result.ok()
    try:
        validity.record(repo, prof, version, why)
    except KeyboardInterrupt:
        raise KeyboardInterrupt(f"interrupted while recording {version}: it may not be recorded; run "
                                f"turpin withdraw {version} REASON again, which is safe") from None
    ctx.log.event("release-withdrawn", version=str(version), why=why)
    print(f"{version} is withdrawn: {why}")
    return Result.ok()
