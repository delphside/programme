"""What counts as an answer under a heading (delphside/programme#103)."""

import unittest

from board.model import RawIssue, classify
from board.obligations import (
    OBLIGATIONS, Answer, assess, headings_answered, is_answer, raised_from_start,
    section_has_text)
from board.tests import profiles

TABLE = "| Check | Result |\n| --- | --- |"


class WhatIsAnAnswer(unittest.TestCase):
    def test_header_and_separator_only_is_not_an_answer(self):
        self.assertFalse(is_answer(TABLE))

    def test_aligned_separator_only_is_not_an_answer(self):
        self.assertFalse(is_answer("| A | B |\n|:---|---:|"))

    def test_a_data_row_makes_it_an_answer(self):
        self.assertTrue(is_answer(TABLE + "\n| lint | passes |"))

    def test_prose_is_an_answer(self):
        self.assertTrue(is_answer("See the design document."))

    def test_placeholders_and_empty_are_not(self):
        for body in ("", "  \n", "none", "None", "n/a", "TBD", "tbc", "- none"):
            with self.subTest(body=body):
                self.assertFalse(is_answer(body))

    def test_prose_before_a_table_still_counts(self):
        self.assertTrue(is_answer("Below.\n\n" + TABLE))

    def test_a_dashed_data_row_is_data(self):
        self.assertTrue(is_answer(TABLE + "\n| lint | passes |\n| - | - |"))


def _project(body):
    return classify(RawIssue(1, "t", "OPEN", body, "Project", {}, (), None, None,
                             frozenset()))


class TheObligationsUseIt(unittest.TestCase):
    def test_a_skeleton_table_does_not_answer_a_heading(self):
        check = headings_answered("Deliveries")
        self.assertFalse(check(_project("## Deliveries\n\n" + TABLE)))
        self.assertTrue(check(_project("## Deliveries\n\n" + TABLE + "\n| 1 | it |")))

    def test_a_skeleton_table_is_no_text(self):
        check = section_has_text("Dependencies and related work")
        self.assertFalse(check(_project("## Dependencies and related work\n\n" + TABLE)))


def _issue(body, kind="Requirement", created="2026-12-06T09:00:00Z"):
    return classify(RawIssue(1, "t", "OPEN", body, kind, {}, (), None, None,
                             frozenset(), created_at=created))


def _answer(issue):
    found = [f for f in assess(issue) if f.obligation.id == "raised-from"]
    return found[0].answer if found else None


class EveryNewIssueSaysWhereItCameFrom(unittest.TestCase):
    """docs/1.2 §2.17: a `Raised from:` line, from the programme file's date."""

    def setUp(self):
        profiles.use_fakes()

    def test_the_start_date_is_the_programme_files(self):
        self.assertEqual("2026-12-05", raised_from_start())

    def test_a_line_present_is_met(self):
        for kind in ("Requirement", "Project", "Decision"):
            with self.subTest(kind=kind):
                self.assertIs(Answer.MET,
                              _answer(_issue("Raised from: owner\n\ntext", kind)))

    def test_a_line_moved_below_a_comment_and_indented_is_met(self):
        body = "<!-- attribution -->\n\n  Raised from: #12 *a title*\n"
        self.assertIs(Answer.MET, _answer(_issue(body)))

    def test_a_line_missing_from_a_new_issue_is_missing(self):
        self.assertIs(Answer.MISSING, _answer(_issue("Just text")))

    def test_the_first_day_of_the_rule_is_owed(self):
        self.assertIs(Answer.MISSING,
                      _answer(_issue("Just text", created="2026-12-05T00:00:00Z")))

    def test_a_line_missing_from_an_older_issue_is_met(self):
        self.assertIs(Answer.MET,
                      _answer(_issue("Just text", created="2026-12-04T23:59:59Z")))

    def test_an_empty_line_is_missing(self):
        for body in ("Raised from:", "Raised from:   \nmore", "Raised from:\n#12"):
            with self.subTest(body=body):
                self.assertIs(Answer.MISSING, _answer(_issue(body)))

    def test_a_pull_request_is_never_asked(self):
        self.assertIsNone(_answer(_issue("Just text", "PullRequest")))

    def test_the_message_names_the_date_from_the_setting(self):
        why = next(o for o in OBLIGATIONS if o.id == "raised-from").why_text
        self.assertIn(raised_from_start(), why)


if __name__ == "__main__":
    unittest.main()
