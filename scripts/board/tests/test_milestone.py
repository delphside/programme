"""What the commits say about the packages they name, and how a plan's findings read.

**The comparison itself is tested through the gate** (`test_release_gate.py`), which is how it
is used. Here is what counts as a mention, against a real history, because the answer is git's:
a wrong answer there does not look wrong, it looks like a package nobody delivered."""

import os
import subprocess
import tempfile
import unittest

from board import milestone, repo
from board.model import RawIssue, classify

from .cases import Cases


def package(n, plan="plan-3"):
    return classify(RawIssue(n, f"issue {n}", "OPEN", "", "Project", {"Route": "Production Release"},
                             (), None, plan, frozenset()))


class HowAPlanReads(Cases):

    def shown(self, delivered, shipped, holds):
        said = milestone.Said(frozenset(delivered), frozenset(shipped))
        board = {i.number: i for i in holds} | {9: package(9, None)}
        return milestone.render("plan-3", holds, said, milestone.compare("plan-3", holds, said, board), colour=False)

    def test_a_package_not_landed_yet_is_no_alarm(self):
        """a plan may disagree until its release is made"""
        text = self.shown({1}, {1}, [package(1), package(2)])
        self.expect("one delivered, one not yet, nothing flagged", (True, True, False),
                    ("ok #1" in text, "-- #2" in text and "not delivered yet" in text, "!!" in text))

    def test_what_only_a_person_can_put_right_is_flagged(self):
        text = self.shown({9}, {9, 2}, [package(2)])
        self.expect("delivered and not planned, and a part that ships", (True, True),
                    ("!! #9 is delivered" in text, "!! #2 is planned and part of it ships" in text))

    def test_an_empty_plan_says_so(self):
        self.expect("said", True, "nothing is planned in it" in self.shown((), (), []))


class WhatCountsAsAMention(Cases):
    """Against a real history, because the answer is git's.

    On 2026-09-21 the model matched case-insensitively and skipped merge commits, so two prose
    sentences counted as trailers and #362's only trailer, on a merge into a release branch,
    counted for nothing.
    """

    @classmethod
    def setUpClass(cls):
        cls._dir = tempfile.TemporaryDirectory()
        cls._was = os.getcwd()
        os.chdir(cls._dir.name)

        def git(*args):
            subprocess.run(["git", *args], check=True, capture_output=True)

        def commit(message):
            git("commit", "-q", "--allow-empty", "-m", "app 0.0.1 api 1.0: " + message)

        git("init", "-q", "-b", "main", ".")
        git("config", "user.email", "t@example.com")
        git("config", "user.name", "test")
        commit("one\n\nRefs #17")
        commit("two\n\nRefs #170\nDelivers #171\nDelivers #172")
        commit("three\n\nCloses #17")
        commit("prose only\n\nThis mentions #17 and says it now refs #17 in a sentence, which is not a\n"
               "trailer. It also says that closes #17, still in prose, as is\n"
               "Delivers #18 in a sentence.\n\nRefs #99")
        git("checkout", "-q", "-b", "merged")
        commit("on a branch that lands\n\nRefs #501")
        git("checkout", "-q", "main")
        git("merge", "-q", "--no-ff", "merged", "-m", "app 0.0.1 api 1.0: merge the branch\n\nDelivers #362")
        git("checkout", "-q", "-b", "unmerged")
        commit("work in progress\n\nRefs #500")
        git("checkout", "-q", "main")
        commit("to be undone\n\nRefs #700")
        undone = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True,
                                text=True).stdout.strip()
        commit(f"Revert the undone one\n\nThis reverts commit {undone}.")
        cls.said = milestone.said_by(repo.effective_messages("HEAD"), lambda sha: True)

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls._was)
        cls._dir.cleanup()

    def test_trailers(self):
        # Two trailers name #17 and two prose sentences do. Only the trailers count: matching any `#N`
        # refused the 0.7.2 release, when b231721 named #224 and #241 as examples in its prose.
        # A line that begins as a `Delivers #N` line does and says more (#18) names its issue, so that what
        # ships for it is found, and delivers nothing.
        self.expect("every trailer, no prose, and no number that begins another", {17, 18, 170, 171, 172, 99, 362, 501},
                    set(self.said.shipped))
        self.expect("delivered is the Delivers lines, several to a commit, a merge's too", {171, 172, 362}, set(self.said.delivered))

    def test_what_is_reachable(self):
        self.expect("a merged branch's own commit counts", True, 501 in self.said.shipped)
        self.expect("a branch not merged here does not", False, 500 in self.said.shipped)

    def test_a_reverted_trailer_counts_for_nothing(self):
        self.expect("a trailer on a commit that was reverted is not evidence", False, 700 in self.said.named)

    def test_a_commit_that_ships_nothing_still_delivers(self):
        said = milestone.said_by(repo.effective_messages("HEAD"), lambda sha: False)
        self.expect("delivered, not shipped", ({171, 172, 362}, set()), (set(said.delivered), set(said.shipped)))


if __name__ == "__main__":
    unittest.main()
