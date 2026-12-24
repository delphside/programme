"""The gates of §9 that are not the board model's, as a deploy runs them on the controller:
`ref` (what REF names, and that a build of it is stored), `valid-release`,
`production-record`, `rehearsal-level`, and the check that two environments do not remove each
other's host files. The gates the host runs (`lock`, `state`, `digests`, `hooks-present`, `pre-deploy`,
`smoke`) reach the run log from `hosts.py`.

A gate that refuses logs itself as refused and raises a business error whose message
starts `refused at gate NAME:`, so the run log and the operator's screen say the same.
A read that cannot be made raises its own technical error and is never read as refused
or as passed (design §4, R62).
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import gitrepo, hosts, profile, settings, validity
from .model import (CONTROLLER, BusinessError, Digest, Environment, Profile, ProfileError, Reason,
                    ReleaseRecord, Repository, RepositoryKind, Role, TechnicalError, Version, read_input)
from .registry.port import BuildImage, RegistryPort, resolve_commit
from .runlog import PASSED, REFUSED, SET_ASIDE, RunLog

_VERSION_REF = re.compile(r"v?[0-9]+\.[0-9]+\.[0-9]+")
_SHA_REF = re.compile(rf"[0-9a-f]{{{settings.SHORT_SHA_MIN},40}}")
LOCAL_IMAGE = "turpin-local/{app}-{image}:{sha}"    # what `build --local` loads into Docker


@dataclass(frozen=True)
class Resolved:
    """What REF names: the commit, its version where it has one, the images by digest (or,
    for a local build, by image id), the release record where there is one, and the
    commit's own profile, which gives the gates their keys (design §8)."""
    commit: str
    version: str
    images: Mapping[str, Digest]
    record: ReleaseRecord | None
    commit_profile: Profile
    local: bool = False


def refuse(log: RunLog, gate: str, reason: Reason, message: str, **metadata) -> BusinessError:
    """The gate refused: logged, and the error to raise."""
    log.gate(gate, REFUSED, message)
    return BusinessError.make(reason, f"refused at gate {gate}: {message}", metadata={"gate": gate, **metadata})


# ---------------------------------------------------------------- the request's own checks

def check_flags_for_role(log: RunLog, env: Environment, unrecorded: bool, off_level: bool,
                         downgrade: bool) -> None:
    """`--unrecorded` and `--downgrade` are for the production role, `--off-level` for the rehearsal's."""
    for given, flag, role in ((unrecorded, "--unrecorded", Role.PRODUCTION), (downgrade, "--downgrade", Role.PRODUCTION),
                              (off_level, "--off-level", Role.REHEARSAL)):
        if given and env.role is not role:
            raise BusinessError.make(Reason.OVERRIDE_WRONG_ROLE,
                                     f"{flag} is for the {role.value} role, and {env.name} is {env.role.value}: leave it out",
                                     metadata={"flag": flag, "environment": env.name})


ENV_PLACEHOLDER = settings.ENV_PLACEHOLDER


def expand_dest(dest: str, name: str) -> str:
    """A host file's `dest` for the environment `name`: every placeholder is the name (design §11)."""
    return dest.replace(ENV_PLACEHOLDER, name)


def host_files_conflict(prof: Profile, env: Environment, templates: Sequence[str],
                        installed: Mapping[str, Sequence[str]]) -> None:
    """The *no mutual removal* gate (§9, *Host files per environment*): two environments of one application on
    one machine that both install host files would each remove the other's on a deploy, unless every installed
    `dest` is named for its environment (contains `{env}`).

    `templates` are the `dest`s the payload (or, for `host-install`, the profile as installed) lists. The set
    judged is `env`'s own, each other environment of the profile on the machine that installs host files
    (`host_files = true`) and each other environment's `installed`, the expanded `dest`s its `current` deploy
    installed. An installed `dest` is named for its environment only where it is a `{env}` template's expansion
    for that environment: an older deploy's `dest` that no template gives is not, so it refuses.
    """
    if not env.host_files or not templates:
        return

    def expand(name: str) -> list[tuple[str, bool]]:
        return [(expand_dest(t, name), ENV_PLACEHOLDER in t) for t in templates]

    judged = {env.name: expand(env.name)}
    for other in prof.environments.values():
        if other.machine != env.machine or other.name == env.name:
            continue
        entries = expand(other.name) if other.host_files else []
        for dest in installed.get(other.name, ()):
            entries.append((dest, any(ENV_PLACEHOLDER in t and expand_dest(t, other.name) == dest
                                      for t in templates)))
        if entries:
            judged[other.name] = entries
    names = sorted(judged)
    unnamed = sorted({dest for entries in judged.values() for dest, named in entries if not named})
    if len(names) > 1 and unnamed:
        raise BusinessError.make(
            Reason.HOST_FILES_CONFLICT,
            f"environments {' '.join(names)} share a machine and all install host files, so each would remove "
            f"the other's: {' '.join(unnamed)} is not named for its environment (use {ENV_PLACEHOLDER} in each "
            f"destination), or set host_files = false on all but one",
            metadata={"environments": names, "destinations": unnamed})


def check_host_files(log: RunLog, prof: Profile, env: Environment, templates: Sequence[str]) -> None:
    """`host_files_conflict` with the host files each other environment on `env`'s machine has installed, read from
    its host (a read, safe to repeat), where `env` installs any."""
    if not env.host_files or not templates:
        return
    installed: dict[str, Sequence[str]] = {}
    for other in prof.environments.values():
        if other.machine != env.machine or other.name == env.name:
            continue
        try:
            installed[other.name] = hosts.host_status(other.machine, prof.application, other.name,
                                                      log=log).installed_host_files
        except TechnicalError as exc:
            if exc.result.reason != Reason.HOST_COMMAND_MISSING.value:
                raise       # a host with no `turpin-host` yet (a first `host-install`) has installed nothing
    host_files_conflict(prof, env, templates, installed)


# ---------------------------------------------------------------- ref

def _stored_build(log: RunLog, registry: Callable[[], RegistryPort], prof: Profile, commit_profile: Profile,
                  commit: str) -> dict[str, Digest]:
    """Each image of the commit's profile, by digest, from candidates; one absent refuses."""
    port, candidates = registry(), Repository(RepositoryKind.CANDIDATES, prof.candidates)
    found: dict[str, Digest] = {}
    missing = []
    for name in commit_profile.images:
        image = port.find_image(candidates, BuildImage(commit, name))
        if image is None:
            missing.append(name)
        else:
            found[name] = image.digest
    if missing:
        raise refuse(log, "ref", Reason.REF_NO_BUILD,
                     f"no build in candidates for {commit[:12]} (missing {' '.join(missing)}): run turpin build",
                     commit=commit)
    return found


def commit_profile_of(log: RunLog, repo: Path, commit: str) -> Profile:
    """The profile at `commit`. A commit this repository lacks is a refused ref: fetch it."""
    try:
        return profile.read_at_commit(repo, commit)
    except ProfileError:
        try:
            gitrepo.git(repo, "cat-file", "-e", f"{commit}^{{commit}}")
        except TechnicalError:
            raise refuse(log, "ref", Reason.REF_UNKNOWN,
                         f"{commit} is not in this repository: git fetch, then try again", ref=commit) from None
        raise


def local_build(repo: Path, prof: Profile, ref: str) -> Resolved | None:
    """A preview on the controller may run an image `build --local` loaded into Docker:
    named by the commit REF gives, identified by Docker's image id. None where there is none."""
    try:
        commit = gitrepo.git(repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}").strip()
    except TechnicalError:
        return None
    if not commit:
        return None
    commit_profile = profile.read_at_commit(repo, commit)
    ids: dict[str, Digest] = {}
    for name in commit_profile.images:
        try:
            done = subprocess.run(
                ["docker", "image", "inspect", LOCAL_IMAGE.format(app=prof.application, image=name, sha=commit),
                 "--format", "{{.Id}}"], capture_output=True, text=True,
                timeout=settings.DOCKER_INSPECT_TIMEOUT, stdin=subprocess.DEVNULL)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        if done.returncode != 0 or not done.stdout.strip():
            return None
        ids[name] = Digest(done.stdout.strip())
    if not ids:
        return None
    return Resolved(commit, profile.version_in_commit(repo, commit), ids, None, commit_profile, local=True)


def resolve(log: RunLog, repo: Path, prof: Profile, env: Environment, ref: str, *,
            registry: Callable[[], RegistryPort], unrecorded: bool) -> Resolved:
    """The `ref` gate: REF checked against the environment's role (R6) and resolved to
    the digests of a build stored in candidates, or, for production, of a record."""
    role = env.role
    if role is Role.PREVIEW and env.machine == CONTROLLER and not _VERSION_REF.fullmatch(ref):
        local = local_build(repo, prof, ref)
        if local is not None:
            log.gate("ref", PASSED, f"resolved {local.commit[:12]} (a local build)")
            return local
    try:
        gitrepo.fetch_tags(repo)
    except TechnicalError as exc:
        log.event("fetch-tags-failed", reason=exc.result.reason)
        if role is Role.PRODUCTION:     # elsewhere a stale view of the tags is all it costs
            print("turpin: the tags could not be fetched from origin: a release another checkout recorded as withdrawn "
                  "is not known here", file=sys.stderr)
    resolved = _resolve_ref(log, repo, prof, env, ref, registry, unrecorded)
    log.gate("ref", PASSED, f"resolved {resolved.commit[:12]}" + (f" (version {resolved.version})" if resolved.version else ""))
    return resolved


def _resolve_ref(log: RunLog, repo: Path, prof: Profile, env: Environment, ref: str,
                 registry: Callable[[], RegistryPort], unrecorded: bool) -> Resolved:
    production = env.role is Role.PRODUCTION
    if _VERSION_REF.fullmatch(ref):
        if unrecorded:
            raise refuse(log, "ref", Reason.REF_UNKNOWN,
                         f"--unrecorded takes a full SHA, not the version {ref}: leave the flag out", ref=ref)
        version = str(read_input("REF", Version.parse, ref.removeprefix("v")))
        tag = gitrepo.tag_for_version(repo, prof, version)
        record = None
        if tag is not None:
            try:
                record = gitrepo.record_of_tag(repo, tag)
            except BusinessError as exc:
                if exc.result.reason != Reason.RECORD_VERSION_UNKNOWN.value:
                    raise
                raise refuse(log, "ref", Reason.REF_RECORD_UNREADABLE,
                             f"tag {tag} carries a record version this tool does not know", tag=tag) from exc
        if record is not None:
            return Resolved(record.commit, str(record.version), record.images, record,
                            profile.read_at_commit(repo, record.commit))
        if production:
            raise refuse(log, "production-record", Reason.PRODUCTION_RECORD_MISSING,
                         f"no record for version {version}: production deploys only rehearsed releases "
                         f"(turpin release makes the record); --unrecorded takes a full SHA", version=version)
        if tag is None:
            raise refuse(log, "ref", Reason.REF_UNKNOWN, f"no tag or record for version {version}", version=version)
        commit = gitrepo.git(repo, "rev-parse", f"{tag}^{{commit}}").strip()     # a release made before the tool
        commit_profile = commit_profile_of(log, repo, commit)
        return Resolved(commit, version, _stored_build(log, registry, prof, commit_profile, commit), None, commit_profile)
    if not _SHA_REF.fullmatch(ref):
        raise refuse(log, "ref", Reason.REF_UNKNOWN, f"{ref} is neither a SHA nor a version", ref=ref)
    if production and (len(ref) != 40 or not unrecorded):
        raise refuse(log, "production-record", Reason.PRODUCTION_RECORD_MISSING,
                     "production takes a version with a record; a raw SHA needs --unrecorded REASON and a full SHA",
                     ref=ref)
    commit = ref
    if len(ref) != 40:
        port = registry()
        try:
            commit = resolve_commit(port.list_versions(Repository(RepositoryKind.CANDIDATES, prof.candidates)),
                                    ref, "REF")
        except BusinessError as exc:
            if exc.result.reason not in (Reason.SHORT_SHA_NO_BUILD.value, Reason.SHORT_SHA_AMBIGUOUS.value):
                raise
            matches = exc.result.metadata.get("matches") or []
            raise refuse(log, "ref", Reason(exc.result.reason),
                         f"{exc.result.message}" + (f" ({' '.join(matches)})" if matches else ""), ref=ref) from exc
    commit_profile = commit_profile_of(log, repo, commit)
    images = _stored_build(log, registry, prof, commit_profile, commit)
    return Resolved(commit, profile.version_in_commit(repo, commit), images, None, commit_profile)


# ---------------------------------------------------------------- valid-release

def valid_release(log: RunLog, repo: Path, prof: Profile, env: Environment, resolved: Resolved, *,
                  downgrade_reason: str | None) -> str | None:
    """A production deploy takes a valid release (§9, *Valid releases*): one that contains the commit
    production runs, and so every live release, and is not withdrawn. `--downgrade` goes back on purpose, to a
    commit that does not contain it, withdrawn or not. Production is read from its host state over `ssh`; one
    with no `current` runs nothing the tool deployed. Returns the commit production runs."""
    log.event("ssh-read", env=env.name, what="host state")
    status = hosts.host_status(env.machine, prof.application, env.name, log=log, stop_on_interrupt=True)
    if status.interrupted:      # the call held the Ctrl+C until it returned
        raise KeyboardInterrupt
    current = status.deployed.current
    commit = None if current is None else current.build.commit
    runs = "no turpin deploy" if current is None else f"{current.version or 'a build'} at {commit[:12]}"
    known = commit is None or gitrepo.commit_present(repo, commit)
    if known and (commit is None or gitrepo.is_ancestor(repo, commit, resolved.commit)):
        version = None if resolved.record is None else resolved.record.version
        if version is not None and version in validity.withdrawn(repo):
            raise refuse(log, "valid-release", Reason.RELEASE_WITHDRAWN,
                         f"{version} is withdrawn (git show {settings.WITHDRAWN_TAGS}{version} says why): release its "
                         f"commit's work again under a new version, or deploy its full SHA with --unrecorded REASON",
                         version=str(version))
        log.gate("valid-release", PASSED, f"contains what {env.name} runs, {runs}" if commit else f"{env.name} has {runs}")
        return commit
    if downgrade_reason is not None:
        log.gate("valid-release", SET_ASIDE, f"downgrade: {downgrade_reason}")
        return commit
    why = (f"{env.name} runs {runs}, which {resolved.version or resolved.commit[:12]} does not contain" if known else
           f"{env.name} runs {runs}, which this checkout does not hold: fetch it")
    raise refuse(log, "valid-release", Reason.PRODUCTION_NOT_CONTAINED,
                 f"{why}. Deploy a release that contains it, or go back on purpose with turpin rollback "
                 f"{env.name} or --downgrade REASON", running=commit)


# ---------------------------------------------------------------- production-record

def production_record(log: RunLog, prof: Profile, resolved: Resolved, registry: Callable[[], RegistryPort], *,
                      unrecorded_reason: str | None, copy: Callable[[Resolved], None] | None) -> None:
    """A production deploy needs a record for VERSION whose digests releases holds; or
    `--unrecorded`, where the release copier puts `SHA-IMAGE` into releases (no version
    is spent). `copy` is None under `--check`, which changes nothing."""
    if resolved.record is not None:
        port, releases = registry(), Repository(RepositoryKind.RELEASES, prof.releases)
        for name in resolved.commit_profile.images:
            digest = resolved.images.get(name)
            if digest is None:
                raise refuse(log, "production-record", Reason.PRODUCTION_RECORD_NOT_IN_RELEASES,
                             f"the record names no image {name}", image=name)
            if port.find_image(releases, digest) is None:
                raise refuse(log, "production-record", Reason.PRODUCTION_RECORD_NOT_IN_RELEASES,
                             f"the record's {name} digest is not in releases", image=name)
        log.gate("production-record", PASSED, f"record for {resolved.version}")
        return
    if copy is not None:
        try:
            copy(resolved)
        except BusinessError as exc:
            raise refuse(log, "production-record", Reason.COPY_TO_RELEASES_FAILED,
                         f"the copy to releases failed: {exc.result.message}") from exc
    log.gate("production-record", SET_ASIDE, f"unrecorded: {unrecorded_reason}")


# ---------------------------------------------------------------- rehearsal-level

def rehearsal_level(log: RunLog, repo: Path, prof: Profile, env: Environment, resolved: Resolved, *,
                    off_level_reason: str | None) -> None:
    """A cycle's first deploy to a rehearsal-role environment is production's current
    record, the same digests (§9). Production is read from its host state over `ssh`."""
    log.event("ssh-read", env=env.name, what="host state")
    status = hosts.host_status(env.machine, prof.application, env.name, log=log)
    made = gitrepo.newest_release_made(repo, prof)
    deployed = status.deployed
    later = [d.deployed for d in (deployed.current, deployed.previous) if d is not None and d.deployed]
    if any(when >= made for when in later):
        log.gate("rehearsal-level", PASSED, "a later deploy of the cycle")
        return
    if off_level_reason is not None:
        log.gate("rehearsal-level", SET_ASIDE, f"off level: {off_level_reason}")
        return
    production = next((e for e in prof.environments.values() if e.role.value == "production"), None)
    if production is None:
        raise refuse(log, "rehearsal-level", Reason.REHEARSAL_OFF_LEVEL,
                     "the profile has no production environment to start from")
    log.event("ssh-read", env=production.name, what="host state")
    current = hosts.host_status(production.machine, prof.application, production.name, log=log).deployed.current
    if current is None:
        raise refuse(log, "rehearsal-level", Reason.REHEARSAL_OFF_LEVEL,
                     "production has no turpin state; a first cycle needs --off-level REASON")
    if current.record is None:
        raise refuse(log, "rehearsal-level", Reason.REHEARSAL_OFF_LEVEL,
                     "production runs a build with no record (deployed before the tool); needs --off-level REASON")
    if {k: str(v) for k, v in current.record.images.items()} == {k: str(v) for k, v in resolved.images.items()}:
        log.gate("rehearsal-level", PASSED, f"starts from production's record {current.record.version}")
        return
    raise refuse(log, "rehearsal-level", Reason.REHEARSAL_OFF_LEVEL,
                 f"a cycle starts from production's current record ({current.record.version}); this deploy is not it. "
                 f"Use --off-level REASON")
