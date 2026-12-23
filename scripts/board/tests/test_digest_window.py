"""Where a weekly digest starts and stops (docs/1.11 *What the digest reports*).

From the rule, not the code: each digest starts where the last one stopped, so
whatever it reads is in exactly one of two consecutive digests. The commits are
read from a real git repository, since what git makes of a date is the fault
this guards (#416)."""

import json
import os
import subprocess
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from board import digest as dg, repo, sources
from board.digest import (DRAFT, ReadTo, build, draft, in_window, issue_lessons, read_to, render, report_before,
                          report_code, resolve, understood, unlessoned_projects, window_start)
from board.model import RawIssue

from .cases import Cases
from .test_board_digest import load

STOP = "2026-12-21T12:12:00Z"
BEFORE, AT, AFTER = "2026-12-21T12:11:59Z", STOP, "2026-12-21T13:57:16Z"
SHA = "0123456789abcdef0123456789abcdef01234567"


def closed(n, at, created="2026-12-01T00:00:00Z", body="## Lessons learnt\n\nA lesson.", kind="Project"):
    return RawIssue(n, f"issue {n}", "CLOSED", body, kind, {"Type of change": "tooling"}, (), None, None,
                    frozenset(), created_at=created, closed_at=at)


class TheWindow(Cases):
    """Issues: from the start, up to and not including the stop."""

    ISSUES = [closed(1, BEFORE, created=BEFORE), closed(2, AT, created=AT), closed(3, AFTER, created=AFTER)]

    def numbers(self, found):
        return [row[0] for row in found]

    def test_an_issue_on_the_day_of_the_run_is_in_exactly_one_of_two_digests(self):
        first = in_window([], self.ISSUES, "2026-12-18T00:00:00Z", STOP)
        second = in_window([], self.ISSUES, STOP, "2026-12-28T10:00:00Z")
        self.expect("raised", ([1], [2, 3]), (self.numbers(first.raised), self.numbers(second.raised)))
        self.expect("closed", ([1], [2, 3]), (self.numbers(first.closed), self.numbers(second.closed)))
        self.expect("the first week is the second's week before", 1, sum(second.closed_before.values()))

    def test_lessons_and_missing_lessons_are_bounded_the_same_way(self):
        bare = [closed(i.number, i.closed_at, body="") for i in self.ISSUES]
        for name, read, issues in (("lessons", issue_lessons, self.ISSUES),
                                   ("missing", unlessoned_projects, bare)):
            self.expect(name, ([1], [2, 3]), (self.numbers(read(issues, "2026-12-18T00:00:00Z", STOP)),
                                             self.numbers(read(issues, STOP, "2026-12-28T10:00:00Z"))))

    def test_a_digest_bounds_everything_it_reads_of_the_issues_by_where_it_stops(self):
        bare = closed(4, AFTER, created=AFTER, body="")
        with mock.patch.object(dg.repo, "_git", return_value=""):
            d = build(sources.Snapshot((), 0, 0, 0, True),
                      sources.Snapshot((*self.ISSUES, bare), 0, 0, 0, True),
                      since="2026-12-18", stops=ReadTo(STOP, "o/own", SHA))
        self.expect("raised, closed, lessons, missing", ([1], [1], [1], []),
                    tuple(map(self.numbers, (d.raised, d.closed, d.lessons, d.unlessoned))))

    def test_a_day_starts_at_its_midnight(self):
        self.expect("a day", "2026-12-21T00:00:00Z", window_start("2026-12-21"))
        self.expect("a moment is itself", STOP, window_start(STOP))


class MergedPullRequestsInTheWindow(Cases):
    def test_the_rest_listing_leaves_out_what_merged_from_the_stop_on(self):
        rows = [{"number": n, "title": "t", "body": "", "merged_at": at, "updated_at": "2026-12-22T00:00:00Z",
                 "user": {"type": "User"}} for n, at in ((3, AFTER), (2, AT), (1, BEFORE))]
        with mock.patch.object(sources._Rest, "items", lambda self, path: iter(rows)):
            first = sources._rest_merged_pull_requests(["o/r"], "2026-12-18T00:00:00Z", "", STOP)
            second = sources._rest_merged_pull_requests(["o/r"], STOP, "", "2026-12-28T10:00:00Z")
        self.expect("each in one", ([1], [3, 2]), ([p.number for p in first], [p.number for p in second]))

    def test_the_stop_reaches_the_search_and_the_listing_that_stands_in_for_it(self):
        with mock.patch.object(sources.profile, "repository_name", return_value="o/r"), \
             mock.patch.object(sources.profile, "watched_repositories", return_value=()), \
             mock.patch.object(sources, "_search_merged", return_value=(None, "refused")) as search, \
             mock.patch.object(sources, "_rest_merged_pull_requests", return_value=[]) as listing:
            sources.merged_pull_requests("2026-12-18T00:00:00Z", {"o/r": False}, until=STOP)
        self.expect("both", (STOP, STOP), (search.call_args.args[-1], listing.call_args.args[-1]))

    def test_the_search_asks_for_the_same_window(self):
        asked = []

        def run(args, **kw):
            asked.append(next(a for a in args if a.startswith("q=")))
            return subprocess.CompletedProcess(args, 0, json.dumps(["https://x/repos/o/r", 1, "t", "", False]), "")
        with mock.patch.object(sources, "run_detached", run):
            sources._search_merged(["o/r"], "2026-12-18T00:00:00Z", STOP)
            sources._search_merged(["o/r"], STOP)
        self.assertIn(f"merged:2026-12-18T00:00:00Z..{BEFORE}", asked[0])
        self.assertIn(f"merged:>={STOP}", asked[1])


class Repository(Cases):
    """A real repository whose commits have the committer dates given."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = tmp.name
        self.git("init", "-q", "-b", "main")
        patch = mock.patch.object(repo, "_git", self.git)
        patch.start()
        self.addCleanup(patch.stop)

    def git(self, *args, at="2026-12-01T00:00:00Z"):
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t", "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at}
        run = subprocess.run(["git", *args], cwd=self.top, env=env, capture_output=True, text=True)
        return run.stdout if run.returncode == 0 else ""

    def commit(self, subject, at):
        self.git("commit", "-q", "--allow-empty", "-m", subject, at=at)
        return self.git("rev-parse", "HEAD").strip()


class TheCommits(Repository):
    def subjects(self, **kw):
        with mock.patch.object(dg, "_subject_without_stamp", lambda s: s):
            d = build(sources.Snapshot((), 0, 0, 0, True), None, **kw)
        return [subject for _, subject in d.landed]

    def test_a_day_starts_at_midnight_whatever_the_hour_of_the_run(self):
        self.commit("day before", "2026-12-20T23:59:59Z")
        expected = self.git("rev-parse", "HEAD").strip()
        self.commit("at midnight", "2026-12-21T00:00:00Z")
        self.commit("first minute", "2026-12-21T00:00:30Z")
        # Git fills a missing time from the clock, which only a run at midnight would hide.
        self.expect("the last commit before the day", expected, resolve("2026-12-21", "main"))

    def test_a_tag_or_sha_starts_at_its_commits_time(self):
        sha = self.commit("read", BEFORE)
        self.git("tag", "v1")
        self.expect("both", (BEFORE, BEFORE), (window_start(sha), window_start("v1")))

    def test_no_commit_before_the_start_is_none(self):
        self.commit("after", AFTER)
        self.expect("none", "", resolve(STOP, "main"))

    def test_what_since_understands(self):
        sha = self.commit("read", BEFORE)
        for given, means in ((STOP, STOP), ("2026-12-21T12:12Z", STOP), ("2026-12-21 12:12", STOP),
                             ("2026-12-21T13:12:00+01:00", STOP), ("2026-12-21", "2026-12-21"), (sha, sha),
                             ("2026-13-45", ""), ("2026-12-21T99:00Z", ""), ("yesterday", ""), (SHA, "")):
            self.expect(given, means, understood(given))

    def test_a_time_with_no_zone_is_utc_wherever_it_runs(self):
        self.addCleanup(time.tzset)
        with mock.patch.dict(os.environ, {"TZ": "Asia/Tokyo"}):
            time.tzset()
            self.expect("UTC", STOP, understood("2026-12-21T12:12"))

    def test_a_moment_starts_after_the_last_commit_before_it(self):
        expected = self.commit("before", BEFORE)
        self.commit("at", AT)
        self.expect("the one before", expected, resolve(STOP, "main"))

    def test_a_commit_reaching_main_late_with_an_early_date_is_in_the_next_digest(self):
        self.commit("old", "2026-12-18T00:00:00Z")
        stopped = self.commit("read", "2026-12-21T11:00:00Z")
        self.commit("late, dated early", "2026-12-21T11:30:00Z")
        self.commit("after", AFTER)
        end = self.git("rev-parse", "HEAD").strip()
        got = self.subjects(since=STOP, base=stopped, stops=ReadTo("2026-12-28T10:00:00Z", "o/own", end))
        self.expect("both", ["after", "late, dated early"], got)

    def test_a_commit_made_while_the_digest_reads_waits_for_the_next(self):
        base = self.commit("old", "2026-12-18T00:00:00Z")
        stop = self.commit("read", BEFORE)
        self.commit("after", AFTER)
        self.expect("only what it read to", ["read"],
                    self.subjects(since="2026-12-18", base=base, stops=ReadTo(STOP, "o/own", stop)))


class TheReadToLine(Cases):
    def test_a_rendered_report_says_where_it_stopped_and_is_read_back(self):
        stops = ReadTo(STOP, "o/own", SHA)
        with mock.patch.object(dg.repo, "_git", return_value=""):
            text = render(build(sources.Snapshot((), 0, 0, 0, True), None, since="2026-12-18", stops=stops))
        self.expect("the days in the heading", "# Weekly digest companion file, 2026-12-18 to 2026-12-21", text.splitlines()[0])
        self.expect("read back", stops, read_to(text))

    def test_a_line_whose_time_is_in_another_form_does_not_count(self):
        self.expect("none", None, read_to(ReadTo("2026-12-21T12:12Z", "o/own", SHA).line()))

    def test_only_a_line_in_the_opening_counts(self):
        self.expect("none", None, read_to("# A report\n\n## Notes\n\n" + ReadTo(STOP, "o/own", SHA).line()))

    def test_the_report_before_is_the_last_written_one_and_never_this_weeks(self):
        with tempfile.TemporaryDirectory() as tmp:
            top = Path(tmp)
            for code, text in (("D_2026_W51", "x"), ("D_2026_W52", "x"), ("D_2026_W53", draft("D", "2026-12-21")),
                               ("D_2027_W01", "x"), ("AN_OLD_2026_W39", "x"),
                               ("D_2026_W52_PAGE", "x"), ("D_2026_W51_PAGE", "x")):
                (top / f"{code}.md").write_text(text)
            self.assertIn(DRAFT, (top / "D_2026_W53.md").read_text())
            self.expect("past a draft and this week's", "D_2026_W52", report_before(top, "D_2027_W01").stem)
            self.expect("regenerating starts where it first did", "D_2026_W51", report_before(top, "D_2026_W52").stem)
            self.expect("none, another family's aside", None, report_before(top, "D_2026_W51"))


class WhereItStarts(Repository):
    NOW = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)
    WEEK_AGO = "2026-12-21T10:00:00Z"

    def starts(self, report):
        last = Path(self.top) / "last.md"
        last.write_text(report)
        return load().starts(last, "o/own", self.NOW)

    def report(self, repository):
        return f"# Weekly digest\n\n{ReadTo(STOP, repository, SHA).line()}\n\n## Notes\n"

    def test_where_the_last_report_stopped(self):
        self.expect("its moment and its commit", (STOP, SHA), self.starts(self.report("o/own")))

    def test_another_applications_commit_is_not_used(self):
        self.expect("the moment alone", (STOP, ""), self.starts(self.report("o/other")))

    def test_a_report_that_does_not_say_is_refused_with_the_line_to_add(self):
        with self.assertRaises(sources.Unavailable) as raised:
            self.starts("# Weekly digest\n\n## Notes\n")
        self.assertIn("last.md does not say where it stopped reading", str(raised.exception))
        self.assertIn("Read to YYYY-MM-DDTHH:MM:SSZ, with o/own at `<sha>`.", str(raised.exception))

    def test_no_report_starts_seven_days_ago_and_says_nothing(self):
        self.expect("a first digest", (self.WEEK_AGO, ""), load().starts(None, "o/own", self.NOW))


class WhichCommitsAreRead(Repository):
    def main_is(self, sha):
        self.git("update-ref", "refs/remotes/origin/main", sha)

    def refused(self, since, read=""):
        with self.assertRaises(sources.Unavailable) as raised:
            load().commits(since, read)
        return str(raised.exception)

    def test_from_the_one_last_read_to_the_last_of_main(self):
        read = self.commit("read", BEFORE)
        landed = self.commit("landed", AFTER)
        self.main_is(landed)
        self.commit("a branch's, not landed", AFTER)
        self.expect("the branch's waits", (read, landed), load().commits(STOP, read))
        self.expect("a short sha will do", (read, landed), load().commits(STOP, read[:7]))

    def test_a_branch_cut_before_the_last_report_does_not_matter(self):
        self.commit("old", BEFORE)
        self.git("branch", "work")
        read, landed = self.commit("read", BEFORE), self.commit("landed", AFTER)
        self.main_is(landed)
        self.git("checkout", "-q", "work")
        self.expect("main is what is read", (read, landed), load().commits(STOP, read))

    def test_from_the_start_where_no_report_names_one(self):
        before, after = self.commit("before", BEFORE), self.commit("after", AFTER)
        self.main_is(after)
        self.expect("the last before it", (before, after), load().commits(STOP, ""))

    def test_a_checkout_behind_the_last_report_is_refused(self):
        old, read = self.commit("old", BEFORE), self.commit("read", AFTER)
        self.main_is(old)
        self.assertIn(f"read to {read}", self.refused(STOP, read))

    def test_a_shallow_checkout_is_refused(self):
        self.main_is(self.commit("all it holds", AFTER))
        self.assertIn("--unshallow", self.refused(STOP, SHA))
        self.assertIn("does not hold main's commits from before", self.refused(STOP))

    def test_a_tag_a_shallow_checkout_holds_apart_from_main_is_refused(self):
        self.commit("tagged", BEFORE)
        self.git("tag", "v1")
        self.git("checkout", "-q", "--orphan", "cut")
        self.main_is(self.commit("all it holds of main", AFTER))
        self.assertIn("--unshallow", self.refused("v1"))

    def test_a_checkout_without_main_is_refused(self):
        self.commit("alone", AFTER)
        self.assertIn("origin/main", self.refused(STOP))


if __name__ == "__main__":
    unittest.main()
