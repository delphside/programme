"""`turpin env create|destroy NAME` and `turpin env list` (design §6, R37, R40).

`create` and `destroy`: an ephemeral environment on this machine. The work is `turpin-host env`'s,
which reads the profile `TURPIN_PROFILE` names, makes or removes the user, the state folder, the
`.env` (its secrets asked for at a hidden prompt) and the Compose project, and runs the `env-*`
hooks. This reads the profile of the current folder's checkout, refusing where it has none, and
sets `TURPIN_PROFILE` to it in the child's environment alone, so a person never sets it at a
shell. It runs `turpin-host env` on this machine with the person's own terminal, since the prompt
is the person's, and maps its exit status.

`list`: one aligned line for each environment of the profile, by name: its role, the machine it
runs on and its URL where it has one. That reads the profile alone: no host, tag or registry.
"""

from __future__ import annotations

from .. import hosts, profile, settings
from ..cli import Args, Context, UsageError
from ..model import Result

USAGE = "usage: turpin env create|destroy NAME\n       turpin env list\n"
MIN_ARGS, MAX_ARGS = 1, 2
ENV_ARG = 1      # the environment's name is checked as the front end reads the arguments, where it is given
FLAGS: dict[str, str] = {}


def check_args(args: Args) -> None:
    """`create` and `destroy` take a name, `list` none; anything else is not a subcommand."""
    sub, given = args.positional[0], len(args.positional) - 1
    if sub not in ("create", "destroy", "list"):
        raise UsageError(f"unknown env subcommand {sub!r}")
    if sub == "list" and given:
        raise UsageError("env list takes no name")
    if sub != "list" and not given:
        raise UsageError(f"env {sub} needs a name")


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
    if args.positional[0] == "list":
        prof = profile.read_working_tree(profile.repo_dir())
        ctx.start_log(prof.application)
        return list_environments(prof)
    repo = profile.repo_dir()
    ctx.start_log(profile.read_working_tree(repo).application)      # refuses a checkout with no profile
    own = profile.profile_path(repo, note=False)
    hosts.call_attached(["env", *args.positional], f"turpin env {' '.join(args.positional)}",
                        extra={settings.ENV_PROFILE: str(own)})
    return Result.ok()
