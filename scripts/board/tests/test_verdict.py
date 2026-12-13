"""A commit's CI verdict comes from the one source the profile names (#348).

From the rules (notes/348's design, decided by the owner 2026-12-13, now in 117's
design and `verdict.py`):

  named       the profile's `[release.verdict]` names the source; a missing or
              wrong key stops, naming it; there is no default
  actions     only runs of the named event on a named branch count: a tag's run,
              a pull request's and another branch's never do
  newest      the newest run of each workflow, at its latest attempt
  halves      a job name in two workflows passes only where both pass
  status      a runner of our own posts commit statuses, read the same way
  answers     success, failure (any other concluded result), pending, missing

The past cases (0.5.0's and 0.11.0's) are cases of these rules."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from board import profile, sources, verdict

from .cases import Cases
from .profiles import TECHNICAL, using

REQUIRED = ["check", "e2e"]


def run(id_, branch, workflow="9"):
    return {"id": id_, "workflow": workflow, "branch": branch}


class Source(Cases):
    def profile_with(self, verdict_table: str) -> Path:
        text = TECHNICAL.read_text()
        start = text.index("[release.verdict]")
        end = text.index("\n[", start + 1)
        path = Path(self.tmp.name) / "app-profile.toml"
        path.write_text(text[:start] + verdict_table + text[end:])
        return path

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_the_fixture_names_push_runs_on_main_and_release_branches(self):
        self.expect("actions", {"source": "actions", "event": "push", "branches": ["main", "release/*"]},
                    verdict.source())

    def test_a_status_source_needs_no_event_or_branch(self):
        with using(self.profile_with('[release.verdict]\nsource = "status"\n')):
            self.expect("status", {"source": "status"}, verdict.source())

    def test_a_missing_or_wrong_key_stops_naming_it(self):
        for table, key in (('[release.verdict]\nevent = "push"\nbranches = ["main"]\n', "release.verdict.source"),
                           ('[release.verdict]\nsource = "anything"\n', "release.verdict.source"),
                           ('[release.verdict]\nsource = "actions"\nbranches = ["main"]\n', "release.verdict.event"),
                           ('[release.verdict]\nsource = "actions"\nevent = "push"\n', "release.verdict.branches"),
                           ('[release.verdict]\nsource = "actions"\nevent = "push"\nbranches = []\n',
                            "release.verdict.branches")):
            with self.subTest(key=key, table=table), using(self.profile_with(table)):
                with self.assertRaises(profile.ProfileError) as caught:
                    verdict.source()
                self.assertIn(key, caught.exception.message)


class Actions(Cases):
    def verdict(self, runs, jobs):
        with mock.patch.object(sources, "workflow_runs", return_value=runs) as asked, \
                mock.patch.object(sources, "run_jobs", side_effect=lambda id_: jobs[id_]):
            got = verdict.conclusions("a" * 40, REQUIRED)
        self.expect("the event asked for is the profile's", "push", asked.call_args.args[1])
        return got

    def test_the_tag_run_does_not_hide_mains_green_run(self):
        """0.11.0, 2026-12-12: the tag's newer run skipped e2e"""
        got = self.verdict([run(2, "v0.11.0"), run(1, "main")],
                           {1: {"check": "success", "e2e": "success"}, 2: {"check": "success", "e2e": "skipped"}})
        self.expect("main's run is the verdict", {"check": "success", "e2e": "success"}, got)

    def test_only_mains_run_counts_where_others_are_green(self):
        """0.5.0: main's run was cancelled; branch and tag runs were green with e2e skipped"""
        got = self.verdict([run(3, "prod-0.5.0"), run(2, "main"), run(1, "0.5.0")],
                           {1: {"check": "success", "e2e": "skipped"}, 2: {"check": "success", "e2e": "cancelled"},
                            3: {"check": "success", "e2e": "skipped"}})
        self.expect("refused on main's run", {"check": "success", "e2e": "cancelled"}, got)

    def test_with_no_run_on_a_named_branch_every_check_is_missing(self):
        got = self.verdict([run(1, "feature")], {1: {"check": "success", "e2e": "success"}})
        self.expect("a branch's green run is not the verdict", {"check": "missing", "e2e": "missing"}, got)

    def test_a_release_branch_matches_its_pattern(self):
        got = self.verdict([run(1, "release/0.12")], {1: {"check": "success", "e2e": "success"}})
        self.expect("release/* is named", {"check": "success", "e2e": "success"}, got)

    def test_the_newest_run_of_a_workflow_is_read_and_older_ones_are_not(self):
        got = self.verdict([run(2, "main"), run(1, "main")],
                           {2: {"check": "success", "e2e": "pending"}, 1: {"check": "success", "e2e": "success"}})
        self.expect("the newer run still running", {"check": "success", "e2e": "pending"}, got)

    def test_a_job_name_in_two_workflows_passes_only_where_both_pass(self):
        got = self.verdict([run(1, "main", "9"), run(2, "main", "10")],
                           {1: {"check": "success", "e2e": "success"}, 2: {"check": "failure"}})
        self.expect("the failing half wins", {"check": "failure", "e2e": "success"}, got)


class Status(Cases):
    def test_statuses_are_read_by_check_name(self):
        path = Path(tempfile.mkdtemp()) / "app-profile.toml"
        text = TECHNICAL.read_text()
        start = text.index("[release.verdict]")
        end = text.index("\n[", start + 1)
        path.write_text(text[:start] + '[release.verdict]\nsource = "status"\n' + text[end:])
        with using(path), mock.patch.object(sources, "status_conclusions",
                                            return_value={"check": "success", "e2e": "error"}), \
                mock.patch.object(sources, "workflow_runs", side_effect=AssertionError("no Actions read")):
            self.expect("the poster's statuses", {"check": "success", "e2e": "error"},
                        verdict.conclusions("a" * 40, REQUIRED))


if __name__ == "__main__":
    unittest.main()
