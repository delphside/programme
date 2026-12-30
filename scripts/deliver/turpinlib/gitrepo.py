"""git: fetching, tags, files at a commit, and a tag's release record (design §5).

The record's one parser is the board model's `repo.tag_record`; this module
calls it and turns what it reads into a `ReleaseRecord`. The release tags, the tag a
release pushes and the bump of `main` are the `release` command's git.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from . import board, hooks, settings
from .model import (BusinessError, FormError, Profile, ProfileError, ProgrammeError, Reason, ReleaseRecord, TechnicalError,
                    UnexpectedError, Version)

# What git prints when a credential, a key or a host name is wrong: fundamental,
# whatever else the text says (checked first).
_FUNDAMENTAL = ("Permission denied", "Host key verification failed", "Could not resolve hostname",
                "Authentication failed", "returned error: 401", "returned error: 403")
# What git prints when the remote cannot be reached for now: a blip.
_UNREACHABLE = ("Could not resolve host", "Connection timed out", "Connection refused",
                "Connection reset", "Connection closed", "Broken pipe", "unable to access",
                "Could not read from remote")


def git(repo: Path | str, *args: str, timeout: int = settings.GIT_CALL_TIMEOUT, detached: bool = False) -> str:
    """The output of `git -C repo args`. A failure is a technical error whose
    metadata holds git's text; the message holds none of it. `detached` starts it in a session of
    its own. Every call holds a Ctrl+C until git has returned (`board.held_interrupt`), since
    `subprocess.run` would kill it, and then raises `KeyboardInterrupt`: a push already running
    runs to its end, and its result is the caller's to read."""
    with board.held_interrupt() as pressed:
        outcome = _git(repo, args, timeout, detached)
    if pressed:
        raise KeyboardInterrupt
    if isinstance(outcome, BaseException):
        raise outcome
    return outcome


def _git(repo, args, timeout, detached):
    """`git`'s output, or the error it is to raise."""
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                              text=True, timeout=timeout, stdin=subprocess.DEVNULL, start_new_session=detached)
    except FileNotFoundError:
        return TechnicalError.make(Reason.GIT_FAILED, "git is not installed: install it")
    except subprocess.TimeoutExpired:
        return TechnicalError.make(Reason.GIT_UNREACHABLE, f"git {args[0]} timed out: try again later", blip=True)
    if done.returncode == 0:
        return done.stdout
    text = done.stderr.strip()
    if any(phrase in text for phrase in _FUNDAMENTAL):
        return TechnicalError.make(Reason.GIT_REFUSED,
                                   f"git {args[0]} was refused: fix the ssh key, the host key, the host name "
                                   f"or the login for the remote", metadata={"tool_text": text})
    if any(phrase in text for phrase in _UNREACHABLE):
        return TechnicalError.make(Reason.GIT_UNREACHABLE,
                                   f"git {args[0]} could not reach the remote: try again later",
                                   metadata={"tool_text": text}, blip=True)
    return TechnicalError.make(Reason.GIT_FAILED, f"git {args[0]} failed: fix the repository",
                               metadata={"tool_text": text, "args": list(args)})


def toplevel(start: Path | str, passed_on: bool = False) -> Path:
    """The working tree `start` is in. The message says how to name the checkout: by running
    from it, and on a passed-on or timed run by `TURPIN_REPO`."""
    try:
        return Path(git(start, "rev-parse", "--show-toplevel").strip())
    except TechnicalError as exc:
        fix = (f"set {settings.ENV_REPO} to the application's checkout" if passed_on
               else "run from the application's checkout")
        raise TechnicalError.wrap(exc, Reason.NOT_IN_REPOSITORY,
                                  f"{start} is not in a git repository: {fix}") from exc


def show(repo: Path | str, sha: str, path: str) -> str:
    """A file's text at a commit (`git show SHA:path`)."""
    return git(repo, "show", f"{sha}:{path}")


def fetch_tags(repo: Path | str) -> None:
    """`git fetch --tags`, before a tag is read (design §10). The production tag is moved, which a plain
    `fetch --tags` refuses (`would clobber existing tag`) and then fails on every run, so its namespace is
    fetched first with force (design §9, *The production tag*). A withdrawn release's tag deleted on `origin`
    (*Valid releases*) is pruned here, as `fetch --tags` leaves it."""
    folder = settings.DEPLOYED_TAG.rpartition("/")[0]
    git(repo, "fetch", "--quiet", "origin", f"+refs/tags/{folder}/*:refs/tags/{folder}/*")
    git(repo, "fetch", "--quiet", "--prune", "origin", f"+refs/tags/{settings.WITHDRAWN_TAGS}*:refs/tags/{settings.WITHDRAWN_TAGS}*")
    git(repo, "fetch", "--tags", "--quiet", "origin")


def tags(repo: Path | str, prefix: str) -> list[str]:
    """The tags starting with `prefix`."""
    return git(repo, "tag", "--list", f"{prefix}*").split()


def tag_version(tag: str, prefixes: Sequence[str]) -> Version | None:
    """The version a release tag of any of `prefixes` names, or None where it is no semver."""
    for prefix in prefixes:
        if prefix and tag.startswith(prefix):
            try:
                return Version.parse(tag[len(prefix):])
            except FormError:
                return None
    return None


def release_tags(repo: Path | str, prefixes: Sequence[str]) -> dict[str, Version]:
    """Every release tag of any prefix that names a semver, with its version, in the order of
    `prefixes`."""
    found: dict[str, Version] = {}
    for prefix in prefixes:
        for tag in tags(repo, prefix) if prefix else ():
            version = tag_version(tag, prefixes)
            if version is not None:
                found[tag] = version
    return found


def newest_release_tag_version(repo: Path | str, prefixes: Sequence[str]) -> Version | None:
    """The highest version among the release tags of any prefix."""
    return max(release_tags(repo, prefixes).values(), default=None)


def is_ancestor(repo: Path | str, ancestor: str, descendant: str) -> bool:
    """Whether `ancestor` is `descendant` or lies behind it (`git merge-base --is-ancestor`)."""
    try:
        done = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", ancestor, descendant],
                              capture_output=True, text=True, timeout=settings.GIT_CALL_TIMEOUT,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TechnicalError.make(Reason.GIT_FAILED, "git merge-base could not run: fix the repository") from exc
    if done.returncode not in (0, 1) or (done.returncode == 1 and done.stderr.strip()):
        raise TechnicalError.make(Reason.GIT_FAILED, "git merge-base failed: fix the repository",
                                  metadata={"tool_text": done.stderr.strip()})
    return done.returncode == 0


def nearest_release_tag(repo: Path | str, sha: str, prefixes: Sequence[str],
                        below: Version | None = None) -> str | None:
    """The release tag of the highest version among those reachable from `sha`, and lower than
    `below` where given (a release being made, or resumed, is not its own predecessor)."""
    reachable = {tag: version for tag, version in release_tags(repo, prefixes).items()
                 if (below is None or version < below) and is_ancestor(repo, f"{tag}^{{commit}}", sha)}
    return max(reachable, key=reachable.__getitem__, default=None)


def commits_between(repo: Path | str, first: str, last: str) -> set[str]:
    """The commits reachable from `last` and not from `first`."""
    return set(git(repo, "rev-list", f"{first}..{last}").split())


def origin_has_tag(repo: Path | str, tag: str) -> bool:
    """Whether `origin` holds the tag (`git ls-remote`)."""
    return bool(git(repo, "ls-remote", "--tags", "origin", f"refs/tags/{tag}").strip())


def push_tag(repo: Path | str, tag: str, sha: str, message: str) -> None:
    """The annotated tag `tag` at `sha`, whose message is `message`, made and pushed to
    `origin`. The push is held against a Ctrl+C (`git`), so it runs to its end; it is spent
    if and only if `origin` holds the tag. A push that failed deletes the local tag again; after a
    Ctrl+C the push's own result is read from `origin`, and the tag is deleted only where
    `origin` lacks it. `KeyboardInterrupt` is raised either way."""
    with tempfile.TemporaryDirectory(prefix="turpin-tag-") as scratch:
        file = Path(scratch) / "message"
        file.write_text(message + "\n")
        git(repo, "tag", "-a", "-F", str(file), tag, sha)
    try:
        git(repo, "push", "-q", "--no-follow-tags", "origin", f"refs/tags/{tag}", detached=True)
    except KeyboardInterrupt:
        try:
            spent = origin_has_tag(repo, tag)
        except (TechnicalError, KeyboardInterrupt):
            spent = False
        if not spent:
            git(repo, "tag", "-d", tag)
        raise
    except BaseException:
        git(repo, "tag", "-d", tag)
        raise


def _tag_object(repo: Path | str, tag: str) -> str:
    """The object the local tag `tag` names (the annotated tag's own), or "" where there is none."""
    if not git(repo, "tag", "--list", tag).strip():
        return ""
    return git(repo, "rev-parse", "--verify", f"refs/tags/{tag}").strip()


def origin_tag_object(repo: Path | str, tag: str) -> str:
    """The object `origin` holds for `tag`, or "" where it holds none (`git ls-remote`)."""
    found = git(repo, "ls-remote", "--tags", "origin", f"refs/tags/{tag}").split()
    return found[0] if found else ""


ORIGIN_UNREAD = "origin_unread"     # the metadata key of a move whose push failed and whose `origin` could not be read


def put_back_mend(tag: str) -> str:
    """What to run where the local tag could not be put back after a move that did not land."""
    return (f"the local tag could not be put back: run git fetch origin +refs/tags/{tag}:refs/tags/{tag} to make "
            f"it agree with origin (git tag -d {tag} where origin has none)")


def move_tag(repo: Path | str, tag: str, sha: str, message: str) -> None:
    """The annotated tag `tag` moved to `sha` with `message` (`git tag -f -a`), then that one ref pushed
    with force: no other tag is deleted or moved. It is spent if and only if `origin` holds the new tag.
    A push that failed or was interrupted may still have landed, so `origin` is asked: where it holds the
    new tag the move is done; where it does not, the local tag is put back as it was and the error says
    what `origin` holds. A Ctrl+C, in the push or in that question, is raised again as `KeyboardInterrupt`
    (`TagNotPutBack` where the local tag could not be put back); a failure to put the tag back is named in
    the error."""
    before = _tag_object(repo, tag)

    def put_back() -> None:
        if before:
            git(repo, "update-ref", f"refs/tags/{tag}", before)
        else:                               # none before: delete what is there now; `-d` of a missing ref is a no-op
            git(repo, "update-ref", "-d", f"refs/tags/{tag}")

    def put_back_noted() -> str:
        """Put the tag back, on every path: the note to add to the error where that failed, else ''. A Ctrl+C
        during the put-back loses its outcome, so it is `TagNotPutBack`."""
        try:
            put_back()
        except TechnicalError:
            return "; " + put_back_mend(tag)
        except KeyboardInterrupt:
            raise TagNotPutBack from None
        return ""

    def held() -> str | None:
        """What `origin` holds: the new tag, a different one, none, or (None) it could not be read. A
        Ctrl+C is raised."""
        try:
            found = origin_tag_object(repo, tag)
        except TechnicalError:
            return None
        return "new" if made and found == made else ("none" if not found else "old")

    def interrupted(ask: bool = True) -> None:
        """A Ctrl+C: keep the local tag only where `origin` holds the new one (asked, unless `ask` is False,
        when the caller has just asked); raise the Ctrl+C again. A put-back that fails, or is itself
        interrupted so that its outcome is lost, is `TagNotPutBack`."""
        spent = False
        if ask:
            try:
                spent = held() == "new"
            except KeyboardInterrupt:
                spent = False
        if not spent and put_back_noted():
            raise TagNotPutBack
        raise KeyboardInterrupt

    made = ""
    try:
        with tempfile.TemporaryDirectory(prefix="turpin-tag-") as scratch:
            file = Path(scratch) / "message"
            file.write_text(message + "\n")
            git(repo, "tag", "-f", "-a", "-F", str(file), tag, sha)
        made = _tag_object(repo, tag)
        git(repo, "push", "-q", "--force", "--no-follow-tags", "origin", f"refs/tags/{tag}", detached=True)
    except KeyboardInterrupt:
        interrupted()
    except TechnicalError as exc:
        if not made:                # git could not make the tag: nothing was pushed
            note = put_back_noted()
            if note:
                raise TechnicalError.wrap(exc, exc.result.reason, exc.result.message.rstrip(".") + note,
                                          blip=bool(exc.result.blip)) from exc
            raise
        try:
            found = held()
        except KeyboardInterrupt:
            interrupted(ask=False)
        if found == "new":
            return
        note = put_back_noted()
        says = {"old": "origin still holds the old tag", "none": "origin holds no such tag",
                None: "origin could not be read, so whether it holds the new tag is not known"}[found]
        raise TechnicalError.wrap(exc, exc.result.reason, f"{exc.result.message.rstrip('.')}; {says}{note}",
                                  blip=bool(exc.result.blip),
                                  metadata={ORIGIN_UNREAD: True} if found is None else None) from exc
    except OSError as exc:          # git could not run: the note of a failed put-back goes into the warning
        note = put_back_noted()
        if note:
            raise TechnicalError.make(Reason.GIT_FAILED,
                                      f"git could not run: {exc.strerror or exc}{note}") from exc
        raise
    except BaseException:
        put_back_noted()
        raise


def push_existing_tag(repo: Path | str, tag: str) -> None:
    """Make sure `origin` holds the local tag `tag` (a run that was killed after making it, before
    its push, leaves it only here): pushing what is already there changes nothing."""
    git(repo, "push", "-q", "--no-follow-tags", "origin", f"refs/tags/{tag}", detached=True)


def record_of_tag(repo: Path | str, tag: str) -> ReleaseRecord | None:
    """The record a release tag carries, or None for a tag that predates the tool.

    A record version this tool does not know is a business error
    (`RECORD_VERSION_UNKNOWN`) the caller treats by its own table (design §10). A
    record whose fields fail their form is an unexpected error: `turpin` wrote it.
    A git failure is a technical error. The parser is the board model's.
    """
    if not git(repo, "tag", "--list", tag).strip():
        raise BusinessError.make(Reason.TAG_NOT_FOUND, f"there is no tag {tag}: name a release tag")
    with board.in_repo(repo):
        try:
            data = board.repo_module().tag_record(tag)
        except board.record_version_unknown() as exc:
            raise BusinessError.make(Reason.RECORD_VERSION_UNKNOWN,
                                     f"tag {tag} holds a record version this tool does not read",
                                     metadata={"tag": tag, "tool_text": str(exc)}) from exc
        except board.unavailable() as exc:
            raise TechnicalError.make(Reason.GIT_FAILED, f"git could not read tag {tag}: fix the repository",
                                      metadata={"tool_text": str(exc)}) from exc
    if data is None:
        return None
    try:
        return ReleaseRecord.from_json(data)
    except FormError as exc:
        raise exc.unexpected(f"the record on tag {tag}") from exc
    except (KeyError, TypeError, AttributeError) as exc:
        raise UnexpectedError.make(Reason.RECORD_MALFORMED,
                                   f"the record on tag {tag} is malformed: raise it as an issue",
                                   metadata={"tag": tag}) from exc


class TagNotPutBack(KeyboardInterrupt):
    """A Ctrl+C during the move of the production tag, after which the local tag could not be put back."""


def commit_present(repo: Path | str, sha: str) -> bool:
    """Whether commit `sha` is in the repository; a git failure is a technical error. Like `git`, it holds a
    Ctrl+C until the call has returned and then raises `KeyboardInterrupt`."""
    failed: BaseException | None = None
    with board.held_interrupt() as pressed:
        try:
            done = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "-q", f"{sha}^{{commit}}"],
                                  capture_output=True, text=True, timeout=settings.GIT_CALL_TIMEOUT,
                                  stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as exc:
            failed = exc
    if pressed:
        raise KeyboardInterrupt
    if failed is not None:
        raise TechnicalError.make(Reason.GIT_FAILED, "git rev-parse could not run: fix the repository") from failed
    if done.returncode == 1 and not done.stderr.strip():
        return False
    if done.returncode != 0:
        raise TechnicalError.make(Reason.GIT_FAILED, "git rev-parse failed: fix the repository",
                                  metadata={"tool_text": done.stderr.strip()})
    return True


def hooks_present(repo: Path | str, sha: str, path: str = "turpin/hooks") -> bool:
    """Whether commit `sha` is in the repository and holds `path`. Telling "it holds none" from "git failed"
    is the point: a git failure is a technical error, so a check that depends on the answer is not skipped."""
    if not commit_present(repo, sha):
        return False
    return bool(git(repo, "ls-tree", "--name-only", sha, "--", path).strip())


def export_paths(repo: Path | str, sha: str, paths: Iterable[str], into: Path) -> bool:
    """The commit's `paths`, written under `into` (`git archive`): the commit's own files, never
    the working tree's. False where the commit is not in the repository or holds none of them."""
    try:
        git(repo, "cat-file", "-e", f"{sha}^{{commit}}")
        done = subprocess.run(["git", "-C", str(repo), "archive", sha, *paths], capture_output=True,
                              timeout=settings.GIT_CALL_TIMEOUT, stdin=subprocess.DEVNULL)
        if done.returncode != 0:
            return False
        with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
            archive.extractall(into, filter="data")
    except (TechnicalError, tarfile.TarError, FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return True


class NoTagAtCommit(Exception):
    """The release production runs has tags, and none names the commit it runs."""


def tag_for_version(repo: Path, prof: Profile, version: str, commit: str = "") -> str | None:
    """The tag naming `version` under any of the profile's prefixes, or None. Where two tags
    carry the version, the one naming `commit` (a full SHA or a prefix of one) is taken. Where a
    commit is given and no tag of that version names it, that is `NoTagAtCommit`: the commit is
    not what the tag says, and a release carried from the wrong tag would list the wrong range.
    With no commit, the first by prefix order, the release prefix first."""
    found = [f"{prefix}{version}" for prefix in (prof.tag_prefix, *prof.history_prefixes)
             if f"{prefix}{version}" in tags(repo, prefix)]
    if commit and found:
        for tag in found:
            if git(repo, "rev-parse", f"{tag}^{{commit}}").strip().startswith(commit):
                return tag
        raise NoTagAtCommit(f"production runs {version} at {commit[:12]}, and none of its tags names that commit: "
                            + ", ".join(f"{t} names {git(repo, 'rev-parse', f'{t}^{{commit}}').strip()[:12]}" for t in found))
    return found[0] if found else None


def _tag_made(repo: Path, tag: str) -> int:
    return int(git(repo, "for-each-ref", f"refs/tags/{tag}", "--format=%(creatordate:unix)").strip() or 0)


def newest_release_made(repo: Path, prof: Profile) -> str:
    """When the newest release tag, of any prefix, was made, as the host writes `deployed`."""
    newest = 0
    for prefix in (prof.tag_prefix, *prof.history_prefixes):
        for tag in tags(repo, prefix):
            newest = max(newest, _tag_made(repo, tag))
    return datetime.fromtimestamp(newest, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def bump_main(repo: Path | str, released: Version, app: str, state: str) -> bool:
    """Bump `main` to the next patch after the released version (design §10, step 6):
    skipped, and False, where `main` already holds that or higher. The change is the
    version-only one `[versions.bump]` allows: the pattern's group replaced in the app's
    version file and in each file `versions.bump.required` lists, then the `bump` hook, in a
    worktree of `origin/main`; the subject is `versions.stamp_form` filled from
    `versions.api`. Pushed to `main` by the owner's git login."""
    from . import profile       # profile imports this module, so the import waits for the call
    git(repo, "fetch", "-q", "origin", "main")
    new = Version(released.major, released.minor, released.patch + 1)
    tree = Path(tempfile.mkdtemp(prefix="turpin-bump-"))
    try:
        git(repo, "worktree", "add", "-q", "--detach", str(tree), "origin/main")
        own = profile.version_in_tree(tree)
        if own > released or own == new:
            return False
        if (tree / ".gitmodules").is_file():
            # the application's hooks are a shim in front of its `programme/` submodule's, and
            # refuse the commit where the submodule is not there (#348)
            git(tree, "submodule", "update", "--init", "--quiet", detached=True)
        data = profile.profile_data(tree)
        versions = data.get("versions") or {}
        file, pattern = profile.version_source(tree)
        files = list(dict.fromkeys([*((versions.get("bump") or {}).get("required") or []), file]))
        for name in files:
            path = tree / name
            try:
                text = path.read_text()
            except OSError as exc:
                raise BusinessError.make(Reason.BUMP_FAILED, f"cannot read {name}, which the bump changes: "
                                         f"fix versions.bump.required", metadata={"file": name}) from exc
            found = pattern.search(text)
            if not found:
                raise BusinessError.make(Reason.BUMP_FAILED, f"{name} has no line the version pattern matches: "
                                         f"fix versions.bump.required", metadata={"file": name})
            path.write_text(text[:found.start(1)] + str(new) + text[found.end(1):])
        hook = hooks.find_hook(tree / "turpin" / "hooks", "bump")
        if hook is not None:
            sha = git(tree, "rev-parse", "HEAD").strip()
            hooks.run_hook(hook, hooks.HookEnv(app=app, env="release", role="controller", sha=sha,
                                               version=str(new), state=state), cwd=tree).require()
        subject = f"bump the version to {new} after releasing {released}"
        form = versions.get("stamp_form")
        if form:
            api = _api_version(tree) if "<M.N>" in form else ""
            subject = form.replace("<X.Y.Z>", str(new)).replace("<M.N>", api).replace("<subject>", subject)
        git(tree, "add", "-A")
        git(tree, "commit", "-q", "-m", subject)
        git(tree, "push", "-q", "origin", "HEAD:main", detached=True)
        return True
    finally:
        try:
            git(repo, "worktree", "remove", "--force", str(tree))
        except ProgrammeError:
            pass
        shutil.rmtree(tree, ignore_errors=True)


def _api_version(tree: Path) -> str:
    """The API version in a tree, read by the board model (`profile.current_version`, from the tree's
    own profile) for the stamp's `<M.N>`. A profile with no `versions.api`, a file that cannot be
    read and a file with no match are all the model's or a profile error, fundamental (exit 2):
    the stamp is never made with a guessed version."""
    try:
        found = board.model_profile().current_version("api", tree, own=True)
    except board.profile_error() as exc:
        raise ProfileError.at(Reason.BOARD_PROFILE_ERROR,
                              f"the stamp needs the API version: fix versions.api ({exc.message})") from exc
    if not found:
        raise ProfileError.at(Reason.BOARD_PROFILE_ERROR,
                              "the stamp needs the API version, which versions.api's file does not give: "
                              "fix versions.api or the file")
    return found


# a `Refs #N`, `Refs: #N` or `Delivers #N` line, anywhere in the message: what follows the keyword
_REFS = re.compile(r"^(?:Refs:?|Delivers) +((?:[\w.-]+/[\w.-]+)?#\d.*)$", re.MULTILINE)
# An issue such a line names: `#N`, or `OWNER/REPO#N`.
_ISSUE = re.compile(r"(?<![\w/.#-])(?:[\w.-]+/[\w.-]+)?#\d+")


def _names(refs: str) -> set[str]:
    """Branch names from `for-each-ref` ref names: `origin/` and `refs/heads/` dropped, `origin/HEAD` left out."""
    found = set()
    for ref in refs.split():
        for prefix in ("refs/remotes/origin/", "refs/heads/"):
            if ref.startswith(prefix) and ref != f"{prefix}HEAD":
                found.add(ref[len(prefix):])
                break
    return found


def _branches_of(repo: Path | str, commit: str) -> list[str]:
    """The branches whose tip is `commit` (origin's and the checkout's own, each once, in name order); where
    none has it, the branches that hold it, or `main` alone where `main` is one of them."""
    scope = ("refs/remotes/origin", "refs/heads")
    tips = _names(git(repo, "for-each-ref", "--points-at", commit, "--format=%(refname)", *scope))
    if tips:
        return sorted(tips)
    holding = _names(git(repo, "for-each-ref", "--contains", commit, "--format=%(refname)", *scope))
    return ["main"] if "main" in holding else sorted(holding)


def _work_packages_of(repo: Path | str, commit: str) -> list[str]:
    """The issues the `Refs` and `Delivers` lines of `origin/main..commit`'s messages name, oldest commit first, each once, as
    written. The lines are read here, as `Refs #N` has no colon for git's own trailer parser, and from the whole
    message, as an attribution paragraph may follow them."""
    text = git(repo, "log", "--reverse", "--format=%B%x00", f"origin/main..{commit}")
    found: list[str] = []
    for message in text.split("\0"):
        for line in _REFS.findall(message):
            found.extend(_ISSUE.findall(line))
    return list(dict.fromkeys(found))


def source_of(repo: Path | str, commit: str, log) -> dict[str, list[str]]:
    """A build's source (design §6, *A build's source*): `{"branches": [...], "work_packages": [...]}`.
    A `git fetch origin` comes first, and a failure of it is logged. A git failure working out either list
    leaves that list empty and is logged; nothing here stops a deploy."""
    try:
        git(repo, "fetch", "--quiet", "origin")
    except ProgrammeError as exc:
        log.event("source-failed", step="fetch", reason=exc.result.reason)
    source: dict[str, list[str]] = {}
    for key, find in (("branches", _branches_of), ("work_packages", _work_packages_of)):
        try:
            source[key] = find(repo, commit)
        except ProgrammeError as exc:
            log.event("source-failed", step=key, reason=exc.result.reason)
            source[key] = []
    return source
