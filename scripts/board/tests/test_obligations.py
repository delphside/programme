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


def _issue(body, kind="Requirement", created="2030-01-02T09:00:00Z"):
    return classify(RawIssue(1, "t", "OPEN", body, kind, {}, (), None, None,
                             frozenset(), created_at=created))


def _answer(issue):
    found = [f for f in assess(issue) if f.obligation.id == "raised-from"]
    return found[0].answer if found else None


class EveryNewIssueSaysWhereItCameFrom(unittest.TestCase):
    """docs/1.2 §2.17: a source, from the programme file's date. The fake
    programme file's date is not the real one, so a date written into the code
    fails these."""

    def setUp(self):
        profiles.use_fakes()

    def met(self, body, kind="Requirement", **kw):
        self.assertIs(Answer.MET, _answer(_issue(body, kind, **kw)), body)

    def missing(self, body, kind="Requirement", **kw):
        self.assertIs(Answer.MISSING, _answer(_issue(body, kind, **kw)), body)

    def test_the_start_date_is_the_programme_files(self):
        self.assertEqual("2030-01-01", raised_from_start())

    def test_a_line_present_is_met(self):
        for kind in ("Requirement", "Project", "Decision"):
            with self.subTest(kind=kind):
                self.met("Raised from: owner\n\ntext", kind)

    def test_a_parent_and_a_work_package_are_asked(self):
        from board.model import RawSubIssue
        parent = RawIssue(1, "t", "OPEN", "x", "Project", {},
                          (RawSubIssue(2, "Project"),), None, None, frozenset(),
                          created_at="2030-01-02T00:00:00Z")
        package = RawIssue(2, "t", "OPEN", "x", "Project", {}, (), 1, None,
                           frozenset(), created_at="2030-01-02T00:00:00Z")
        for raw in (parent, package):
            with self.subTest(kind=type(classify(raw)).__name__):
                self.assertIs(Answer.MISSING, _answer(classify(raw)))

    def test_a_line_moved_below_a_comment_and_indented_is_met(self):
        self.met("<!-- attribution -->\n\n  Raised from: #12 *a title*\n")

    def test_a_heading_form_answer_is_met(self):
        self.met("### Raised from\n\nowner\n\n### Other\n\nx")

    def test_a_heading_form_answer_naming_an_issue_is_met(self):
        self.met("### Raised from\n\n#12 *a title*\n\n### Other\n\nx")
        self.met("### Raised from\n\n#12")

    def test_an_empty_heading_and_no_response_are_missing(self):
        self.missing("### Raised from\n\n### Other\n\nx")
        self.missing("### Raised from\n\n_No response_\n\n### Other\n\nx")
        self.missing("Raised from: _No response_")

    def test_a_placeholder_is_missing(self):
        for body in ("Raised from: <source>", "Raised from: *the source*",
                     "### Raised from\n\n<source>", "### Raised from\n\n*the source*"):
            with self.subTest(body=body):
                self.missing(body)

    def test_a_source_with_an_italic_title_is_met(self):
        self.met("Raised from: #12 *a title*")

    def test_a_line_missing_from_a_new_issue_is_missing(self):
        self.missing("Just text")

    def test_the_start_date_itself_is_owed(self):
        self.missing("Just text", created="2030-01-01T00:00:00Z")

    def test_a_line_missing_from_an_older_issue_is_met(self):
        self.met("Just text", created="2029-12-31T23:59:59Z")

    def test_an_unknown_creation_time_is_met(self):
        self.met("Just text", created=None)

    def test_an_empty_line_is_missing(self):
        for body in ("Raised from:", "Raised from:   \nmore", "Raised from:\n#12"):
            with self.subTest(body=body):
                self.missing(body)

    def test_a_pull_request_and_a_ticket_are_never_asked(self):
        self.assertIsNone(_answer(_issue("Just text", "PullRequest")))
        self.assertIsNone(_answer(_issue("Just text", "Ticket")))

    def test_the_message_names_the_date_from_the_setting(self):
        why = next(o for o in OBLIGATIONS if o.id == "raised-from").why_text
        self.assertIn("2030-01-01", why)


if __name__ == "__main__":
    unittest.main()
