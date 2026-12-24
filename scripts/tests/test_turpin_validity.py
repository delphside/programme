"""Which releases are valid, and what a deploy, a rollback and `turpin withdraw` record
(delphside/programme#117; design §9, *Valid releases*).

Test conditions derive from docs/1.2 *Making a release, then deploying it*, not from the code. The history is a real
repository with a bare `origin`; production's host state is faked at `hosts.host_status`.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import signal
import threading
from unittest import mock

from . import test_turpin_deploy as deploy_tests
from . import test_turpin_hosts as host_tests
from .test_turpin_deployed_tag import RealGit, git

from turpinlib import gates, gitrepo, hosts, model, validity  # noqa: E402
from turpinlib.commands import deploy, rollback, settle  # noqa: E402
from turpinlib.model import (Build, BusinessError, Deployed, DeployedBuild, Environment, Outcome, Reason,  # noqa: E402
                             ReleaseRecord, Result, Role, TechnicalError, Version)


class World(RealGit):
    """Releases 0.11.0 and 0.12.0 on `main`, one after the other."""

    def setUp(self):
        super().setUp()
        self.prof = mock.Mock(application="acme", tag_prefix="v", history_prefixes=("prod-",))
        self.env = mock.Mock(spec=Environment, machine="prod", role=Role.PRODUCTION)
        self.env.name = "production"
        self.production: str | None = None
        self.at: dict[str, str] = {}
        self.release("0.11.0")
        self.release("0.12.0")
        self.unreadable = False
        patcher = mock.patch.object(hosts, "host_status", self.host_status)
        patcher.start()
        self.addCleanup(patcher.stop)

    def host_status(self, machine, app, env, *, log, stop_on_interrupt=False):
        if self.unreadable:
            raise TechnicalError.make(Reason.HOST_STATUS_UNREADABLE, "the host is away")
        version = next((v for v, sha in self.at.items() if sha == self.production), "")
        current = None if self.production is None else DeployedBuild(Build(self.production, {}), None, "x", 1, version)
        return hosts.HostStatus(Deployed("finished", None, None, None, current, None), (), (), ())

    def release(self, version, tag=None):
        """A commit on the branch that is out, released as `version`."""
        self.at[version] = self.commit(f"release {version}")
        self.tag(tag or f"v{version}", self.at[version])

    def tag(self, name, commit):
        git(self.work, "tag", "-a", "-m", name, name, commit)
        git(self.work, "push", "-q", "origin", f"refs/tags/{name}")

    def emergency(self, version, start):
        """`version` cut from release `start`, as an emergency is; `main` is out again afterwards."""
        git(self.work, "checkout", "-q", "-b", f"emergency-{version}", self.at[start])
        self.release(version)
        git(self.work, "checkout", "-q", "main")

    def merge_back(self, version):
        git(self.work, "merge", "-q", "-s", "ours", "-m", "merge back", self.at[version])

    def gate(self, version, downgrade=None):
        """The production deploy's gate for `version`: the commit production runs, or its refusal's message."""
        record = ReleaseRecord("acme", Version.parse(version), self.at[version], {}, "2026-11-01T00:00:00Z")
        resolved = gates.Resolved(self.at[version], version, {}, record, self.prof)
        try:
            return gates.valid_release(self.log, self.work, self.prof, self.env, resolved, downgrade_reason=downgrade)
        except BusinessError as exc:
            return exc.result.message

    def deploy(self, version, downgrade=None):
        """What `turpin deploy production VERSION` does to the releases; the gate has to pass."""
        before = self.gate(version, downgrade)
        self.assertEqual(self.production, before)
        self.production = self.at[version]
        self.quietly(validity.after_change, self.work, self.prof, self.log, before, self.production, f"went to {version}")

    def roll_back(self, version):
        """`turpin rollback production`, the host going back to `version`, as its command does it."""
        ctx = mock.Mock(log=self.log)
        was, unread = rollback.what_runs(self.prof, self.env, ctx)
        self.production = self.at[version]
        return self.quietly(rollback.after_rollback, self.work, self.prof, self.env, ctx, was, unread)

    @staticmethod
    def quietly(function, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return function(*args)

    def withdrawn(self):
        """The releases `origin` records as withdrawn."""
        return git(self.origin, "tag", "--list", "withdrawn/*").replace("withdrawn/", "").split()

    def valid(self):
        """The valid releases, with what production runs now."""
        return sorted(str(v) for v in validity.valid(self.work, self.prof, self.production))

    def left_out(self, version):
        """The releases that one made now as `version` from HEAD would be refused for."""
        return [str(v) for v in validity.left_out(self.work, self.prof, "HEAD", Version.parse(version),
                                                          self.production)]


class Scenarios(World):
    """The cases the rules were tried against."""

    def test_normal_releases_stay_valid_and_the_older_one_is_deployed_only_on_purpose(self):
        self.deploy("0.11.0")
        self.deploy("0.12.0")
        self.assertEqual([], self.withdrawn())
        self.assertIn("which 0.11.0 does not contain", self.gate("0.11.0"))
        self.assertEqual(self.at["0.12.0"], self.gate("0.11.0", downgrade="0.12.0 loses moves"))
        self.assertEqual([], self.left_out("0.13.0"))
        self.deploy("0.11.0", downgrade="0.12.0 loses moves")
        self.assertEqual(["0.12.0"], self.withdrawn())

    def test_a_release_that_waits_is_not_valid_while_an_emergency_without_it_is_live(self):
        self.deploy("0.11.0")
        self.emergency("0.12.1", start="0.11.0")
        self.assertEqual(self.at["0.11.0"], self.gate("0.12.0"))       # the emergency waits: 0.12.0 may still go
        self.assertEqual(["0.11.0", "0.12.0", "0.12.1"], self.valid())
        self.deploy("0.12.1")
        self.assertEqual((["0.12.1"], []), (self.valid(), self.withdrawn()))
        self.assertIn("runs 0.12.1", self.gate("0.12.0"))
        self.assertEqual(["0.12.1"], self.left_out("0.12.2"))          # not merged back yet
        self.merge_back("0.12.1")
        self.assertEqual([], self.left_out("0.12.2"))
        self.release("0.12.2")
        self.deploy("0.12.2")
        self.assertEqual((["0.12.2"], []), (self.valid(), self.withdrawn()))

    def test_an_emergency_rolled_back_leaves_the_release_that_waited_valid(self):
        """The emergency was the wrong idea: the release that waited goes out as it is."""
        self.deploy("0.11.0")
        self.emergency("0.12.1", start="0.11.0")
        self.deploy("0.12.1")
        self.roll_back("0.11.0")
        self.assertEqual((["0.11.0", "0.12.0"], ["0.12.1"]), (self.valid(), self.withdrawn()))
        self.assertEqual([], self.left_out("0.13.0"))                   # main has 0.12.0; 0.12.1 is not needed
        self.deploy("0.12.0")

    def test_a_replacement_need_not_contain_the_release_an_emergency_passed(self):
        self.deploy("0.11.0")
        self.emergency("0.12.1", start="0.11.0")
        git(self.work, "checkout", "-q", "-b", "again", self.at["0.12.1"])
        self.assertEqual(["0.12.0"], self.left_out("0.12.2"))           # 0.12.0 still waits, and is valid
        self.deploy("0.12.1")
        self.assertEqual([], self.left_out("0.12.2"))
        self.release("0.12.2")
        self.deploy("0.12.2")
        self.assertEqual((["0.12.2"], []), (self.valid(), self.withdrawn()))

    def test_an_emergency_that_waits_is_passed_by_the_release_deployed_in_its_place(self):
        self.deploy("0.11.0")
        self.emergency("0.12.1", start="0.11.0")
        self.deploy("0.12.0")
        self.assertEqual((["0.12.0"], []), (self.valid(), self.withdrawn()))
        self.assertIn("runs 0.12.0", self.gate("0.12.1"))
        self.assertEqual([], self.left_out("0.13.0"))

    def test_of_two_emergencies_cut_from_one_release_the_first_deployed_leaves_the_other_not_valid(self):
        self.deploy("0.11.0")
        self.emergency("0.12.1", start="0.11.0")
        self.emergency("0.12.3", start="0.11.0")
        self.deploy("0.12.1")
        self.assertEqual((["0.12.1"], []), (self.valid(), self.withdrawn()))

    def test_a_rolled_back_release_is_withdrawn(self):
        self.deploy("0.11.0")
        self.deploy("0.12.0")
        self.roll_back("0.11.0")
        self.assertEqual(["0.12.0"], self.withdrawn())
        self.assertIn("0.12.0 is withdrawn", self.gate("0.12.0"))
        self.assertIn("reason: rolled back to 0.11.0", git(self.origin, "tag", "-l", "--format=%(contents)", "withdrawn/0.12.0"))

    def test_an_emergency_after_a_rollback_leaves_out_the_bad_release_and_the_next_has_both(self):
        self.deploy("0.11.0")
        self.deploy("0.12.0")
        self.roll_back("0.11.0")
        self.emergency("0.12.1", start="0.11.0")
        self.deploy("0.12.1")
        self.assertEqual(["0.12.0"], self.withdrawn())
        self.merge_back("0.12.1")
        self.release("0.12.2")
        self.deploy("0.12.2")
        self.assertEqual(["0.12.0"], self.withdrawn())


class EndingARelease(World):
    def test_going_back_past_several_releases_withdraws_each_of_them(self):
        self.deploy("0.11.0")
        self.release("0.13.0")
        self.release("0.14.0")
        self.deploy("0.12.0")
        self.deploy("0.14.0")            # contains 0.13.0, which was never deployed itself
        self.deploy("0.11.0", downgrade="all three are bad")
        self.assertEqual(["0.12.0", "0.13.0", "0.14.0"], self.withdrawn())

    def test_a_rollback_does_not_touch_a_release_that_waits(self):
        self.deploy("0.11.0")
        self.deploy("0.12.0")
        self.release("0.13.0")
        self.roll_back("0.11.0")
        self.assertEqual(["0.12.0"], self.withdrawn())
        self.assertEqual(self.at["0.11.0"], self.gate("0.13.0"))

    def test_a_rollback_takes_out_every_release_that_what_ran_contains(self):
        self.deploy("0.11.0")
        self.release("0.13.0")
        self.deploy("0.13.0")            # contains 0.12.0, which was never deployed itself
        self.roll_back("0.11.0")
        self.assertEqual(["0.12.0", "0.13.0"], self.withdrawn())

    def test_a_build_that_is_no_release_records_only_what_it_takes_out(self):
        git(self.work, "checkout", "-q", "-b", "trial", self.at["0.11.0"])
        self.at["trial"] = self.commit("a trial")
        git(self.work, "checkout", "-q", "main")
        change = lambda before, after: self.quietly(validity.after_change, self.work, self.prof, self.log,
                                                    self.at[before], self.at[after], "x")
        change("0.11.0", "trial")
        self.assertEqual([], self.withdrawn())
        change("0.12.0", "trial")
        self.assertEqual(["0.12.0"], self.withdrawn())

    def test_the_tags_are_fetched_first_so_a_record_undone_on_origin_does_not_hide_a_release(self):
        self.tag("withdrawn/0.12.0", self.at["0.12.0"])
        git(self.origin, "tag", "-d", "withdrawn/0.12.0")
        self.production = self.at["0.12.0"]
        self.roll_back("0.11.0")
        self.assertEqual(["0.12.0"], self.withdrawn())

    def test_a_full_disk_is_a_warning(self):
        with mock.patch.object(gitrepo, "push_tag", side_effect=OSError(28, "No space left on device")):
            told = validity.after_change(self.work, self.prof, self.log, self.at["0.12.0"], self.at["0.11.0"], "x")
        self.assertEqual(Outcome.WARNING, told.outcome)
        self.assertIn("run turpin withdraw 0.12.0 REASON", told.message)

    def test_a_ctrl_c_while_a_rollback_records_says_the_production_tag_was_not_moved(self):
        self.production = self.at["0.12.0"]
        with mock.patch.object(gitrepo, "push_tag", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt) as caught:
            self.roll_back("0.11.0")
        self.assertIn("turpin withdraw 0.12.0 REASON", str(caught.exception))
        self.assertIn("deployed/production was left where it was", str(caught.exception))
        self.assertIn(self.at["0.11.0"], str(caught.exception))

    def test_a_ctrl_c_in_the_fetch_names_the_releases_this_checkout_knows_left(self):
        with mock.patch.object(gitrepo, "fetch_tags", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt) as caught:
            validity.after_change(self.work, self.prof, self.log, self.at["0.12.0"], self.at["0.11.0"], "x")
        self.assertIn("run turpin withdraw 0.12.0 REASON", str(caught.exception))

    def test_a_rollback_off_a_release_already_withdrawn_records_it_once(self):
        self.deploy("0.11.0")
        self.deploy("0.12.0")
        self.tag("withdrawn/0.12.0", self.at["0.12.0"])
        ended = self.roll_back("0.11.0")
        self.assertEqual([], ended)
        self.assertEqual(["0.12.0"], self.withdrawn())

    def test_a_rollback_with_nothing_running_before_or_after_says_nothing_of_a_release(self):
        ctx = mock.Mock(log=self.log)       # a first deploy that was killed, then ended
        was, unread = rollback.what_runs(self.prof, self.env, ctx)
        told = rollback.after_rollback(self.work, self.prof, self.env, ctx, was, unread)
        self.assertNotIn("withdraw", " ".join(r.message for r in told))

    def test_a_rollback_onto_a_withdrawn_release_goes_ahead(self):
        self.deploy("0.11.0")
        self.deploy("0.12.0")
        self.tag("withdrawn/0.11.0", self.at["0.11.0"])
        self.roll_back("0.11.0")
        self.assertEqual(["0.11.0", "0.12.0"], self.withdrawn())
        self.assertEqual(self.at["0.11.0"], self.origin_tag()[0])

    def test_a_rollback_that_changes_no_release_ends_none(self):
        self.deploy("0.11.0")            # a deploy of 0.12.0 stopped part-way: production still counts as 0.11.0
        self.roll_back("0.11.0")
        self.assertEqual([], self.withdrawn())

    def test_every_release_is_valid_while_production_runs_nothing(self):
        self.emergency("0.12.1", start="0.11.0")
        self.assertEqual(["0.11.0", "0.12.0", "0.12.1"], self.valid())
        self.deploy("0.12.0")
        self.assertEqual([], self.withdrawn())

    def test_going_forward_records_nothing_and_does_not_ask_origin(self):
        with mock.patch.object(gitrepo, "fetch_tags", side_effect=AssertionError):
            self.assertIsNone(validity.after_change(self.work, self.prof, self.log, self.at["0.11.0"], self.at["0.12.0"], "x"))
            self.assertIsNone(validity.after_change(self.work, self.prof, self.log, None, self.at["0.12.0"], "x"))

    def test_a_version_with_two_tags_is_contained_where_either_is(self):
        """Tile Lite Elite's 0.10.1: `v0.10.1` on a commit a rebase replaced, `prod-0.10.1` on `main`'s."""
        git(self.work, "checkout", "-q", "-b", "replaced", self.first)
        orphan = self.commit("replaced by a rebase")
        git(self.work, "checkout", "-q", "main")
        self.tag("v0.10.1", orphan)
        self.assertEqual(["0.10.1"], self.left_out("0.13.0"))
        self.tag("prod-0.10.1", self.second)
        self.assertEqual([], self.left_out("0.13.0"))
        self.deploy("0.12.0")
        self.assertEqual([], self.withdrawn())

    def test_a_push_refused_or_an_origin_not_reached_is_a_warning_naming_the_command_for_each_release_left(self):
        for name, fail in (("refused", lambda: git(self.work, "remote", "set-url", "--push", "origin", str(self.dir / "nowhere.git"))),
                           ("not reached", lambda: git(self.work, "remote", "set-url", "origin", str(self.dir / "nowhere.git")))):
            with self.subTest(name):
                if name == "refused":
                    self.deploy("0.11.0")
                    self.release("0.13.0")
                    self.deploy("0.13.0")
                self.production = self.at["0.13.0"]
                self.left_unrecorded(fail)

    def left_unrecorded(self, fail):
        fail()
        ended, moved = self.roll_back("0.11.0")
        self.assertEqual((Outcome.WARNING, Reason.WITHDRAWN_NOT_RECORDED.value), (ended.outcome, ended.reason))
        self.assertIn("turpin withdraw 0.12.0 REASON and turpin withdraw 0.13.0 REASON", ended.message)
        self.assertEqual(set(), validity.withdrawn(self.work))         # no local tag origin lacks

    def test_a_state_unread_before_the_rollback_warns_and_does_not_stop_it(self):
        ctx = mock.Mock(log=self.log)
        self.unreadable = True
        was, unread = rollback.what_runs(self.prof, self.env, ctx)
        self.unreadable, self.production = False, self.at["0.11.0"]
        (ended,) = rollback.after_rollback(self.work, self.prof, self.env, ctx, was, unread)
        self.assertIn("the host is away", ended.message)
        self.assertIn("turpin withdraw VERSION REASON", ended.message)
        self.assertEqual(self.at["0.11.0"], self.origin_tag()[0])    # the production tag still moved

    def test_a_ctrl_c_during_the_read_before_the_rollback_changes_nothing(self):
        status = self.host_status("prod", "acme", "production", log=self.log)
        from dataclasses import replace
        with mock.patch.object(hosts, "host_status", lambda *a, **k: replace(status, interrupted=True)), \
                self.assertRaises(KeyboardInterrupt) as caught:
            rollback.what_runs(self.prof, self.env, mock.Mock(log=self.log))
        self.assertIn("nothing changed", str(caught.exception))

    def test_a_ctrl_c_while_recording_says_the_change_stands_and_what_to_run(self):
        with mock.patch.object(gitrepo, "push_tag", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt) as caught:
            validity.after_change(self.work, self.prof, self.log, self.at["0.12.0"], self.at["0.11.0"], "x")
        self.assertIn("production's change stands; run turpin withdraw 0.12.0 REASON", str(caught.exception))


class TheGate(World):
    def test_a_running_commit_this_checkout_lacks_is_refused(self):
        self.production = "b" * 40
        self.assertIn("this checkout does not hold: fetch it", self.gate("0.12.0"))

    def test_the_same_release_again_and_a_first_deploy_pass(self):
        self.assertIsNone(self.gate("0.12.0"))
        self.production = self.at["0.12.0"]
        self.assertEqual(self.production, self.gate("0.12.0"))

    def test_a_withdrawn_release_is_refused_even_with_downgrade_unless_it_goes_back(self):
        self.tag("withdrawn/0.12.0", self.at["0.12.0"])
        for self.production in (None, self.at["0.11.0"], self.at["0.12.0"]):
            self.assertIn("0.12.0 is withdrawn", self.gate("0.12.0", downgrade="go back"))
        self.release("0.13.0")
        self.production = self.at["0.13.0"]
        self.assertIn("runs 0.13.0", self.gate("0.12.0"))
        self.assertEqual(self.production, self.gate("0.12.0", downgrade="go back"))

    def test_a_withdrawn_releases_commit_goes_as_a_build_with_no_record(self):
        self.production = self.at["0.11.0"]
        self.tag("withdrawn/0.12.0", self.at["0.12.0"])
        resolved = gates.Resolved(self.at["0.12.0"], "0.12.0", {}, None, self.prof)
        self.assertEqual(self.production, gates.valid_release(self.log, self.work, self.prof, self.env, resolved,
                                                              downgrade_reason=None))

    def test_a_ctrl_c_during_the_read_is_a_ctrl_c(self):
        from dataclasses import replace
        status = self.host_status("prod", "acme", "production", log=self.log)
        with mock.patch.object(hosts, "host_status", lambda *a, **k: replace(status, interrupted=True)), \
                self.assertRaises(KeyboardInterrupt):
            self.gate("0.12.0")


class DeployRecords(deploy_tests.Deploying):
    """When `turpin deploy` records them, and what it says where it could not."""

    def setUp(self):
        super().setUp()
        self.records["v0.10.2"] = deploy_tests.record()
        self.registry.releases = {deploy_tests.SERVER, deploy_tests.WEB}
        self.steps, self.told = [], None
        settles = self.settle_version
        def after_change(repo, prof, log, before, after, why):
            self.steps.append(("record", before, after, why))
            if isinstance(self.told, BaseException):
                raise self.told
            return self.told
        for patcher in (
                mock.patch.object(gates, "valid_release", lambda log, *a, **k: log.gate("valid-release", "passed") or "b" * 40),
                mock.patch.object(validity, "would_take_out", lambda repo, prof, before, after:
                                  [Version.parse("0.10.1")] if (before, after) == ("b" * 40, deploy_tests.SHA) else []),
                mock.patch.object(validity, "after_change", after_change),
                mock.patch.object(settle, "settle_version", lambda *a: self.steps.append(("settle",)) or settles(*a)),
                mock.patch.object(deploy, "post_deploy", lambda *a: self.steps.append(("post-deploy",))),
                mock.patch.object(gitrepo, "move_tag", lambda *a: self.steps.append(("tag",)))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_tags_that_cannot_be_fetched_are_said_and_do_not_stop_it(self):
        self.host_ok()
        away = TechnicalError.make(Reason.HOST_STATUS_UNREADABLE, "origin is away")
        with mock.patch.object(gitrepo, "fetch_tags", side_effect=away):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(0, code, err)
        self.assertIn("the tags could not be fetched from origin", err)

    NOTE = "0.10.1 not recorded as withdrawn: "

    def test_it_records_after_settle_and_before_the_check(self):
        self.host_ok()
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(0, code, err)
        self.assertEqual([("settle",), ("record", "b" * 40, deploy_tests.SHA, "production went to 0.10.2"), ("post-deploy",), ("tag",)],
                         self.steps)

    def test_a_failure_to_record_is_a_warning_and_the_steps_after_it_run(self):
        self.host_ok()
        self.told = Result(Outcome.WARNING, reason=Reason.WITHDRAWN_NOT_RECORDED.value, message="could not record 0.10.1")
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(0, code)
        self.assertIn("could not record 0.10.1", err)
        self.assertEqual(("tag",), self.steps[-1])

    def test_a_ctrl_c_while_recording_names_those_left_once_and_the_tag(self):
        self.host_ok()
        self.told = KeyboardInterrupt("run turpin withdraw 0.10.1 REASON")
        code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertEqual(1, err.count("turpin withdraw 0.10.1 REASON"))
        self.assertIn("deployed/production was left where it was", err)

    def test_an_interruption_before_it_recorded_says_what_to_record(self):
        live = hosts.HostCall(code=0, gates=[(g.split()[1], "passed") for g in deploy_tests.HOST_GATES], interrupted=True)
        with mock.patch.object(hosts, "call_host", lambda *a, **k: live):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn(self.NOTE + "run turpin withdraw 0.10.1 REASON", err)
        self.host_ok()
        self.settle_result = KeyboardInterrupt()
        self.assertIn(self.NOTE + "run turpin withdraw 0.10.1 REASON", self.deploy("production", "0.10.2")[2])

    def test_an_outcome_not_seen_says_to_record_them_where_production_runs_it(self):
        with mock.patch.object(hosts, "call_host", side_effect=KeyboardInterrupt):
            code, _, err = self.deploy("production", "0.10.2")
        self.assertEqual(130, code)
        self.assertIn(self.NOTE + f"where turpin status production shows it runs {deploy_tests.SHA}, run", err)

    def test_an_interruption_of_the_check_after_it_recorded_says_nothing_of_them(self):
        self.host_ok()
        with mock.patch.object(deploy, "post_deploy", side_effect=KeyboardInterrupt):
            self.assertNotIn("withdraw", self.deploy("production", "0.10.2")[2])


class ReadBeforeTheRollback(host_tests.CommandsBase):
    """A Ctrl+C in the read before a production rollback stops it, however the read ends."""

    def pressed(self, *plan):
        self.plan({"wait_for_end": True, **plan[0]}, *plan[1:])
        timer = threading.Timer(0.8, os.kill, (os.getpid(), signal.SIGINT))
        timer.start()
        self.addCleanup(timer.cancel)
        return self.main("rollback", "production")

    def test_the_rollback_is_not_sent(self):
        good = {"exit": 0, "stdout": json.dumps({"outcome": "ok", "metadata": {
            "state": "finished", "pending": None, "last_request": None, "current": None, "previous": None,
            "running": [], "host_files": [], "deploys": []}})}
        for name, first in (("a blip, then a good read", {"exit": 255, "stderr": ["Connection reset by peer"]}),
                            ("an error", {"exit": 255, "stderr": ["odd"]}),
                            ("the host's error", {"exit": 2}),
                            ("output that does not parse", {"exit": 0})):
            with self.subTest(name):
                for old in (self.stub / "calls").iterdir():
                    old.unlink()
                (self.stub / "sent.log").unlink(missing_ok=True)
                code, _, err = self.pressed(first, good)
                self.assertEqual(130, code, err)
                self.assertIn("nothing changed; run turpin rollback production again", err)
                self.assertEqual(["status"], [r["argv"][-1].split()[1] for r in self.sent()])


class RollbackNotes(host_tests.CommandsBase):
    """A production rollback that was interrupted or not seen to end says to record what it took out."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(rollback, "what_runs", lambda *a: ("b" * 40, ""))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_each_such_end_says_so_and_only_on_production(self):
        blip = {"exit": 255, "stderr": ["Connection reset by peer"]}
        with mock.patch.object(hosts, "call_host", side_effect=KeyboardInterrupt):
            self.assertIn(validity.NOT_RECORDED, self.main("rollback", "production")[2])
            self.assertNotIn("withdraw", self.main("rollback", "preview")[2])
        began = hosts.HostCall(code=0, gates=[("lock", "passed")], interrupted=True)
        def call(*a, log, **k):
            for gate in ("lock", "rollback-target"):
                log.gate(gate, "passed")
            return began
        with mock.patch.object(hosts, "call_host", call):
            self.assertIn(validity.NOT_RECORDED, self.main("rollback", "production")[2])
        self.plan(blip, blip, blip)
        self.assertIn(validity.NOT_RECORDED, self.main("rollback", "production")[2])


class Withdraw(World):
    """The command, through the front end, in the application's checkout."""

    def setUp(self):
        super().setUp()
        for patcher in (mock.patch("turpinlib.profile.repo_dir", lambda: self.work),
                        mock.patch("turpinlib.profile.read_working_tree", lambda repo: self.prof)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def withdraw(self, *argv):
        from turpinlib import cli
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["withdraw", *argv])
        return code, out.getvalue(), err.getvalue()

    def test_it_records_the_release_and_its_reason_on_origin_and_is_safe_to_rerun(self):
        code, _, err = self.withdraw("0.12.0", "replaced by 0.12.1")
        self.assertEqual(0, code, err)
        self.assertEqual(["0.12.0"], self.withdrawn())
        self.assertRegex(git(self.work, "tag", "-l", "--format=%(contents)", "withdrawn/0.12.0"),
                         r"^withdrawn: 0\.12\.0\ndeclared: \d{4}-\d\d-\d\dT[\d:]+Z\nreason: replaced by 0\.12\.1\n")
        self.assertEqual("v0.12.0", git(self.work, "tag", "-l", "--format=%(contents:subject)", "v0.12.0").strip())
        code, out, _ = self.withdraw("v0.12.0", "again")
        self.assertEqual(0, code)
        self.assertIn("already withdrawn", out)

    def test_a_ctrl_c_says_to_run_it_again(self):
        with mock.patch.object(gitrepo, "push_tag", side_effect=KeyboardInterrupt):
            code, _, err = self.withdraw("0.12.0", "x")
        self.assertEqual(130, code)
        self.assertIn("run turpin withdraw 0.12.0 REASON again", err)

    def test_an_unknown_version_and_a_missing_reason_are_refused(self):
        self.assertEqual(1, self.withdraw("0.99.0", "x")[0])
        self.assertEqual(64, self.withdraw("0.12.0")[0])
        self.assertEqual(1, self.withdraw("0.12.0", " ")[0])
        self.assertEqual([], self.withdrawn())

    def test_a_record_deleted_on_origin_is_forgotten_here(self):
        self.withdraw("0.12.0", "a mistake")
        git(self.origin, "tag", "-d", "withdrawn/0.12.0")
        gitrepo.fetch_tags(self.work)
        self.assertEqual(set(), validity.withdrawn(self.work))
