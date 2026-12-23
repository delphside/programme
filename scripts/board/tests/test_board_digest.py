"""`board-digest.py`'s wiring: what it reads, and what it hands the digest.

From the rules, not the code: the removed files and the repositories' visibility
are read once and reach `build`, and a private repository is kept out of the
waiting list. No network: every read is stubbed."""

import contextlib
import importlib.util
import io
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from board import profile, sources
from board.claims import Pull
from board.digest import Digest, ReadTo, draft, page as started_page, read_to, report_code
from board.sources import MergedPullRequest, MergedPullRequests

from .cases import Cases

OWN_PROGRAMME_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = Path(__file__).resolve().parents[1] / "board-digest.py"


TIP, READ, FOUND = "c0ffee", "abc123", "f00d"


def fake_git(*args):
    """A checkout whose `main` is at TIP and holds READ, with FOUND the last commit before any day."""
    if args[0] == "rev-parse":
        return {"origin/main": TIP, f"{READ}^{{commit}}": READ}.get(args[-1], "") + "\n"
    if args[0] == "merge-base":
        return args[1] + "\n"
    return FOUND + "\n" if args[0] == "rev-list" else ""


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
             mock.patch.object(bd.records, "weekly_digests", return_value=Path("/nonexistent")), \
             mock.patch.object(bd.repo, "_git", fake_git), \
             mock.patch.object(bd, "fetch", return_value=sources.Snapshot((), 0, 0, 0, True)), \
             mock.patch.object(bd, "visibility", return_value=seen), \
             mock.patch.object(bd, "merged_pull_requests", return_value=merged) as search, \
             mock.patch.object(bd, "removed_files", return_value=({("o/other", 2): ("x",)}, (("o/other", 9),))) as files, \
             mock.patch.object(bd, "changed_files", return_value=(({("o/own", 1): ("records/a.md",)}), (("o/other", 2),))) as changed, \
             mock.patch.object(bd, "open_pull_requests", return_value=()), \
             mock.patch.object(bd, "build", side_effect=lambda *a, **kw: calls.update(kw)), \
             mock.patch.object(bd, "page", return_value=""), \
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

    def run_write(self, pulls, existing=None, argv=("--write",), last=None, merged=MergedPullRequests([]),
                  page=None, next_draft=None):
        """Run `--write` in a temporary live checkout with `pulls` open (or the
        exception to raise instead). Returns the exit status, stderr and the
        report's path. `last` is an earlier week's report to put beside it."""
        bd = load()
        tmp = self.tmp = tempfile.TemporaryDirectory()  # kept: its finalizer deletes the directory
        self.addCleanup(tmp.cleanup)
        live = Path(tmp.name)
        reports = live / "records/2.4-weekly-digest"
        if existing is not None:
            reports.mkdir(parents=True)
            (reports / f"{report_code(date.today())}.md").write_text(existing)
        if last is not None:
            reports.mkdir(parents=True, exist_ok=True)
            (reports / f"{report_code(date.today() - timedelta(days=7))}.md").write_text(last)
        if next_draft is not None:
            reports.mkdir(parents=True, exist_ok=True)
            (reports / f"{report_code(date.today() + timedelta(days=7))}.md").write_text(next_draft)
        if page is not None:
            reports.mkdir(parents=True, exist_ok=True)
            (reports / f"{report_code(date.today())}_PAGE.md").write_text(page)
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

        self.built = {}
        passed = [timedelta(0)]

        class Clock(datetime):
            """One on which each fetch takes an hour."""
            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + passed[0]

        def fetching(*args, **kw):
            passed[0] += timedelta(hours=1)
            return sources.Snapshot((), 0, 0, 0, True)

        real_build = bd.build

        def build(*args, **kw):
            self.built = kw
            return real_build(*args, **kw)

        with mock.patch.object(bd.profile, "repository_name", return_value="o/own"), \
             mock.patch.object(bd.profile, "watched_repositories", return_value=()), \
             mock.patch.object(bd.profile, "programme_file", return_value=programme), \
             mock.patch.object(bd.records, "improvement_registers", return_value=registers), \
             mock.patch.object(bd.records, "weekly_digests", return_value=reports), \
             mock.patch.object(bd.records, "live", return_value=live), \
             mock.patch.object(bd.repo, "_git", fake_git), \
             mock.patch.object(bd, "datetime", Clock), \
             mock.patch.object(bd, "build", side_effect=build), \
             mock.patch.object(bd, "fetch", side_effect=fetching) as fetch, \
             mock.patch.object(bd, "visibility", return_value={"o/own": False}), \
             mock.patch.object(bd, "merged_pull_requests", side_effect=[merged]) as search, \
             mock.patch.object(bd, "removed_files", return_value=({}, ())), \
             mock.patch.object(bd, "changed_files", return_value=({}, ())), \
             mock.patch.object(bd, "open_pull_requests", return_value=()), \
             mock.patch.object(bd, "open_pulls", side_effect=listing), \
             contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()) as printed:
            code = bd.main(list(argv))
        self.printed = printed.getvalue()
        self.asked, self.search, self.fetch = asked, search, fetch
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

    def test_it_starts_where_the_last_report_stopped_and_says_where_it_stops(self):
        stopped = (date.today() - timedelta(days=7)).isoformat() + "T12:12:00Z"
        last = f"# Last\n\n{ReadTo(stopped, 'o/elsewhere', 'abc123').line()}\n\n## Notes\n"
        code, err, path = self.run_write([], last=last)
        self.expect("exit and nothing to say", (0, ""), (code, err))
        self.expect("read from there", stopped, self.search.call_args.args[0])
        stops = read_to(path.read_text())
        self.expect("up to the moment it states", self.search.call_args.kwargs["until"], stops.moment)
        self.expect("its own repository", "o/own", stops.repository)
        self.assertLess(stops.moment, sources.stamp(datetime.now(timezone.utc) + timedelta(minutes=30)),
                        "the moment before anything was read")
        self.expect("at main's last commit", TIP, stops.commit)
        self.expect("another application's commit is not used", FOUND, self.built["base"])
        self.expect("the registers are compared with it", last, self.built["last"])

    def test_the_commits_start_after_the_one_the_last_report_names(self):
        last = f"# Last\n\n{ReadTo('2026-01-01T00:00:00Z', 'o/own', READ).line()}\n\n## Notes\n"
        self.run_write([], last=last)
        self.expect("that commit", READ, self.built["base"])

    def test_a_start_the_checkout_does_not_hold_is_refused_before_anything_is_read(self):
        last = f"# Last\n\n{ReadTo('2026-01-01T00:00:00Z', 'o/own', 'dead').line()}\n\n## Notes\n"
        code, err, path = self.run_write([], last=last)
        self.expect("cannot say", 2, code)
        self.assertIn("cannot say: the last report read to dead", err)
        self.expect("nothing is read or written", (False, False), (self.fetch.called, path.exists()))

    def test_a_last_report_that_does_not_say_leaves_the_draft_as_it_was(self):
        notes = draft("X", "2026-01-01")
        code, err, path = self.run_write([], existing=notes, last="# Last\n\n## Notes\n")
        self.expect("cannot say", 2, code)
        self.assertIn("does not say where it stopped reading", err)
        self.expect("the draft and its notes stay", notes, path.read_text())

    def test_nothing_is_written_where_the_merged_pull_requests_cannot_be_read(self):
        notes = draft("X", "2026-01-01")
        code, err, path = self.run_write([], existing=notes, merged=sources.Unavailable("gh failed"))
        self.expect("cannot say", (2, "cannot say: gh failed\n"), (code, err))
        self.expect("the draft stays, and the next digest starts where this one would", notes, path.read_text())
        code, _, _ = self.run_write([], argv=[], merged=sources.Unavailable("gh failed"))
        self.expect("a printed one says so in its text", 0, code)

    def test_a_start_that_is_not_in_the_past_is_refused(self):
        code, err, path = self.run_write([], argv=("--write", "--since", "2999-01-01"))
        self.expect("cannot say", 2, code)
        self.assertIn("not in the past", err)
        self.assertFalse(path.exists())

    def test_a_since_that_is_nothing_known_is_refused(self):
        with self.assertRaises(SystemExit):
            self.run_write([], argv=("--write", "--since", "no-such-tag"))

    def page_of(self, path):
        return path.with_name(f"{path.stem}_PAGE.md")

    def test_the_page_is_started_beside_its_companion_file_and_each_links_the_other(self):
        code, _, path = self.run_write([], argv=("--write", "--decided", "I kept the check"))
        text = self.page_of(path).read_text()
        self.expect("exit", 0, code)
        self.assertIn(f"]({path.name})", text)
        self.assertIn(f"]({self.page_of(path).name})", path.read_text())
        self.assertIn("- I kept the check", text)
        self.assertNotIn("I kept the check", path.read_text())

    def test_a_page_already_there_is_left_as_it_is_and_said(self):
        _, err, path = self.run_write([], page="Claude wrote this", argv=("--write", "--decided", "I kept the check"))
        self.expect("kept", "Claude wrote this", self.page_of(path).read_text())
        self.assertIn("left as it is", err)
        self.assertIn("--decided", err)
        self.assertTrue(path.exists(), "the companion file is written")

    def test_a_page_not_yet_written_on_is_started_again(self):
        fresh = started_page(Digest("2026-01-01T00:00:00Z", "2026-01-08"), report_code(date.today()))
        _, err, path = self.run_write([], page=fresh, argv=("--write", "--decided", "I kept the check"))
        self.assertIn("- I kept the check", self.page_of(path).read_text())
        self.assertNotIn("left as it is", err)
        written = fresh.replace("## Themes\n\n*To be written.*", "## Themes\n\n1. A theme")
        _, _, path = self.run_write([], page=written)
        self.expect("one part written is enough to keep it", written, self.page_of(path).read_text())

    def test_next_weeks_draft_is_never_overwritten(self):
        *_, path = self.run_write([], next_draft="## Notes\n\n- a note\n")
        after = path.parent / f"{report_code(date.today() + timedelta(days=7))}.md"
        self.expect("next week's draft is as it was", "## Notes\n\n- a note\n", after.read_text())

    def test_a_page_holding_only_a_judgement_is_kept(self):
        judged = started_page(Digest("2026-01-01T00:00:00Z", "2026-01-08"), report_code(date.today()), ["I kept it"])
        _, err, path = self.run_write([], page=judged)
        self.expect("kept", judged, self.page_of(path).read_text())
        self.assertIn("left as it is", err)
        _, err, path = self.run_write([], page=judged, argv=("--write", "--decided", "I kept it"))
        self.expect("the same one given again starts the page again", False, "left as it is" in err)

    def test_without_write_the_page_is_printed_first_with_its_judgement(self):
        self.run_write([], argv=("--decided", "I kept the check"))
        code = report_code(date.today())
        self.assertIn(f"`{code}_PAGE`", self.printed)
        self.assertLess(self.printed.index("- I kept the check"), self.printed.index("# Weekly digest companion file"))

    def test_a_drafts_notes_are_kept(self):
        existing = draft(report_code(date.today()), "2026-12-21").replace(
            "Anything noticed during the week, for the review.", "- the watcher lied twice")
        _, _, path = self.run_write([], existing=existing)
        self.assertIn("- the watcher lied twice", path.read_text())

    def test_a_refused_report_starts_no_page(self):
        code, _, path = self.run_write([], existing="# A written report")
        self.expect("refused", 1, code)
        self.assertFalse(self.page_of(path).exists())

    def test_next_weeks_draft_starts_on_the_day_of_the_run(self):
        _, _, path = self.run_write([])
        following = path.with_name(f"{report_code(date.today() + timedelta(days=7))}.md").read_text()
        self.assertIn(date.today().isoformat(), following.splitlines()[0])

    def test_since_overrides_the_last_report(self):
        last = f"# Last\n\n{ReadTo('2026-01-01T00:00:00Z', 'o/own', 'abc123').line()}\n\n## Notes\n"
        self.run_write([], last=last, argv=("--write", "--since", "2026-02-03"))
        self.expect("the day given", "2026-02-03T00:00:00Z", self.search.call_args.args[0])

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
