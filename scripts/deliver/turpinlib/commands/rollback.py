"""`turpin rollback ENV`: ENV's previous deploy, by the host's state table (design §6, §11).

The host's `turpin-host rollback` takes the lock and acts by the state it finds. The
request is an *idempotent receiver*'s: its `request_id` is made once here and kept across
retries, and a retry sends `repeat` true, so the host answers the repeat from its record
and the rollback takes effect at most once.

A bare host has no payload on disk to name the fallback, so the request carries
`[turpin].fallback`, which the host names on that refusal.

A Ctrl+C closes the host's input. The host reads it only until it holds the lock, so a
rollback that had begun runs to its end and this exits by its result, saying so. On production
a host call whose outcome was not seen (an `ssh`-level failure, or a repeat's end) keeps its error and says the tag was
not moved.

On production, once the rollback is done, the `deployed/production` tag moves to the commit the host
now runs (design §9, *The production tag*); a failure to move it is a warning.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from pathlib import Path

from .. import deployed, hosts, profile, settings
from ..cli import Args, Context
from ..model import Environment, ErrorType, Outcome, ProgrammeError, Profile, Reason, Result, Role
from ..runlog import expected_gates
from .deploy import combine
from .status import environment_of

USAGE = "usage: turpin rollback ENV\n"
MIN_ARGS = MAX_ARGS = 1
ENV_ARG = 0      # the environment's name is checked as the front end reads the arguments
FLAGS: dict[str, str] = {}

NO_FALLBACK = "the application has named no fallback"


def request_for(prof, env, request_id: str, repeat: bool) -> dict:
    """The request `turpin-host rollback` reads (design §6's table)."""
    return {
        "request_id": request_id, "repeat": repeat, "app": prof.application, "env": env.name,
        "role": env.role.value, "login": env.login.value,
        "repo": prof.releases if env.role is Role.PRODUCTION else prof.candidates,
        "lock": env.lock, "project": env.project, "url": env.url or "", "pull_timeout": env.pull_timeout, "wait": None,
        # a repeat waits for the lock the length of time settings.py names (design §11)
        "lock_wait": settings.WAIT_DEFAULT_MINUTES if repeat else None,
        "fallback": prof.fallback or NO_FALLBACK}


def after_began(env: Environment, failed: bool = False) -> str:
    """What an interruption that came after the rollback began says: the rollback ran to its end, and on
    production, unless it failed, the tag was not moved."""
    told = ("the interruption came after the rollback began, so it ran to its end: "
            f"run turpin status {env.name} to see what {env.name} runs")
    if env.role is Role.PRODUCTION and not failed:
        told += "; " + deployed.not_moved(deployed.ROLLBACK, "the rollback was interrupted", env.name).message
    return told


def run(args: Args, ctx: Context) -> Result:
    repo = profile.repo_dir()
    prof = profile.read_working_tree(repo)
    ctx.start_log(prof.application, expected_gates("rollback"))
    env = environment_of(prof, args.positional[0])
    request_id = str(uuid.uuid4())      # once per command, kept across its retries
    try:
        call = hosts.call_host(env.machine, ["rollback", prof.application, env.name], log=ctx.log,
                               request=lambda repeat: request_for(prof, env, request_id, repeat),
                               retry=True, note_earlier_attempt=True,
                               where=f"run turpin status {env.name} to see where it stopped")
    except KeyboardInterrupt as stopped:
        if isinstance(stopped, hosts.HostInterrupted) and not stopped.outcome_unseen:
            # the host reads an interruption only while it waits for the lock (§6, item 3)
            raise KeyboardInterrupt(f"interrupted while waiting for the lock: nothing changed; "
                                    f"run turpin rollback {env.name} again") from None
        # any other interruption, or the host's after a repeat: the call may have reached the host and taken the lock
        told = (f"interrupted: the call may have reached the host; "
                f"run turpin status {env.name} to see what it holds")
        if env.role is Role.PRODUCTION:
            told += "; " + deployed.not_moved(deployed.ROLLBACK, "the rollback was interrupted", env.name).message
        raise KeyboardInterrupt(told) from None
    except ProgrammeError as exc:
        if exc.outcome_unseen and env.role is Role.PRODUCTION:
            # an ssh-level failure: what the host did was not seen; the error and its exit stand, with the tag's note
            told = deployed.not_moved(deployed.ROLLBACK, "the host's outcome was not seen and the rollback may have run",
                                      env.name).message
            raise type(exc)(replace(exc.result, message=f"{exc.result.message.rstrip('.')}; {told}")) from exc
        if not exc.after_interruption:
            raise
        # the host ran to its end after the interruption and failed: its failure, with what came after it
        raise type(exc)(replace(exc.result, message=f"{exc.result.message.rstrip('.')}; {after_began(env, failed=True)}")) from exc
    found: list[Result] = []
    if call.code == 3:      # the host's last write of the run folder failed after its pivot: the rollback stands (§11)
        told = call.result
        found.append(Result(Outcome.ERROR, ErrorType.TECHNICAL, False,
                      told.reason if told is not None and told.reason else Reason.DEPLOY_LIVE_WITH_ERRORS.value,
                      message=f"the rollback is done, but a step after it failed on the host (the message above): "
                              f"run turpin status {env.name} to see what it holds, and turpin status {env.name} --resync "
                              "to make the run folder match the record",
                      cause=told))
    if call.interrupted:
        # the host ran to its end once it held the lock (§6, item 3); the tag is not moved
        found.append(Result(Outcome.WARNING, reason=Reason.INTERRUPTED_AFTER_ROLLBACK_BEGAN.value,
                            message=after_began(env)))
    if env.role is Role.PRODUCTION and not call.interrupted:
        try:
            moved = move_tag(repo, prof, env, ctx)
        except KeyboardInterrupt as exc:
            raise KeyboardInterrupt("; ".join([str(exc), *(r.message for r in found)])) from None
        if moved is not None:
            found.append(moved)
    if not found:
        return Result.ok()
    return found[0] if len(found) == 1 else combine(found)


def move_tag(repo: Path, prof: Profile, env: Environment, ctx: Context) -> Result | None:
    """The `deployed/production` tag to the commit production now runs, read from the host's state (the
    rollback's result does not carry it), the message saying it was a rollback (design §9, *The production tag*)."""
    try:
        status = hosts.host_status(env.machine, prof.application, env.name, log=ctx.log)
        if status.interrupted:      # the call's own Ctrl+C was held until it returned: the tag is not moved
            raise KeyboardInterrupt
        current = status.deployed.current
    except ProgrammeError as exc:
        return deployed.not_moved(deployed.ROLLBACK, f"the host's state could not be read: "
                                  f"{exc.result.message.rstrip('.')}", env.name)
    except KeyboardInterrupt:
        raise KeyboardInterrupt("interrupted while reading the host's state: the rollback is done; "
                                + deployed.not_moved(deployed.ROLLBACK, "the host's state was not read",
                                                     env.name).message) from None
    if current is None:
        return deployed.not_moved(deployed.ROLLBACK, "the host reports no current deploy", env.name)
    return deployed.move(repo, ctx.log, deployed.ROLLBACK, current.build.commit, current.version,
                         current.build.images)
