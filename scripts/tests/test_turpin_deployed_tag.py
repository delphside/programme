"""The production tag (delphside/programme#117, G13; design §9, *The production tag*; R101).

Two kinds of test. The git ones use a real working repository and a bare `origin`, so the tag is made
and pushed as it is in use. The command ones run `turpin deploy` and `turpin rollback` through the front
end, with the tag's move replaced by a recorder, to show when it is asked for, and with what.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import signal
import subprocess
import threading
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from . import test_turpin_deploy as deploy_tests
from . import test_turpin_hosts as host_tests
from .test_turpin_core import PROFILE

from board import pin  # noqa: E402
from turpinlib import deployed, gates, gitrepo, hosts, profile, settings, validity  # noqa: E402
from turpinlib.commands import deploy, rollback  # noqa: E402
from turpinlib.model import Digest, Outcome, ProfileError, Reason, Result, TechnicalError  # noqa: E402
from turpinlib.runlog import RunLog  # noqa: E402

SERVER, WEB = deploy_tests.SERVER, deploy_tests.WEB
TAG = settings.DEPLOYED_TAG
REAL_POST_DEPLOY = deploy.post_deploy


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True).stdout


class RealGit(unittest.TestCase):
    """A working repository with two commits and a bare `origin` it has pushed to."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.origin, self.work = self.dir / "origin.git", self.dir / "work"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.work)], check=True)
        git(self.work, "remote", "add", "origin", str(self.origin))
        # turpin's own git calls make an annotated tag, which needs an identity: give the work repository one, as an
        # operator's checkout has, so the tests pass on a machine with none (CI)
        git(self.work, "config", "user.name", "t")
        git(self.work, "config", "user.email", "t@t")
        self.first = self.commit("one")
        self.second = self.commit("two")
        git(self.work, "push", "-q", "origin", "main")
        patcher = mock.patch.dict("os.environ", {"TURPIN_LOG_DIR": str(self.dir / "logs")})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.log = RunLog.start("acme", "test", [])

    def commit(self, text):
        (self.work / "f").write_text(text)
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", text)
        return git(self.work, "rev-parse", "HEAD").strip()

    def origin_tag(self, tag=TAG):
        """(the commit the tag on origin names, its message) or None."""
        if not git(self.origin, "tag", "--list", tag).strip():
            return None
        assert git(self.origin, "cat-file", "-t", f"refs/tags/{tag}").strip() == "tag", "not annotated"
        return (git(self.origin, "rev-parse", f"{tag}^{{commit}}").strip(),
                git(self.origin, "tag", "--list", "--format=%(contents)", tag).strip())

    def move(self, commit, action=deployed.DEPLOY, version="0.10.2", images=None):
        return deployed.move(self.work, self.log, action, commit, version,
                             {"server": Digest(SERVER)} if images is None else images)


class MovingTheTag(RealGit):
    def test_the_first_move_makes_an_annotated_tag_on_origin_at_the_commit_with_the_message_form(self):    # S171
        self.assertIsNone(self.move(self.first))
        commit, message = self.origin_tag()
        self.assertEqual(self.first, commit)
        lines = message.splitlines()
        self.assertEqual("action: deploy", lines[0])
        self.assertRegex(lines[1], r"^deployed: \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual([f"version: 0.10.2", f"commit: {self.first}", f"image server: {SERVER}"], lines[2:])

    def test_a_later_move_takes_the_tag_to_the_new_commit_and_the_new_message(self):                      # S171
        self.move(self.first)
        self.assertIsNone(self.move(self.second, images={"server": Digest(SERVER), "web": Digest(WEB)}))
        commit, message = self.origin_tag()
        self.assertEqual(self.second, commit)
        self.assertIn(f"image web: {WEB}", message)
        self.assertNotIn(self.first, message)

    def test_an_application_with_no_version_has_a_message_without_a_version_line(self):                   # S177
        self.assertIsNone(self.move(self.first, version=""))
        _, message = self.origin_tag()
        self.assertNotIn("version", message)
        self.assertIn(f"commit: {self.first}", message)

    def test_a_rollback_says_so_in_the_message(self):                                                     # S176
        self.assertIsNone(self.move(self.first, action=deployed.ROLLBACK))
        self.assertTrue(self.origin_tag()[1].startswith("action: rollback\n"))

    def test_no_other_tag_is_moved_or_deleted_and_only_this_one_is_pushed(self):                          # S178
        git(self.work, "tag", "-a", "-m", "release", "v0.10.1", self.first)
        git(self.work, "tag", "prod-0.10.0", self.first)
        git(self.work, "push", "-q", "origin", "refs/tags/v0.10.1", "refs/tags/prod-0.10.0")
        git(self.work, "tag", "-a", "-m", "mine", "deployed/rehearsal", self.second)       # local only
        git(self.work, "tag", "local-only", self.second)
        before = git(self.origin, "for-each-ref", "refs/tags", "--format=%(refname) %(objectname)")
        here = git(self.work, "for-each-ref", "refs/tags", "--format=%(refname) %(objectname)")
        self.move(self.first)
        self.move(self.second)
        self.assertEqual(here.splitlines(), [line for line in git(
            self.work, "for-each-ref", "refs/tags", "--format=%(refname) %(objectname)").splitlines()
            if not line.startswith(f"refs/tags/{TAG} ")])
        after = git(self.origin, "for-each-ref", "refs/tags", "--format=%(refname) %(objectname)").splitlines()
        self.assertEqual(sorted(before.splitlines()), sorted(line for line in after if not line.startswith(f"refs/tags/{TAG} ")))
        self.assertEqual({"refs/tags/v0.10.1", "refs/tags/prod-0.10.0", f"refs/tags/{TAG}"}, {line.split()[0] for line in after})
        self.assertEqual(self.second, git(self.work, "rev-parse", "local-only").strip())

    def test_the_tag_is_not_a_release_tag_to_any_reader_of_the_prefixes(self):                            # S178
        git(self.work, "tag", "-a", "-m", "r", "v0.10.1", self.first)
        git(self.work, "tag", "prod-0.10.0", self.first)
        before = gitrepo.release_tags(self.work, ("v", "prod-"))
        self.move(self.first)
        self.assertEqual(TAG, git(self.work, "tag", "--list", TAG).strip())
        self.assertEqual({"v0.10.1", "prod-0.10.0"}, set(before))
        self.assertEqual(before, gitrepo.release_tags(self.work, ("v", "prod-")))

    def test_a_push_that_fails_is_a_warning_with_the_commands_and_the_tag_is_where_it_was(self):          # S175
        self.move(self.first)
        before = git(self.origin, "rev-parse", f"refs/tags/{TAG}").strip()
        local = git(self.work, "rev-parse", f"refs/tags/{TAG}").strip()
        git(self.work, "remote", "set-url", "origin", str(self.dir / "nowhere.git"))
        result = self.move(self.second)
        self.assertEqual((Outcome.WARNING, Reason.DEPLOYED_TAG_NOT_MOVED.value), (result.outcome, result.reason))
        self.assertIn(f"{TAG} may have been left where it was", result.message)      # origin could not be read
        self.assertIn(f"git tag -f -a -F - {TAG} {self.second}", result.message)
        self.assertIn(f"git push --force --no-follow-tags origin refs/tags/{TAG}", result.message)
        self.assertEqual(local, git(self.work, "rev-parse", f"refs/tags/{TAG}").strip())     # put back
        git(self.work, "remote", "set-url", "origin", str(self.origin))
        self.assertEqual(before, git(self.origin, "rev-parse", f"refs/tags/{TAG}").strip())

    def test_a_first_push_that_fails_leaves_no_local_tag(self):                                           # S175
        git(self.work, "remote", "set-url", "origin", str(self.dir / "nowhere.git"))
        self.assertIsNotNone(self.move(self.first))
        self.assertEqual("", git(self.work, "tag", "--list", TAG).strip())

    def test_the_commands_the_warning_gives_make_the_tag_as_the_tool_does(self):                          # S175
        git(self.work, "remote", "set-url", "origin", str(self.dir / "nowhere.git"))
        result = self.move(self.second)
        git(self.work, "remote", "set-url", "origin", str(self.origin))
        command = result.message.split("with: ", 1)[1]
        subprocess.run(["sh", "-c", f"cd {self.work} && {command}"], check=True, capture_output=True,
                       env={"PATH": "/usr/bin:/bin:/usr/local/bin", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        commit, message = self.origin_tag()
        self.assertEqual(self.second, commit)
        self.assertIn("action: deploy", message)

    def test_a_check_that_did_not_pass_moves_nothing_and_gives_the_commands(self):                        # S173
        self.move(self.first)
        result = deployed.move(self.work, self.log, deployed.DEPLOY, self.second, "0.10.2", {}, held_back="the post-deploy check did not pass")
        self.assertIn("the post-deploy check did not pass", result.message)
        self.assertIn("printf '%s\\n' 'action: deploy'", result.message)
        self.assertIn(f"| git tag -f -a -F - {TAG} {self.second} && git push --force --no-follow-tags origin "
                      f"refs/tags/{TAG}", result.message)
        self.assertEqual(self.first, self.origin_tag()[0])

    def test_a_push_does_not_follow_other_tags_even_where_git_is_set_to(self):                             # S181
        git(self.work, "config", "push.followTags", "true")
        git(self.work, "tag", "-a", "-m", "unpushed", "v9.9.9", self.first)
        self.assertIsNone(self.move(self.second))
        self.assertIsNone(self.origin_tag("v9.9.9"))

    def interrupted_after(self, push_runs):
        """`gitrepo.git` as it is, except that the push ends in a Ctrl+C: after it ran, or before."""
        real = gitrepo.git

        def held(repo, *args, **kwargs):
            if args[0] == "push":
                if push_runs:
                    real(repo, *args, **kwargs)
                raise KeyboardInterrupt
            return real(repo, *args, **kwargs)
        return mock.patch.object(gitrepo, "git", held)

    def test_a_ctrl_c_after_the_push_reached_origin_leaves_the_new_local_tag(self):                        # S171
        self.move(self.first)
        with self.interrupted_after(True), self.assertRaises(KeyboardInterrupt) as caught:
            self.move(self.second)
        self.assertEqual(self.second, self.origin_tag()[0])
        self.assertEqual(self.second, git(self.work, "rev-parse", f"{TAG}^{{commit}}").strip())
        self.assertIn(f"git ls-remote origin refs/tags/{TAG}", str(caught.exception))
        self.assertIn("the deploy is live", str(caught.exception))
        self.assertIn(f"git push --force --no-follow-tags origin refs/tags/{TAG}", str(caught.exception))

    def test_a_ctrl_c_before_the_push_reached_origin_puts_the_local_tag_back(self):                        # S171
        self.move(self.first)
        with self.interrupted_after(False), self.assertRaises(KeyboardInterrupt):
            self.move(self.second)
        self.assertEqual(self.first, self.origin_tag()[0])
        self.assertEqual(self.first, git(self.work, "rev-parse", f"{TAG}^{{commit}}").strip())

    def test_a_ctrl_c_while_the_local_tag_is_made_leaves_the_local_tag_as_it_was(self):                      # S171
        self.move(self.first)
        real = gitrepo.git

        def held(repo, *args, **kwargs):
            if args[:2] == ("tag", "-f"):
                real(repo, *args, **kwargs)
                raise KeyboardInterrupt
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", held), self.assertRaises(KeyboardInterrupt):
            self.move(self.second)
        self.assertEqual(self.first, git(self.work, "rev-parse", f"{TAG}^{{commit}}").strip())

    def test_another_clone_holding_the_old_tag_takes_the_moved_one_by_fetch_tags(self):                    # S182
        other = self.dir / "other"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(other)], check=True, capture_output=True)
        self.move(self.first)
        git(other, "fetch", "-q", "--tags")
        self.move(self.second)
        refused = subprocess.run(["git", "-C", str(other), "fetch", "--tags", "origin"],
                                 capture_output=True, text=True)
        self.assertEqual((1, True), (refused.returncode, "would clobber existing tag" in refused.stderr))
        git(other, "fetch", "-q", "origin", f"+refs/tags/{TAG}:refs/tags/{TAG}")      # the command §9 gives
        self.assertEqual(self.second, git(other, "rev-parse", f"{TAG}^{{commit}}").strip())
        git(other, "update-ref", f"refs/tags/{TAG}", git(other, "rev-parse", f"refs/tags/{TAG}").strip())
        self.move(self.first)
        gitrepo.fetch_tags(other)
        self.assertEqual(self.first, git(other, "rev-parse", f"{TAG}^{{commit}}").strip())

    def test_fetch_tags_where_origin_has_no_production_tag_is_quiet(self):                                  # S182
        gitrepo.fetch_tags(self.work)

    def test_a_ctrl_c_where_the_local_tag_cannot_be_put_back_says_so_and_stays_a_ctrl_c(self):             # S171 h
        self.move(self.first)
        real = gitrepo.git

        def failing(repo, *args, **kwargs):
            if args[0] == "push":
                raise KeyboardInterrupt
            if args[0] == "update-ref":
                raise TechnicalError.make(Reason.GIT_FAILED, "git update-ref failed: fix the repository")
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", failing), self.assertRaises(KeyboardInterrupt) as caught:
            self.move(self.second)
        self.assertIn("the local tag could not be put back", str(caught.exception))
        self.assertNotIn("(the local tag is put back)", str(caught.exception))
        self.assertIn(f"git fetch origin +refs/tags/{TAG}:refs/tags/{TAG}", str(caught.exception))

    def test_a_ctrl_c_held_during_the_look_for_the_commit_is_raised_after_the_call(self):                  # S171 j
        class Pressed:
            def __enter__(self):
                return [True]

            def __exit__(self, *args):
                return False
        with mock.patch.object(gitrepo.board, "held_interrupt", lambda: Pressed()), self.assertRaises(KeyboardInterrupt):
            gitrepo.commit_present(self.work, self.first)

    def test_a_ctrl_c_during_the_look_for_the_commit_says_what_to_do(self):                              # S171 j
        with mock.patch.object(gitrepo, "commit_present", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt) as caught:
            self.move(self.first)
        self.assertIn("the deploy is live", str(caught.exception))
        self.assertIn(f"git ls-remote origin refs/tags/{TAG}", str(caught.exception))

    def refusing_push(self, then):
        """`gitrepo.git` with a push that fails, and `then` for the next call of the kind it names."""
        real = gitrepo.git

        def held(repo, *args, **kwargs):
            if args[0] == "push":
                raise TechnicalError.make(Reason.GIT_UNREACHABLE, "git push could not reach the remote: try again later",
                                          blip=True)
            if args[0] in then:
                raise then[args[0]]
            return real(repo, *args, **kwargs)
        return mock.patch.object(gitrepo, "git", held)

    def test_a_ctrl_c_while_origin_is_asked_after_a_failed_push_is_a_ctrl_c(self):                        # S171 k
        self.move(self.first)
        with self.refusing_push({"ls-remote": KeyboardInterrupt()}), self.assertRaises(KeyboardInterrupt):
            self.move(self.second)
        self.assertEqual(self.first, git(self.work, "rev-parse", f"{TAG}^{{commit}}").strip())

    def test_a_failed_push_whose_local_tag_cannot_be_put_back_says_so_and_keeps_the_pushs_error(self):    # S175 k
        self.move(self.first)
        failure = TechnicalError.make(Reason.GIT_FAILED, "git update-ref failed: fix the repository")
        with self.refusing_push({"update-ref": failure}):
            result = self.move(self.second)
        self.assertEqual(Outcome.WARNING, result.outcome)
        self.assertIn("git push could not reach the remote", result.message)
        self.assertIn("the local tag could not be put back", result.message)
        self.assertIn(f"git fetch origin +refs/tags/{TAG}:refs/tags/{TAG}", result.message)

    def pressed_after_update_ref(self, push_fails):
        """`gitrepo.git` where the push fails (`push_fails`: with an error, else with a Ctrl+C) and a Ctrl+C
        arrives during the put-back: `update-ref` runs, then the Ctrl+C is raised, as `git()` does."""
        real = gitrepo.git

        def held(repo, *args, **kwargs):
            if args[0] == "push":
                if push_fails:
                    raise TechnicalError.make(Reason.GIT_UNREACHABLE,
                                              "git push could not reach the remote: try again later", blip=True)
                raise KeyboardInterrupt
            out = real(repo, *args, **kwargs)
            if args[0] == "update-ref":
                raise KeyboardInterrupt
            return out
        return mock.patch.object(gitrepo, "git", held)

    def test_a_ctrl_c_during_the_put_back_after_a_failed_push_says_the_local_tag_was_not_put_back(self):    # S171 l
        for first in (True, False):
            with self.subTest(first=first):
                if not first:
                    self.move(self.first)
                with self.pressed_after_update_ref(True), self.assertRaises(KeyboardInterrupt) as caught:
                    self.move(self.first if first else self.second)
                self.assertIn("the local tag could not be put back", str(caught.exception))
                self.assertNotIn("(the local tag is put back)", str(caught.exception))
                self.assertIn(f"git fetch origin +refs/tags/{TAG}:refs/tags/{TAG}", str(caught.exception))

    def test_a_first_move_interrupted_before_the_tag_is_made_leaves_no_tag(self):                   # S171 m
        real = gitrepo.git

        def held(repo, *args, **kwargs):
            if args[:2] == ("tag", "-f"):
                raise KeyboardInterrupt
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", held), self.assertRaises(KeyboardInterrupt) as caught:
            gitrepo.move_tag(self.work, TAG, self.first, "m")
        self.assertNotIsInstance(caught.exception, gitrepo.TagNotPutBack)
        self.assertEqual("", git(self.work, "tag", "--list", TAG).strip())

    def test_a_first_moves_failed_push_whose_tag_cannot_be_deleted_says_so(self):                        # S175 l
        failure = TechnicalError.make(Reason.GIT_FAILED, "git update-ref failed: fix the repository")
        with self.refusing_push({"update-ref": failure}):
            result = self.move(self.first)
        self.assertIn("git push could not reach the remote", result.message)
        self.assertIn("the local tag could not be put back", result.message)

    def test_a_second_ctrl_c_lost_in_the_put_back_is_reported_as_not_put_back(self):                      # S171 n
        real = gitrepo.git

        def held(repo, *args, **kwargs):
            if args[0] in ("push", "update-ref"):
                raise KeyboardInterrupt
            return real(repo, *args, **kwargs)
        self.move(self.first)
        with mock.patch.object(gitrepo, "git", held), self.assertRaises(gitrepo.TagNotPutBack):
            gitrepo.move_tag(self.work, TAG, self.second, "m")
        with mock.patch.object(gitrepo, "git", held), self.assertRaises(KeyboardInterrupt) as caught:
            self.move(self.second)
        self.assertIn("the local tag could not be put back", str(caught.exception))
        self.assertIn(f"git fetch origin +refs/tags/{TAG}:refs/tags/{TAG}", str(caught.exception))
        self.assertNotIn("(the local tag is put back)", str(caught.exception))

    def test_a_ctrl_c_in_the_push_and_a_second_while_origin_is_asked_puts_the_local_tag_back(self):       # S171 o
        self.move(self.first)
        real = gitrepo.git

        def pressed(repo, *args, **kwargs):
            if args[0] in ("push", "ls-remote"):
                raise KeyboardInterrupt
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", pressed), self.assertRaises(KeyboardInterrupt) as caught:
            gitrepo.move_tag(self.work, TAG, self.second, "m")
        self.assertNotIsInstance(caught.exception, gitrepo.TagNotPutBack)
        self.assertEqual(self.first, git(self.work, "rev-parse", f"{TAG}^{{commit}}").strip())

    def test_an_os_error_whose_local_tag_cannot_be_put_back_says_so_in_the_warning(self):               # S175 m
        self.move(self.first)
        real = gitrepo.git

        def failing(repo, *args, **kwargs):
            if args[0] == "push":
                raise OSError(2, "No such file or directory")
            if args[0] == "update-ref":
                raise TechnicalError.make(Reason.GIT_FAILED, "git update-ref failed: fix the repository")
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", failing):
            result = self.move(self.second)
        self.assertEqual(Outcome.WARNING, result.outcome)
        self.assertIn("git could not run", result.message)
        self.assertIn("the local tag could not be put back", result.message)
        self.assertIn(f"git fetch origin +refs/tags/{TAG}:refs/tags/{TAG}", result.message)

    def test_a_tag_made_but_not_read_back_whose_put_back_fails_says_so_in_the_warning(self):            # S175 n
        self.move(self.first)
        real, calls = gitrepo._tag_object, []

        def second_read_fails(repo, tag):
            calls.append(tag)
            if len(calls) == 2:
                raise TechnicalError.make(Reason.GIT_FAILED, "git rev-parse failed: fix the repository")
            return real(repo, tag)
        real_git = gitrepo.git

        def no_put_back(repo, *args, **kwargs):
            if args[0] == "update-ref":
                raise TechnicalError.make(Reason.GIT_FAILED, "git update-ref failed: fix the repository")
            return real_git(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "_tag_object", second_read_fails), \
                mock.patch.object(gitrepo, "git", no_put_back):
            result = self.move(self.second)
        self.assertEqual(Outcome.WARNING, result.outcome)
        self.assertIn("git rev-parse failed", result.message)
        self.assertIn("the local tag could not be put back", result.message)

    def test_a_tag_made_but_not_read_back_is_put_back(self):                                              # S175 i
        self.move(self.first)
        real, calls = gitrepo._tag_object, []

        def second_read_fails(repo, tag):
            calls.append(tag)
            if len(calls) == 2:
                raise TechnicalError.make(Reason.GIT_FAILED, "git rev-parse failed: fix the repository")
            return real(repo, tag)
        with mock.patch.object(gitrepo, "_tag_object", second_read_fails):
            result = self.move(self.second)
        self.assertEqual(Outcome.WARNING, result.outcome)
        self.assertEqual(self.first, git(self.work, "rev-parse", f"{TAG}^{{commit}}").strip())
        self.assertEqual(self.first, self.origin_tag()[0])

    def test_a_commit_that_is_not_in_this_checkout_is_a_warning_naming_the_fetch(self):                  # S175 j
        result = self.move("c" * 40)
        self.assertEqual(Outcome.WARNING, result.outcome)
        self.assertIn("is not in this checkout: run git fetch origin", result.message)
        self.assertIsNone(self.origin_tag())

    def test_a_git_that_cannot_make_the_tag_is_a_warning_not_an_error(self):                              # S175 e
        real = gitrepo.git

        def failing(repo, *args, **kwargs):
            if args[:2] == ("tag", "-f"):
                raise TechnicalError.make(Reason.GIT_FAILED, "git tag could not lock the ref: fix the repository")
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", failing):
            result = self.move(self.first)
        self.assertEqual(Outcome.WARNING, result.outcome)
        self.assertIn("git tag could not lock the ref", result.message)     # the original error, not a second one
        self.assertNotIn("could not be put back", result.message)           # nothing was made, so nothing to put back
        self.assertEqual("", git(self.work, "tag", "--list", TAG).strip())

    def test_a_push_that_fails_but_landed_is_a_move_done(self):                                           # S175 g
        real = gitrepo.git

        def landed(repo, *args, **kwargs):
            if args[0] == "push":
                real(repo, *args, **kwargs)
                raise TechnicalError.make(Reason.GIT_UNREACHABLE, "git push could not reach the remote: try again later",
                                          blip=True)
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", landed):
            self.assertIsNone(self.move(self.first))
        self.assertEqual(self.first, self.origin_tag()[0])

    def test_a_push_that_fails_says_what_origin_holds(self):                                              # S175 g
        self.move(self.first)
        git(self.work, "remote", "set-url", "origin", str(self.dir / "nowhere.git"))
        result = self.move(self.second)
        self.assertIn("origin could not be read", result.message)
        git(self.work, "remote", "set-url", "origin", str(self.origin))
        real = gitrepo.git

        def refused(repo, *args, **kwargs):
            if args[0] == "push":
                raise TechnicalError.make(Reason.GIT_UNREACHABLE, "git push could not reach the remote: try again later",
                                          blip=True)
            return real(repo, *args, **kwargs)
        with mock.patch.object(gitrepo, "git", refused):
            told = self.move(self.second).message
        self.assertIn("origin still holds the old tag", told)
        self.assertIn(f"{TAG} was left where it was", told)


class DeployMovesIt(deploy_tests.Deploying):
    """When `turpin deploy` asks for the move, and with what."""

    def setUp(self):
        super().setUp()
        self.records["v0.10.2"] = deploy_tests.record()
        self.registry.releases = {SERVER, WEB}
        self.moves = []
        self.move_result = None
        patcher = mock.patch.object(gitrepo, "move_tag", self.move_tag)
        patcher.start()
        self.addCleanup(patcher.stop)

    def move_tag(self, repo, tag, sha, message):
        self.moves.append((tag, sha, message))
        if self.move_result is not None:
            raise self.move_result

    def test_a_passing_check_moves_it_to_the_deployed_commit_with_the_builds_digests(self):               # S171
        self.host_ok()
        self.assertEqual(0, self.deploy("production", "0.10.2")[0])
        ((tag, sha, message),) = self.moves
        self.assertEqual((TAG, deploy_tests.SHA), (tag, sha))
        self.assertIn("action: deploy", message)
        self.assertIn("version: 0.10.2", message)
        self.assertIn(f"image server: {SERVER}", message)

    def test_an_application_with_no_hook_has_it_moved_once_the_deploy_is_live(self):                      # S172
        # the real `post_deploy`, on a commit that holds no `turpin/hooks`
        self.host_ok()
        with mock.patch.object(deploy, "post_deploy", REAL_POST_DEPLOY), \
                mock.patch.object(gitrepo, "hooks_present", lambda repo, sha: False):
            self.assertEqual(0, self.deploy("production", "0.10.2")[0])
        self.assertEqual(1, len(self.moves))

    def test_a_commit_with_hooks_but_no_post_deploy_has_it_moved_once_the_deploy_is_live(self):            # S172
        def hooks_only(repo, sha, paths, into):
            (into / "turpin" / "hooks").mkdir(parents=True)
            (into / "turpin" / "hooks" / "build").write_text("#!/bin/sh\n")
            return True
        self.host_ok()
        with mock.patch.object(deploy, "post_deploy", REAL_POST_DEPLOY), \
                mock.patch.object(gitrepo, "hooks_present", lambda repo, sha: True), \
                mock.patch.object(gitrepo, "export_paths", hooks_only):
            self.assertEqual(0, self.deploy("production", "0.10.2")[0])
        self.assertEqual(1, len(self.moves))

    def test_a_check_that_fails_or_says_not_yet_leaves_it_and_warns_with_the_commands(self):              # S173
        for code in (1, 75):
            with self.subTest(code=code):
                self.moves.clear()
                self.host_ok()
                warning = Result(Outcome.WARNING, reason=Reason.POST_DEPLOY_REPORTED.value,
                                 message=f"check post-deploy reported exit {code} (the deploy stands)")
                with mock.patch.object(deploy, "post_deploy", lambda *a: warning):
                    code_out, _, err = self.deploy("production", "0.10.2")
                self.assertEqual(0, code_out)
                self.assertEqual([], self.moves)
                self.assertIn(f"{TAG} was left where it was", err)
                self.assertIn(f"git push --force --no-follow-tags origin refs/tags/{TAG}", err)
                self.assertIn("printf '%s\\n' 'action: deploy'", err)
                self.assertIn(f"| git tag -f -a -F - {TAG} {deploy_tests.SHA}", err)

    def test_a_git_that_fails_where_the_check_is_looked_for_holds_the_tag_back(self):                      # S173 c
        failure = TechnicalError.make(Reason.GIT_FAILED, "git rev-parse failed: fix the repository")
        self.host_ok()
        with mock.patch.object(deploy, "post_deploy", REAL_POST_DEPLOY), \
                mock.patch.object(gitrepo, "hooks_present", side_effect=failure):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual((0, []), (code, self.moves))
        self.assertIn("check post-deploy could not run: git rev-parse failed", err)
        self.assertIn(f"{TAG} was left where it was", err)

    def host_exit_3(self):
        told = {"outcome": "error", "type": "technical", "blip": False, "reason": "HOST_PRUNE_FAILED", "domain": "turpin",
                "message": "pruning failed", "metadata": {}, "violations": []}
        self.plan({"exit": 3, "stderr": deploy_tests.HOST_GATES + ["@result " + json.dumps(told)]})

    def test_a_ctrl_c_during_the_look_for_the_commit_says_the_deploy_is_live(self):                       # S171 j
        self.host_ok()
        with mock.patch.object(gitrepo, "commit_present", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("the deploy is live", err)
        self.assertIn(f"git ls-remote origin refs/tags/{TAG}", err)

    def test_a_ctrl_c_while_settling_keeps_what_the_host_left_to_do(self):                                # S171 i
        self.host_exit_3()
        self.settle_result = KeyboardInterrupt()
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("while settling", err)
        self.assertIn("the deploy is live, but a step after it failed on the host", err)

    def test_a_ctrl_c_during_the_check_keeps_what_the_host_left_to_do(self):                              # S171 i
        self.host_exit_3()
        with mock.patch.object(deploy, "post_deploy", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("during the post-deploy check", err)
        self.assertIn("the deploy is live, but a step after it failed on the host", err)

    def test_a_ctrl_c_while_moving_it_keeps_what_settle_left_to_do(self):                                 # S171 g
        self.settle_result = Result(Outcome.ERROR, deploy_tests.ErrorType.TECHNICAL, False, Reason.SETTLE_INCOMPLETE.value,
                                    message="settle of 0.10.2 failed; left to do: #1; rerun turpin settle 0.10.2")
        self.move_result = KeyboardInterrupt()
        self.host_ok()
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("deploy is live", err)
        self.assertIn("left to do: #1; rerun turpin settle 0.10.2", err)

    def test_an_os_error_from_the_move_is_a_warning_and_the_deploy_stands(self):                          # S175 h
        self.move_result = FileNotFoundError(2, "No such file or directory")
        self.host_ok()
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(0, code)
        self.assertIn(f"{TAG} was left where it was (git could not run", err)

    def test_a_check_that_did_not_pass_is_logged_as_the_tag_held_back(self):                              # S173
        self.host_ok()
        warning = Result(Outcome.WARNING, reason=Reason.POST_DEPLOY_REPORTED.value, message="check post-deploy reported exit 1")
        with mock.patch.object(deploy, "post_deploy", lambda *a: warning):
            self.deploy("production", "0.10.2")
        log = sorted((self.dir / "logs" / "acme").glob("deploy-*.log"))[-1]
        self.assertIn("tag-held-back", {json.loads(line)["event"] for line in log.read_text().splitlines()})

    def test_a_real_hook_that_says_not_yet_holds_the_tag_back_with_a_warning(self):                       # S173 b
        def hook_75(repo, sha, paths, into):
            (into / "turpin" / "hooks").mkdir(parents=True)
            hook = into / "turpin" / "hooks" / "post-deploy"
            hook.write_text("#!/bin/sh\nexit 75\n")
            hook.chmod(0o755)
            return True
        self.host_ok()
        with mock.patch.object(deploy, "post_deploy", REAL_POST_DEPLOY), \
                mock.patch.object(gitrepo, "hooks_present", lambda repo, sha: True), \
                mock.patch.object(gitrepo, "export_paths", hook_75):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(0, code)
        self.assertEqual([], self.moves)
        self.assertIn("check post-deploy reported exit 75", err)
        self.assertIn(f"{TAG} was left where it was", err)

    def test_a_push_that_fails_is_a_warning_and_the_deploy_stands(self):                                  # S174
        self.move_result = TechnicalError.make(Reason.GIT_UNREACHABLE, "git push could not reach the remote: try again later",
                                               blip=True)
        self.host_ok()
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(0, code)
        self.assertEqual(["0.10.2"], self.settled)
        self.assertIn(f"{TAG} was left where it was", err)
        self.assertIn("could not reach the remote", err)

    def test_check_asks_for_nothing(self):                                                                # S179
        self.host_ok()
        self.deploy("production", "0.10.2", "--check")
        self.assertEqual([], self.moves)

    def test_a_non_production_deploy_asks_for_nothing(self):                                              # S180
        self.host_ok()
        self.assertEqual(0, self.deploy("preview", deploy_tests.SHA)[0])
        self.assertEqual([], self.moves)

    def test_a_deploy_with_no_version_has_a_message_without_a_version_line(self):                         # S177
        self.host_ok()
        with mock.patch.object(deploy_tests.profile, "version_in_commit", lambda repo, sha: ""):
            self.assertEqual(0, self.deploy("production", deploy_tests.SHA, "--unrecorded", "x")[0])
        ((_, _, message),) = self.moves
        self.assertNotIn("version", message)

    def test_a_settle_that_left_work_does_not_keep_the_tag_from_moving(self):                             # S171
        self.settle_result = Result(Outcome.ERROR, deploy_tests.ErrorType.TECHNICAL, False, Reason.SETTLE_INCOMPLETE.value,
                                    message="settle of 0.10.2 failed; left to do: #1")
        self.host_ok()
        self.assertEqual(3, self.deploy("production", "0.10.2")[0])
        self.assertEqual(1, len(self.moves))

    def interrupted_says_tag_not_moved(self, err, env="production"):
        self.assertEqual([], self.moves)
        self.assertIn(f"{TAG} was left where it was", err)
        self.assertIn(f"| git tag -f -a -F - {TAG} {deploy_tests.SHA}", err)

    def test_a_ctrl_c_where_the_call_may_have_reached_the_host_says_the_tag_was_not_moved(self):          # S171 e
        with mock.patch.object(hosts, "call_host", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("may have reached the host", err)
        self.interrupted_says_tag_not_moved(err)
        self.assertIn(f"only where turpin status production shows it runs {deploy_tests.SHA}", err)
        self.assertIn("run turpin settle 0.10.2 first where it shows the deploy live", err)

    def test_a_ctrl_c_after_the_host_went_live_says_the_tag_was_not_moved(self):                          # S171 e
        call = hosts.HostCall(code=0, gates=[(g.split()[1], "passed") for g in deploy_tests.HOST_GATES], interrupted=True)
        with mock.patch.object(hosts, "call_host", lambda *a, **k: call):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("went live", err)
        self.interrupted_says_tag_not_moved(err)

    def test_a_ctrl_c_while_settling_says_the_tag_was_not_moved(self):                                    # S171 e
        self.settle_result = KeyboardInterrupt()
        self.host_ok()
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("while settling", err)
        self.interrupted_says_tag_not_moved(err)

    def test_a_ctrl_c_during_the_post_deploy_check_says_the_tag_was_not_moved(self):                      # S171 e
        self.host_ok()
        with mock.patch.object(deploy, "post_deploy", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("during the post-deploy check", err)
        self.interrupted_says_tag_not_moved(err)

    def test_a_ctrl_c_then_an_ssh_blip_is_retried_under_the_same_request_id_and_ends_as_a_deploy_does(self):  # S171 p
        self.plan({"wait_for_end": True, "exit": 255, "stderr": ["Connection reset by peer"]},
                  {"exit": 0, "stderr": deploy_tests.HOST_GATES + [deploy_tests.OK_RESULT]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.deploy("production", "0.10.2")
        first, second = self.requests()[-2:]
        self.assertEqual((first["request_id"], True), (second["request_id"], second["repeat"]))
        self.assertEqual((0, 1), (code, len(self.moves)))

    BLIP = {"exit": 255, "stderr": ["Connection reset by peer"]}

    def test_a_production_deploy_whose_retries_run_out_keeps_exit_75_and_says_the_tag_was_not_moved(self):  # S171 q
        self.plan(self.BLIP, self.BLIP, self.BLIP)
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(75, code)
        self.assertIn("the connection to", err)
        self.interrupted_says_tag_not_moved(err)
        self.assertNotIn("earlier attempt", err)
        self.assertIn(f"only where turpin status production shows it runs {deploy_tests.SHA}", err)
        self.assertIn("run turpin settle 0.10.2 first where it shows the deploy live", err)

    def test_a_ctrl_c_then_an_ssh_error_that_is_not_retried_keeps_exit_70_and_says_the_tag_was_not_moved(self):  # S171 r
        self.plan({"wait_for_end": True, "exit": 255, "stderr": ["something ssh does not say"]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(70, code)
        self.interrupted_says_tag_not_moved(err)
        self.assertIn(f"only where turpin status production shows it runs {deploy_tests.SHA}", err)
        self.assertIn("run turpin settle 0.10.2 first where it shows the deploy live", err)

    def test_a_non_production_deploy_whose_retries_run_out_says_nothing_of_the_tag(self):                 # S171 s
        self.plan(self.BLIP, self.BLIP, self.BLIP)
        with mock.patch.object(gates, "rehearsal_level"):       # the level gate reads production's host: not the subject
            code, _, err = self.deploy("rehearsal", deploy_tests.SHA)
        self.assertEqual((75, 3), (code, len(self.requests())))     # the deploy call itself ran its three attempts
        self.assertNotIn(TAG, err)

    def test_a_production_deploy_whose_host_call_fails_with_the_hosts_own_result_says_nothing_of_the_tag(self):  # S171 t
        refused = {**host_tests.RESULT, "reason": "HOST_REFUSED", "message": "refused by the host"}
        self.plan({"exit": 1, "stderr": deploy_tests.HOST_GATES + ["@result " + json.dumps(refused)]})
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(1, code)
        self.assertNotIn(TAG, err)

    INTERRUPTED = {"exit": 130, "stderr": ["@result " + json.dumps({**host_tests.RESULT, "reason": "HOST_INTERRUPTED"})]}
    # a repeat waits for the lock (`lock_wait`), so what it can meet is the wait limit, exit 75, not a blip to retry
    LOCK_WAIT_LIMIT = {"exit": 75, "stderr": ["@gate lock refused", "@result " + json.dumps(
        {**host_tests.RESULT, "type": "technical", "blip": True, "reason": "HOST_LOCK_WAIT_LIMIT",
         "message": "the lock stayed held for the wait limit"})]}

    def test_a_blip_then_the_hosts_interruption_on_the_repeat_is_not_a_change_that_is_not_live(self):      # S171 u
        self.plan(self.BLIP, self.INTERRUPTED)
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("the call may have reached the host; run turpin status production to see what it holds", err)
        self.assertNotIn("not live", err)
        self.assertNotIn("nothing changed", err)
        self.interrupted_says_tag_not_moved(err)
        self.assertIn(f"only where turpin status production shows it runs {deploy_tests.SHA}", err)
        self.assertIn("run turpin settle 0.10.2 first where it shows the deploy live", err)

    def test_a_blip_then_a_refusal_on_the_repeat_keeps_the_refusal_and_says_the_tag_was_not_moved(self):   # S171 v
        self.plan(self.BLIP, self.LOCK_WAIT_LIMIT)
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(75, code)
        self.assertIn("the lock stayed held for the wait limit", err)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.interrupted_says_tag_not_moved(err)
        self.assertIn(f"only where turpin status production shows it runs {deploy_tests.SHA}", err)
        self.assertIn("run turpin settle 0.10.2 first where it shows the deploy live", err)

    def test_a_non_production_blip_then_the_hosts_interruption_on_the_repeat_says_nothing_of_the_tag(self):  # S171 w
        self.plan(self.BLIP, self.INTERRUPTED)
        with mock.patch.object(gates, "rehearsal_level"):       # the level gate reads production's host: not the subject
            code, _, err = self.deploy("rehearsal", deploy_tests.SHA)
        self.assertEqual(130, code)
        self.assertIn("the call may have reached the host", err)
        self.assertNotIn("not live", err)
        self.assertNotIn("nothing changed", err)
        self.assertNotIn(TAG, err)

    def test_a_non_production_blip_then_a_refusal_on_the_repeat_says_nothing_of_the_tag(self):             # S171 w
        self.plan(self.BLIP, self.LOCK_WAIT_LIMIT)
        with mock.patch.object(gates, "rehearsal_level"):       # the level gate reads production's host: not the subject
            code, _, err = self.deploy("rehearsal", deploy_tests.SHA)
        self.assertEqual(75, code)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.assertNotIn("nothing changed", err)
        self.assertNotIn(TAG, err)

    def test_a_production_check_whose_three_attempts_end_in_blips_says_nothing_of_the_tag(self):           # S171 x
        self.plan(self.BLIP, self.BLIP, self.BLIP)
        code, _, err = self.deploy("production", "0.10.2", "--check")
        self.assertEqual(75, code)
        self.assertIn("the connection to", err)
        self.assertNotIn(TAG, err)

    def test_a_ctrl_c_in_the_wait_between_attempts_says_the_call_may_have_reached_the_host_and_moves_no_tag(self):  # S171 z
        self.plan(self.BLIP)
        with mock.patch.object(hosts, "_sleep", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("the call may have reached the host", err)
        self.assertNotIn("not live", err)
        self.interrupted_says_tag_not_moved(err)
        self.assertIn(f"only where turpin status production shows it runs {deploy_tests.SHA}", err)
        self.assertIn("run turpin settle 0.10.2 first where it shows the deploy live", err)

    def test_a_repeat_that_ends_in_the_hosts_own_error_gets_the_earlier_attempt_note_and_the_tag_note(self):  # S171 aa
        self.plan(self.BLIP, {"exit": 2, "stderr": ["turpin-host: it broke"]})
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(2, code)
        self.assertIn("run turpin settle 0.10.2 first where it shows the deploy live", err)
        self.assertIn("it broke", err)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.interrupted_says_tag_not_moved(err)
        self.assertIn(f"only where turpin status production shows it runs {deploy_tests.SHA}", err)

    def test_a_ctrl_c_whose_host_call_then_ends_in_the_hosts_own_error_gives_that_error_and_nothing_of_the_tag(self):  # S171 y
        refused = {**host_tests.RESULT, "reason": "HOST_REFUSED", "message": "refused by the host"}
        self.plan({"wait_for_end": True, "exit": 1, "stderr": deploy_tests.HOST_GATES + ["@result " + json.dumps(refused)]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(1, code)
        self.assertIn("refused by the host", err)
        self.assertNotIn(TAG, err)
        self.assertEqual([], self.moves)

    def test_a_ctrl_c_under_check_says_nothing_of_the_tag(self):                                           # S171 f
        with mock.patch.object(hosts, "call_host", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("production", "0.10.2", "--check")
        self.assertEqual(130, code)
        self.assertNotIn(TAG, err)

    def test_a_ctrl_c_in_a_non_production_deploy_says_nothing_of_the_tag(self):                           # S180
        with mock.patch.object(hosts, "call_host", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("preview", deploy_tests.SHA)
        self.assertEqual(130, code)
        self.assertNotIn(TAG, err)

    def test_a_ctrl_c_while_moving_it_says_the_deploy_is_live(self):                                      # S171
        self.move_result = KeyboardInterrupt()
        self.host_ok()
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn("deploy is live", err)
        self.assertIn(f"git ls-remote origin refs/tags/{TAG}", err)


class RollbackMovesIt(host_tests.CommandsBase):
    """`turpin rollback` reads what production runs from the host and moves the tag to it."""

    GATES = ["@gate lock passed", "@gate rollback-target passed"]
    BUILD = {"n": 1, "sha": "c" * 40, "version": "0.10.1", "images": {"server": SERVER}, "record": None,
             "deployed": "2026-11-01T00:00:00Z"}

    def setUp(self):
        super().setUp()
        self.moves = []
        for patcher in (
                mock.patch.object(gitrepo, "move_tag", lambda repo, tag, sha, message: self.moves.append((tag, sha, message))),
                # which releases a rollback withdraws is test_turpin_validity.py's
                mock.patch.object(rollback, "what_runs", lambda *a: (None, "")),
                mock.patch.object(validity, "after_change", lambda *a: None)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def status(self, current):
        meta = {"state": "restored", "pending": None, "last_request": None, "current": current, "previous": None,
                "running": [], "host_files": [], "deploys": []}
        return {"exit": 0, "stdout": json.dumps({"outcome": "ok", "metadata": meta})}

    def test_it_moves_the_tag_to_the_commit_the_host_runs_with_a_rollback_message(self):                 # S176
        self.plan({"exit": 0, "stderr": self.GATES}, self.status(self.BUILD))
        self.assertEqual(0, self.main("rollback", "production")[0])
        ((tag, sha, message),) = self.moves
        self.assertEqual((TAG, "c" * 40), (tag, sha))
        self.assertIn("action: rollback", message)
        self.assertIn("version: 0.10.1", message)
        self.assertIn(f"image server: {SERVER}", message)
        self.assertEqual(["rollback", "status"], [r["argv"][-1].split()[1] for r in self.sent()])

    def ready_to_run(self, err):
        """The hand commands a rollback warning gives are the deploy's form, with a rollback message."""
        self.assertIn(f"printf '%s\\n' 'action: rollback'", err)
        self.assertIn(f"| git tag -f -a -F - {TAG} ", err)
        self.assertIn(f"git push --force --no-follow-tags origin refs/tags/{TAG}", err)

    def test_a_host_state_that_cannot_be_read_is_a_warning_and_the_rollback_stands(self):                # S175 d
        self.plan({"exit": 0, "stderr": self.GATES}, {"exit": 0, "stdout": "not json"})
        code, _, err = self.main("rollback", "production")
        self.assertEqual(0, code)
        self.assertEqual([], self.moves)
        self.assertIn(f"{TAG} was left where it was", err)
        self.ready_to_run(err)
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)

    def test_a_ctrl_c_where_the_call_may_have_reached_the_host_says_the_tag_was_not_moved(self):           # S176 e
        with mock.patch.object(hosts, "call_host", side_effect=KeyboardInterrupt):
            code, _, err = self.main("rollback", "production")
        self.assertEqual((130, []), (code, self.moves))
        self.assertIn("may have reached the host", err)
        self.ready_to_run(err)

    def test_a_ctrl_c_in_a_non_production_rollback_says_nothing_of_the_tag(self):                         # S180
        with mock.patch.object(hosts, "call_host", side_effect=KeyboardInterrupt):
            code, _, err = self.main("rollback", "preview")
        self.assertEqual(130, code)
        self.assertNotIn(TAG, err)

    def test_a_host_with_no_current_deploy_is_a_warning_with_the_commands(self):                         # S175 f
        self.plan({"exit": 0, "stderr": self.GATES}, self.status(None))
        code, _, err = self.main("rollback", "production")
        self.assertEqual(0, code)
        self.assertEqual([], self.moves)
        self.ready_to_run(err)
        self.assertIn("the host reports no current deploy", err)

    def interrupted_after_it_began(self, code, *results):
        """A production rollback, the Ctrl+C arriving while the host works: the host ends with `code`."""
        self.plan({"wait_for_end": True, "exit": code, "stderr": self.GATES + ["@result " + json.dumps(r) for r in results],
                   "stdout_after_end": "rolled back"}, self.status(self.BUILD))
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        return self.main("rollback", "production")

    def test_a_rollback_interrupted_after_it_began_says_the_tag_was_not_moved_and_gives_the_commands(self):  # S176 c
        code, _, err = self.interrupted_after_it_began(0)
        self.assertEqual((0, [], 1), (code, self.moves, len(self.sent())))     # the status is not read
        self.assertIn("the interruption came after the rollback began", err)
        self.assertIn(f"{TAG} was left where it was", err)
        self.ready_to_run(err)

    def test_a_rollback_interrupted_after_it_began_and_ending_with_errors_keeps_the_error_and_exit_3(self):  # S176 c
        told = {**host_tests.RESULT, "outcome": "error", "type": "technical", "blip": False, "reason": "HOST_PRUNE_FAILED",
                "message": "the prune failed"}
        code, _, err = self.interrupted_after_it_began(3, told)
        self.assertEqual((3, [], 1), (code, self.moves, len(self.sent())))
        self.assertIn("a step after it failed on the host", err)
        self.assertIn("the interruption came after the rollback began", err)
        self.assertIn(f"{TAG} was left where it was", err)

    def test_a_rollback_interrupted_after_it_began_and_failing_keeps_the_failure_and_the_text(self):         # S176 c
        failed = {**host_tests.RESULT, "type": "technical", "blip": False, "reason": "RESTORE_FAILED",
                  "message": "the restore did not complete"}
        code, _, err = self.interrupted_after_it_began(2, failed)
        self.assertEqual((2, [], 1), (code, self.moves, len(self.sent())))
        self.assertIn("the restore did not complete", err)
        self.assertIn("the interruption came after the rollback began", err)
        self.assertNotIn(TAG, err)

    def test_a_rollback_the_host_refuses_after_a_ctrl_c_past_the_lock_keeps_the_refusal_and_says_nothing_of_the_tag(self):  # S176 c
        refused = {**host_tests.RESULT, "reason": "RESTORE_STATE_REFUSED", "message": "a job has committed since"}
        code, _, err = self.interrupted_after_it_began(1, refused)
        self.assertEqual((1, [], 1), (code, self.moves, len(self.sent())))
        self.assertIn("a job has committed since", err)
        self.assertIn("the interruption came after the rollback began", err)
        self.assertNotIn(TAG, err)

    def test_a_ctrl_c_then_an_ssh_error_that_is_not_retried_does_not_claim_the_interruption_came_after_it_began(self):  # S176 j
        told = {**host_tests.RESULT, "reason": "HOST_INTERRUPTED"}
        self.plan({"wait_for_end": True, "exit": 255,
                   "stderr": self.GATES + ["@result " + json.dumps(told), "something ssh does not say"]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((70, []), (code, self.moves))
        self.assertNotIn("came after the rollback began", err)
        self.ready_to_run(err)          # the host's outcome was not seen: the tag's note

    def test_a_ctrl_c_then_an_ssh_blip_is_retried_and_does_not_claim_the_interruption_came_after_it_began(self):  # S176 i
        blip = {"wait_for_end": True, "exit": 255, "stderr": ["Connection reset by peer"]}
        self.plan(blip, {"exit": 0, "stderr": self.GATES}, self.status(self.BUILD))
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((0, 1), (code, len(self.moves)))
        self.assertNotIn("came after the rollback began", err)
        first, second = [json.loads(s["line"]) for s in self.sent()[:2]]
        self.assertEqual((first["request_id"], True), (second["request_id"], second["repeat"]))

    BLIP = {"exit": 255, "stderr": ["Connection reset by peer"]}

    def test_a_production_rollback_whose_retries_run_out_keeps_exit_75_and_says_the_tag_was_not_moved(self):  # S176 k
        self.plan(self.BLIP, self.BLIP, self.BLIP)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((75, []), (code, self.moves))
        self.assertIn("the connection to", err)
        self.ready_to_run(err)
        self.assertNotIn("earlier attempt", err)
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)

    def test_a_ctrl_c_then_an_ssh_error_that_is_not_retried_keeps_exit_70_and_says_the_tag_was_not_moved(self):  # S176 l
        self.plan({"wait_for_end": True, "exit": 255, "stderr": ["something ssh does not say"]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((70, []), (code, self.moves))
        self.ready_to_run(err)

    def test_a_non_production_rollback_whose_retries_run_out_says_nothing_of_the_tag(self):                 # S176 m
        self.text += '\n[environments.rehearsal]\nrole = "rehearsal"\nssh = "acme-reh"\nlogin = "oci-instance-principal"\n'
        self.plan(self.BLIP, self.BLIP, self.BLIP)
        code, _, err = self.main("rollback", "rehearsal")
        self.assertEqual(75, code)
        self.assertNotIn(TAG, err)

    def test_a_host_that_fails_after_a_ctrl_c_with_no_result_is_not_marked_as_after_the_interruption(self):  # S176 n
        self.plan({"wait_for_end": True, "exit": 2, "stderr": self.GATES + ["turpin-host: it broke"]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((2, []), (code, self.moves))
        self.assertNotIn("came after the rollback began", err)

    def test_a_host_that_refuses_before_it_holds_the_lock_after_a_ctrl_c_does_not_claim_the_rollback_began(self):  # S176 o
        refused = {**host_tests.RESULT, "reason": "HOST_LOCK_HELD", "message": "the lock is held"}
        self.plan({"wait_for_end": True, "exit": 1, "stderr": ["@gate lock refused", "@result " + json.dumps(refused)]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((1, []), (code, self.moves))
        self.assertIn("the lock is held", err)
        self.assertNotIn("came after the rollback began", err)
        self.assertNotIn(TAG, err)

    def test_a_255_on_a_controller_run_environment_after_a_ctrl_c_is_the_hosts_failure_and_says_the_interruption_came_after_the_rollback_began(self):  # S176 p
        told = {**host_tests.RESULT, "type": "technical", "blip": False, "reason": "RESTORE_FAILED", "message": "it failed"}
        self.plan({"wait_for_end": True, "exit": 255, "stderr": self.GATES + ["@result " + json.dumps(told)]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.main("rollback", "preview")
        self.assertEqual(code, 70)
        self.assertIn("the interruption came after the rollback began", err)
        self.assertNotIn(TAG, err)

    INTERRUPTED = {"exit": 130, "stderr": ["@result " + json.dumps({**host_tests.RESULT, "reason": "HOST_INTERRUPTED"})]}
    # a repeat waits for the lock (`lock_wait`), so what it can meet is the wait limit, exit 75, not a blip to retry
    LOCK_WAIT_LIMIT = {"exit": 75, "stderr": ["@gate lock refused", "@result " + json.dumps(
        {**host_tests.RESULT, "type": "technical", "blip": True, "reason": "HOST_LOCK_WAIT_LIMIT",
         "message": "the lock stayed held for the wait limit"})]}

    def test_a_blip_then_the_hosts_interruption_on_the_repeat_is_not_nothing_changed(self):               # S176 q
        self.plan(self.BLIP, self.INTERRUPTED)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((130, []), (code, self.moves))
        self.assertIn("the call may have reached the host; run turpin status production to see what it holds", err)
        self.assertNotIn("nothing changed", err)
        self.ready_to_run(err)
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)

    def test_a_blip_then_a_refusal_on_the_repeat_keeps_the_refusal_and_says_the_tag_was_not_moved(self):  # S176 r
        self.plan(self.BLIP, self.LOCK_WAIT_LIMIT)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((75, []), (code, self.moves))
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)
        self.assertIn("the lock stayed held for the wait limit", err)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.ready_to_run(err)

    def non_production(self):
        self.text += '\n[environments.rehearsal]\nrole = "rehearsal"\nssh = "acme-reh"\nlogin = "oci-instance-principal"\n'

    def test_a_non_production_blip_then_the_hosts_interruption_on_the_repeat_says_nothing_of_the_tag(self):  # S176 s
        self.non_production()
        self.plan(self.BLIP, self.INTERRUPTED)
        code, _, err = self.main("rollback", "rehearsal")
        self.assertEqual(130, code)
        self.assertIn("the call may have reached the host", err)
        self.assertNotIn("nothing changed", err)
        self.assertNotIn(TAG, err)

    def test_a_non_production_blip_then_a_refusal_on_the_repeat_says_nothing_of_the_tag(self):            # S176 s
        self.non_production()
        self.plan(self.BLIP, self.LOCK_WAIT_LIMIT)
        code, _, err = self.main("rollback", "rehearsal")
        self.assertEqual(75, code)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.assertNotIn(TAG, err)

    def test_a_state_read_whose_first_attempt_ends_in_a_blip_and_its_repeat_in_a_refusal_has_no_earlier_attempt_note(self):  # S176 t
        refused = {"exit": 1, "stderr": ["@result " + json.dumps({**host_tests.RESULT, "reason": "HOST_REFUSED",
                                                                  "message": "refused by the host"})]}
        self.plan({"exit": 0, "stderr": self.GATES}, self.BLIP, refused)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((0, []), (code, self.moves))
        self.assertIn("the host's state could not be read: refused by the host", err)
        self.assertNotIn("earlier attempt", err)

    def test_a_repeat_that_ends_in_a_refusal_after_a_ctrl_c_past_the_lock_keeps_after_interruption(self):  # S176 u
        refusal = hosts.BusinessError.make(Reason.HOST_REFUSED, "refused by the host")
        refusal.after_interruption = True
        told = hosts._unseen_after_a_repeat(refusal, "where", True)
        self.assertEqual((True, True), (told.after_interruption, told.outcome_unseen))
        self.assertIn("an earlier attempt may have reached the host", told.result.message)
        plain = hosts._unseen_after_a_repeat(refusal, "where", False)
        self.assertEqual("refused by the host", plain.result.message)

    def a_blip_then_a_refusal_after_a_ctrl_c_past_the_lock(self, env):
        """The first attempt ends in a blip; the repeat holds the lock, the Ctrl+C arrives, and the host refuses."""
        refused = {**host_tests.RESULT, "reason": "RESTORE_STATE_REFUSED", "message": "a job has committed since"}
        self.plan(self.BLIP, {"wait_for_end": True, "exit": 1, "stderr": self.GATES + ["@result " + json.dumps(refused)]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        return self.main("rollback", env)

    def test_a_production_blip_then_a_refusal_after_a_ctrl_c_past_the_lock_gives_the_tag_note_alone(self):  # S176 v
        code, _, err = self.a_blip_then_a_refusal_after_a_ctrl_c_past_the_lock("production")
        self.assertEqual((1, []), (code, self.moves))
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)
        self.assertIn("a job has committed since", err)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.assertNotIn("came after the rollback began", err)
        self.assertNotIn("came after it began", err)
        self.ready_to_run(err)

    def test_a_non_production_blip_then_a_refusal_after_a_ctrl_c_past_the_lock_says_it_came_after_it_began(self):  # S176 w
        self.non_production()
        code, _, err = self.a_blip_then_a_refusal_after_a_ctrl_c_past_the_lock("rehearsal")
        self.assertEqual(1, code)
        self.assertIn("a job has committed since", err)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.assertIn("the interruption came after the rollback began", err)
        self.assertNotIn(TAG, err)

    def test_a_ctrl_c_in_the_wait_between_attempts_says_the_call_may_have_reached_the_host_and_moves_no_tag(self):  # S176 x
        self.plan(self.BLIP)
        with mock.patch.object(hosts, "_sleep", side_effect=KeyboardInterrupt):
            code, _, err = self.main("rollback", "production")
        self.assertEqual((130, []), (code, self.moves))
        self.assertIn("the call may have reached the host", err)
        self.assertNotIn("nothing changed", err)
        self.ready_to_run(err)
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)

    def test_a_repeat_that_ends_in_the_hosts_own_error_gets_the_earlier_attempt_note_and_the_tag_note(self):  # S176 y
        self.plan(self.BLIP, {"exit": 2, "stderr": ["turpin-host: it broke"]})
        code, _, err = self.main("rollback", "production")
        self.assertEqual((2, []), (code, self.moves))
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)
        self.assertIn("it broke", err)
        self.assertIn("an earlier attempt may have reached the host", err)
        self.ready_to_run(err)

    def test_a_ctrl_c_while_the_hosts_state_is_read_through_the_call_moves_no_tag(self):                   # S176 d
        self.plan({"exit": 0, "stderr": self.GATES},
                  {"wait_for_end": True, "exit": 0, "stdout_after_end": self.status(self.BUILD)["stdout"]})
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        code, _, err = self.main("rollback", "production")
        self.assertEqual((130, []), (code, self.moves))
        self.assertIn("interrupted while reading the host's state: the rollback is done", err)
        self.ready_to_run(err)
        self.assertIn("replace COMMIT, in both places, by the commit turpin status production shows", err)

    def test_a_rollback_with_errors_still_moves_it_and_keeps_exit_3(self):                               # S176
        told = {**host_tests.RESULT, "outcome": "error", "type": "technical", "blip": False, "reason": "HOST_PRUNE_FAILED",
                "message": "the prune failed"}
        self.plan({"exit": 3, "stderr": self.GATES + ["@result " + json.dumps(told)]}, self.status(self.BUILD))
        self.assertEqual(3, self.main("rollback", "production")[0])
        self.assertEqual(1, len(self.moves))

    def test_a_ctrl_c_while_the_tag_is_moved_says_the_rollback_is_done_and_gives_the_commands(self):       # S176 f
        told = {**host_tests.RESULT, "outcome": "error", "type": "technical", "blip": False, "reason": "HOST_PRUNE_FAILED",
                "message": "the prune failed"}
        self.plan({"exit": 3, "stderr": self.GATES + ["@result " + json.dumps(told)]}, self.status(self.BUILD))
        with mock.patch.object(gitrepo, "move_tag", side_effect=KeyboardInterrupt):
            code, _, err = self.main("rollback", "production")
        self.assertEqual(130, code)
        self.assertIn("the rollback is done", err)
        self.assertIn(f"git ls-remote origin refs/tags/{TAG}", err)
        self.assertIn("action: rollback", err)
        self.assertIn("a step after it failed on the host", err)         # what the rollback left to do is kept

    def test_a_ctrl_c_during_the_look_for_the_commit_says_the_rollback_is_done(self):                     # S176 f
        self.plan({"exit": 0, "stderr": self.GATES}, self.status(self.BUILD))
        with mock.patch.object(gitrepo, "commit_present", side_effect=KeyboardInterrupt):
            code, _, err = self.main("rollback", "production")
        self.assertEqual(130, code)
        self.assertIn("the rollback is done", err)
        self.assertIn(f"git ls-remote origin refs/tags/{TAG}", err)

    def test_a_refused_rollback_leaves_the_tag_and_reads_no_state(self):                                  # S176 g
        refused = {**host_tests.RESULT, "reason": "RESTORE_STATE_REFUSED", "message": "a job has committed since"}
        self.plan({"exit": 1, "stderr": self.GATES + ["@result " + json.dumps(refused)]}, self.status(self.BUILD))
        code, _, err = self.main("rollback", "production")
        self.assertEqual((1, []), (code, self.moves))
        self.assertEqual(1, len(self.sent()))
        self.assertNotIn(TAG, err)
        self.assertNotIn("came after the rollback began", err)

    def test_a_rollback_whose_restore_failed_leaves_the_tag_and_reads_no_state(self):                    # S176 h
        failed = {**host_tests.RESULT, "type": "technical", "blip": False, "reason": "RESTORE_FAILED",
                  "message": "the restore did not complete"}
        self.plan({"exit": 2, "stderr": self.GATES + ["@result " + json.dumps(failed)]}, self.status(self.BUILD))
        code, _, err = self.main("rollback", "production")
        self.assertEqual(([], 1), (self.moves, len(self.sent())))
        self.assertNotEqual(0, code)
        self.assertNotIn(TAG, err)
        self.assertNotIn("came after the rollback began", err)

    def test_a_non_production_rollback_reads_nothing_and_moves_nothing(self):                            # S180
        self.plan({"exit": 0, "stderr": self.GATES})
        self.assertEqual(0, self.main("rollback", "preview")[0])
        self.assertEqual([], self.moves)
        self.assertEqual(1, len(self.sent()))



class HooksPresent(RealGit):
    def test_it_tells_no_hooks_and_no_commit_from_hooks_and_from_a_git_failure(self):                  # S173 c
        (self.work / "turpin" / "hooks").mkdir(parents=True)
        (self.work / "turpin" / "hooks" / "build").write_text("x")
        with_hooks = self.commit("three")
        self.assertEqual((False, True, False), (gitrepo.hooks_present(self.work, self.first),
                                                gitrepo.hooks_present(self.work, with_hooks),
                                                gitrepo.hooks_present(self.work, "c" * 40)))
        with self.assertRaises(TechnicalError):
            gitrepo.hooks_present(self.dir / "not-a-repository", self.first)


class PrefixesAndPin(unittest.TestCase):
    def test_a_release_or_history_prefix_the_tag_begins_with_is_refused_by_the_profile(self):           # S183
        for prefix in ("deployed/", "d", "deployed/prod"):
            for old, new in (('tag_prefix = "v"', f'tag_prefix = "{prefix}"'),
                             ('history_prefixes = ["prod-"]', f'history_prefixes = ["{prefix}"]')):
                text = PROFILE.replace(old, new)
                with self.subTest(prefix=prefix, key=old[:10]):
                    self.assertNotEqual(PROFILE, text)
                    with self.assertRaises(ProfileError):
                        profile.parse(text, "p")

    def test_an_empty_prefix_is_refused_since_it_lists_every_tag_the_production_tag_too(self):         # S183
        for old, new in (('tag_prefix = "v"', 'tag_prefix = ""'), ('history_prefixes = ["prod-"]', 'history_prefixes = [""]')):
            with self.subTest(old), self.assertRaises(ProfileError):
                profile.parse(PROFILE.replace(old, new), "p")

    def test_the_board_models_reader_refuses_the_same_prefixes_and_holds_the_same_tag_name(self):      # S183
        from types import SimpleNamespace
        from board import profile as board_profile
        from board import repo
        self.assertEqual(TAG, repo.DEPLOYED_TAG)
        for prefix in ("", "d", "deployed/", "deployed/prod", "deployed/production"):
            with self.subTest(prefix), mock.patch.object(
                    board_profile, "technical", lambda root=None, p=prefix: SimpleNamespace(string=lambda key: p)):
                with self.assertRaises(board_profile.ProfileError), contextlib.redirect_stderr(io.StringIO()):
                    repo._tag_prefix()
        with mock.patch.object(board_profile, "technical", lambda root=None: SimpleNamespace(string=lambda key: "v")):
            self.assertEqual("v", repo._tag_prefix())

    def test_the_board_models_history_prefixes_are_refused_and_accepted_the_same_way(self):            # S183
        from types import SimpleNamespace
        from board import profile as board_profile
        from board import repo

        def technical(prefixes):
            return lambda root=None: SimpleNamespace(
                has_table=lambda name: True, data={"release": {"history_prefixes": prefixes}},
                strings=lambda key: prefixes)
        for prefix in ("deployed/prod", "", "d", "deployed/", "deployed/production"):
            with self.subTest(prefix), mock.patch.object(board_profile, "technical", technical([prefix])), \
                    self.assertRaises(board_profile.ProfileError), contextlib.redirect_stderr(io.StringIO()):
                repo._history_prefixes()
        with mock.patch.object(board_profile, "technical", technical(["prod-"])):
            self.assertEqual(["prod-"], repo._history_prefixes())

    def test_the_prefixes_of_the_applications_are_accepted(self):                                       # S183
        self.assertEqual("v", profile.parse(PROFILE, "p").tag_prefix)

    def test_a_checkout_detached_at_the_production_tag_is_not_kept_on_purpose_but_one_at_a_release_is(self):  # S184
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
        (repo / "f").write_text("x")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "x")
        git(repo, "tag", "-a", "-m", "d", TAG)
        git(repo, "checkout", "-q", "--detach", TAG)
        self.assertFalse(pin.kept_on_purpose(repo))
        git(repo, "tag", "-a", "-m", "r", "v0.1.0")
        self.assertTrue(pin.kept_on_purpose(repo))

    def test_the_pins_pattern_matches_the_production_tag(self):                                         # S184
        import fnmatch
        self.assertTrue(fnmatch.fnmatch(TAG, pin.DEPLOYED_TAGS))


if __name__ == "__main__":
    unittest.main()
