"""The weekly digest, the `weekly-digest` activity in docs/3.8.

From the programme's docs/1.7's brake, not from the code. The cases that matter are the ones
where a bug would flatter the report or repeat a settled question:

  the measure     programme overhead raised per week (types `tooling` and
                  `documentation`, not the type called `non-functional`),
                  beside the week before; every other type counted with its
                  reading; and what is waiting on the owner. Owner, 2026-09-21
                  and 2026-09-27.
  the share       an observation, not the target: no threshold verdict, no
                  date, and no request to confirm what the owner has already
                  answered. Until 2026-09-27 the digest still asked.
  the window      an issue raised and closed inside the week was still raised;
                  closed means closed in the window, not merely touched
  judgement       "anything I decided that you might have decided differently"
                  cannot be derived; an empty section must say it was not
                  written, never that there was nothing

No network: canned counts and issues, a temporary git repository, and
docs/1.1's example of the review record."""

import collections
import re
import unittest

from pathlib import Path

from board.digest import (CONCLUDE, RoundCount, documents, note_records, review_rounds, unparsed, unrecorded, unlessoned_projects, lessons_in_notes, DRAFT, Digest, with_conclusions, Window, draft, in_window, issue_lessons,
                          notes_for_write, notes_of, register_rows, render, section, MEASURED_AT, REVIEWERS, readable, record_problems,
                          unread_round_lines)
from board.model import RawIssue
from board.sources import MergedPullRequest

from .cases import Cases


def digest(tooling=48, total=100, **kw):
    d = Digest(since="2026-09-21", until="2026-09-27", tooling=tooling, total=total, **kw)
    d.by_type = collections.Counter({"tooling": tooling, "other": total - tooling})
    return d


def issue(n, kind_of_change, created, closed=None, body="", issue_type="Requirement"):
    return RawIssue(n, f"issue {n}", "CLOSED" if closed else "OPEN", body, issue_type,
                    {"Type of change": kind_of_change} if kind_of_change else {}, (), None, None,
                    frozenset(), created_at=created, closed_at=closed)


class TheBrake(Cases):
    def test_overhead_raised_and_closed_is_counted_beside_the_week_before(self):
        w = Window(overhead=[(401, "a tooling fix")],
                   closed_by_type=collections.Counter({"tooling": 2, "bug": 9}),
                   raised_before=collections.Counter({"tooling": 2, "documentation": 1, "bug": 5}),
                   closed_before=collections.Counter({"documentation": 4}))
        text = render(digest(window=w))
        self.expect("raised and closed this week, overhead only", True,
                    "**1** programme overhead issues raised (`tooling` or `documentation`) and **2** closed" in text)
        self.expect("beside the week before", True, "against **3** raised and **4** closed in the seven days before" in text)
        self.expect("and each is named", True, "#401 a tooling fix" in text)

    def test_every_type_is_counted_raised_closed_and_open_with_its_reading(self):
        w = Window(raised_by_type=collections.Counter({"functional": 4, "bug": 1}),
                   closed_by_type=collections.Counter({"bug": 2}),
                   raised_before=collections.Counter({"bug": 3}),
                   closed_before=collections.Counter({"functional": 1}))
        d = digest(window=w)
        d.by_type = collections.Counter({"functional": 10, "bug": 2})
        text = render(d)
        # Owner, 2026-09-27: this week raised, closed, open; then last week the same.
        self.expect("grouped by week", True,
                    "| type of change | this week: raised | closed | open | last week: raised | closed | open | use of Pat's time |" in text)
        self.expect("functional", True, "| `functional` | 4 | 0 | 10 | 0 | 1 | 0 | constructive |" in text)
        self.expect("bugs", True, "| `bug` | 1 | 2 | 2 | 3 | 0 | 0 | poor quality overhead" in text)
        # A quiet type still gets its row, so a week with no bugs is visible.
        self.expect("a type with nothing is still shown", True, "| `documentation` | 0 | 0 | 0 | 0 | 0 | 0 |" in text)
        # Owner, 2026-09-27: cosmetic is counted separately and credited as functional.
        self.expect("cosmetic reads as functional", True,
                    "| `cosmetic` | 0 | 0 | 0 | 0 | 0 | 0 | constructive |" in text)
        odd = render(digest(window=Window(raised_by_type=collections.Counter({"spike": 1}))))
        self.expect("a type the programme's docs/1.7 does not name is shown, not dropped", True,
                    "| `spike` | 1 | 0 | 0 | 0 | 0 | 0 | not in the programme's docs/1.7 |" in odd)

    def test_what_is_waiting_on_the_owner_is_listed_or_said_to_be_nothing(self):
        self.expect("nothing waiting says nothing", True,
                    "**Nothing** GitHub reports as waiting on you" in render(digest()))
        one = render(digest(waiting=[(407, "Programme BAU", "tick R3")]))
        self.expect("one thing is singular", True, "**1** thing GitHub reports" in one)
        self.expect("and says what is asked", True, "#407 Programme BAU: tick R3" in one)

    def test_the_share_is_an_observation_not_a_verdict(self):
        text = render(digest(48, 100))
        self.expect("it is shown", True, "**48%**" in text)
        self.expect("from where it started", True, f"{MEASURED_AT}%" in text)
        self.expect("as an observation", True, "as an observation" in text)
        self.expect("with no date for a horizon", False, "2026-10-17" in text)
        # The owner answered on 2026-09-21; asking again is the defect this replaced.
        self.expect("and no request to confirm", False, "confirm" in text)

    def test_the_share_is_arithmetic(self):
        self.expect("it rounds down, never up", 48, digest(48, 100).share)
        self.expect("no issues at all does not divide by zero", 0, digest(0, 0).share)


class TheWindow(Cases):
    START = "2026-09-21"

    def test_raised_counts_open_and_closed_alike(self):
        w = in_window([issue(1, "tooling", "2026-09-22T10:00:00Z")],
                      [issue(2, "documentation", "2026-09-23T10:00:00Z", closed="2026-09-24T10:00:00Z")],
                      self.START)
        self.expect("both are raised", [1, 2], [n for n, _ in w.raised])
        self.expect("both are overhead", [1, 2], [n for n, _ in w.overhead])
        self.expect("and the one closed in the week is closed", [2], [n for n, _ in w.closed])
        self.expect("counted by its type", {"documentation": 1}, dict(w.closed_by_type))

    def test_overhead_means_tooling_and_documentation_not_the_type_called_non_functional(self):
        w = in_window([issue(1, "functional", "2026-09-22T10:00:00Z"),
                                                issue(2, "non-functional", "2026-09-22T10:00:00Z"),
                                                issue(3, None, "2026-09-22T10:00:00Z"),
                                                issue(4, "documentation", "2026-09-22T10:00:00Z")], [], self.START)
        # the programme's docs/1.7, owner 2026-09-27: the overhead is tooling and documentation.
        self.expect("only those two types", [4], [n for n, _ in w.overhead])
        self.expect("every type is still counted", {"functional": 1, "non-functional": 1, "unset": 1, "documentation": 1},
                    dict(w.raised_by_type))

    def test_a_decision_is_counted_as_a_decision_not_as_unset(self):
        w = in_window([issue(1, None, "2026-09-22T10:00:00Z", issue_type="Decision"),
                       issue(2, None, "2026-09-22T10:00:00Z")],
                      [issue(3, None, "2026-09-20T10:00:00Z", closed="2026-09-23T10:00:00Z",
                             issue_type="Decision")], self.START)
        # the programme's docs/1.2 §2.6: a Decision carries no Type of change.
        self.expect("raised", {"decision": 1, "unset": 1}, dict(w.raised_by_type))
        self.expect("closed", {"decision": 1}, dict(w.closed_by_type))

    def test_the_week_before_is_the_seven_days_before_the_window(self):
        w = in_window([issue(1, "tooling", "2026-09-14T00:00:00Z"),
                       issue(2, "bug", "2026-09-20T23:59:00Z"),
                       issue(3, "tooling", "2026-09-13T23:59:00Z")],
                      [issue(4, "bug", "2026-08-01T00:00:00Z", closed="2026-09-15T00:00:00Z"),
                       issue(5, "bug", "2026-08-01T00:00:00Z", closed="2026-09-13T00:00:00Z")], self.START)
        self.expect("raised on the 14th and the 20th, not the 13th", {"tooling": 1, "bug": 1}, dict(w.raised_before))
        self.expect("closed on the 15th, not the 13th", {"bug": 1}, dict(w.closed_before))

    def test_open_last_week_reconciles_with_open_now(self):
        # Open at the end of last week, plus raised, less closed, is open now:
        # the check that both open counts mean what they say.
        open_now = [issue(1, "bug", "2026-09-01T00:00:00Z"), issue(2, "bug", "2026-09-22T00:00:00Z")]
        closed = [issue(3, "bug", "2026-09-02T00:00:00Z", closed="2026-09-23T00:00:00Z"),
                  issue(4, "bug", "2026-09-02T00:00:00Z", closed="2026-09-10T00:00:00Z"),
                  issue(5, "bug", "2026-09-22T00:00:00Z", closed="2026-09-24T00:00:00Z")]
        w = in_window(open_now, closed, self.START)
        self.expect("open at the end of last week: #1 and #3, not #4 closed before it", 2, w.open_before["bug"])
        self.expect("reconciles: 2 + 2 raised - 2 closed = 2 open now", len(open_now),
                    w.open_before["bug"] + w.raised_by_type["bug"] - w.closed_by_type["bug"])

    def test_an_old_issue_closed_before_the_window_is_not_closed_in_it(self):
        w = in_window([], [issue(5, "tooling", "2026-08-01T00:00:00Z", closed="2026-09-01T00:00:00Z")], self.START)
        self.expect("not listed", [], w.closed)
        self.expect("nor counted", 0, sum(w.closed_by_type.values()))


REGISTERS = """## Continual improvement

### The problem register

| id | problem | occurrences | initiative | raised |
| --- | --- | --- | --- | --- |
| `P-1` | old trouble | twice | `CI-1` | 2026-09-01 |
| `P-2` | new trouble | twice | none yet | 2026-09-22 |

### The continual improvement register

| id | initiative | measure it moves | state | raised |
| --- | --- | --- | --- | --- |
| `CI-1` | finished work | a | done 2026-09-10 | 2026-09-01 |
| `CI-2` | ongoing work | b | in progress | 2026-09-02 |
"""


class TheReview(Cases):
    """the programme's docs/1.11, owner 2026-09-27: the digest collates lessons learnt and tracks
    recurring problems and improvement initiatives."""

    def test_a_section_is_read_to_the_next_heading_of_its_level(self):
        body = "## Design\nx\n## Lessons learnt\n\nfirst\n### detail\nsecond\n## Deliveries\ny"
        self.expect("the section and its subsections, nothing after", "first\n### detail\nsecond",
                    section(body, "Lessons learnt"))
        self.expect("no such heading is empty", "", section(body, "Nothing"))

    def test_lessons_come_from_issues_closed_in_the_window(self):
        lesson = "## Lessons learnt\n\nrun it once before merging"
        found = issue_lessons([issue(1, "tooling", "2026-09-01", closed="2026-09-22T00:00:00Z", body=lesson),
                               issue(2, "tooling", "2026-09-01", closed="2026-09-10T00:00:00Z", body=lesson),
                               issue(3, "tooling", "2026-09-01", closed="2026-09-23T00:00:00Z", body="no lessons")],
                              "2026-09-21")
        self.expect("only the one closed this week that recorded one", [(1, "issue 1", "run it once before merging")], found)

    def test_the_registers_are_read_from_records_2_7(self):
        problems = register_rows(REGISTERS, "The problem register")
        self.expect("every row", ["`P-1`", "`P-2`"], [r["id"] for r in problems])
        self.expect("keyed by the header", "none yet", problems[1]["initiative"])
        self.expect("and the other table separately", 2,
                    len(register_rows(REGISTERS, "The continual improvement register")))

    def test_a_capitalised_header_keys_the_same(self):
        capitalised = REGISTERS.replace("| id | problem | occurrences | initiative | raised |",
                                        "| ID | Problem | Occurrences | Initiative | Raised |")
        problems = register_rows(capitalised, "The problem register")
        self.expect("keyed in lower case", "none yet", problems[1]["initiative"])

    def test_open_ones_are_reported_and_new_ones_marked(self):
        d = digest(problems=register_rows(REGISTERS, "The problem register"),
                   initiatives=register_rows(REGISTERS, "The continual improvement register"))
        text = render(d)
        self.expect("a new problem is marked", True, "`P-2` new trouble: none yet **new this week**" in text)
        self.expect("an older one is not", True, "`P-1` old trouble: `CI-1`\n" in text)
        self.expect("an open initiative is shown", True, "`CI-2` ongoing work: in progress" in text)
        self.expect("a finished one is not", False, "finished work" in text)

    def test_a_capitalised_done_state_is_not_reported(self):
        rows = register_rows(REGISTERS, "The continual improvement register")
        for r in rows:
            r["state"] = r.get("state", "").replace("done", "Done")
        self.expect("Done counts as done", False, "finished work" in render(digest(initiatives=rows)))

    def test_there_is_no_memory_section(self):
        # The programme's docs/1.11, owner 2026-10-27: a lesson goes in the draft's notes.
        self.expect("Claude's memory is not read", False, "added to its memory" in render(digest()))


class ReviewAndNotes(Cases):
    """the programme's docs/1.11: Claude reviews weekly, the owner monthly; notes between digests
    go in next week's draft."""

    def test_a_report_ends_with_a_box_for_each_review(self):
        text = render(digest())
        self.expect("Claude's weekly review", True, "- [ ] **Claude** — weekly review" in text)
        self.expect("the owner's monthly review", True, "- [ ] **owner** — monthly review" in text)
        self.expect("and they are last", True, text.rstrip().endswith("the report is fixed once ticked"))

    def test_a_drafts_notes_reach_the_report(self):
        d = draft("TLE_WD_2026_W40", "2026-09-28")
        self.expect("a new draft is marked as one", True, DRAFT in d)
        self.expect("and its placeholder is not a note", "", notes_of(d))
        written = d.replace("Anything noticed during the week, for the review.", "- the watcher lied twice")
        self.expect("a note is read back", "- the watcher lied twice", notes_of(written))
        self.expect("and carried into the report", True,
                    "- the watcher lied twice" in render(digest(), notes=notes_of(written)))

    def test_writing_keeps_a_drafts_notes_and_refuses_a_written_report(self):
        d = draft("TLE_WD_2026_W40", "2026-09-28").replace(
            "Anything noticed during the week, for the review.", "- a note")
        self.expect("no file: nothing to keep", "", notes_for_write(None))
        self.expect("a draft: its notes are kept", "- a note", notes_for_write(d))
        self.expect("a written report: refused", None, notes_for_write(render(digest())))

    def test_no_notes_says_so(self):
        self.expect("rather than an empty heading", True, "None were added to this week's draft." in render(digest()))


class Conclusions(Cases):
    """the programme's docs/1.11, owner 2026-09-27: every lesson and note ends with a conclusion,
    decided at the weekly review, so the digest leaves one to decide for each."""

    def test_each_lesson_from_an_issue_has_one(self):
        text = render(digest(lessons=[(1, "a", "first"), (2, "b", "second")]))
        self.expect("one per lesson", 2, text.count(CONCLUDE))

    def test_each_note_has_one_whatever_its_shape(self):
        self.expect("a bullet, with its continuation line kept above it", 2,
                    with_conclusions("- one\n  more of one\n- two").count(CONCLUDE))
        self.expect("continuation stays with its note", True,
                    with_conclusions("- one\n  more of one\n- two").startswith("- one\n  more of one\n  - *Conclusion"))
        self.expect("text with no bullets is one note", 1, with_conclusions("plain note").count(CONCLUDE))
        self.expect("text before the first bullet takes none; each bullet takes one", 2,
                    with_conclusions("Anything noticed during the week.\n- one\n- two").count(CONCLUDE))
        self.expect("the placeholder is dropped before real notes", "- one",
                    notes_of("## Notes\n\nAnything noticed during the week, for the review.\n- one\n"))
        self.expect("a note's top-level round lines share its conclusion", 1,
                    with_conclusions("- abc1234 rounds:\n- R1 reader — x — y\n- R1 cost: reader 5k").count(CONCLUDE))
        self.expect("no notes, nothing to conclude", "", with_conclusions(""))
        self.expect("and the report carries them", 2, render(digest(), notes="- a\n- b").count(CONCLUDE))

    def test_nothing_to_conclude_asks_for_nothing(self):
        self.expect("an empty week has no conclusions to decide", 0,
                    render(digest()).count(CONCLUDE))

    def test_the_owners_box_is_ticked_by_claude_when_he_says(self):
        self.expect("so no review means editing a file", True,
                    "Claude ticks this when the owner says it is done" in render(digest()))


class WhatIsNotDerived(Cases):
    def test_an_unwritten_judgement_says_so_and_never_claims_nothing(self):
        self.expect("an unwritten section says so", True, "was not written" in render(digest()))
        self.expect("and does not claim there was nothing", False, "nothing to report" in render(digest()))
        written = render(digest(), ["I left status.sh alone"])
        self.expect("a supplied judgement is shown", True, "I left status.sh alone" in written)
        self.expect("and the disclaimer goes away", False, "was not written" in written)

    # D54: "removing tooling is as much in scope as adding it", so a week that
    # removed nothing must say so.
    def test_deletion_is_reported_even_when_it_is_zero(self):
        plain = render(digest(lines_added=4174, lines_removed=334))
        self.expect("nothing removed is stated, not omitted", True, "Nothing was removed this week." in plain)
        self.expect("the line counts appear", True, "4174 lines added, 334 removed" in plain)
        self.expect("a deleted file is named", True,
                    "`scripts/old.sh`" in render(digest(files_deleted=["scripts/old.sh"])))


class DocumentReviews(Cases):
    """The programme's docs/1.1: a document change's pull request records each
    material finding in its *Review rounds* section, and the digest collects them."""

    ROUNDS = """- R1 reader — 1.5 *Roles by name* — "you" in a table cell (also truth)
- R1 truth — 1.5 *One fact, one home* — a pointer to the wrong document
- R1 truth — 1.5 *True now* — a field table missing the digest
- R2 truth — 1.5 *True now* — a count left wrong (from a fix to R1 reader truth)
- R2 reader — 1.5 *Brevity* — a duplicated clause (missed in R1)
- R3 none
- owner — none"""

    def test_each_finding_is_counted_by_reviewer_with_its_markers(self):
        c = RoundCount().add(self.ROUNDS)
        # The shared R1 finding is one line, credited to both.
        self.expect("by reviewer", {"reader": 2, "truth": 4}, dict(c.by_reviewer))
        self.expect("found by both", 1, c.both)
        self.expect("from a fix", 1, c.from_fix)
        # Truth shared the R1 reader finding it then faulted the fix to.
        self.expect("a fix faulted by a reviewer who shared the finding is not crossed", 0, c.crossed)
        self.expect("missed by an earlier round", 1, c.missed)
        self.expect("an owner line of none is not a finding", 0, c.owner)

    def test_a_fix_is_crossed_only_when_another_reviewer_faults_it(self):
        c = RoundCount().add("- R2 truth — x — y (from a fix to R1 truth)\n"
                             "- R2 reader — x — z (from a fix)\n"
                             "- R3 reader — x — w (from a fix to owner)\n"
                             "- R3 reader — x — v (from a fix to R1 truth)")
        self.expect("four are from a fix", 4, c.from_fix)
        # Not its own finding's fix, a bare marker or the owner's; only the reader faulting truth's.
        self.expect("crossed", 1, c.crossed)
        self.expect("the summary names it", True, "of them crossed (only other reviewers made the finding fixed): 1" in c.summary())
        self.expect("a malformed marker is not crossed", 0, RoundCount().add("- R2 reader — x — y (from a fix to R2)").crossed)
        shared = RoundCount().add("- R2 reader — x — y (from a fix to R1 truth reader)")
        self.expect("a reviewer who shared the finding fixed is not crossed", 0, shared.crossed)

    def test_a_finding_on_resume_is_counted_and_named(self):
        c = RoundCount().add("- R1 truth — x — y\n"
                             "- R1 reader — x — z (from a fix to R1 truth) (on resume)\n"
                             "- R2 reader — x — w (from a fix to R1 truth)")
        self.expect("one on resume", 1, c.on_resume)
        self.expect("still from a fix and crossed", (2, 2), (c.from_fix, c.crossed))
        self.expect("the summary names it", True, "found on resume: 1" in c.summary())

    def test_a_round_or_owner_with_nothing_is_not_counted(self):
        c = RoundCount().add("- R3 reader — none\n- R3 none\n- owner — not reviewed")
        self.expect("nothing", ({}, 0), (dict(c.by_reviewer), c.owner))
        self.expect("an owner finding counts", 1, RoundCount().add("- owner — 1.5 *x* — a wrong link").owner)

    def test_the_missed_share_and_the_cost_are_counts(self):
        c = RoundCount().add(self.ROUNDS + "\n- R1 cost: reader 60k, 80%; truth 90.5k, 75%")
        self.expect("missed share", "1 of 5 findings missed by an earlier round (20%)",
                    c.missed_share())
        self.expect("cost", "150k tokens, about 50k per material finding; 2 finding(s) not costed", c.cost())
        self.expect("a cost line is not a finding", 5, c.findings)
        self.expect("no findings", "no reviewer findings", RoundCount().missed_share())
        self.expect("no cost lines", "no cost lines; 5 finding(s) not costed", RoundCount().add(self.ROUNDS).cost())

    def test_tokens_are_divided_only_by_the_findings_they_paid_for(self):
        c = RoundCount().add("- R1 reader — x — y\n- R1 cost: reader 100K, 80%")
        c.add("- R1 reader — x — a\n- R1 truth — x — b")
        self.expect("mixed", "100k tokens, about 100k per material finding; "
                    "2 finding(s) not costed", c.cost())
        self.expect("a cost line with no k figure is said", "no cost figure read; 1 cost figure(s) not read or for no reviewer",
                    RoundCount().add("- R1 cost: reader 60000").cost())
        self.expect("and counted beside one that has", "50k tokens; 1 cost figure(s) not read or for no reviewer",
                    RoundCount().add("- R1 cost: reader 50k\n- R2 cost: reader 60000").cost())

    def test_each_note_is_its_own_record(self):
        notes = ("- 2026-09-22, rounds for abc1234:\n  - R1 reader — x — y\n  - R1 cost: reader 50k\n"
                 "- 2026-09-23, rounds for def5678:\n  - R1 reader — x — a\n  - R1 truth — x — b")
        text = render(digest(reviews=[]), notes=notes)
        self.expect("tokens paid for one finding", True,
                    "50k tokens, about 50k per material finding; 2 finding(s) not costed" in text)

    def test_a_week_whose_rounds_found_nothing_still_reports_its_cost(self):
        text = render(digest(reviews=[("o/p", 1, "docs", "- R1 none\n- R1 cost: reader 40k, 90%")]))
        self.expect("cost", True, "Cost: 40k tokens." in text)

    def test_round_lines_at_the_top_level_stay_with_their_note(self):
        notes = ("Before the notes.\n- abc1234 rounds:\n- R1 reader — x — y\n- R1 truth — x — z\n"
                 "- R1 cost: reader 50k, 80%; truth 60k\n- R2 none\n- owner — none\n- def5678 rounds:\n  - R1 none")
        self.expect("records", 3, len(note_records(notes)))
        text = render(digest(reviews=[]), notes=notes)
        self.expect("cost paid for both findings", True,
                    "110k tokens, about 55k per material finding." in text)

    def test_bang_for_buck_is_by_reviewer_and_by_round(self):
        c = RoundCount().add("- R1 reader — x — y (also truth)\n- R1 truth — x — z\n"
                             "- R1 cost: reader 60k, 80%; truth 90k, 75%\n"
                             "- R2 none\n- R2 cost: reader 40k; truth 60k")
        self.expect("value", "By reviewer, a shared finding counting for each: reader 100k for 1 (100k each); "
                    "truth 150k for 2 (75k each). "
                    "By round: R1 150k for 2 (75k each); R2 100k for 0", c.value())
        mixed = RoundCount().add("- R1 reader — x — a\n- R1 truth — x — b\n"
                                 "- R2 Reader — x — c\n- R2 cost: reader 30k; truth 20k; about 5k")
        self.expect("an uncosted round's findings are not charged to another's tokens",
                    "By reviewer, a shared finding counting for each: reader 30k for 1 (30k each); "
                    "truth 20k for 0. By round: R2 55k for 1 (55k each). Not costed: 2 finding(s)",
                    mixed.value())
        self.expect("a figure naming no reviewer is counted for none", 1, mixed.unread_costs)
        self.expect("a bare figure is counted for none too", 1, RoundCount().add("- R1 cost: 150k").unread_costs)
        text = render(digest(reviews=[("o/p", 1, "docs", "- R1 reader — x — y\n- R1 cost: reader 40k")]))
        self.expect("the digest prints it", True, "**Bang for buck.** By reviewer" in text)
        self.expect("an uncosted record is counted", "No cost lines. Not costed: 1 finding(s)",
                    RoundCount().add("- R1 reader — x — y").value())
        unfigured = RoundCount().add("- R1 change — x — a\n- R1 cost: reader 100k; truth about 50k")
        self.expect("a reviewer with no figure is said", (0, 1, True),
                    (unfigured.found["change"], unfigured.unfigured,
                     unfigured.value().endswith("By a reviewer with no cost figure: 1 finding(s)")))
        bare = RoundCount().add("- R1 reader — x — y\n- R1 cost: reader 60000")
        self.expect("a cost line with no k figure costs nothing", (0, 1, "No cost figure read. Not costed: 1 finding(s)"),
                    (bare.costed_findings, bare.uncosted, bare.value()))
        self.expect("a bare figure is its round's", ("By round: R1 150k for 1 (150k each). "
                                                    "By a reviewer with no cost figure: 1 finding(s)"),
                    RoundCount().add("- R1 reader — x — a\n- R1 cost: 150k").value())
        shared = RoundCount().add("- R1 change — x — a (also owner)\n- R1 cost: reader 10k")
        self.expect("a finding is counted once however many lack a figure", 1, shared.unfigured)
        ordered = RoundCount().add("- R10 cost: reader 10k\n- R2 cost: Truth 20k\n- R2 truth — x — y\n- R1 reader — x — z\n- R01 cost: reader 5k")
        self.expect("rounds in number order, names in any case, R01 as R1",
                    ("By round: R1 5k for 1 (5k each); R2 20k for 1 (20k each); R10 10k for 0", 1),
                    (ordered.value().split(". ")[1], ordered.found["truth"]))
        for body, tokens in (("reader 1,200k", 0), ("reader 1.2.5k", 0), ("reader 1_000k", 0), ("reader v1.2k", 0), ("reader 60k, 80%; truth 1,200k", 60), ("reader 60k; truth 1_000k", 60), ("reader 60k; truth v1.2k", 60)):
            c = RoundCount().add(f"- R1 cost: {body}")
            self.expect(f"a malformed figure is not read: {body}", (tokens, 1), (c.tokens, c.unread_costs))
        self.expect("a week with no figure read still counts its uncosted findings",
                    "no cost figure read; 1 finding(s) not costed; 1 cost figure(s) not read or for no reviewer",
                    RoundCount().add("- R1 reader — x — y\n- R1 cost: reader 1,200k").cost())
        self.expect("a figure of 0k is read", "0k tokens, about 0k per material finding",
                    RoundCount().add("- R1 reader — x — y\n- R1 cost: reader 0k").cost())
        self.expect("a marker's names in any case", 1,
                    RoundCount().add("- R1 truth — x — y\n- R2 reader — x — z (from a fix to R1 Truth)").crossed)
        unnamed = RoundCount().add("- R1 reader — x — y\n- R1 cost: about 50k")
        self.expect("an empty reviewer list is not printed", "By round: R1 50k for 1 (50k each). By a reviewer with no cost figure: 1 finding(s)",
                    unnamed.value())

    def test_the_example_in_docs_1_1_counts_as_it_should(self):
        # The record's form is docs/1.1's example; the parser is tested against it.
        doc = (Path(__file__).resolve().parents[3] / "docs" / "1.1-programme-tooling.md").read_text()
        example = re.search(r"```text\n(?:- doc:[^\n]*\n)?(- R1 reader.*?)```", doc, re.S).group(1)
        doc_line = re.search(r"```text\n(- doc:[^\n]*)\n", doc).group(1)
        rows, without, unread = documents(doc_line + "\n" + example, "o/p#1")
        self.expect("the example's doc: line is read whole", (1, 0, 0), (len(rows), without, unread))
        c = RoundCount().add(example)
        self.expect("counts",
                    ({"reader": 3, "truth": 3}, 1, 2, 2, 1, 1, 0, 5, 370),
                    (dict(c.by_reviewer), c.both, c.from_fix, c.crossed, c.on_resume, c.missed, c.owner,
                     c.findings, c.tokens))

    def test_rounds_in_the_notes_are_counted_for_a_change_with_no_pull_request(self):
        notes = "- 2026-09-22, review rounds for abc1234:\n  - R1 reader — x — y (also truth)\n  - R2 none"
        text = render(digest(reviews=[]), notes=notes)
        self.expect("counted", True, "reader 1, truth 1" in text)

    def test_only_pull_requests_with_the_section_are_collected(self):
        prs = [MergedPullRequest("o/p", 1, "docs", "## Review rounds\n\n" + self.ROUNDS),
               MergedPullRequest("o/p", 2, "code", "Before: x")]
        self.expect("one", [1], [n for _, n, _, _ in review_rounds(prs)])

    def test_none_owed_is_told_apart_from_no_record(self):
        prs = [MergedPullRequest("o/p", 1, "docs", "## Review rounds\n\n" + self.ROUNDS),
               MergedPullRequest("o/p", 2, "report", "## Review rounds\n\nNone owed: a report."),
               MergedPullRequest("o/p", 3, "code", "Before: x"),
               MergedPullRequest("o/p", 4, "bump", "Bumps x", bot=True),
               MergedPullRequest("o/p", 5, "record", "## Review rounds\n\n- None owed: a record"),
               MergedPullRequest("o/p", 6, "empty", "## Review rounds\n\n## Next")]
        self.expect("rounds", [1], [n for _, n, _, _ in review_rounds(prs)])
        self.expect("unrecorded: no section or an empty one, and no bot's", [3, 6],
                    [n for _, n, _ in unrecorded(prs)])
        text = render(digest(reviews=review_rounds(prs), unrecorded=unrecorded(prs)))
        self.expect("named in the digest", True,
                    "Merged with neither *Review rounds* nor `None owed`, and with files that owe a record or are unread: o/p#3, o/p#6." in text)
        self.expect("the review of the reviews has a place", True,
                    "### Review of the reviews" in text)

    def test_a_search_that_did_not_answer_is_said_not_read_as_none(self):
        self.expect("unavailable", True,
                    "Not available" in render(digest(reviews=None)))
        self.expect("none merged", True,
                    "No pull request merged this week recorded" in render(digest(reviews=[])))


class ProjectsClosedWithoutLessons(Cases):
    START = "2026-09-21"

    def test_a_project_closed_with_neither_lessons_nor_delegation_is_named(self):
        def closed(n, body, issue_type="Project"):
            return RawIssue(n, f"issue {n}", "CLOSED", body, issue_type, {}, (), None, None,
                            frozenset(), created_at="2026-09-01T00:00:00Z",
                            closed_at="2026-09-22T00:00:00Z")
        found = unlessoned_projects([closed(1, "## Lessons learnt\n\nA lesson."),
                                     closed(2, "## Lessons learnt\n\nDelegated to #9."),
                                     closed(3, "## Requirements\n\nx"),
                                     closed(4, "x", issue_type="Decision")], self.START)
        self.expect("only the project with neither", [3], [n for n, _ in found])


THIS = "delphside/tile-lite-elite"
OTHERS = ["programme", "dark-portal"]


def noted(notes, numbers):
    return lessons_in_notes(notes, numbers, THIS, OTHERS)


class LessonsInTheNotes(Cases):
    """CI-11: a closed project whose lessons are in the week's notes is not
    reported as having none. The fixture is W44's notes, verbatim: #485, #515
    and #520 recorded theirs there; #516, #518 and #527 are named in them, but
    only in passing."""
    NOTES = (Path(__file__).resolve().parent / "fixtures" / "notes" / "w44-lessons.txt").read_text()
    # W45's note, verbatim: two projects whose lessons were not written.
    W45 = ("- 2026-11-02, the board sweep: delphside/tile-lite-elite#407 and #427 sat at\n"
           "  Project Closedown for 15 days with their lessons unwritten, although both\n"
           "  are Claude's to close.")

    def test_projects_whose_lessons_are_in_the_notes_are_found(self):
        self.expect("the three W44 named", {485, 515, 520}, noted(self.NOTES, [485, 515, 516, 518, 520, 527]))

    def test_a_note_saying_the_lessons_are_unwritten_is_not_them(self):
        self.expect("W45, wrapped as written", set(), noted(self.W45, [407, 427]))
        one_line = "- delphside/tile-lite-elite#407 sat at Project Closedown with its lessons unwritten."
        self.expect("on one line", set(), noted(one_line, [407]))
        for said in ("no lessons", "without lessons", "not written", "missing"):
            self.expect(said, set(), noted(f"- #407 closed, {said}. A lesson.", [407]))

    def test_another_repositorys_issue_is_not_this_ones(self):
        self.expect("owner/repo#N", set(), noted("- delphside/programme#124 closed. A lesson.", [124]))
        self.expect("programme #N", set(), noted("- programme #124 closed. A lesson.", [124]))
        self.expect("this repository's, qualified", {124},
                    noted("- delphside/tile-lite-elite#124 closed. A lesson.", [124]))
        self.expect("this repository's, bare", {124}, noted("- #124 closed. A lesson.", [124]))

    def test_a_bare_mention_is_not_a_lesson(self):
        self.expect("no lesson word", set(), noted("- #485 was merged on Monday.", [485]))

    def test_an_issue_named_only_further_down_a_record_is_not_its_subject(self):
        notes = "- #520 passed.\n  A lesson: the field was not there since #516."
        self.expect("#520 only", {520}, noted(notes, [516, 520]))

    def test_a_longer_number_is_not_the_project(self):
        self.expect("#4851 is not #485", set(), noted("- #4851 closed. A lesson.", [485]))

    def test_a_record_does_not_borrow_the_next_ones_lesson(self):
        self.expect("only #9", {9}, noted("- #485 closed.\n- #9 closed. A lesson.", [485, 9]))

    def test_a_record_under_a_lessons_heading_counts(self):
        notes = "### Lessons\n\n- #485 closed.\n\n### Other\n\n- #9 closed."
        self.expect("the one under it", {485}, noted(notes, [485, 9]))

    def test_a_heading_naming_the_project_and_a_lesson_counts(self):
        self.expect("heading and body", {485}, noted("#### #485\n\nThe lesson was x.", [485]))

    def test_render_leaves_out_a_project_with_lessons_in_the_notes(self):
        d = digest(unlessoned=[(485, "a"), (516, "b")])
        text = render(d, notes=self.NOTES)
        self.assertIn("no lessons learnt and no delegation: #516.", text)
        self.assertNotIn("no lessons learnt and no delegation: #485", text)

    def test_render_says_nothing_when_every_one_is_in_the_notes(self):
        self.assertNotIn("no lessons learnt and no delegation",
                         render(digest(unlessoned=[(485, "a")]), notes=self.NOTES))


FIXTURES = Path(__file__).resolve().parent / "fixtures" / "reviews"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def rounds_of(name: str) -> str:
    """The *Review rounds* section of a pull request body kept verbatim."""
    return section(fixture(name), "Review rounds")


class ExistingRecordsCountAsBefore(Cases):
    """A golden capture, taken from the code before CI-12 changed the parser and
    kept only as a regression oracle (docs/1.9): the counts of records written
    in the earlier form, which must not move. The pull requests are
    delphside/programme#124 and #89 verbatim, 1.1's example as it was before
    the change, and the ROUNDS of `DocumentReviews`."""

    EXAMPLE = fixture("docs-1.1-example-before.txt")

    def capture(self, text):
        c = RoundCount().add(text)
        return {"by_reviewer": dict(c.by_reviewer), "findings": c.findings, "both": c.both,
                "from_fix": c.from_fix, "crossed": c.crossed, "on_resume": c.on_resume,
                "missed": c.missed, "owner": c.owner, "tokens": c.tokens, "cost_lines": c.cost_lines,
                "costed_findings": c.costed_findings, "uncosted": c.uncosted,
                "unread_costs": c.unread_costs, "figures_read": c.figures_read, "unfigured": c.unfigured,
                "spent": dict(c.spent), "found": dict(c.found),
                "cost": c.cost(), "value": c.value()}

    def test_pr_124_record_counts_with_its_marked_before_the_dash_lines(self):
        """#124 holds the six `(on resume)` lines the parser first missed: its
        counts moved from 67 findings, none from a fix, to 73 and six, and
        its `(also truth, minor)` line now credits both reviewers."""
        self.expect("124", {
            "by_reviewer": {"reader": 39, "truth": 49}, "findings": 73, "both": 15, "from_fix": 6,
            "crossed": 1, "on_resume": 6, "missed": 0, "owner": 0, "tokens": 5051.0, "cost_lines": 24,
            "costed_findings": 73, "uncosted": 0, "unread_costs": 2, "figures_read": 48, "unfigured": 0,
            "spent": {"R1": 4771.0, "R2": 280.0, "reader": 2114.0, "truth": 2657.0},
            "found": {"R1": 73, "reader": 39, "truth": 49},
            "cost": "5051k tokens, about 69k per material finding; 2 cost figure(s) not read or for no reviewer",
            "value": "By reviewer, a shared finding counting for each: reader 2114k for 39 (54k each); "
                     "truth 2657k for 49 (54k each). By round: R1 4771k for 73 (65k each); R2 280k for 0"},
            self.capture(rounds_of("pr124-body.txt")))

    def test_pr_89_record_counts_as_before_nothing(self):
        self.expect("89", {
            "by_reviewer": {}, "findings": 0, "both": 0, "from_fix": 0, "crossed": 0, "on_resume": 0,
            "missed": 0, "owner": 0, "tokens": 0, "cost_lines": 0, "costed_findings": 0, "uncosted": 0,
            "unread_costs": 0, "figures_read": 0, "unfigured": 0, "spent": {}, "found": {},
            "cost": "no cost lines", "value": "No cost lines"},
            self.capture(rounds_of("pr89-body.txt")))

    def test_1_1s_old_example_counts_as_before(self):
        self.expect("example", {
            "by_reviewer": {"reader": 3, "truth": 3}, "findings": 5, "both": 1, "from_fix": 2, "crossed": 2,
            "on_resume": 1, "missed": 1, "owner": 0, "tokens": 370.0, "cost_lines": 3, "costed_findings": 5,
            "uncosted": 0, "unread_costs": 0, "figures_read": 6, "unfigured": 0,
            "spent": {"R1": 150.0, "R2": 120.0, "R3": 100.0, "reader": 150.0, "truth": 220.0},
            "found": {"R1": 3, "R2": 2, "reader": 3, "truth": 3},
            "cost": "370k tokens, about 74k per material finding",
            "value": "By reviewer, a shared finding counting for each: reader 150k for 3 (50k each); "
                     "truth 220k for 3 (73k each). By round: R1 150k for 3 (50k each); "
                     "R2 120k for 2 (60k each); R3 100k for 0"},
            self.capture(self.EXAMPLE))

    def test_the_rounds_of_the_suite_count_as_before(self):
        self.expect("rounds", {
            "by_reviewer": {"reader": 2, "truth": 4}, "findings": 5, "both": 1, "from_fix": 1, "crossed": 0,
            "on_resume": 0, "missed": 1, "owner": 0, "tokens": 0, "cost_lines": 0, "costed_findings": 0,
            "uncosted": 5, "unread_costs": 0, "figures_read": 0, "unfigured": 0, "spent": {}, "found": {},
            "cost": "no cost lines; 5 finding(s) not costed", "value": "No cost lines. Not costed: 5 finding(s)"},
            self.capture(DocumentReviews.ROUNDS))


DOC = ("- doc: docs/a.md; type rule; words 1200; change correction; lines 14; places 3; "
       "last review 2026-10-26; terms added 0")
TABLE = ("| pull request | document | type | change | words | lines | places | last review | terms added "
         "| rounds | material findings | from a fix | tokens |")
WITH_DOC = f"""{DOC}
- R1 reader — 1.5 *Roles by name* — a finding
- R1 truth — 1.5 *True now* — another (from a fix to R1 reader)
- R1 cost: reader 60k, 80%; truth 90k, 75%
- R2 reader — 1.5 *Brevity* — one more
- R2 cost: reader 40k, 85%; truth 30k, 85%
- R3 none
- owner — none"""


def pr(n, body, title="a change", bot=False, repository="o/p"):
    return MergedPullRequest(repository, n, title, "Before: x\n\n## Review rounds\n\n" + body, bot)


def week(*prs, notes=""):
    """The digest's text for these merged pull requests, as `build` hands them."""
    return render(digest(reviews=review_rounds(prs), unrecorded=unrecorded(prs), unparsed=unparsed(prs)),
                  notes=notes)


def rows_of(text, where="o/p#1"):
    return [line for line in text.splitlines() if line.startswith(f"| {where} |")]


def row_with(doc_line, rest="- R1 none"):
    """The one table row a pull request holding this `doc:` line gives."""
    return rows_of(week(pr(1, f"{doc_line}\n{rest}")))[0]


class UnreadableRecords(Cases):
    """A *Review rounds* section with text and no line the digest can read was
    counted as none: programme #89, about 4M tokens and 120 findings."""

    def test_prose_only_record_is_listed_as_unparsed(self):
        prs = [pr(1, "Round 1 found about 20 points, all fixed.\n\n| a | b |\n| --- | --- |\n| x | 2 |")]
        self.expect("listed", [("o/p", 1, "a change")], unparsed(prs))
        self.expect("named in the digest", True, "o/p#1" in week(*prs).split("Unparsed", 1)[-1])

    def test_unparsed_record_summary_does_not_say_no_material_findings(self):
        text = week(pr(1, "Round 1 found about 20 points, all fixed."))
        self.expect("not none", False, "material findings: none" in text)
        self.expect("one full stop", False, ".." in text)

    def test_one_readable_line_makes_a_prose_record_parsed(self):
        prs = [pr(1, "Round 1 found about 20 points.\n\n- R1 none")]
        self.expect("parsed", [], unparsed(prs))
        self.expect("and says none", True, "material findings: none" in week(*prs))

    def test_none_owed_record_is_not_unparsed(self):
        prs = [pr(1, "None owed"), pr(2, "None owed — a record"), pr(3, "- None owed: a report")]
        self.expect("none unparsed", [], unparsed(prs))
        self.expect("none unrecorded", [], unrecorded(prs))

    def test_footer_only_section_is_listed_as_empty_not_unparsed(self):
        prs = [pr(1, "---\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n\n"
                     "https://claude.ai/code/session_018ZJc3xYVZABiG4ANeJrZuL\n"),
               pr(2, "")]
        self.expect("not unparsed", [], unparsed(prs))
        self.expect("empty", [1, 2], [n for _, n, _ in unrecorded(prs)])

    def test_bot_pull_request_with_prose_is_not_listed_unparsed(self):
        prs = [pr(1, "Bumps x from 1 to 2.", bot=True)]
        self.expect("not unparsed", [], unparsed(prs))
        self.expect("not unrecorded", [], unrecorded(prs))

    def test_no_material_finding_prose_lines_are_not_readable(self):
        text = "- R1: no material finding\n- R1 reader: no material finding\n- R1: reports not kept"
        self.expect("unparsed", [("o/p", 1, "a change")], unparsed([pr(1, text)]))
        self.expect("and counts nothing", 0, RoundCount().add(text).findings)

    def test_hyphenated_finding_line_is_not_a_finding(self):
        self.expect("hyphens", 0, RoundCount().add("- R1 reader - rule - finding").findings)
        self.expect("em-dashes", 1, RoundCount().add("- R1 reader — rule — finding").findings)

    def test_pr_89_record_is_unparsed(self):
        merged = MergedPullRequest("delphside/programme", 89, "document-review", fixture("pr89-body.txt"))
        self.expect("listed", [("delphside/programme", 89, "document-review")], unparsed([merged]))
        text = render(digest(reviews=review_rounds([merged]), unparsed=unparsed([merged])))
        self.expect("by repository and number", True, "Unparsed" in text and "delphside/programme#89" in text)
        self.expect("no summary of none", False, "material findings: none" in text)
        self.expect("no footer copied", False, "Generated with" in text or "claude.ai/code/session" in text)

    def test_one_cost_line_makes_pr_89_parsed(self):
        body = fixture("pr89-body.txt").replace("## Review rounds\n", "## Review rounds\n\n- R1 cost: reader 4000k\n")
        merged = MergedPullRequest("delphside/programme", 89, "document-review", body)
        self.expect("not listed", [], unparsed([merged]))
        self.expect("and the cost is given", True, "4000k tokens" in week(merged))


class Footers(Cases):
    FORMS = ["---", "🤖 Generated with [Claude Code](https://claude.com/claude-code)",
             "https://claude.ai/code/session_018ZJc3xYVZABiG4ANeJrZuL",
             "https://claude.ai/code/session_018ZJc3xYVZABiG4ANeJrZuL   ",
             "_Generated by [Claude Code](https://claude.ai/code)_"]

    def test_each_footer_form_is_dropped_from_copied_text(self):
        for form in self.FORMS:
            self.expect(form, "- R1 none", review_rounds([pr(1, f"- R1 none\n\n{form}\n")])[0][3])

    def test_a_footer_between_lines_is_dropped_too(self):
        kept = review_rounds([pr(1, "- R1 none\n---\n- owner — none")])[0][3]
        self.expect("both lines stay", "- R1 none\n- owner — none", kept)

    def test_text_merely_containing_a_session_url_is_kept(self):
        text = ("- R1 none\nSession: https://claude.ai/code/session_018Z\n"
                "See https://claude.ai/code/session_018Z for it\n----\n***\nGenerated with Claude Code\n"
                "*Generated by [Claude Code](https://claude.ai/code)*")
        self.expect("all kept", text, review_rounds([pr(1, text)])[0][3])

    def test_a_records_document_headings_sit_below_its_pull_requests(self):
        body = "#### docs/a.md\n- R1 none\n- R1 cost: truth 50k\n\n####\tdocs/b.md\n- R1 none\n```\n#### kept\n```"
        text = render(digest(reviews=[("o/p", 1, "docs", body)]))
        self.expect("one level down", (True, True, False),
                    ("##### docs/a.md" in text, "\n#### kept" in text, "\n####\tdocs/b.md" in text))
        self.expect("the pull request's heading stays", True, "#### o/p#1 docs" in text)

    def test_a_footer_form_inside_a_code_fence_is_kept(self):
        text = "- R1 none\n```\n---\n```"
        self.expect("kept", text, review_rounds([pr(1, text)])[0][3])


class DocumentRows(Cases):
    """CI-12: a `doc:` line carries a document's inputs; the digest tables them
    beside what its review found."""

    def test_doc_line_makes_a_row_with_every_input(self):
        text = week(pr(1, WITH_DOC))
        self.expect("the header", True, TABLE in text)
        self.expect("the row", ["| o/p#1 | docs/a.md | rule | correction | 1200 | 14 | 3 | 2026-10-26 | 0 "
                                "| 3 | 3 | 1 | 220k |"], rows_of(text))
        self.expect("none unread", False, "`doc:` field(s) not read" in text)

    def test_doc_line_fields_read_in_any_order(self):
        shuffled = ("- doc: docs/a.md; terms added 0; last review 2026-10-26; places 3; lines 14; change correction; "
                    "words 1200; type rule")
        spaced = ("- doc:   docs/a.md ;type rule;  words 1200 ; change correction;lines 14;places 3;"
                  "last review 2026-10-26; terms added 0;")
        self.expect("same row", row_with(DOC), row_with(shuffled))
        self.expect("spaces", row_with(DOC), row_with(spaced))

    def test_misspelt_doc_lines_make_no_row(self):
        for line in ["- doc docs/a.md; type rule", "- Doc: docs/a.md; type rule", "- docs: docs/a.md; type rule",
                     "* doc: docs/a.md; type rule", "-doc: docs/a.md; type rule"]:
            self.expect(line, False, TABLE in week(pr(1, f"{line}\n- R1 none")))

    def test_missing_doc_field_is_shown_unread_and_counted(self):
        for key in ["; type rule", "; words 1200", "; change correction", "; lines 14", "; places 3",
                    "; last review 2026-10-26", "; terms added 0"]:
            text = week(pr(1, f"{DOC.replace(key, '')}\n- R1 none"))
            self.expect(f"{key}: one ?", 1, rows_of(text)[0].count("?"))
            self.expect(f"{key}: counted", True, "1 `doc:` field(s) not read" in text)

    def test_unknown_type_or_change_is_shown_unread(self):
        for bad in ["type Rule", "type runbooks", "type", "change fix", "change New-rule", "change"]:
            key = bad.split()[0]
            line = re.sub(rf"{key}( [\w-]+)?;", f"{bad};", DOC)
            self.expect(bad, 1, row_with(line).count("?"))
        for good in ["type runbook", "type code", "type readme", "change code", "change new-term"]:
            key = good.split()[0]
            self.expect(good, 0, row_with(re.sub(rf"{key}( [\w-]+)?;", f"{good};", DOC)).count("?"))

    def test_comma_or_approximate_word_count_is_not_read(self):
        for bad in ["16,946", "~17000", "17k", "0", "-5", "16946.5"]:
            self.expect(bad, True, "| correction | ? | 14 |" in row_with(DOC.replace("words 1200", f"words {bad}")))
        self.expect("plain", True, "| 16946 |" in row_with(DOC.replace("words 1200", "words 16946")))

    def test_lines_and_terms_added_read_only_whole_numbers(self):
        for field, bad in [("lines 14", "lines +12/-3"), ("lines 14", "lines -3"), ("terms added 0", "terms added none")]:
            self.expect(bad, 1, row_with(DOC.replace(field, bad)).count("?"))
        self.expect("zero lines is read", 0, row_with(DOC.replace("lines 14", "lines 0")).count("?"))

    def test_tokens_are_partial_only_when_a_figure_is_not_read(self):
        body = f"{DOC}\n- R1 reader — x — y\n- R1 cost: reader 60k, 30k\n"
        self.expect("a read figure naming no reviewer is not partial", True, row_with(body, "").endswith("| 90k |"))
        body = f"{DOC}\n- R1 reader — x — y\n- R1 cost: reader 60k, truth 1,200k\n"
        self.expect("an unread figure is", True, row_with(body, "").endswith("| 60k (partial) |"))
        for cost in ["reader about sixty thousand", "reader 1,200k"]:
            body = f"{DOC}\n- R1 reader — x — y\n- R1 cost: {cost}\n"
            self.expect(f"no figure read: {cost}", True, row_with(body, "").endswith("| ? |"))
        self.expect("no cost line", True, row_with(DOC, "- R1 none").endswith("| —  |".replace("  ", " ")))

    def test_a_runs_count_on_a_cost_line_leaves_its_tokens_whole(self):
        body = f"{DOC}\n- R1 none\n- R1 cost: reader 60k, 80%, 3 runs; truth 50k, 85%\n"
        self.expect("110k, not partial", True, row_with(body, "").endswith("| 110k |"))
        c = RoundCount().add(body)
        self.expect("tokens, nothing unread", (110.0, 0), (c.tokens, c.unread_figures))

    def test_a_code_fence_holds_no_heading_or_doc_line(self):
        body = f"#### docs/a.md\n{DOC}\n- R1 none\n```text\n#### docs/z.md\n{DOC}\n```"
        rows, without, unread = documents(body, "x")
        self.expect("one row, nothing else", (1, 0, 0), (len(rows), without, unread))

    def test_places_is_the_count_of_places_changed(self):
        self.expect("read", True, "| 14 | 3 |" in row_with(DOC))
        self.expect("0 for a file reviewed unchanged", True, "| 14 | 0 |" in row_with(DOC.replace("places 3", "places 0")))
        for bad in ["three", "3.5", "-1"]:
            self.expect(bad, True, "| 14 | ? |" in row_with(DOC.replace("places 3", f"places {bad}")))
        text = week(pr(1, DOC.replace("places 3; ", "") + "\n- R1 none"))
        self.expect("missing is one field not read", True, "1 `doc:` field(s) not read" in text)

    def test_last_review_never_is_read(self):
        self.expect("never", True, "| never |" in row_with(DOC.replace("2026-10-26", "never")))

    def test_invalid_last_review_date_is_not_read(self):
        for bad in ["Never", "2026-13-40", "2026-1-5", "26 Oct"]:
            self.expect(bad, True, "| ? |" in row_with(DOC.replace("2026-10-26", bad)))

    def test_unknown_or_repeated_keys_are_counted_not_read(self):
        text = week(pr(1, DOC + "; reviewers 2; words 5\n- R1 none"))
        self.expect("the first word count kept", True, "| 1200 |" in rows_of(text)[0])
        self.expect("two counted", True, "2 `doc:` field(s) not read" in text)
        text = week(pr(1, DOC.replace("type rule", "typerule") + "\n- R1 none"))
        self.expect("a key run into its value is not read", True, "| ? |" in rows_of(text)[0])

    def test_doc_path_with_spaces_is_kept_whole_and_an_empty_path_is_no_row(self):
        path = "benchmark-run runbook (3.1.7-changes/x/benchmark-run-runbook.md)"
        self.expect("whole", True, f"| {path} |" in row_with(DOC.replace("docs/a.md", path)))
        self.expect("no row", False, TABLE in week(pr(1, DOC.replace("docs/a.md", "") + "\n- R1 none")))
        rows, without, unread = documents(DOC.replace("docs/a.md", "") + "\n- R1 none", "o/p#1")
        self.expect("the path-less line is one field not read", (0, 1), (len(rows), unread))

    def test_a_documents_rounds_are_its_highest_round_not_how_many(self):
        rows, _, _ = documents(DOC + "\n- R1 none\n- R3 none", "o/p#1")
        self.expect("three", 3, rows[0].rounds)

    def test_lines_under_a_heading_belong_to_its_document(self):
        body = f"""Prose first.

#### docs/a.md
{WITH_DOC}

#### docs/b.md
- doc: docs/b.md; type procedure; words 900; change applied; lines 3; places 2; last review never; terms added 1
- R1 truth — 1.5 *True now* — x
- R1 cost: truth 50k, 80%
- R2 none
- R2 cost: truth 20k, 85%
- owner — none"""
        text = week(pr(1, body))
        self.expect("a", ["| o/p#1 | docs/a.md | rule | correction | 1200 | 14 | 3 | 2026-10-26 | 0 | 3 | 3 | 1 | 220k |"],
                    [r for r in rows_of(text) if "docs/a.md" in r])
        self.expect("b", ["| o/p#1 | docs/b.md | procedure | applied | 900 | 3 | 2 | never | 1 | 2 | 1 | 0 | 70k |"],
                    [r for r in rows_of(text) if "docs/b.md" in r])

    def test_per_document_findings_and_tokens_sum_to_the_record(self):
        rounds = rounds_of("pr124-body.txt")
        every = re.sub(r"^(#### (.+))$", lambda m: f"{m.group(1)}\n- doc: {m.group(2)}; type rule; words 1000; "
                       "change correction; lines 10; places 2; last review never; terms added 0", rounds, flags=re.M)
        docs, without, unread = documents(every, "o/p#1")
        record = RoundCount().add(rounds)
        self.expect("25 headings, 25 rows", (25, 0, 0), (len(docs), without, unread))
        self.expect("findings sum", record.findings, sum(d.findings for d in docs))
        self.expect("tokens sum", record.tokens, sum(d.tokens or 0 for d in docs))

    def test_heading_without_doc_line_counts_as_document_without_inputs(self):
        body = f"#### docs/a.md\n{WITH_DOC}\n\n#### docs/b.md\n- R1 none\n- R1 cost: truth 50k\n\n#### docs/c.md\n"
        docs, without, unread = documents(body, "o/p#1")
        self.expect("one row, two without", (1, 2), (len(docs), without))
        self.expect("said in the digest", True, "Reviewed documents with no `doc:` line: 2" in week(pr(1, body)))

    def test_adding_a_doc_line_moves_a_document_from_the_count_to_the_table(self):
        before = documents("#### docs/b.md\n- R1 none", "x")
        after = documents("#### docs/b.md\n" + DOC.replace("docs/a.md", "docs/b.md") + "\n- R1 none", "x")
        self.expect("before", (0, 1), (len(before[0]), before[1]))
        self.expect("after", (1, 0), (len(after[0]), after[1]))

    def test_single_document_record_needs_no_heading(self):
        text = week(pr(1, WITH_DOC))
        self.expect("a row and no count of the missing", (1, False),
                    (len(rows_of(text)), "no `doc:` line:" in text))
        rows, without, _ = documents("- R1 reader — x — y\n- R1 none", "x")
        self.expect("rounds with no doc line are one document without", (0, 1), (len(rows), without))

    def test_lines_before_the_first_heading_and_other_headings(self):
        before = f"- R1 reader — x — pre\n{DOC}\n\n#### docs/b.md\n- R1 reader — x — y"
        rows, without, _ = documents(before, "x")
        self.expect("the preamble's doc line is a row whose outputs are unknown", (1, 1, None),
                    (len(rows), without, rows[0].findings))
        text = "#### docs/b.md\n" + DOC + "\n- R1 reader — x — y\n### Not a document\n- R1 truth — x — z"
        rows, without, _ = documents(text, "x")
        self.expect("a ### heading starts no document", (1, 0, 2), (len(rows), without, rows[0].findings))

    def test_doc_line_in_the_draft_takes_no_conclusion(self):
        notes = ("- 2026-11-02, review rounds for abc1234:\n  " + DOC + "\n  - R1 reader — x — y\n"
                 "  - R1 cost: reader 60k, 80%\n  - R2 none")
        text = render(digest(reviews=[]), notes=notes)
        self.expect("one note, one conclusion", 1, text.count(CONCLUDE))
        row = [line for line in text.splitlines() if "| docs/a.md |" in line]
        self.expect("the commit is in the pull request column", True,
                    len(row) == 1 and row[0].startswith("| 2026-11-02, review rounds for abc1234 |"))
        self.expect("the record's rounds, findings and tokens", True, row[0].endswith("| 2 | 1 | 0 | 60k |"))
        top = "- 2026-11-02, review rounds for abc1234:\n- doc: docs/a.md; type rule\n  - R1 none"
        self.expect("a top-level doc line belongs to the note above", 1, render(digest(reviews=[]), notes=top).count(CONCLUDE))

    def test_pr_124_documents_each_get_a_row(self):
        headed = re.sub(r"^#### (?!Round 2|Answers round)(.+)$", lambda m: f"#### {m.group(1)}\n- doc: {m.group(1)}; "
                        "type rule; words 1000; change correction; lines 10; places 2; last review never; terms added 0",
                        rounds_of("pr124-body.txt"), flags=re.M)
        text = week(MergedPullRequest("delphside/programme", 124, "Week 1", f"## Review rounds\n\n{headed}"))
        self.expect("23 rows", 23, sum(1 for line in text.splitlines() if line.startswith("| delphside/programme#124 |")))
        self.expect("docs/1.1's row", True, "| delphside/programme#124 | docs/1.1 | rule | correction | 1000 | 10 | 2 | never | 0 | 1 | 7 | 0 | 307k |" in text)
        self.expect("docs/1.2's row", True, "| delphside/programme#124 | docs/1.2 | rule | correction | 1000 | 10 | 2 | never | 0 | 1 | 13 | 3 | 314k |" in text)
        self.expect("round 2 and the answers round are headings with no doc line", True,
                    "Reviewed documents with no `doc:` line: 2" in text)

    def test_pr_124_as_merged_counts_as_it_falls(self):
        merged = MergedPullRequest("delphside/programme", 124, "Week 1", fixture("pr124-body.txt"))
        text = week(merged)
        self.expect("not unparsed", [], unparsed([merged]))
        self.expect("no table", False, TABLE in text)
        self.expect("25 headings", True, "Reviewed documents with no `doc:` line: 25" in text)
        self.expect("its counts", True, "material findings: reader 39, truth 49; found by both" in text)
        self.expect("no footer", False, "Generated by" in text or "claude.ai/code/session" in text)

    def test_week_without_doc_lines_has_no_document_table(self):
        self.expect("no table", False, TABLE in week(pr(1, DocumentReviews.ROUNDS)))

    def test_the_format_example_in_docs_1_1_parses_as_documented(self):
        doc = (Path(__file__).resolve().parents[3] / "docs" / "1.1-programme-tooling.md").read_text()
        example = re.search(r"```text\n((?:- R\d[^\n]*\n)*\n?#### docs/.*?)```", doc, re.S).group(1)
        rows, without, unread = documents(example, "x")
        self.expect("two documents, both with every input", (2, 0, 0), (len(rows), without, unread))
        c = RoundCount().add(example)
        self.expect("the counts the document says", (4, 0, 0, 790.0, 0),
                    (c.findings, c.both, c.from_fix, c.tokens, c.owner))


class MarkersBeforeTheDash(Cases):
    """The W46 digest read none of the six `(on resume)` findings of #124's
    round 1, which put the marker before the dash. The fixture is those lines,
    taken from records/2.4-weekly-digest/PRG_WD_2026_W46.md."""

    def test_the_w46_lines_are_read(self):
        c = RoundCount().add(fixture("w46-marked-before-the-dash.txt"))
        self.expect("on resume, from a fix and crossed", (6, 6, 1), (c.on_resume, c.from_fix, c.crossed))
        self.expect("every finding line", (18, 22), (c.by_reviewer["reader"], c.by_reviewer["truth"]))
        self.expect("both reviewers, with `(also truth, minor)` read", 3, c.both)

    def test_a_marker_before_the_dash_is_read(self):
        c = RoundCount().add("- R1 reader (on resume) — 1.5 *Say what is* — a claim (from a fix to R1 truth)")
        self.expect("one finding, on resume, from a fix", ({"reader": 1}, 1, 1, 1),
                    (dict(c.by_reviewer), c.findings, c.on_resume, c.from_fix))
        self.expect("and nothing unread", [], c.unread_lines)

    def test_two_reviewers_before_the_dash_are_both_credited(self):
        c = RoundCount().add("- R1 reader and R1 truth (on resume) — 1.5 *Say what is* — a claim "
                             "(from a fix to R1 reader and R1 truth) (also truth)")
        self.expect("as (also truth) credits both, once as a finding",
                    ({"reader": 1, "truth": 1}, 1, 1, 1, 1),
                    (dict(c.by_reviewer), c.findings, c.both, c.on_resume, c.from_fix))
        c = RoundCount().add("- R1 reader and R1 truth — a claim — more")
        self.expect("with no marker either", ({"reader": 1, "truth": 1}, 1, 1),
                    (dict(c.by_reviewer), c.findings, c.both))

    def test_the_markers_at_the_end_read_as_before(self):
        c = RoundCount().add("- R1 reader — 1.5 *Say what is* — a claim (from a fix to R1 truth) (on resume)")
        self.expect("docs/1.1's form", ({"reader": 1}, 1, 1, 1),
                    (dict(c.by_reviewer), c.on_resume, c.from_fix, c.findings))

    def test_a_count_before_the_dash_is_weighed(self):
        c = RoundCount().add("- R1 reader (count 3) — 1.5 *Say what is* — a claim in three places")
        self.expect("three findings", ({"reader": 3}, 3), (dict(c.by_reviewer), c.findings))
        c = RoundCount().add("- R1 reader (count 3) — x — y (count 2)")
        self.expect("two counts are not read, and it is one", (1, 2), (c.findings, c.unread_counts))

    def test_also_with_words_after_the_reviewer_credits_both(self):
        c = RoundCount().add("- R1 reader — 1.5 *Say what is* — a claim (also truth, minor)")
        self.expect("both", ({"reader": 1, "truth": 1}, 1), (dict(c.by_reviewer), c.both))

    def test_a_dash_less_line_is_still_not_a_finding(self):
        c = RoundCount().add("- R1 reader (on resume) - 1.5 - a claim")
        self.expect("not read, so counted unread", (0, 1), (c.findings, len(c.unread_lines)))


class UnreadRoundLines(Cases):
    """A line that looks like a round line and is not read is counted and shown,
    so the report says what it skipped (P-8)."""

    def lines(self, text, rounds=False):
        from board import digest as dg
        return dg.unread_round_lines(text, rounds)

    def test_a_bullet_round_line_nothing_reads_is_unread(self):
        text = ("- R1 reader: no material finding\n- R1 reader — a — b\n- R1 none\n- R1 cost: reader 5k\n"
                "- owner — none\n- doc: docs/a.md; type rule\n- R2 reviewers found nothing")
        self.expect("only the two", ["- R1 reader: no material finding", "- R2 reviewers found nothing"],
                    self.lines(text))

    def test_a_table_row_is_unread_under_a_round_heading_or_in_a_record(self):
        table = "| R1 | 4 | 2 |\n| 2 | 5 | 1 |\n| x | 3 |"
        self.expect("an R-row anywhere, a number row only under a round heading",
                    ["| R1 | 4 | 2 |"], self.lines(table))
        self.expect("a heading naming a round", ["| R1 | 4 | 2 |", "| 2 | 5 | 1 |"],
                    self.lines("#### Round totals\n\n" + table))
        self.expect("a review record's table", ["| R1 | 4 | 2 |", "| 2 | 5 | 1 |"], self.lines(table, rounds=True))

    def test_a_fenced_example_is_not_read(self):
        self.expect("none", [], self.lines("```\n- R1 reader: no finding\n```"))

    def test_a_record_counts_them_and_the_digest_lists_them(self):
        prs = [pr(1, "- R1 reader — a — b\n- R1 reader: no material finding\n- R1: reports not kept")]
        text = week(*prs)
        self.expect("the record's line says how many", True, "round lines not read: 2." in text)
        self.expect("the lines are quoted after it", True,
                    "*Round lines not read (2):*\n\n- `- R1 reader: no material finding`\n"
                    "- `- R1: reports not kept`" in text)
        self.expect("and the week's line says it too", True, "**This week:**" in text
                    and text.split("**This week:**")[1].split("\n")[0].count("round lines not read: 2") == 1)

    def test_a_record_with_none_says_zero_and_lists_nothing(self):
        text = week(pr(1, "- R1 reader — a — b"))
        self.expect("zero is said", True, "round lines not read: 0" in text)
        self.expect("and nothing is listed", False, "Round lines not read (" in text)

    def test_a_number_row_in_a_pull_requests_record_is_unread_without_a_heading(self):
        text = week(pr(1, "- R1 reader — a — b\n\n| 2 | 5 | 1 |"))
        self.expect("counted", True, "round lines not read: 1." in text)
        self.expect("and quoted", True, "- `| 2 | 5 | 1 |`" in text)
        self.expect("but not in a note without a round heading", False,
                    "round lines not read: 1" in render(digest(), notes="- a note:\n  | 2 | 5 | 1 |"))

    def test_notes_are_counted_too(self):
        text = render(digest(), notes="- a change:\n  - R1 reader: no material finding")
        self.expect("counted in the notes' line", True, "round lines not read: 1" in text)
        self.expect("and listed", True, "- `- R1 reader: no material finding`" in text)


class RegisterLinks(Cases):
    REGISTERS = """## The problem register

| ID | Problem | Why | Initiative | Raised |
| --- | --- | --- | --- | --- |
| `P-1` | a [doc](../docs/1.4.md#x) problem | because | [CI-1](2.7-x.md#ci-1) | 2026-11-09 |

## The continual improvement register

| ID | Initiative | State | Raised |
| --- | --- | --- | --- |
| `CI-1` | an [outside one](https://example.org/a), [anchor](#here), [root](/x), [mail](mailto:a@b.c) | open, see [the issue](../applications/a.md) | 2026-11-09 |
"""

    def test_relative_link_targets_are_one_folder_deeper(self):
        d = digest()
        d.problems = register_rows(self.REGISTERS, "The problem register")
        d.initiatives = register_rows(self.REGISTERS, "The continual improvement register")
        text = render(d)
        self.expect("a problem's link and its initiative's", True,
                    "a [doc](../../docs/1.4.md#x) problem: [CI-1](../2.7-x.md#ci-1)" in text)
        self.expect("an initiative's state", True, "open, see [the issue](../../applications/a.md)" in text)
        self.expect("absolute, anchor, root and mail links are left", True,
                    "[outside one](https://example.org/a), [anchor](#here), [root](/x), [mail](mailto:a@b.c)" in text)


class EveryRepositoryLandsAndDeletes(Cases):
    """*What landed* and *What was deleted* cover every repository the programme
    watches, and the digest is committed to a public repository (P-8)."""

    PUBLIC = [MergedPullRequest("o/programme", 12, "Fix the thing", ""),
              MergedPullRequest("o/programme", 9, "Another", ""),
              MergedPullRequest("o/dark-portal", 3, "Third", "")]
    @property
    def PRIVATE(self):
        return [MergedPullRequest("o/desk", 7, "SECRET TITLE", "", private=True),
                MergedPullRequest("o/desk", 8, "SECRET TWO", "", private=True)]

    def text(self, prs, removed=None, unread=(), **kw):
        return render(digest(elsewhere=prs, removed=removed or {}, removed_unread=list(unread), **kw))

    def test_the_heading_counts_commits_and_pull_requests_elsewhere(self):
        d = digest(landed=[("abc1234", "a commit")] * 3, elsewhere=self.PUBLIC + self.PRIVATE)
        self.expect("both", True, "## What landed — 3 commits, 5 pull requests elsewhere" in render(d))

    def test_the_other_repositories_pull_requests_are_listed_by_repository(self):
        text = self.text(self.PUBLIC)
        self.expect("each as owner/name#N title, grouped", True,
                    "- o/dark-portal#3 Third\n- o/programme#9 Another\n- o/programme#12 Fix the thing" in text)

    def test_a_private_repository_is_counted_and_nothing_else(self):
        text = self.text(self.PUBLIC + self.PRIVATE, removed={("o/desk", 7): ("secret/path.md",)})
        self.expect("by count", True, "- o/desk: 2 pull request(s) in a private repository, not listed" in text)
        self.expect("no title", False, "SECRET" in text)
        self.expect("no path", False, "secret/path.md" in text)
        self.expect("its removals counted", True, "- o/desk: 1 file(s) removed in a private repository, not listed" in text)

    def test_the_removed_files_are_listed_with_their_pull_request(self):
        text = self.text(self.PUBLIC, removed={("o/programme", 12): ("docs/old.md", "scripts/x.sh"),
                                               ("o/programme", 9): (), ("o/dark-portal", 3): ("a.txt",)})
        self.expect("owner/name#N: path", True,
                    "- o/dark-portal#3: `a.txt`\n- o/programme#12: `docs/old.md`\n- o/programme#12: `scripts/x.sh`" in text)
        self.expect("not nothing", False, "Nothing was removed" in text)

    def test_a_failed_read_is_said_not_read_as_nothing_removed(self):
        text = self.text(self.PUBLIC, unread=[("o/programme", 12)])
        self.expect("said", True, "*Not read:* the files removed by o/programme#12." in text)
        self.expect("not nothing", False, "Nothing was removed" in text)

    def test_a_search_that_did_not_answer_is_said_in_both_sections(self):
        text = render(digest(elsewhere=None, landed=[("abc1234", "a commit")]))
        self.expect("landed", True, "## What landed — 1 commits, pull requests elsewhere not read" in text)
        self.expect("and says so", 2, text.count("*Not read:* the "))
        self.expect("deleted does not claim nothing", False, "Nothing was removed" in text)

    def test_nothing_is_hidden_behind_a_cap(self):
        prs = [MergedPullRequest("o/programme", n, f"t{n}", "") for n in range(1, 61)]
        text = self.text(prs)
        self.expect("all sixty", 60, text.count("- o/programme#"))
        self.expect("no more line", False, "…and" in text)

    def test_a_repository_that_could_not_be_read_is_not_called_private(self):
        text = render(digest(elsewhere=self.PUBLIC, unread_repositories=["o/hidden"]))
        self.expect("under not read in all three sections", 3, text.count("o/hidden"))
        self.expect("not private", False, "private" in text)
        self.expect("the files too", True, "*Not read:* the pull requests of o/hidden, so what they removed." in text)

    def test_the_review_counts_say_which_repositories_were_not_read(self):
        text = render(digest(reviews=[], unread_repositories=["o/hidden", "o/other"]))
        self.expect("said in the review section", True,
                    "*Not read:* the review records of o/hidden, o/other, so this week's counts are not complete."
                    in text.split("### Document reviews")[1])
        self.expect("and not when all were read", False,
                    "the review records of" in render(digest(reviews=[])))

    def test_unread_files_of_private_pull_requests_are_a_count(self):
        text = self.text(self.PUBLIC + self.PRIVATE, unread=[("o/desk", 7), ("o/desk", 8), ("o/programme", 12)])
        self.expect("a count, not the numbers", True,
                    "*Not read:* the files removed by o/programme#12; "
                    "the files removed by 2 pull request(s) in private repositories." in text)
        self.expect("no private number", False, "o/desk#" in text)

    def test_a_private_repositorys_waiting_pull_requests_are_counted_only(self):
        from unittest import mock

        from board import digest as dg, sources
        from board.model import PR_STATE
        waiting = lambda n: RawIssue(n, f"SECRET {n}", "OPEN", "", "PullRequest", {PR_STATE: "Awaiting review"},
                                     (), None, None, frozenset())
        with mock.patch.object(dg.repo, "_git", return_value=""):
            d = dg.build(sources.Snapshot((), 0, 0, 0, True), None, since="2026-10-19",
                         other_prs={"o/desk": [waiting(1), waiting(2)], "o/programme": [waiting(3)]},
                         private_repositories=["o/desk"])
        text = render(d)
        self.expect("counted with the others", True, "**3** things GitHub reports as waiting on you" in text)
        self.expect("by count", True, "- o/desk: 2 pull request(s) in a private repository, not listed" in text)
        self.expect("no title", False, "SECRET 1" in text or "SECRET 2" in text)
        self.expect("a public one is listed", True, "- o/programme#3 SECRET 3" in text)

    def test_nothing_anywhere_still_says_nothing_was_removed(self):
        self.expect("said", True, "Nothing was removed this week." in self.text([]))


class CountMarker(Cases):
    """`(count N)` makes a finding line N material findings."""

    def add(self, text):
        return RoundCount().add(text)

    def test_count_marker_multiplies_a_reviewers_findings(self):
        c = self.add("- R1 reader — x — y (count 5)")
        self.expect("five", ({"reader": 5}, 5), (dict(c.by_reviewer), c.findings))

    def test_count_marker_on_a_shared_finding_credits_each_reviewer(self):
        c = self.add("- R1 reader — x — y (also truth) (count 5)")
        self.expect("each, both, all once", ({"reader": 5, "truth": 5}, 5, 5), (dict(c.by_reviewer), c.both, c.findings))

    def test_count_marker_counts_in_from_a_fix_crossed_resume_and_missed(self):
        c = self.add("- R1 truth — x — y\n"
                     "- R2 reader — x — z (from a fix to R1 truth) (on resume) (missed in R1) (count 3)\n"
                     "- R2 reader — x — w (from a fix to R1 reader) (count 3)\n"
                     "- R2 reader — x — v (from a fix) (count 3)")
        self.expect("counts", (10, 9, 3, 3, 3), (c.findings, c.from_fix, c.crossed, c.on_resume, c.missed))

    def test_count_marker_counts_in_findings_left_out_of_a_rate(self):
        self.expect("no cost line", 4, self.add("- R1 reader — x — y (count 4)").uncosted)
        c = self.add("- R1 reader — x — y\n- R1 truth — x — z (count 4)\n- R1 cost: reader 60k")
        self.expect("a reviewer without a figure", (5, 5, 4), (c.costed_findings, c.found["R1"], c.unfigured))

    def test_count_one_marker_changes_nothing(self):
        text = "- R1 reader — x — y (also truth) (from a fix to R0 truth)\n- R1 cost: reader 60k; truth 90k"
        a, b = self.add(text), self.add(text.replace("(also truth)", "(also truth) (count 1)"))
        self.expect("same", vars(a), vars(b))

    def test_count_marker_leaves_tokens_unchanged(self):
        self.expect("tokens", 150.0, self.add("- R1 reader — x — y (count 9)\n- R1 cost: reader 60k; truth 90k").tokens)

    def test_owner_count_marker_counts_owner_findings(self):
        self.expect("owner", 2, self.add("- owner — 1.5 *x* — y (count 2)").owner)

    def test_malformed_count_markers_are_text_and_counted_unread(self):
        for bad in ["(count 0)", "(count -1)", "(count 2.5)", "(count 1,200)", "(count five)", "(Count 5)",
                    "(count5)", "( count 5 )", "(count 2) (count 3)"]:
            c = self.add(f"- R1 reader — x — y {bad}")
            self.expect(bad, (1, True), (c.findings, c.unread_counts >= 1))
        self.expect("said in the digest", True,
                    "count marker(s) not read" in RoundCount().add("- R1 reader — x — y (count 0)").cost())

    def test_a_word_beginning_count_is_not_a_marker(self):
        c = self.add("- R1 reader — x — y (counted twice)")
        self.expect("one finding, nothing unread", (1, 0), (c.findings, c.unread_counts))

    def test_count_marker_on_a_none_or_cost_line_is_not_read(self):
        c = self.add("- R1 none (count 3)\n- R2 cost: reader 60k (count 3)")
        self.expect("no findings, two unread", (0, 2), (c.findings, c.unread_counts))


class OwnerLines(Cases):
    def test_owner_reviewed_none_and_not_reviewed_are_not_findings(self):
        for line in ["owner — none", "owner — reviewed, none", "owner — not reviewed", "owner — reviewed — none"]:
            self.expect(line, 0, RoundCount().add(f"- R1 reader — x — y\n- {line}").owner)
        self.expect("a finding is", 1, RoundCount().add("- owner — 1.5 *x* — y").owner)
        self.expect("text that holds \"none\" is still a finding", 1,
                    RoundCount().add("- owner — 1.5 r — none of the links work").owner)

    def test_owner_finding_after_merge_counts_as_owner_found(self):
        line = "- owner — 1.5 *x* — y (after merge, 2026-11-01)"
        self.expect("record", 1, RoundCount().add(line).owner)
        self.expect("a bad date still counts", 1, RoundCount().add(line.replace("2026-11-01", "1 Nov")).owner)
        notes = "- Owner's finding on delphside/programme#124, after merge:\n  " + line
        text = render(digest(reviews=[]), notes=notes)
        self.expect("counted from a note in a later week", True, "found by the owner afterwards: 1" in text)
        self.expect("the note is not said to be a change with no pull request", True,
                    "From the notes below (changes with no pull request, and findings after a merge):" in text)
        self.expect("an owner line at the top level joins the note above", 1,
                    render(digest(reviews=[]), notes="- a note\n- owner — reviewed, none").count(CONCLUDE))


PR229 = """R1 reader — 1.5 What is true now — the shallow-clone sentence named a depth that does not reach the rule's commit (also truth)
R1 cost: reader 83k, 85%, 3 runs; truth 72k, 85%, 2 runs
R2 truth — 1.5 What is true now — agents-common sent a reviewer to git log with no shallow-clone caveat
R2 cost: reader 85k, 80%, 3 runs; truth 88k, 85%, 3 runs
R3 none
R3 cost: reader 85k, 85%, 2 runs; truth 87k, 85%, 2 runs
owner — not reviewed"""


class FormsAWriterWrites(Cases):
    """Lines without a leading dash, `none material`, and an owner's bracketed note."""

    def test_a_record_with_no_leading_dashes_reads_as_with_them(self):
        c = RoundCount().add(PR229, rounds=True)
        self.expect("findings", ({"reader": 1, "truth": 2}, 2, 0, 3, [], 500),
                    (dict(c.by_reviewer), c.findings, c.owner, c.cost_lines, c.unread_lines, c.tokens))
        dashed = "\n".join("- " + line for line in PR229.splitlines())
        self.expect("the same as with dashes", RoundCount().add(dashed).summary(), c.summary())

    def test_each_dashless_pattern_is_read(self):
        for line in ["R1 reader — x — y", "R1 cost: reader 5k", "R3 none", "owner — not reviewed", "doc: docs/a.md; type rule"]:
            self.expect(line, True, digest_reads(line))
            self.expect(line + " is not unread", [], unread_round_lines(line))

    def test_a_dashless_round_line_is_not_a_new_note_record(self):
        notes = "- abc1234 rounds:\nR1 reader — x — y\nR1 cost: reader 5k\nowner — none\n- def5678 rounds:\nR1 none"
        self.expect("two", 2, len(note_records(notes)))
        rows, without, _ = documents("doc: docs/a.md; type rule\nR1 none", "w")
        self.expect("a dashless doc: line is a row", 1, len(rows))

    def test_a_prose_line_opening_with_a_round_is_not_shaped_like_one(self):
        for prose in ["R1 found nothing.", "R1 is each document's two reviews plus two resumed checks.",
                      "R11's two findings were both from a fix."]:
            self.expect(prose, [], unread_round_lines(prose))

    def test_a_dashless_line_shaped_like_a_round_line_is_counted(self):
        for line in ["R1 reader x — y", "R2 — something"]:
            self.expect(line, [line], unread_round_lines(line))

    def test_none_material_is_none(self):
        for line in ["- R1 reader — none material (minor: the preview bullet could be trimmed)",
                     "- R3 change-reviewer — none material", "R2 reader — none material; one minor thing",
                     "- R1 reader — none", "- R1 — none material", "R1 — none material (minor)"]:
            c = RoundCount().add(line)
            self.expect(line, (0, 0), (c.findings, c.owner))
            self.expect(line + " is read", True, digest_reads(line))
        self.expect("a round with only these is not unread", [], unread_round_lines("- R1 — none material"))
        self.expect("none of is a finding", 1, RoundCount().add("- R1 reader — none of the links work").findings)

    def test_an_owner_line_with_a_bracketed_note_is_no_finding(self):
        for line in ["- owner — not reviewed (rules agreed in the chat)", "- owner — reviewed, none (the rules were agreed)",
                     "owner — not reviewed (a) (b)"]:
            self.expect(line, 0, RoundCount().add(line).owner)
        self.expect("a count", 2, RoundCount().add("- owner — 1.5 *x* — y (count 2)").owner)
        self.expect("a date", 1, RoundCount().add("- owner — 1.5 *x* — y (after merge, 2026-11-20)").owner)


def digest_reads(line):
    from board.digest import readable
    return readable(line)


GOOD = """None owed: x"""


def record(text):
    return "Intro\n\n## Review rounds\n\n" + text + "\n\n---\n"


def from_docs_1_1():
    doc = (Path(__file__).resolve().parents[3] / "docs" / "1.1-programme-tooling.md").read_text()
    return re.findall(r"```text\n(.*?)```", doc, re.S)


class RecordProblems(Cases):
    """The check of a pull request body's *Review rounds* section."""

    GOOD = ("- doc: docs/1.5.md; type rule; words 100; change applied; lines 3; places 1; last review never; terms added 0\n"
            "- R1 reader — x — y\n- R1 cost: reader 5k, 80%\n- R2 none\n- R2 cost: reader 4k\n- owner — not reviewed")

    def problems(self, text):
        return record_problems(record(text))

    def has(self, text, fragment):
        found = [p for p in self.problems(text) if fragment in p]
        self.assertTrue(found, f"{fragment!r} not in {self.problems(text)}")
        return found

    def test_a_good_record_has_none(self):
        self.expect("none", [], self.problems(self.GOOD))

    def test_the_docs_1_1_examples_have_none(self):
        blocks = from_docs_1_1()
        self.assertGreaterEqual(len(blocks), 2)
        for block in blocks[:2]:
            self.expect("example", [], self.problems(block))

    def test_none_owed_has_none_whatever_else(self):
        self.expect("none owed", [], record_problems("## Review rounds\n\nNone owed: a record"))
        self.expect("with a dash", [], record_problems("## Review rounds\n\n- None owed: a record\n\nprose"))

    def test_no_section_or_an_empty_one(self):
        self.expect("no section", 1, len(record_problems("Just a body")))
        self.expect("empty", 1, len(record_problems("## Review rounds\n\n---\n")))
        self.expect("none body", 1, len(record_problems(None)))

    def test_no_line_the_digest_reads(self):
        self.expect("one for the line", 1, len(self.has("Round 1 found some things.", "no line of the record")))

    def test_a_round_shaped_line_not_read_is_quoted(self):
        self.has(self.GOOD + "\n- R9 reader found something", "- R9 reader found something")

    def test_a_heading_that_is_not_level_4(self):
        for hashes in ("###", "#####", "######"):
            self.has(self.GOOD + f"\n\n{hashes} docs/x.md\n- R1 none", f"level {len(hashes)}")
        self.expect("level 4 is fine", [], [p for p in self.problems(self.GOOD + "\n\n#### docs/x.md\n- doc: docs/x.md; type rule; words 1; change applied; lines 0; places 0; last review never; terms added 0") if "level" in p])

    def test_a_document_with_no_doc_line_is_named(self):
        text = ("- R1 cost: change 5k\n\n#### docs/a.md\n- doc: docs/a.md; type rule; words 1; change applied; lines 0; places 0; last review never; terms added 0\n"
                "- R1 none\n\n#### docs/b.md\n- R1 none\n- owner — none")
        self.expect("b only", 1, len(self.has(text, "docs/b.md")))
        self.expect("a not", [], [p for p in self.problems(text) if "docs/a.md" in p])

    def test_a_record_with_rounds_and_no_heading_and_no_doc_line(self):
        self.has("- R1 none\n- R1 cost: reader 5k\n- owner — none", "no heading and no doc: line")

    def test_doc_fields_not_read_are_counted(self):
        self.has(self.GOOD.replace("words 100", "words 1,000"), "doc: fields not read: 1")

    def test_a_round_with_no_cost_line_is_named(self):
        text = self.GOOD.replace("- R2 cost: reader 4k\n", "")
        self.expect("R2", 1, len(self.has(text, "no cost line for round R2")))
        self.expect("two", 1, len(self.has(text.replace("- R2 none", "- R2 none\n- R3 none"), "round R2, R3")))

    def test_no_cost_line_at_all(self):
        text = "- doc: docs/a.md; type rule; words 1; change applied; lines 0; places 0; last review never; terms added 0\n- R1 none\n- owner — none"
        self.expect("one", 1, len(self.has(text, "no cost line")))
        self.expect("no round is named", [], [p for p in self.problems(text) if "for round" in p])

    def test_no_owner_line(self):
        self.has(self.GOOD.replace("\n- owner — not reviewed", ""), "no owner line")

    def test_cost_figures_and_counts_not_read(self):
        self.has(self.GOOD.replace("reader 5k, 80%", "reader 5000"), "cost figure")
        self.has(self.GOOD.replace("- R1 reader — x — y", "- R1 reader — x — y (count two)"), "marker")
        self.has(self.GOOD.replace("- R2 none", "- R2 none (count 3 )"), "marker")

    def test_a_document_with_no_cost_line_under_its_heading_is_named(self):
        doc = "- doc: docs/{0}.md; type {1}; words 1; change applied; lines 0; places 0; last review never; terms added 0\n"
        text = ("#### docs/a.md\n" + doc.format("a", "rule") + "- R1 reader — x — y\n- R1 cost: reader 5k; truth 6k\n\n"
                "#### docs/b.md\n" + doc.format("b", "rule") + "- R1 truth — x — z\n\n- owner — none")
        self.expect("b", ["no cost line under docs/b.md for round R1"],
                    [p for p in self.problems(text) if "cost line" in p])
        code = "- R1 cost: change 3k\n\n" + text.replace("b.md; type rule", "b.md; type code")
        self.expect("a code file's cost line is the record's", [],
                    [p for p in self.problems(code) if "cost line" in p])
        self.expect("and is still owed", ["no cost line under docs/b.md for round R1"],
                    [p for p in self.problems(text.replace("b.md; type rule", "b.md; type code")) if "cost line" in p])
        self.expect("the record's own cost line counts for every heading", [],
                    [p for p in self.problems("- R1 cost: change 5k\n\n" + text) if "cost line" in p])

    def test_the_record_s_own_rounds_need_their_cost_lines(self):
        doc = "- doc: docs/a.md; type rule; words 1; change applied; lines 0; places 0; last review never; terms added 0\n"
        text = ("- R1 change — 1.10 x — a finding spanning files\n- R2 none\n- R1 cost: change 5k\n\n"
                "#### docs/a.md\n" + doc + "- R1 none\n- R1 cost: reader 5k\n\n- owner — none")
        self.expect("R2", ["no cost line for round R2"], [p for p in self.problems(text) if "cost line" in p])

    def test_rounds_under_a_code_file_with_no_cost_line_anywhere(self):
        text = ("- R1 change — x — y\n\n#### scripts/a.py\n- doc: scripts/a.py; type code; words 1; change code; "
                "lines 0; places 0; last review never; terms added 0\n- R1 change — x — z\n\n- owner — none")
        self.expect("none", ["the record has rounds and no cost line"],
                    [p for p in self.problems(text) if "cost line" in p])

    def test_a_code_file_s_own_cost_line_counts(self):
        text = ("#### scripts/a.py\n- doc: scripts/a.py; type code; words 5; change code; lines 1; places 1; "
                "last review never; terms added 0\n- R1 change — x — z\n- R1 cost: change 5k\n\n- owner — none")
        self.expect("none", [], [p for p in self.problems(text) if "cost line" in p])

    def test_cost_lines_under_a_heading_with_no_doc_line_are_the_record_s(self):
        text = ("- R1 reader — x — y\n- R2 none\n\n#### rules: three documents\n"
                "- R1 cost: reader 5k\n- R2 cost: reader 4k\n\n- owner — none")
        problems = self.problems(text)
        self.expect("no cost message", [], [p for p in problems if "cost line" in p])
        self.expect("the heading is reported", 1, len([p for p in problems if "no doc: line" in p]))

    def test_a_finding_by_a_reviewer_the_digest_does_not_know(self):
        text = self.GOOD.replace("- R2 none\n", "- R2 none — the fix to R1 holds\n")
        self.has(text, "a reviewer the digest does not know (none;")
        self.has(self.GOOD.replace("R1 reader", "R1 change-reviewer"), "(change-reviewer;")
        self.expect("none material by any name is no finding", [],
                    [p for p in self.problems(self.GOOD.replace("- R2 none\n", "- R2 change-reviewer — none material\n"))
                     if "does not know" in p])

    def test_several_doc_lines_with_no_heading(self):
        doc = "- doc: docs/{0}.md; type rule; words 1; change applied; lines 0; places 0; last review never; terms added 0\n"
        self.has(doc.format("b") + self.GOOD, "2 doc: lines and no #### heading")
        self.has(doc.format("b") + self.GOOD + "\n\n```text\n#### eg\n```", "2 doc: lines and no #### heading")

    def test_an_also_marker_naming_an_unknown_reviewer(self):
        self.has(self.GOOD.replace("R1 reader — x — y", "R1 reader — x — y (also chnage)"), "(chnage;")

    def test_a_finding_by_a_reviewer_its_cost_line_gives_no_figure(self):
        text = self.GOOD.replace("- R1 reader — x — y\n", "- R1 reader — x — y\n- R1 truth — x — z\n")
        self.has(text, "cost line gives no figure for: 1")

    def test_a_second_or_capitalised_reviewer_is_checked(self):
        self.has(self.GOOD.replace("R1 reader — x", "R1 reader and R1 chnage — x"), "(chnage;")
        self.expect("capitalised is known", [],
                    [p for p in self.problems(self.GOOD.replace("R1 reader — x", "R1 Reader — x")) if "does not know" in p])

    def test_a_fenced_heading_does_not_split_the_record_s_cost_lines(self):
        text = self.GOOD + "\n\n```text\n#### docs/eg.md\n- R3 reader — x — y\n```"
        self.expect("fenced", [], [p for p in self.problems(text) if "cost line" in p])

    def test_a_record_s_none_round_is_costed_by_its_documents(self):
        doc = "- doc: docs/{0}.md; type rule; words 1; change applied; lines 0; places 0; last review never; terms added 0\n"
        block = ("#### docs/{0}.md\n" + doc + "- R1 reader — x — y\n- R1 cost: reader {1}k; truth 6k\n"
                 "- R2 cost: reader {1}k; truth 7k\n\n")
        text = "- R2 none\n\n" + block.format("a", 5) + block.format("b", 8) + "- owner — reviewed, none"
        self.expect("none", [], [p for p in self.problems(text) if "cost line" in p])
        self.has(re.sub(r"- R2 cost: reader \dk; truth 7k\n", "", text), "no cost line for round R2")

    def test_a_heading_in_a_code_fence_is_not_flagged(self):
        text = self.GOOD + "\n\n```text\n### not a heading\n```"
        self.expect("fenced", [], [p for p in self.problems(text) if "heading of level" in p])

    def test_programme_229_reads_but_has_no_doc_line(self):
        found = record_problems("## Review rounds\n\n" + PR229)
        self.expect("only the doc: line", ["the record has rounds and no heading and no doc: line"], found)


class RecordedOnOwnerFormsCostRepeatsAndMinor(Cases):
    """The W49 digest's lesson 3 and the owner's two rules of 2026-11-30: a
    record kept on another pull request, an owner line in neither of 1.1's
    forms, a cost line written under two headings and minor findings on a
    finding line."""

    DOC = "- doc: docs/{0}.md; type rule; words 1; change applied; lines 0; places 0; last review never; terms added 0\n"

    def problems(self, text):
        return record_problems(record(text))

    def test_recorded_on_another_pull_request_counts_nothing_and_is_not_unparsed(self):
        prs = [pr(1, "Recorded on delphside/programme#261"),
               pr(2, "- Recorded on delphside/tile-lite-elite#642: one review of both")]
        self.expect("not a record of its own", [], review_rounds(prs))
        self.expect("not unparsed", [], unparsed(prs))
        self.expect("not unrecorded", [], unrecorded(prs))

    def test_recorded_on_is_accepted_by_the_check(self):
        self.expect("bare", [], record_problems("## Review rounds\n\nRecorded on delphside/programme#261"))
        self.expect("with a reason", [],
                    record_problems("## Review rounds\n\n- Recorded on o/p#2: one review of both pull requests"))

    def test_recorded_on_without_owner_repo_and_number_is_warned(self):
        for bad in ("Recorded on #261", "Recorded on programme#261", "Recorded on the other pull request",
                    "Recorded on o/p#0", "Recorded on o/p#2abc"):
            found = record_problems("## Review rounds\n\n" + bad)
            self.expect(bad, True, any("Recorded on" in p for p in found))
            self.expect(bad + ": listed as unparsed", [("o/p", 1, "a change")], unparsed([pr(1, bad)]))
        rounds = "Recorded on #261\n\n" + RecordProblems.GOOD.replace("owner — not reviewed", "owner — change agreed")
        found = record_problems("## Review rounds\n\n" + rounds)
        self.expect("the record's other faults are reported too", (True, True),
                    (any("Recorded on" in p for p in found), any("owner line" in p for p in found)))
        self.expect("and its rounds are counted", 1, len(review_rounds([pr(1, rounds)])))

    def test_an_owner_line_in_neither_form_is_no_finding(self):
        for line in ("owner — rule wording agreed in the chat", "owner — change agreed in the chat"):
            self.expect(line, 0, RoundCount().add("- R1 reader — x — y\n- " + line).owner)
        self.expect("the finding form still counts", 1, RoundCount().add("- owner — 1.5 *x* — y").owner)
        for line in ("owner — not reviewed — rule agreed in the chat", "owner — change agreed (see 1.5 — x)",
                     "owner — reviewed — none — a later note", "owner — not reviewed (agreed) — x",
                     "owner — Not reviewed — x", "owner — not reviewed, rule agreed — later",
                     "owner — not reviewed: rule agreed — x", "owner — none yet — x"):
            self.expect(line, 0, RoundCount().add("- " + line).owner)
        for line in ("owner — reviewed — none", "owner — none", "owner — reviewed, none (rules agreed)"):
            self.expect(line + " is none", 0, RoundCount().add("- " + line).owner)
        for line in ("owner — 1.5 —", "owner — — y", "owner — 1.5—y"):
            self.expect(line + " is no finding", 0, RoundCount().add("- " + line).owner)
        c = RoundCount().add("- owner — change agreed (count two)")
        self.expect("a count marker on a line that is no finding is not read", (0, 1), (c.owner, c.unread_counts))
        self.expect("a rule opening with a word that begins none counts", 1,
                    RoundCount().add("- owner — nonesuch — x").owner)
        self.expect("a finding in brackets counts", 1, RoundCount().add("- owner — 1.5 — (a missing link)").owner)
        self.expect("with a count", 2, RoundCount().add("- owner — 1.5 *x* — y (count 2)").owner)

    def test_an_owner_line_in_neither_form_is_warned(self):
        good = RecordProblems.GOOD
        for line in ("owner — rule wording agreed in the chat", "owner — change agreed in the chat",
                     "owner — not reviewed — rule agreed in the chat"):
            found = [p for p in self.problems(good.replace("owner — not reviewed", line)) if "owner line" in p]
            self.expect(line, 1, len(found))
        for line in ("owner — not reviewed", "owner — reviewed, none", "owner — not reviewed (rule agreed in the chat)",
                     "owner — 1.5 *x* — y", "owner — 1.5 *x* — y (after merge, 2026-11-20)"):
            self.expect(line, [], [p for p in self.problems(good.replace("owner — not reviewed", line))
                                   if "owner line" in p])

    def test_a_cost_line_written_under_two_headings_is_warned(self):
        block = "#### docs/{0}.md\n" + self.DOC + "- R1 reader — x — y\n- R1 cost: reader 5k; truth 6k\n\n"
        text = block.format("a") + block.format("b") + "- owner — none"
        self.expect("once", 1, len([p for p in self.problems(text) if "cost line" in p and "twice" in p]))
        other = text.replace("reader 5k; truth 6k\n\n#### docs/b", "reader 7k; truth 6k\n\n#### docs/b")
        self.expect("different figures", [], [p for p in self.problems(other) if "twice" in p])
        record_own = "- R1 cost: reader 5k; truth 6k\n\n" + block.format("a") + "- owner — none"
        self.expect("the record's own and a heading's", 1,
                    len([p for p in self.problems(record_own) if "twice" in p]))
        spaced = text.replace("- R1 cost: reader 5k; truth 6k\n\n#### docs/b", "- R1 cost: reader 5k;  truth 6k\n\n#### docs/b")
        self.expect("spacing apart", 1, len([p for p in self.problems(spaced) if "twice" in p]))
        no_k = text.replace("reader 5k; truth 6k", "2 agents")
        self.expect("a line with no figure in k", [], [p for p in self.problems(no_k) if "twice" in p])
        fenced = text.replace(block.format("b"), "```text\n" + block.format("b") + "```\n")
        self.expect("the check ignores a fenced example", [], [p for p in self.problems(fenced) if "twice" in p])

    def test_minor_on_a_finding_line_is_warned(self):
        good = RecordProblems.GOOD
        for line in ("- R1 reader — x — minor findings: a, b, c (count 3)", "- R1 reader — x — a typo (minor)",
                     "- R1 reader (minor) — x — y"):
            found = [p for p in self.problems(good.replace("- R1 reader — x — y", line)) if "minor" in p]
            self.expect(line, 1, len(found))
        self.expect("none material with a minor note is fine", [],
                    [p for p in self.problems(good.replace("- R2 none", "- R2 reader — none material (minor: a typo)"))
                     if "minor" in p])
        self.expect("a fenced example is fine", [],
                    [p for p in self.problems(good + "\n\n```text\n- R1 reader — x — a typo (minor)\n```") if "minor" in p])
        self.expect("a fenced owner example is fine", [],
                    [p for p in self.problems(good + "\n\n```text\n- owner — change agreed\n```") if "owner line" in p])
        self.expect("a second reviewer's minor grade is fine", [],
                    [p for p in self.problems(good.replace("x — y", "x — y (also truth, minor)")) if "minor" in p])
        self.expect("a word holding minor is fine", [],
                    [p for p in self.problems(good.replace("x — y", "x — the minority rule")) if "minor" in p])

    def test_programme_262_case(self):
        # #262: five minor findings on one finding line, counted as five material.
        text = RecordProblems.GOOD.replace("- R1 reader — x — y",
                                           "- R1 truth — 1.5 — minor findings: a; b; c; d; e (count 5)")
        self.expect("warned", True, any("minor" in p for p in self.problems(text)))


DOCLINE = "- doc: docs/a.md; type rule; words 5; change applied; lines 1; places 1; last review never; terms added 0\n"


class OwesNoRoundsByFiles(Cases):
    """A pull request with no *Review rounds* section whose changed files all owe
    none (docs/1.1 *what owes none*) is no finding and is not unrecorded; the
    files come from the programme file's `review_record` and `programme.submodule`."""

    NO_SECTION = "Just a body"
    MISSING = "there is no Review rounds section, or it is empty"

    def test_records_and_change_documents_owe_none(self):
        for files in (["records/2.4-weekly-digest/PRG_WD_2026_W50.md"],
                      ["applications/tile-lite-elite/3.1.6-profile.md", "records/2.3-activity-log.csv"]):
            self.expect(str(files), [], record_problems(self.NO_SECTION, files))
            self.expect("empty section too", [], record_problems("## Review rounds\n\n---\n", files))
            self.expect("and not unrecorded", [], unrecorded([pr(1, "")], {("o/p", 1): tuple(files)}))

    def test_a_pin_move_owes_none(self):
        self.expect("the submodule path alone", [], record_problems(self.NO_SECTION, ["programme"]))
        self.expect("unrecorded leaves it out", [], unrecorded([pr(1, "")], {("o/p", 1): ("programme",)}))
        self.expect("a path under it is not the pin", 1, len(record_problems(self.NO_SECTION, ["programme/docs/1.1.md"])))

    def test_a_runbook_under_applications_still_owes_a_record(self):
        files = ["applications/x/3.1.9-runbook-restore.md"]
        found = record_problems(self.NO_SECTION, files)
        self.expect("warned, naming it", True, len(found) == 1 and files[0] in found[0])
        self.expect("unrecorded keeps it", [1], [n for _, n, _ in unrecorded([pr(1, "")], {("o/p", 1): tuple(files)})])
        self.expect("case does not matter", 1, len(record_problems(self.NO_SECTION, ["records/Runbook.md"])))

    def test_one_file_that_owes_a_record_makes_the_pull_request_owe_one(self):
        files = ["records/a.md", "docs/1.1-programme-tooling.md", "scripts/board/digest.py", "docs/1.5.md", "README.md"]
        found = record_problems(self.NO_SECTION, files)
        self.expect("one finding", 1, len(found))
        self.expect("names the files that owe, up to three", True,
                    found[0].count("docs/1.1") == 1 and "scripts/board/digest.py" in found[0] and "docs/1.5.md" in found[0]
                    and "README.md" not in found[0] and "records/a.md" not in found[0])
        self.expect("unrecorded keeps it", [1], [n for _, n, _ in unrecorded([pr(1, "")], {("o/p", 1): tuple(files)})])

    def test_no_files_do_not_owe_none(self):
        self.expect("an empty list", [self.MISSING], record_problems(self.NO_SECTION, []))
        self.expect("unrecorded keeps it", [1], [n for _, n, _ in unrecorded([pr(1, "")], {("o/p", 1): ()})])

    def test_files_not_known_change_nothing(self):
        self.expect("none", [self.MISSING], record_problems(self.NO_SECTION))
        self.expect("none given", [self.MISSING], record_problems(self.NO_SECTION, None))
        self.expect("unrecorded without files", [1], [n for _, n, _ in unrecorded([pr(1, "")])])
        self.expect("a pull request whose files were unread stays unrecorded", [1, 2],
                    [n for _, n, _ in unrecorded([pr(1, ""), pr(2, "")], {("o/p", 3): ("records/a.md",)})])

    def test_a_section_is_judged_whatever_the_files(self):
        self.expect("a good record with code files", [], record_problems(record(RecordProblems.GOOD), ["scripts/a.py"]))
        self.expect("a bad one with records", True,
                    bool(record_problems(record("- R1 reader — x — y"), ["records/a.md"])))

    def test_the_setting_is_read_from_the_programme_file(self):
        from board import profile
        self.expect("prefixes", ["records/", "applications/"],
                    profile.programme_file().strings("review_record.owes_none_prefixes"))


class AlsoWithSeveralReviewers(Cases):
    """`(also truth, change)` credits each known reviewer in it, and the first
    word whatever it is; other words are notes."""

    def test_every_known_reviewer_is_credited(self):
        c = RoundCount().add("- R1 reader — x — y (also truth, change)\n- R1 cost: reader 5k, truth 5k, change 5k")
        self.expect("by reviewer", {"reader": 1, "truth": 1, "change": 1}, dict(c.by_reviewer))
        self.expect("one finding, found by both", (1, 1), (c.findings, c.both))
        self.expect("found per reviewer", (1, 1, 1, 0), (c.found["reader"], c.found["truth"], c.found["change"], c.unfigured))

    def test_a_note_is_not_a_reviewer(self):
        c = RoundCount().add("- R1 reader — x — y (also truth, minor)")
        self.expect("only truth", {"reader": 1, "truth": 1}, dict(c.by_reviewer))
        c = RoundCount().add("- R1 reader — x — y (also truth, a note, owner)")
        self.expect("neither a note nor the owner", {"reader": 1, "truth": 1}, dict(c.by_reviewer))

    def test_the_check_reads_each_and_still_strips_the_marker(self):
        body = lambda marker: record(RecordProblems.GOOD.replace("x — y", "x — y " + marker)
                                     .replace("reader 5k, 80%", "reader 5k, truth 5k, change 5k"))
        self.expect("all known", [], record_problems(body("(also truth, change)")))
        self.expect("minor is not a warning", [], record_problems(body("(also truth, minor)")))
        found = record_problems(body("(also chnage, truth)"))
        self.expect("an unknown first word is still warned", True, any("(chnage;" in p for p in found))
        found = record_problems(body("(also truth, chnage)"))
        self.expect("a later unknown word is a note", [], found)
        self.expect("minor outside the marker is warned", True,
                    any("minor" in p for p in record_problems(body("(also truth) minor"))))


class AlsoOnlyInMarkers(Cases):
    PROSE = "- R1 reader — 1.5 *One home* — the rule (stated in 1.2; also 1.4) is copied (from a fix to R1 truth)"

    def test_prose_in_the_text_is_no_marker(self):
        c = RoundCount().add(self.PROSE)
        self.expect("credits only its reviewer", {"reader": 1}, dict(c.by_reviewer))
        self.expect("and gives no warning", [], [p for p in record_problems(record(
            RecordProblems.GOOD.replace("- R1 reader — x — y", self.PROSE))) if "also" in p or "1.4" in p])
        prose2 = "- R1 reader — x — the rule (also 1.4) is copied"
        self.expect("an `(also …)` in the text", {"reader": 1}, dict(RoundCount().add(prose2).by_reviewer))

    def test_a_trailing_also_inside_a_parenthesis_credits_only_a_known_reviewer(self):
        line = "- R1 reader — x — the rule is copied (stated in 1.2; also 1.4)"
        self.expect("credits nobody else", {"reader": 1}, dict(RoundCount().add(line).by_reviewer))
        self.expect("no warning", [], [p for p in record_problems(record(
            RecordProblems.GOOD.replace("- R1 reader — x — y", line))) if "also" in p or "1.4" in p])
        line = "- R1 reader — x — y (from a fix to R1 reader; also truth)"
        self.expect("a known reviewer is credited", {"reader": 1, "truth": 1}, dict(RoundCount().add(line).by_reviewer))
        self.expect("and warned", True, any("inside another marker" in p for p in record_problems(record(
            RecordProblems.GOOD.replace("- R1 reader — x — y", line)))))
        line = "- R1 reader — x — y (also chnage)"
        self.expect("a plain also with an unknown word still credits it", {"reader": 1, "chnage": 1},
                    dict(RoundCount().add(line).by_reviewer))
        self.expect("and draws the unknown-reviewer warning", True, any("(chnage;" in p for p in record_problems(
            record(RecordProblems.GOOD.replace("- R1 reader — x — y", line)))))

    def test_trailing_and_leading_markers_still_read(self):
        for line in ("- R1 reader — x — y (also truth)", "- R1 reader — x — y (from a fix to R1 truth) (also truth)",
                     "- R1 reader (also truth) — x — y", "- R1 reader — x — the rule (stated) is copied (also truth)"):
            self.expect(line, {"reader": 1, "truth": 1}, dict(RoundCount().add(line).by_reviewer))


class AlsoInsideAnotherMarker(Cases):
    FIX = "- R3 change — x — y (from a fix to R3 reader; also truth)"

    def test_the_fix_target_stops_at_the_semicolon_and_the_also_is_read(self):
        c = RoundCount().add("- R3 change — x — y (from a fix to R3 reader; also truth)\n- R3 cost: change 5k, truth 5k")
        self.expect("by reviewer", {"change": 1, "truth": 1}, dict(c.by_reviewer))
        self.expect("found per reviewer", (1, 1), (c.found["change"], c.found["truth"]))
        self.expect("crossed against {reader}", (1, 1), (c.from_fix, c.crossed))
        c = RoundCount().add("- R3 reader — x — y (from a fix to R3 reader; also truth)")
        self.expect("both, and not crossed by the reviewer it was fixed from", (1, 0), (c.both, c.crossed))
        c = RoundCount().add("- R3 truth — x — y (from a fix to R3 reader; also change)")
        self.expect("the also does not join the fix target", (1, 1), (c.from_fix, c.crossed))

    def test_it_is_warned(self):
        found = record_problems(record(RecordProblems.GOOD.replace("- R1 reader — x — y", self.FIX)))
        self.expect("one warning, quoting the line", 1, len([p for p in found if "inside another marker" in p]))
        self.expect("with the form", True, any("write it as its own `(also …)` marker: " + self.FIX in p for p in found))
        good = RecordProblems.GOOD.replace("- R1 reader — x — y", "- R1 reader — x — y (from a fix to R3 reader) (also truth)")
        good = good.replace("reader 5k, 80%", "reader 5k, truth 5k")
        self.expect("its own marker is fine", [], record_problems(record(good)))

    def test_minor_in_it_is_not_a_finding_of_minor(self):
        found = record_problems(record(RecordProblems.GOOD.replace(
            "x — y", "x — y (from a fix to R3 reader; also truth, minor)")))
        self.expect("only the inside warning", 1, len([p for p in found if "inside another" in p]))
        self.expect("no minor warning", [], [p for p in found if "says minor" in p])


class RecordedOnWithItsOwnLines(Cases):
    """`Recorded on X` followed by lines the digest reads is this pull request's
    own record, its cost lines on X."""

    OWN = ("Recorded on o/p#9\n\n" + DOCLINE + "- R1 reader — x — y (also truth)\n- R1 none\n- R2 truth — x — z\n"
           "- owner — not reviewed")

    def test_the_digest_says_which_files_were_unread(self):
        text = render(digest(unrecorded=[("o/p", 4, "t")], changed_unread=[("o/p", 4)]))
        self.expect("named", True, "*Not read:* the changed files of o/p#4" in text)
        self.expect("the label", True, "and with files that owe a record or are unread: o/p#4." in text)

    def test_it_is_a_record_with_costed_findings(self):
        prs = [pr(1, self.OWN)]
        self.expect("a record of its own", 1, len(review_rounds(prs)))
        self.expect("not unparsed, not unrecorded", ([], []), (unparsed(prs), unrecorded(prs)))
        c = RoundCount().add(self.OWN, rounds=True)
        self.expect("costed", (2, 2, 0, 0), (c.findings, c.costed_findings, c.uncosted, c.unfigured))
        self.expect("by round", (1, 1), (c.found["R1"], c.found["R2"]))
        self.expect("by reviewer", ({"reader": 1, "truth": 2}, 1, 2), (dict(c.by_reviewer), c.found["reader"], c.found["truth"]))
        self.expect("no cost line of its own", 0, c.cost_lines)

    def test_findings_outside_a_recorded_on_record_stay_uncosted(self):
        c = RoundCount().add("- R1 reader — x — y")
        self.expect("uncosted", (0, 1), (c.costed_findings, c.uncosted))
        c = RoundCount().add(self.OWN)
        self.expect("a record not read as a pull request's section too", (0, 2), (c.costed_findings, c.uncosted))

    def test_the_check_asks_for_no_cost_line_and_no_figure(self):
        found = record_problems("## Review rounds\n\n" + self.OWN)
        self.expect("nothing", [], found)

    def test_the_check_reads_it_like_any_record(self):
        found = record_problems("## Review rounds\n\n" + self.OWN.replace("- owner — not reviewed\n", "").replace("\n- owner — not reviewed", ""))
        self.expect("an owner line is still asked for", ["there is no owner line"], found)
        found = record_problems("## Review rounds\n\n" + self.OWN.replace("(also truth)", "(also chnage)"))
        self.expect("and an unknown reviewer is found", True, any("chnage" in p for p in found))

    def test_a_cost_line_of_its_own_is_warned(self):
        found = record_problems("## Review rounds\n\n" + self.OWN + "\n- R1 cost: reader 5k\n- R2 cost: truth 5k")
        self.expect("one warning naming the pull request", 1,
                    len([p for p in found if "recorded on o/p#9 has a cost line of its own" in p]))
        self.expect("saying why", True, any("would count twice" in p for p in found))
        self.expect("and no missing-cost finding", [], [p for p in found if "no cost line" in p])

    def test_only_the_opening_is_unchanged(self):
        for text in ("Recorded on o/p#9", "Recorded on o/p#9: one review of both pull requests, costed there"):
            prs = [pr(1, text)]
            self.expect("counts nothing", ([], [], []), (review_rounds(prs), unparsed(prs), unrecorded(prs)))
            self.expect("no finding", [], record_problems("## Review rounds\n\n" + text))


class TheReferenceReviewer(Cases):
    ROUND0 = (DOCLINE + "- R0 reference — 1.5 *One home* — the fact is written twice\n- R0 none\n"
              "- R0 cost: reference 120k, 85%, 4 runs\n- R1 none\n- R1 cost: reader 5k\n- owner — not reviewed")

    def test_it_is_a_known_reviewer(self):
        self.expect("known", True, "reference" in REVIEWERS)
        self.expect("none is read as one of the digest's own lines", True, readable("- R0 none"))

    def test_round_0_parses_everywhere_a_round_does(self):
        c = RoundCount().add(self.ROUND0, rounds=True)
        self.expect("finding", ({"reference": 1}, 1, 0, 0), (dict(c.by_reviewer), c.findings, c.uncosted, c.unfigured))
        self.expect("cost", ({"R0": 120.0, "reference": 120.0, "R1": 5.0, "reader": 5.0}, 2),
                    (dict(c.spent), c.cost_lines))
        self.expect("found", (1, 1), (c.found["R0"], c.found["reference"]))
        self.expect("no line unread", [], c.unread_lines)
        self.expect("by round, R0 first", True, c.value().index("R0 ") < c.value().index("R1 "))
        c = RoundCount().add("- R0 none\n- R0 cost: reference 120k, 4 runs", rounds=True)
        self.expect("a round 0 none and a cost line with no estimate are read", ({"R0": 120.0, "reference": 120.0}, 0, 0, 0),
                    (dict(c.spent), c.unread_costs, c.unread_figures, len(c.unread_lines)))

    def test_the_check_has_none_for_a_round_0_record(self):
        self.expect("none", [], record_problems("## Review rounds\n\n" + self.ROUND0))
        text = self.ROUND0.replace("- R0 cost: reference 120k, 85%, 4 runs\n", "")
        self.expect("a round 0 without cost is asked for it", ["no cost line for round R0"],
                    [p for p in record_problems("## Review rounds\n\n" + text) if "cost" in p])
        self.expect("by an unfigured reviewer", True,
                    any("no figure" in p for p in record_problems(
                        "## Review rounds\n\n" + self.ROUND0.replace("reference 120k", "reader 120k"))))

    def test_round_0_under_a_document_heading(self):
        text = ("- R0 cost: reference 30k\n- R1 cost: reader 4k\n\n#### docs/a.md\n" + DOCLINE
                + "- R0 reference — 1.5 — x\n- R0 none\n\n#### docs/b.md\n" + DOCLINE.replace("a.md", "b.md")
                + "- R0 none\n- R1 none\n- owner — not reviewed\n")
        rows, lacking, unread = documents(text, "o/p#1")
        self.expect("findings by document", [1, 0], [r.findings for r in rows])
        self.expect("rounds of each document", [0, 1], [r.rounds for r in rows])
        self.expect("no fault", [], record_problems("## Review rounds\n\n" + text))


if __name__ == "__main__":
    unittest.main()
