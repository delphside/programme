"""`turpin deploy ENV REF`: a commit's or a release's images to an environment (design §6, §9, §11).

The controller resolves REF (the `ref` gate), runs the gates that read the registry, the
board's tags and the hosts' states (`valid-release`, `production-record`,
`rehearsal-level`), and sends the host one request, which the host answers by §11's steps. The
request is an *idempotent receiver*'s: its `request_id` is made once here and kept across
retries, and a retry sends `repeat` true, so the host answers it from its record and the deploy takes effect at most
once.

The pivot is the host's step 10 (`finished`). Before it, an error stops the run by its
type and the host has undone what it changed. After it, a failure is an error, the steps
that do not need it still run, and the exit is 3, the message naming what reruns it:
the host's prune (the next deploy), `settle` on production (`turpin settle VERSION`), and
`post-deploy`, a check whose failure is only a warning, and on production the move of the
`deployed/production` tag and the record of the releases that are withdrawn, warnings too
(design §9, *The production tag* and *Valid releases*).

A Ctrl+C closes the host's input: before the pivot the host undoes the deploy, after it
the change stays live. The message says which, and only says "nothing changed" where the
host confirms it.
"""

from __future__ import annotations

import tempfile
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import deployed, gates, gitrepo, hooks, hosts, profile, remote, settings, validity
from ..cli import Args, Context
from ..model import (ComponentKind, Environment, ErrorType, FormError, Outcome, Profile, ProgrammeError, Reason,
                     Result, Role, Version)
from ..registry import connect
from ..registry.port import RegistryPort
from ..runlog import RunLog, expected_gates, state_folder
from . import settle
from .status import environment_of

USAGE = ("usage: turpin deploy ENV REF [--wait[=MIN]] [--check] [--set-aside GATE REASON]\n"
         "                         [--unrecorded REASON] [--off-level REASON] [--downgrade REASON]\n")
MIN_ARGS = MAX_ARGS = 2
ENV_ARG = 0      # the environment's name is checked as the front end reads the arguments
FLAGS = {"--wait": "optional", "--check": "switch"}
GATE_FLAGS = ("--set-aside", "--unrecorded", "--off-level", "--downgrade")


def wait_minutes(args: Args) -> int | None:
    """`--wait[=MIN]`: the minutes to wait for the lock and for a hook's *not yet*."""
    if "--wait" not in args.values:
        return None
    text = args.values["--wait"]
    if text == "":
        return settings.WAIT_DEFAULT_MINUTES
    if not text.isdigit():
        raise FormError("--wait", text, "a number of minutes", "NOT_MINUTES").business("--wait")
    return int(text)


def open_registry(prof: Profile, log: RunLog) -> RegistryPort:
    """The controller's own registry login (read only), made on the first read."""
    return connect.connect(prof.application, connect.component_of(ComponentKind.CONTROLLER, prof.login), log)


def request_for(prof: Profile, env: Environment, resolved: gates.Resolved, request_id: str, repeat: bool, *,
                wait: int | None, check: bool, set_aside: list[tuple[str, str]],
                source: dict[str, list[str]]) -> dict[str, Any]:
    """The request `turpin-host deploy` reads (design §6's table)."""
    return {
        "request_id": request_id, "repeat": repeat, "app": prof.application, "env": env.name,
        "role": env.role.value, "sha": resolved.commit, "version": resolved.version,
        "images": {name: str(digest) for name, digest in resolved.images.items()},
        "repo": prof.releases if env.role is Role.PRODUCTION else prof.candidates,
        "login": env.login.value,
        # the builder's login where the environment is on the builder's machine, else the environment's own
        "login_component": profile.login_component(prof, env),
        "payload_image": resolved.commit_profile.payload_image or "",
        "pull_timeout": env.pull_timeout, "lock": env.lock, "project": env.project, "url": env.url or "", "wait": wait,
        # a repeat waits for the lock the length of time `--wait` or settings.py names (design §11)
        "lock_wait": wait if wait is not None else (settings.WAIT_DEFAULT_MINUTES if repeat else None),
        "check": check, "local": resolved.local,
        "record": resolved.record.to_json() if resolved.record is not None else None,
        "set_aside": [{"gate": gate, "reason": reason} for gate, reason in set_aside],
        "host_files": env.host_files, "env_join": list(env.join), "source": source}


def copy_unrecorded(prof: Profile, log: RunLog, resolved: gates.Resolved) -> None:
    """`--unrecorded`: each image by digest into releases as `SHA-IMAGE`, by `turpin promote` on the
    release copier, with its login (R33). A copy already there is a no-op, so a blip is retried."""
    request = {"login": prof.copy_login.value, "candidates": prof.candidates, "releases": prof.releases,
               "commit": resolved.commit, "images": {name: str(digest) for name, digest in resolved.images.items()},
               "version": None, "record": None}
    log.event("step", name="copier", where=prof.copy_on)
    remote.call_turpin(prof.copy_on, ["promote", prof.application], log=log, request=request, retry=True,
                       where=f"run turpin deploy production {resolved.commit} --unrecorded again")


def post_deploy(repo: Path, env: Environment, resolved: gates.Resolved, prof: Profile, log: RunLog) -> Result | None:
    """The application's `post-deploy` check, from the commit's hooks, run on the controller.
    A failure is a warning: the deploy stands."""
    def could_not(why: str) -> str:
        return f"check post-deploy could not run: {why} (the deploy stands; turpin rollback {env.name} undoes it)"

    try:
        present = gitrepo.hooks_present(repo, resolved.commit)
    except ProgrammeError as exc:      # git failed: the check is not skipped, so the tag is held back
        log.event("check-failed", name="post-deploy", reason=exc.result.reason)
        return Result(Outcome.WARNING, reason=Reason.POST_DEPLOY_REPORTED.value, message=could_not(exc.result.message))
    if not present:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        if not gitrepo.export_paths(repo, resolved.commit, ["turpin/hooks"], Path(tmp)):
            log.event("check-failed", name="post-deploy", reason=Reason.GIT_FAILED.value)
            return Result(Outcome.WARNING, reason=Reason.POST_DEPLOY_REPORTED.value,
                          message=could_not("git could not export the commit's hooks"))
        try:
            path = hooks.find_hook(Path(tmp) / "turpin" / "hooks", "post-deploy")
            if path is None:
                return None
            result = hooks.run_hook(path, hooks.HookEnv(
                app=prof.application, env=env.name, role=env.role.value, sha=resolved.commit,
                version=resolved.version, state=str(state_folder(prof.application)),
                images={name: str(digest) for name, digest in resolved.images.items()}, url=env.url or ""), cwd=repo)
        except ProgrammeError as exc:
            text = could_not(exc.result.message)
            log.event("check-failed", name="post-deploy", reason=exc.result.reason)
            return Result(Outcome.WARNING, reason=Reason.POST_DEPLOY_REPORTED.value, message=text)
    if result.passed:
        return None
    log.event("check-failed", name="post-deploy", code=result.code)
    return Result(Outcome.WARNING, reason=Reason.POST_DEPLOY_REPORTED.value,
                  message=f"check post-deploy reported exit {result.code} (the deploy stands; "
                          f"turpin rollback {env.name} undoes it)")


def after_the_pivot(result: Result, rerun: str) -> Result:
    """A step after the pivot that raised: an error, not a stop, naming what reruns it."""
    return Result(Outcome.ERROR, result.type, result.blip, result.reason, result.domain,
                  f"{result.message.rstrip('.')}; rerun {rerun}", result.metadata, result.violations, result)


def combine(found: list[Result]) -> Result:
    """The deploy's own result once it is live: ok, a warning, or done with errors (3)."""
    if not found:
        return Result.ok()
    failed = [r for r in found if r.outcome is Outcome.ERROR]
    if not failed:
        return found[0] if len(found) == 1 else Result(Outcome.WARNING, reason=found[0].reason,
                                                        message="; ".join(r.message for r in found), errors=tuple(found))
    first = failed[0]
    return Result(Outcome.ERROR, first.type, first.blip, first.reason, first.domain,
                  "; ".join(r.message for r in found), {"errors": len(failed)}, (), None, tuple(found))


def run(args: Args, ctx: Context) -> Result:
    repo = profile.repo_dir()
    prof = profile.read_working_tree(repo)
    name, ref = args.positional
    env = environment_of(prof, name)
    check = "--check" in args.switches
    wait = wait_minutes(args)
    ctx.start_log(prof.application, expected_gates("deploy", env.role, check))
    log = ctx.log
    log.event("deploy", env=name, role=env.role.value, ref=ref)
    rerun = f"turpin deploy {name} {ref}"
    registry_port: list[RegistryPort] = []
    was_running: str | None = None      # the commit production ran before this deploy
    ends: list[Version] | None = []     # the releases this deploy takes out, until it has recorded them
    copied: list[str] = []      # set once the copy to releases (`--unrecorded`) has been started

    def registry() -> RegistryPort:
        if not registry_port:
            registry_port.append(open_registry(prof, log))
        return registry_port[0]

    try:
        gates.check_flags_for_role(log, env, "--unrecorded" in args.reasons, "--off-level" in args.reasons,
                                   "--downgrade" in args.reasons)
        resolved = gates.resolve(log, repo, prof, env, ref, registry=registry, unrecorded="--unrecorded" in args.reasons)
        gates.check_host_files(log, prof, env, [f.dest for f in resolved.commit_profile.host_files])
        if env.role is Role.PRODUCTION:
            # before the record's gate, which copies the images under `--unrecorded`
            was_running = gates.valid_release(log, repo, prof, env, resolved, downgrade_reason=args.reasons.get("--downgrade"))
            ends = validity.would_take_out(repo, prof, was_running, resolved.commit)
            gates.production_record(
                log, prof, resolved, registry, unrecorded_reason=args.reasons.get("--unrecorded"),
                copy=None if check else lambda found: (copied.append(found.commit), copy_unrecorded(prof, log, found)))
        if env.role is Role.REHEARSAL:
            gates.rehearsal_level(log, repo, prof, env, resolved, off_level_reason=args.reasons.get("--off-level"))
        source = gitrepo.source_of(repo, resolved.commit, log)      # worked out once, not once per retry
    except KeyboardInterrupt:
        raise KeyboardInterrupt(
            "interrupted before the host was called: nothing that runs changed and the change is not live; "
            + ("the copy of the images to releases was started (one already there is a no-op); " if copied else "")
            + f"run {rerun} again") from None

    request_id = str(uuid.uuid4())      # once per command, kept across its retries
    errors: list[Result] = []

    settles = env.role is Role.PRODUCTION and resolved.record is not None

    def only_where_live() -> str:
        """Where the call may not have been seen to end: the commands are for a commit that runs, and a deploy
        with a record is settled before the tag moves, so a deploy live and not settled is settled first."""
        return (f"run these only where turpin status {name} shows it runs {resolved.commit}"
                + (f", and run turpin settle {resolved.version} first where it shows the deploy live"
                   if settles else ""))

    def tag_note(told: str, why: str, may_be_live: bool = False) -> str:
        """An interruption keeps what an earlier step left to do; on production it also says that the
        production tag was not moved, and which releases were not recorded as withdrawn, with the commands."""
        told = "; ".join([told, *(r.message for r in errors)])
        if env.role is not Role.PRODUCTION or check:
            return told
        unrecorded = validity.note(ends, f"where turpin status {name} shows it runs {resolved.commit}, "
                                   if may_be_live else "")
        told = "; ".join(filter(None, [told, unrecorded]))
        return deployed.interrupted(told, deployed.DEPLOY, why, resolved.commit, resolved.version or "",
                                    resolved.images)

    try:
        call = hosts.call_host(
            env.machine, ["deploy", prof.application, name], log=log, retry=True, note_earlier_attempt=True,
            request=lambda repeat: request_for(prof, env, resolved, request_id, repeat, wait=wait, check=check,
                                               set_aside=args.set_aside, source=source),
            where=f"run turpin status {name} to see where it stopped")
    except KeyboardInterrupt as stopped:
        if isinstance(stopped, hosts.HostInterrupted) and not stopped.outcome_unseen:
            # the host read the interruption and undid what it had changed (§6, item 4)
            raise KeyboardInterrupt(f"interrupted: the host stopped and the change is not live; "
                                    f"run {rerun} again") from None
        # any other interruption, or the host's after a repeat: the call may have reached the host and gone past its pivot
        raise KeyboardInterrupt(tag_note(
            f"interrupted: the call may have reached the host; run turpin status {name} to see what it holds",
            f"the deploy was interrupted and may not be live: {only_where_live()}", True)) from None
    except ProgrammeError as exc:
        if not exc.outcome_unseen or check or env.role is not Role.PRODUCTION:
            raise
        # an ssh-level failure: what the host did was not seen, so the deploy may be live; the error and its exit
        # stand, with the tag's note
        raise type(exc)(replace(exc.result, message=tag_note(
            exc.result.message.rstrip("."),
            f"the host's outcome was not seen and the deploy may be live: {only_where_live()}", True))) from exc
    if check:
        print("check: every gate passed; nothing changed")
        return Result.ok()

    if call.code == 3:      # the host's prune failed after its pivot: the deploy stands (§11)
        told = call.result
        errors.append(Result(Outcome.ERROR, ErrorType.TECHNICAL, False,
                             told.reason if told is not None and told.reason else Reason.DEPLOY_LIVE_WITH_ERRORS.value,
                             message="the deploy is live, but a step after it failed on the host: "
                                     f"the next deploy repeats it, and turpin status {name} --resync "
                                     "makes the run folder match the record",
                             cause=told))
    if call.interrupted:
        # the host ran past its pivot before it read the interruption: no further step is started (§6, item 4)
        raise KeyboardInterrupt(tag_note(
            f"interrupted after the deploy went live: {name} runs the new build; "
            + (f"run turpin settle {resolved.version} to settle the board; " if settles else "")
            + "the post-deploy check was not run", "the deploy was interrupted"))
    if settles:
        try:
            outcome = settle.settle_version(repo, prof, resolved.version, log)
        except ProgrammeError as exc:
            outcome = after_the_pivot(exc.result, f"turpin settle {resolved.version}")
        except KeyboardInterrupt:
            raise KeyboardInterrupt(tag_note(
                f"interrupted while settling: the deploy is live; run turpin settle {resolved.version} to finish",
                "the deploy was interrupted")) from None
        if outcome.outcome is not Outcome.OK:
            errors.append(outcome)
    if env.role is Role.PRODUCTION:
        try:
            unrecorded = validity.after_change(repo, prof, log, was_running, resolved.commit,
                                               f"production went to {resolved.version or resolved.commit[:12]}")
        except KeyboardInterrupt as stopped:
            ends = []       # the message names those left
            raise KeyboardInterrupt(tag_note(str(stopped), "the deploy was interrupted")) from None
        ends = []           # recorded, or a warning says which are not
        if unrecorded is not None:
            errors.append(unrecorded)
    try:
        warning = post_deploy(repo, env, resolved, prof, log)
    except KeyboardInterrupt:
        raise KeyboardInterrupt(tag_note("interrupted during the post-deploy check: the deploy is live",
                                         "the deploy was interrupted")) from None
    if warning is not None:
        errors.append(warning)
    if env.role is Role.PRODUCTION:
        try:
            moved = deployed.move(repo, log, deployed.DEPLOY, resolved.commit, resolved.version or "",
                                  resolved.images, held_back="the post-deploy check did not pass" if warning is not None else "")
        except KeyboardInterrupt as exc:
            raise KeyboardInterrupt("; ".join([str(exc), *(r.message for r in errors)])) from None
        if moved is not None:
            errors.append(moved)
    return combine(errors)
