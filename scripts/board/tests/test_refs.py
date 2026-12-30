"""Which issue a commit, a pull request or a branch names.

The rule has one owner, `board/refs.py`; until 2026-09-26 it had six copies
that disagreed (#421). The cases are the rule's own, from
`issue-mentions.sh`'s measured decision: the capitalised trailer counts, and
prose does not. The second half runs `board-refs.py` against a real history,
because that command is what the hooks and deploy.sh ask.
"""

import subprocess
import tempfile
import unittest
from pathlib import Path

from board import refs

from .cli import run
from .gitrepo import History


class AMessage(unittest.TestCase):
    def test_refs_and_closes_both_name(self):
        self.assertEqual({12, 34}, refs.named("fix it\n\nRefs #12\nCloses #34"))

    def test_delivers_names_and_only_it_delivers(self):
        text = "land it\n\nDelivers #12\nDelivers #13\nRefs #14\nCloses #15\nThis Delivers #16 in prose\nDelivers #17 mostly"
        self.assertEqual({12, 13, 14, 15}, refs.named(text))
        self.assertEqual({12, 13}, refs.delivers(text))
        self.assertEqual({12}, refs.delivers("saved by the browser\r\n\r\nDelivers #12\r\n"))

    def test_a_line_meant_as_delivers_and_not_read_is_found(self):
        wrong = ["Delivers #1, #2", 'Delivers #3 "a title"', "Delivers #4.", "delivers #5", "Delivers: #6", "  Delivers #7"]
        self.assertEqual([w.strip() for w in wrong], refs.misread("\n".join(wrong)))
        self.assertEqual({9, 10, 11}, refs.misnamed("Delivers #9, #10\ndelivers: #11, as #7 asked\nDelivers #12"))
        self.assertEqual([], refs.misread("Delivers #1\nthe commit that Delivers #2, in prose\nDelivers the core"))

    def test_only_closes_closes(self):
        self.assertEqual({34}, refs.closes("Refs #12\nCloses #34"))

    def test_prose_in_lower_case_is_not_a_trailer(self):
        self.assertEqual(set(), refs.named("this closes #103 eventually, refs #9"))

    def test_githubs_other_keywords_are_not_ours(self):
        self.assertEqual(set(), refs.named("Fixes #5\nResolves #6"))

    def test_a_colon_is_not_our_form(self):
        self.assertEqual(set(), refs.named("Refs: #7"))

    def test_a_longer_number_is_not_a_shorter_one(self):
        self.assertEqual({1234}, refs.named("Refs #1234"))


class AnActivity(unittest.TestCase):
    """BAU work names its docs/1.4 activity in place of an issue (CLAUDE.md)."""

    def test_the_line_names_it(self):
        self.assertEqual("document-review", refs.activity("Activity: document-review\n\n## x"))

    def test_among_other_trailers(self):
        self.assertEqual("weekly-digest", refs.activity("x\n\nActivity: weekly-digest\nInitiative: i-1"))

    def test_a_full_stop_after_it_is_allowed(self):
        # TLE #565 wrote it at the end of a paragraph's line.
        self.assertEqual("reference-review", refs.activity("x\n\nActivity: reference-review.\n"))

    def test_a_body_saved_by_the_browser_with_crlf(self):
        # GitHub's web form saves a body with CRLF line endings.
        self.assertEqual("document-review", refs.activity("Activity: document-review\r\n\r\n## x"))

    def test_in_prose_it_is_not_one(self):
        self.assertIsNone(refs.activity("the Activity: document-review line"))

    def test_nor_without_an_id(self):
        self.assertIsNone(refs.activity("Activity:\n"))
        self.assertIsNone(refs.activity("Activity: Document Review"))


class APullRequest(unittest.TestCase):
    def test_the_titles_leading_number(self):
        self.assertEqual({414}, refs.pull_request_names("#414 Scheduler core", ""))

    def test_and_the_bodys_trailers(self):
        self.assertEqual({414, 400}, refs.pull_request_names("#414 Scheduler core", "Refs #400."))

    def test_a_number_later_in_the_title_is_not_the_lead(self):
        self.assertEqual(set(), refs.pull_request_names("fix for #12", ""))


class AnOpenPull(unittest.TestCase):
    def test_every_form_counts(self):
        self.assertEqual({1, 2, 3, 4}, refs.pull_names("#1 title", "Refs #2\nCloses #3", "4-work"))

    def test_the_branch_name_alone_counts(self):
        self.assertEqual({415}, refs.pull_names("fix it", "", "415-admin-cli"))
        self.assertEqual({415}, refs.pull_names("fix it", "", "issue-415-admin-cli"))

    def test_no_branch_and_a_branch_naming_none(self):
        self.assertEqual(set(), refs.pull_names("fix it", "", None))
        self.assertEqual(set(), refs.pull_names("fix it", "", "main"))


class ABranch(unittest.TestCase):
    def test_n_name(self):
        self.assertEqual(415, refs.branch_issue("415-admin-cli"))

    def test_the_older_issue_n_name(self):
        self.assertEqual(214, refs.branch_issue("issue-214-build-once"))

    def test_a_remote_tracking_name(self):
        self.assertEqual(415, refs.branch_issue("origin/415-admin-cli"))

    def test_an_unnumbered_branch(self):
        self.assertIsNone(refs.branch_issue("tidy-up"))

    def test_main(self):
        self.assertIsNone(refs.branch_issue("main"))


class TheCommandAgainstARealHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._dir = tempfile.TemporaryDirectory()
        repo = cls.repo = Path(cls._dir.name)

        def git(*args):
            subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@e", "-c", "user.name=t", *args],
                           check=True, capture_output=True)

        git("init", "-q", "-b", "main")
        for message in ("base", "one\n\nRefs #7", "two, which closes #7 in passing\n\nCloses #8"):
            git("commit", "-q", "--allow-empty", "-m", message)
        git("tag", "mid")
        git("commit", "-q", "--allow-empty", "-m", "three\n\nRefs #7\nRefs #9")
        git("checkout", "-q", "-b", "side", "mid")
        git("commit", "-q", "--allow-empty", "-m", "side work")
        git("checkout", "-q", "main")
        git("merge", "-q", "--no-ff", "side", "-m", "merge side\n\nRefs #11")

    @classmethod
    def tearDownClass(cls):
        cls._dir.cleanup()

    def refs(self, *args, stdin=""):
        return run("board/board-refs.py", "-C", str(self.repo), *args, stdin=stdin)

    def test_count_commits_naming_7_not_the_prose_in_8s_commit(self):
        self.assertEqual("2", self.refs("count", "main", "7").stdout.strip())

    def test_count_a_merges_trailer_counts(self):
        self.assertEqual("1", self.refs("count", "main", "11").stdout.strip())

    def test_count_over_a_range(self):
        self.assertEqual("1", self.refs("count", "mid..main", "7").stdout.strip())

    def test_numbers_every_issue_named_ascending(self):
        self.assertEqual(["7", "8", "9", "11"], self.refs("numbers", "main").stdout.split())

    def test_commits_the_right_ones(self):
        self.assertEqual(2, len(self.refs("commits", "main", "7").stdout.splitlines()))

    def test_an_unknown_revision_names_nothing_and_exits_0(self):
        result = self.refs("count", "no-such-ref", "7")
        self.assertEqual((0, "0"), (result.returncode, result.stdout.strip()))

    def test_named_from_a_message_on_stdin(self):
        self.assertEqual(["3", "4"], run("board/board-refs.py", "named", stdin="x\n\nRefs #4\nCloses #3\nfixes #5\n").stdout.split())

    def test_branch(self):
        self.assertEqual("415", run("board/board-refs.py", "branch", "415-x").stdout.strip())

    def test_an_unnumbered_branch_prints_nothing(self):
        self.assertEqual("", run("board/board-refs.py", "branch", "tidy-up").stdout.strip())

    def test_an_unknown_command_is_refused(self):
        self.assertEqual(2, run("board/board-refs.py", "frobnicate").returncode)


class TheLanding(unittest.TestCase):
    """What a branch ships and does not deliver, and the reverse, before it lands."""

    def test_each_finding_has_a_line_and_the_exit_is_0(self):
        with History() as h:
            base = h.commit("base")
            for work, message, says in (
                    (h.ship, "part\n\nRefs #7", ["#7 ships and no commit delivers it"]),
                    (h.commit, "a document\n\nDelivers #8", ["#7 ships", "#8 is delivered and ships nothing"]),
                    (h.commit, "land\n\nDelivers #7", ["#8 is delivered"]),
                    (h.ship, "and ship\n\nDelivers #8", ["ok landing"])):
                work(message)
                result = run("board/board-refs.py", "-C", str(h.path), "landing", base, "main")
                lines = result.stdout.splitlines()
                self.assertEqual((0, len(says)), (result.returncode, len(lines)), lines)
                for line, start in zip(lines, says):
                    self.assertTrue(line.startswith(start), line)
            h.ship("half\n\nDelivers #9, #10")
            self.assertIn("is not read", run("board/board-refs.py", "-C", str(h.path), "landing", "main~1", "main").stdout)
            unknown = run("board/board-refs.py", "-C", str(h.path), "landing", "nosuch", "main")
            self.assertEqual((1, False), (unknown.returncode, "Traceback" in unknown.stderr))


if __name__ == "__main__":
    unittest.main()
