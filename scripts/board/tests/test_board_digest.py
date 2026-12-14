"""`board-digest.py`'s wiring: what it reads, and what it hands the digest.

From the rules, not the code: the removed files and the repositories' visibility
are read once and reach `build`, and a private repository is kept out of the
waiting list. No network: every read is stubbed."""

import contextlib
import importlib.util
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from board import profile, sources
from board.claims import Pull
from board.digest import report_code
from board.sources import MergedPullRequest, MergedPullRequests

from .cases import Cases

OWN_PROGRAMME_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = Path(__file__).resolve().parents[1] / "board-digest.py"


def load():
    spec = importlib.util.spec_from_file_location("board_digest_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TheDigestScript(Cases):
    def test_it_hands_the_digest_what_it_read(self):
        bd = load()
        merged = MergedPullRequests([MergedPullRequest("o/own", 1, "own", ""),
                                     MergedPullRequest("o/other", 2, "other", ""),
                                     MergedPullRequest("o/own", 3, "recorded", "## Review rounds\n\nNone owed: x"),
                                     MergedPullRequest("o/other", 4, "private", "", private=True),
                                     MergedPullRequest("o/other", 5, "a bot's", "", bot=True)])
        merged.unread = ("o/hidden",)
        seen = {"o/own": False, "o/other": True, "o/hidden": None, "o/open": False}
        calls = {}
        registers = mock.Mock()
        registers.read_text.return_value = ""
        with mock.patch.object(bd.profile, "repository_name", return_value="o/own"), \
             mock.patch.object(bd.profile, "watched_repositories", return_value=("o/other", "o/hidden", "o/open")), \
             mock.patch.object(bd.records, "improvement_registers", return_value=registers), \
             mock.patch.object(bd, "fetch", return_value=sources.Snapshot((), 0, 0, 0, True)), \
             mock.patch.object(bd, "visibility", return_value=seen), \
             mock.patch.object(bd, "merged_pull_requests", return_value=merged) as search, \
             mock.patch.object(bd, "removed_files", return_value=({("o/other", 2): ("x",)}, (("o/other", 9),))) as files, \
             mock.patch.object(bd, "changed_files", return_value=(({("o/own", 1): ("records/a.md",)}), (("o/other", 2),))) as changed, \
             mock.patch.object(bd, "open_pull_requests", return_value=()), \
             mock.patch.object(bd, "build", side_effect=lambda *a, **kw: calls.update(kw)), \
             mock.patch.object(bd, "render", return_value=""):
            code = bd.main(["--since", "2026-10-19"])
        self.expect("exit", 0, code)
        self.expect("the visibility read once is the search's", seen, search.call_args.args[1])
        self.expect("only other repositories' pull requests have their files read",
                    ["o/other"] * 3, [p.repository for p in files.call_args.args[0]])
        self.expect("the files are read only of the public pull requests with no record, not one with a record, "
                    "a private one or a bot's", [("o/own", 1), ("o/other", 2)],
                    [(p.repository, p.number) for p in changed.call_args.args[0]])
        self.expect("the unread ones are passed on", [("o/other", 2)], list(calls["changed_unread"]))
        self.expect("and reach the digest", {("o/own", 1): ("records/a.md",)}, calls["changed"])
        self.expect("the files reach the digest", ({("o/other", 2): ("x",)}, [("o/other", 9)]),
                    (calls["removed"], list(calls["removed_unread"])))
        self.expect("private and unreadable repositories are counted only",
                    {"o/other", "o/hidden"}, set(calls["private_repositories"]))
        self.expect("an unreadable repository is passed on", ("o/hidden",), tuple(calls["unread_repositories"]))


class WritingTheReport(Cases):
    """`--write` warns of an open pull request of the programme's repository that
    names or changes the report it writes, and writes it all the same."""

    def run_write(self, pulls, existing=None, argv=("--write",)):
        """Run `--write` in a temporary live checkout with `pulls` open (or the
        exception to raise instead). Returns the exit status, stderr and the
        report's path."""
        bd = load()
        tmp = self.tmp = tempfile.TemporaryDirectory()  # kept: its finalizer deletes the directory
        self.addCleanup(tmp.cleanup)
        live = Path(tmp.name)
        reports = live / "records/2.4-weekly-digest"
        if existing is not None:
            reports.mkdir(parents=True)
            (reports / f"{report_code(date.today())}.md").write_text(existing)
        registers = mock.Mock()
        registers.read_text.return_value = ""
        programme = mock.Mock()
        real = profile.programme_file(OWN_PROGRAMME_ROOT)
        programme.string.side_effect = lambda key: "o/programme" if key == "programme.repository" else real.string(key)
        err = io.StringIO()
        asked = []

        def listing(repo):
            asked.append(repo)
            if isinstance(pulls, Exception):
                raise pulls
            return pulls

        with mock.patch.object(bd.profile, "repository_name", return_value="o/own"), \
             mock.patch.object(bd.profile, "watched_repositories", return_value=()), \
             mock.patch.object(bd.profile, "programme_file", return_value=programme), \
             mock.patch.object(bd.records, "improvement_registers", return_value=registers), \
             mock.patch.object(bd.records, "weekly_digests", return_value=reports), \
             mock.patch.object(bd.records, "live", return_value=live), \
             mock.patch.object(bd, "fetch", return_value=sources.Snapshot((), 0, 0, 0, True)), \
             mock.patch.object(bd, "visibility", return_value={"o/own": False}), \
             mock.patch.object(bd, "merged_pull_requests", return_value=MergedPullRequests([])), \
             mock.patch.object(bd, "removed_files", return_value=({}, ())), \
             mock.patch.object(bd, "changed_files", return_value=({}, ())), \
             mock.patch.object(bd, "open_pull_requests", return_value=()), \
             mock.patch.object(bd, "open_pulls", side_effect=listing), \
             contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = bd.main(list(argv))
        self.asked = asked
        return code, err.getvalue(), reports / f"{report_code(date.today())}.md"

    @property
    def report(self):
        return f"records/2.4-weekly-digest/{report_code(date.today())}.md"

    def test_a_pull_request_claiming_the_report_warns_and_it_is_still_written(self):
        code, err, path = self.run_write([Pull("o/programme", 7, "notes", (), (self.report,))])
        self.expect("the programme's repository is the one asked", ["o/programme"], self.asked)
        self.expect("exit", 0, code)
        self.assertTrue(path.exists(), "the report is written")
        self.assertIn(f"WARN o/programme#7 notes names or changes {self.report}: its notes are not in this "
                      "report until it merges", err)
        self.assertIn("git restore", err)

    def test_a_pull_request_changing_the_report_warns(self):
        code, err, _ = self.run_write([Pull("o/programme", 8, "edit", (self.report,), ())])
        self.expect("exit", 0, code)
        self.assertIn("WARN o/programme#8", err)

    def test_a_claim_of_the_directory_warns(self):
        _, err, _ = self.run_write([Pull("o/programme", 9, "dir", (), ("records/2.4-weekly-digest/",))])
        self.assertIn("WARN o/programme#9", err)

    def test_an_unrelated_pull_request_gives_no_warning(self):
        code, err, path = self.run_write([Pull("o/programme", 3, "other", ("docs/1.1.md",), ("scripts/",)),
                                          Pull("o/programme", 4, "next week", ("records/2.4-weekly-digest/PRG_WD_2099_W01.md",), ())])
        self.expect("exit", 0, code)
        self.expect("nothing said", "", err)
        self.assertTrue(path.exists())

    def test_without_write_no_pull_request_is_read(self):
        code, err, path = self.run_write([], argv=[])
        self.expect("exit", 0, code)
        self.expect("no read", [], self.asked)
        self.assertFalse(path.exists())

    def test_a_written_report_is_refused_before_any_pull_request_is_read(self):
        code, err, _ = self.run_write([], existing="# a written report\n")
        self.expect("exit", 1, code)
        self.expect("no read", [], self.asked)
        self.assertNotIn("WARN o/", err)

    def test_pull_requests_that_cannot_be_read_are_said_and_it_is_still_written(self):
        code, err, path = self.run_write(sources.Unavailable("gh failed"))
        self.expect("exit", 0, code)
        self.assertTrue(path.exists())
        self.assertIn("could not check for open pull requests in o/programme claiming", err)
        self.assertNotIn("WARN o/", err)


if __name__ == "__main__":
    unittest.main()
