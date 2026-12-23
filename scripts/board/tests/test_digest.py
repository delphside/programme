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

No network: canned counts and issues, and the review model's own records
(`board/review.py`), built in the test."""

import collections
import unittest

from pathlib import Path

from board import owes, review
from board.digest import (CONCLUDE, MEASURED_AT, Counts, DRAFT, Digest, Window, below, document_rows, draft, in_window, issue_lessons,
                          lessons_in_notes, note_records, note_reviews, notes_for_write, notes_of, register_rows,
                          TO_WRITE, page, render, review_rounds, short_ref, unlessoned_projects, unparsed, unrecorded, with_conclusions)
from board.model import RawIssue, section
from board.sources import MergedPullRequest

from .cases import Cases
from .test_review import OTHER, PR, RECORDS, SHA, body_with, doc, finding, for_change, record, run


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
    START = "2026-09-21T00:00:00Z"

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
                   initiatives=register_rows(REGISTERS, "The continual improvement register"),
                   last="# Last\n\n- `P-1` old trouble: `CI-1`\n\n`P-2` is to be raised.\n")
        text = render(d)
        self.expect("a new problem is marked", True, "`P-2` new trouble: none yet **new this week**" in text)
        self.expect("an older one is not", True, "`P-1` old trouble: `CI-1`\n" in text)
        self.expect("an open initiative is shown", True, "`CI-2` ongoing work: in progress" in text)
        self.expect("a finished one is not", False, "finished work" in text)

    def test_a_capitalised_done_state_is_not_reported(self):
        rows = register_rows(REGISTERS, "The continual improvement register")
        for r in rows:
            r["state"] = r.get("state", "").replace("done", "Done")
        self.expect("so does dropped", False, "finished work" in render(digest(initiatives=[
            {**r, "state": "dropped by the owner"} for r in rows if "finished work" in r.values()])))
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
        self.expect("which covers the page", True, "and the page written" in text)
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
        self.expect("a heading or a fenced comment in a note ends nothing", "- one\n\n## Two\n- two",
                    notes_of("# Draft\n\n## Notes\n\n- one\n\n## Two\n- two\n"))
        self.expect("the Notes heading is found at any level and case", "- one", notes_of("###  notes\n\n- one\n"))
        self.expect("a bullet that only names a change holds a review record and takes none", 0,
                    with_conclusions(f"- {SHA}\n  <!-- a record -->").count(CONCLUDE))
        self.expect("no notes, nothing to conclude", "", with_conclusions(""))
        self.expect("and the report carries them", 2, render(digest(), notes="- a\n- b").count(CONCLUDE))

    def test_nothing_to_conclude_asks_for_nothing(self):
        self.expect("an empty week has no conclusions to decide", 0,
                    render(digest()).count(CONCLUDE))

    def test_the_owners_box_is_ticked_by_claude_when_he_says(self):
        self.expect("so no review means editing a file", True,
                    "Claude ticks this when the owner says it is done" in render(digest()))


class TheOwnersPage(Cases):
    """The programme's docs/1.11 *What the digest is*: one page, five parts."""

    def test_it_has_the_five_parts_in_order(self):
        text = page(digest(), "D_2026_W53")
        self.expect("the parts", ["The week in one line", "Themes", "How our measures are working",
                                  "Does an area need a rethink?",
                                  "What I decided that you might have decided differently"],
                    [line[3:] for line in text.splitlines() if line.startswith("## ")])

    def test_it_asks_the_five_questions_once_each(self):
        rows = [line.split(" | ")[0][2:] for line in page(digest(), "D_2026_W53").splitlines()
                if line.startswith("| ")][2:]
        self.expect("the questions", ["Are we delivering?", "Is the effort in the right place?", "Can we afford it?",
                                      "Are agreed rules followed?", "Do reviews pay?"], rows)

    def test_an_unfilled_part_says_it_is_to_be_written(self):
        text = page(digest(), "D_2026_W53")
        for part in ("The week in one line", "Themes", "Does an area need a rethink?"):
            self.expect(part, True, f"## {part}\n\n{TO_WRITE}\n" in text)
        self.expect("and two cells of each question", 10, sum(line.count(TO_WRITE) for line in text.splitlines()
                                                              if line.startswith("| ")))

    def test_it_holds_no_incident_or_list(self):
        text = page(digest(landed=[("abc1234", "a commit")], waiting=[(407, "Programme BAU", "tick R3")],
                           raised=[(9, "an incident")]), "D_2026_W53")
        for part in ("a commit", "Programme BAU", "an incident"):
            self.expect(part, False, part in text)


class WhatIsNotDerived(Cases):
    def test_an_unwritten_judgement_says_so_and_never_claims_nothing(self):
        plain = page(digest(), "D_2026_W53")
        self.expect("an unwritten section says so", True, "Not written." in plain)
        self.expect("and does not claim there was nothing", True, "does not mean there was nothing" in plain)
        written = page(digest(), "D_2026_W53", ["I left status.sh alone"])
        self.expect("a supplied judgement is shown", True, "- I left status.sh alone" in written)
        self.expect("and the disclaimer goes away", False, "Not written." in written)
        self.expect("it is the page's, not the companion file's", False,
                    "decided differently" in render(digest()))

    # D54: "removing tooling is as much in scope as adding it", so a week that
    # removed nothing must say so.
    def test_deletion_is_reported_even_when_it_is_zero(self):
        plain = render(digest(lines_added=4174, lines_removed=334))
        self.expect("nothing removed is stated, not omitted", True, "Nothing was removed this week." in plain)
        self.expect("the line counts appear", True, "4174 lines added, 334 removed" in plain)
        self.expect("a deleted file is named", True,
                    "`scripts/old.sh`" in render(digest(files_deleted=["scripts/old.sh"])))



def pr(n, body, title="a change", bot=False, repository="o/p"):
    """A merged pull request whose body ends with this *Review rounds* section."""
    return MergedPullRequest(repository, n, title, "Before: x\n\n## Review rounds\n\n" + body, bot)


def reviewed(*records, notes=""):
    """The digest's text for pull requests (one per record, numbered from 378, in programme) as `build` hands them."""
    prs = [MergedPullRequest("delphside/programme", 378 + i, f"change {i}",
                             "## Review rounds\n\n" + review.compose(for_change(r, f"delphside/programme#{378 + i}")))
           for i, r in enumerate(records)]
    return week(*prs, notes=notes)


def week(*prs, notes=""):
    d = digest(reviews=review_rounds(prs), unrecorded=unrecorded(prs), unparsed=unparsed(prs),
               merged_refs=[f"{p.repository}#{p.number}" for p in prs])
    d.since, d.until = "2026-12-07", "2026-12-14"
    return render(d, notes=notes)


def counts(*records, **kw):
    c = Counts()
    for r in records:
        c.add(r, **kw)
    return c


def rounds_of(*rounds, owner=None, **kw):
    return record(rounds=tuple(rounds), **({"owner": owner} if owner else {}), **kw)


def rnd(n, findings=(), runs=None):
    return review.Round(n, tuple(runs if runs is not None else [run()]), tuple(findings))


class TheCountsFromARecord(Cases):
    """docs/1.11 *What the digest reviews each week*: each count is computed from `review.Record`s."""

    def test_two_reviewers_on_one_finding_count_for_each_and_once_in_all(self):
        c = counts(rounds_of(rnd(1, [finding(reviewers=("reader", "truth"))], [run(), run("truth", tokens=70000, runs=1)])))
        self.expect("by reviewer", {"reader": 1, "truth": 1}, dict(c.by_reviewer))
        self.expect("in all, once", 1, c.findings)
        self.expect("both lenses made it", 1, c.both)

    def test_a_second_change_reviewer_has_its_own_tokens_and_findings_under_the_views_label(self):
        c = counts(rounds_of(rnd(1, [finding("R1-1", (("change", 1), ("change", 2)), document=None),
                                     finding("R1-2", (("change", 2),), document=None)],
                                [run("change", None, 50000, 1, 80), run("change", None, 40000, 1, 70, ordinal=2)])))
        self.expect("findings by reviewer", {"change": 1, "change 2": 2}, dict(c.by_reviewer))
        self.expect("tokens by reviewer", (50000, 40000), (c.spent["change"], c.spent["change 2"]))
        self.expect("found by reviewer", (1, 2), (c.found["change"], c.found["change 2"]))
        self.expect("tokens in all", 90000, c.tokens)
        self.expect("the findings in all", 2, c.findings)
        self.assertIn("change 2 40k for 2 (20k each)", c.value())
        self.assertIn("change 2 2", c.summary())

    def test_found_by_both_is_the_kinds_reader_and_truth_whatever_their_ordinals(self):
        runs = [run(), run("truth", tokens=70000, runs=1), run("truth", tokens=70000, runs=1, ordinal=2)]
        for who in ((("reader", 1), ("truth", 2)), (("reader", 1), ("truth", 1))):
            self.expect(str(who), 1, counts(rounds_of(rnd(1, [finding(reviewers=who)], runs))).both)
        self.expect("two truth reviewers are not both", 0,
                    counts(rounds_of(rnd(1, [finding(reviewers=(("truth", 1), ("truth", 2)))], runs))).both)
        self.expect("a reader and a change reviewer are not both", 0,
                    counts(rounds_of(rnd(1, [finding(reviewers=(("change", 2), ("reader", 1)))],
                                        [run(), run("change", None, ordinal=1), run("change", None, ordinal=2)]))).both)

    def test_a_fault_found_only_by_change_2_after_a_fix_to_a_change_finding_is_crossed(self):
        both = [run("change", None, 50000, 1, 80), run("change", None, 40000, 1, 70, ordinal=2)]
        r = rounds_of(rnd(1, [finding("R1-1", (("change", 1),), document=None)], both),
                      rnd(2, [finding("R2-1", (("change", 2),), document=None, caused_by="R1-1"),    # crossed
                              finding("R2-2", (("change", 1),), document=None, caused_by="R1-1"),    # the same reviewer's
                              finding("R2-3", (("change", 1), ("change", 2)), document=None, caused_by="R1-1")], both))
        c = counts(r)
        self.expect("from a fix, crossed", (3, 1), (c.from_fix, c.crossed))
        # and the other way: a fix to a `change 2` finding, found by `change` alone
        r = rounds_of(rnd(1, [finding("R1-1", (("change", 2),), document=None)], both),
                      rnd(2, [finding("R2-1", (("change", 1),), document=None, caused_by="R1-1")], both))
        self.expect("crossed the other way", 1, counts(r).crossed)

    def test_a_finding_by_one_lens_is_not_found_by_both(self):
        self.expect("one", 0, counts(rounds_of(rnd(1, [finding()]))).both)

    def test_a_count_of_three_is_three_findings_for_each_reviewer(self):
        c = counts(RECORDS["a finding with count 3"])
        self.expect("weighted", (3, {"reader": 3}), (c.findings, dict(c.by_reviewer)))
        both = counts(rounds_of(rnd(1, [finding(reviewers=("reader", "truth"), count=3)],
                                    [run(), run("truth", tokens=70000, runs=1)])))
        self.expect("both, weighted", (3, 3), (both.findings, both.both))

    def test_a_fix_is_from_a_fix_and_crossed_only_by_another_lenss_finding(self):
        r = rounds_of(
            rnd(1, [finding("R1-1", ("truth",), text="x")], [run("truth"), run("reader")]),
            rnd(2, [finding("R2-1", ("reader",), caused_by="R1-1"),         # crossed: reader's fault, truth's finding
                    finding("R2-2", ("truth",), caused_by="R1-1"),          # the same lens's fix
                    finding("R2-3", ("reader", "truth"), caused_by="R1-1"),  # truth is among its reviewers
                    finding("R2-4", ("reader",), caused_by="owner")],       # never crossed
                [run("reader"), run("truth")]))
        c = counts(r)
        self.expect("from a fix", 4, c.from_fix)
        self.expect("crossed", 1, c.crossed)

    def test_a_crossed_fix_weighs_its_count(self):
        r = rounds_of(rnd(1, [finding("R1-1", ("truth",))], [run("truth")]),
                      rnd(2, [finding("R2-1", ("reader",), count=2, caused_by="R1-1")], [run("reader")]))
        self.expect("two", (2, 2), (counts(r).from_fix, counts(r).crossed))

    def test_on_resume_and_missed_in(self):
        r = rounds_of(rnd(1, [finding(on_resume=True)]), rnd(2, [finding("R2-1", missed_in=1, count=2)]))
        c = counts(r)
        self.expect("on resume", 1, c.on_resume)
        self.expect("missed, weighted", 2, c.missed)
        self.expect("as a share of the findings", "2 of 3 findings missed by an earlier round (67%)", c.missed_share())
        self.expect("no findings, no share", "no reviewer findings", Counts().missed_share())

    def test_the_owners_findings_are_weighted_and_all_counted_in_a_merged_review(self):
        c = counts(RECORDS["owner findings with after_merge"])
        self.expect("2 and 1", 3, c.owner)
        self.expect("his result is not a finding", 0, counts(RECORDS["owner reviewed, none"]).owner)

    def test_round_0_is_the_reference_reviewers_and_is_counted_like_any_round(self):
        c = counts(RECORDS["round 0 by reference with no estimate"])
        self.expect("a finding by reference", {"reference": 1}, dict(c.by_reviewer))
        self.expect("its tokens are spent", 60000 + 60000, c.tokens)
        self.expect("and shown by round 0", True, "R0 60k for 1 (60k each)" in c.value())

    def test_tokens_per_finding_in_all_by_reviewer_and_by_round_with_a_reviewer_or_round_with_none_against_0(self):
        r = rounds_of(rnd(1, [finding(reviewers=("reader", "truth"))], [run(tokens=100000), run("truth", tokens=200000, runs=1)]),
                      rnd(2, [], [run(tokens=50000), run("change", None, 30000, 1, 80)]))
        c = counts(r)
        self.expect("spent", 380000, c.tokens)
        self.expect("in all, each finding once", "380k tokens, about 380k per material finding", c.cost())
        self.expect("by reviewer a shared finding counts for each, and a reviewer with none shows 0",
                    "By reviewer, a shared finding counting for each: change 30k for 0; reader 150k for 1 (150k each); "
                    "truth 200k for 1 (200k each). By round: R1 300k for 1 (300k each); R2 80k for 0",
                    c.value())

    def test_a_record_held_by_another_adds_nothing(self):
        self.expect("a holder record", 0, counts(RECORDS["a recorded on holder"]).tokens)
        self.expect("a change owing none", False, bool(counts(RECORDS["a change owing none with a reason"])))

    def test_an_earlier_weeks_review_counts_only_the_owner_findings_after_merge_in_the_week(self):
        r = RECORDS["owner findings with after_merge"]
        self.expect("inside", 2, counts(r, owner_between=("2026-11-30", "2026-12-06")).owner)
        self.expect("outside", 0, counts(r, owner_between=("2026-12-07", "2026-12-13")).owner)
        self.expect("and nothing else of it", 0, counts(r, owner_between=("2026-11-30", "2026-12-06")).tokens)


    def test_a_record_in_the_week_leaves_out_an_owner_finding_dated_after_it(self):
        r = record(owner=review.Owner("findings", (review.OwnerFinding("1.5", "in", 2, None),
                                                   review.OwnerFinding("1.5", "before", 1, "2026-12-09"),
                                                   review.OwnerFinding("1.5", "after", 4, "2026-12-20"))))
        self.expect("the week's last day", 3, counts(r, last_day="2026-12-14").owner)
        self.expect("without a window, all", 7, counts(r).owner)

    def test_the_week_the_digest_covers_is_the_window_of_its_owner_findings(self):
        r = record(owner=review.Owner("findings", (review.OwnerFinding("1.5", "after", 4, "2026-12-20"),)))
        text = reviewed(r)
        self.expect("not counted in the week it was not made", True, "found by the owner afterwards: 0" in text)


class TheDigestReadsRecordsOnlyThroughTheModel(Cases):
    def test_a_review_recorded_on_another_pull_request_is_counted_once_from_its_holder(self):
        holder = record(changes=(PR, OTHER), documents=(doc(), doc("b.md", change=OTHER)),
                        rounds=(rnd(1, [finding()]),))
        pair = [MergedPullRequest("delphside/programme", 378, "holder", "## Review rounds\n\n" + review.compose(holder)),
                MergedPullRequest("delphside/tile-lite-elite", 700, "other",
                                  "## Review rounds\n\n" + review.compose(RECORDS["a recorded on holder"]))]
        self.expect("one review", [378], [r.number for r in review_rounds(pair)])
        self.expect("none unparsed or unrecorded", ([], []), (unparsed(pair), unrecorded(pair)))
        text = week(*pair)
        self.expect("counted once", 1, text.count("**This week:** material findings: reader 1;"))
        self.expect("not twice", 0, text.count("reader 2"))
        self.expect("the other pull request is not heading a record", False, "#### delphside/tile-lite-elite#700" in text)

    def test_a_record_written_for_another_change_is_unparsed_and_not_counted(self):
        copy = MergedPullRequest("delphside/programme", 379, "a copy",
                                 "## Review rounds\n\n" + review.compose(record()))
        own = MergedPullRequest("delphside/programme", 378, "own", "## Review rounds\n\n" + review.compose(record()))
        self.expect("only the one it is written for", [378], [r.number for r in review_rounds([own, copy])])
        got = unparsed([own, copy])
        self.expect("the copy is listed with the reason", [379], [n for _, n, _, _ in got])
        self.expect("saying whose it is", True, "is for delphside/programme#378" in got[0][3])
        text = week(own, copy)
        self.expect("counted once", 1, text.count("**This week:** material findings: reader 1;"))
        self.expect("and said", True, "Unparsed, so counted as nothing: delphside/programme#379" in text)

    def test_the_holder_carries_the_counts_only_when_it_merged_in_the_week(self):
        dependent = [MergedPullRequest("delphside/tile-lite-elite", 700, "other",
                                       "## Review rounds\n\n" + review.compose(RECORDS["a recorded on holder"]))]
        self.expect("alone it adds nothing", False, "**This week:**" in week(*dependent))

    def test_a_change_owing_none_adds_nothing_and_is_not_unrecorded(self):
        prs = [MergedPullRequest("delphside/programme", 378, "a record", "## Review rounds\n\n"
                                 + review.compose(RECORDS["a change owing none with a reason"]))]
        self.expect("not read as rounds", ([], [], []), (review_rounds(prs), unrecorded(prs), unparsed(prs)))

    def test_a_commit_straight_to_main_counts_from_its_bullet_in_the_notes(self):
        notes = "Notes.\n\n" + review.splice_note("", SHA, RECORDS["a commit on main"])
        got = note_reviews(notes)
        self.expect("the commit's record", [SHA], [ref for ref, _ in got.commits])
        text = reviewed(notes=notes)
        self.expect("counted like a pull request's", True, "**This week:** material findings: reader 1;" in text)
        self.expect("with its row, the commit short", True, "| delphside/programme@aaaaaaa | docs/a.md |" in text)
        self.expect("and its own line", True, "From the notes below" in text)

    def test_an_owner_finding_after_a_merge_in_an_earlier_week_counts_when_its_date_is_in_the_week(self):
        inside = review.splice_note("", PR, RECORDS["owner findings with after_merge"])
        text = week(notes=inside.replace("2026-12-01", "2026-12-08"))
        self.expect("his 2 findings, and no tokens or findings of the pull request", True,
                    "found by the owner afterwards: 2" in text and "material findings: none" in text)
        self.expect("outside the week", False, "**This week:**" in week(notes=inside))
        # The week is 2026-12-07 to 2026-12-14; the fixture's own date, 2026-12-01, is before it.

    def test_a_note_naming_a_pull_request_merged_in_the_week_is_not_counted_twice(self):
        r = RECORDS["owner findings with after_merge"]
        r = review.Record(**{**r.__dict__, "owner": review.Owner("findings", tuple(
            review.OwnerFinding(f.rule, f.text, f.count, "2026-12-08") for f in r.owner.findings))})
        both = MergedPullRequest("delphside/programme", 378, "x", "## Review rounds\n\n" + review.compose(r))
        text = week(both, notes=review.splice_note("", PR, r))
        self.expect("once, from the pull request, though the note's dates are in the week too", True,
                    "found by the owner afterwards: 3" in text and "found by the owner afterwards: 6" not in text)

    def test_a_data_block_of_another_version_is_unparsed_and_not_counted(self):
        v1 = body_with(record()).replace('"version":2', '"version":1')
        prs = [MergedPullRequest("delphside/programme", 5, "t", v1)]
        self.expect("not a review", [], review_rounds(prs))
        found = unparsed(prs)
        self.expect("unparsed with the first reason", ([("delphside/programme", 5)], True),
                    ([(r, n) for r, n, _, _ in found], "only version 2 is read" in found[0][3]))
        text = week(*prs)
        line = next(line for line in text.splitlines() if line.startswith("Unparsed"))
        self.expect("on the line opening Unparsed", True,
                    "delphside/programme#5 (" in line and "only version 2 is read" in line)
        self.expect("and not counted", False, "**This week:**" in text)

    def test_a_pull_request_whose_record_was_not_read_has_its_own_heading_saying_so(self):
        # docs/1.11: "the summary under the pull request's own heading says the record was not read"
        v1 = body_with(record()).replace('"version":2', '"version":1')
        text = week(MergedPullRequest("delphside/programme", 5, "a change of mine", v1))
        lines = text.splitlines()
        at = lines.index("#### delphside/programme#5 a change of mine")
        self.assertIn("record was not read", lines[at + 2])
        self.assertIn("only version 2 is read", lines[at + 2])

    def test_a_section_that_is_no_record_is_unparsed_with_its_reason_and_one_with_none_is_unrecorded(self):
        prs = [pr(1, "- R1 reader — x — y"), pr(2, "None owed: a record"), pr(3, "---"),
               MergedPullRequest("delphside/programme", 4, "none", "Before: x"),
               pr(5, "- R1 reader — x — y", bot=True)]
        self.expect("unparsed: the old forms, not a bot's", [1, 2], [n for _, n, _, _ in unparsed(prs)])
        self.expect("unrecorded: no section or an empty one, not a bot's", [3, 4], [n for _, n, _ in unrecorded(prs)])
        self.expect("rounds", [], review_rounds(prs))

    def test_a_footer_after_the_record_is_not_part_of_it(self):
        body = review.compose(record()) + "\n\n---\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n"
        self.expect("read", [378], [r.number for r in review_rounds([MergedPullRequest("delphside/programme", 378, "t", "## Review rounds\n\n" + body)])])

    def test_the_old_record_parser_is_gone(self):
        from board import digest
        for name in ("record_problems", "RoundCount", "documents", "readable", "unread_round_lines", "also_reviewers"):
            self.assertFalse(hasattr(digest, name), name)


class TheTableGivesCI12sInputsPerDocumentAndOutputsPerRound(Cases):
    """CI-12 (records/2.7): the inputs per Document, and the outputs per Round."""

    def make(self):
        return record(
            documents=(doc("docs/a.md", words=100, lines=5, places=2, last_review="never", terms_added=1),
                       doc("docs/b.md", type="code", kind="code", words=40, lines=9, places=3, last_review="2026-11-01")),
            rounds=(review.Round(1, (run(scope="docs/a.md", tokens=60000), run("truth", "docs/a.md", 40000, 1, 90),
                                     run("change", None, 30000, 1, 85)),
                                (finding("R1-1", ("reader",), "docs/a.md"), finding("R1-2", ("change",), None),
                                 finding("R1-3", ("reader",), "docs/b.md"))),
                    review.Round(2, (run(scope="docs/b.md", tokens=20000),),
                                 (finding("R2-1", ("reader",), "docs/b.md", caused_by="R1-3", count=2),))))

    def test_one_row_per_document_with_its_inputs_and_its_rounds_findings_from_a_fix_and_tokens(self):
        rows = document_rows(self.make())
        self.expect("one each", ["docs/a.md", "docs/b.md"], [r.document.path for r in rows])
        self.expect("a", ["delphside/programme#378", "docs/a.md", "rule", "applied", "100", "5", "2", "never", "1",
                          "1", "1", "0", "100k"], rows[0].cells())
        self.expect("b: the highest round with a run or a finding naming it, its findings, those from a fix",
                    ["delphside/programme#378", "docs/b.md", "code", "code", "40", "9", "3", "2026-11-01", "0",
                     "2", "3", "2", "20k"], rows[1].cells())

    def test_rounds_come_only_from_runs_and_findings_that_name_the_document_and_show_a_question_mark_where_none_does(self):
        # docs/1.11 *What the digest reviews each week*: a run whose scope is null is the whole review's,
        # in no row's rounds or tokens.
        rec = record(documents=(doc("src/c.py", type="code", kind="code"), doc("docs/d.md"), doc("docs/e.md")),
                     rounds=(review.Round(1, (run("change", None, 30000, 1, 85), run("reader", "docs/d.md", 5000)),
                                          (finding("R1-1", ("change",), None),)),
                             review.Round(3, (run("change", None, 9000, 1, 85),),
                                          (finding("R3-1", ("reader",), "docs/e.md"),))))
        c, d, e = document_rows(rec)
        self.expect("no run or finding names the code file: a question mark, and no tokens", ("?", "—"), (c.cells()[9], c.cells()[12]))
        self.expect("a run names it: its round and tokens", ("1", "5k"), (d.cells()[9], d.cells()[12]))
        self.expect("a finding names it, no run does: its round, and no tokens", ("3", "—"), (e.cells()[9], e.cells()[12]))

    def test_the_table_is_in_the_digest(self):
        text = reviewed(self.make())
        self.assertIn("| pull request | document | type | kind | words | lines | places | last review | terms added "
                      "| rounds | material findings | from a fix | tokens |", text)
        self.assertIn("| delphside/programme#378 | docs/a.md | rule | applied | 100 | 5 | 2 | never | 1 | 1 | 1 | 0 | 100k |", text)
        self.assertIn("| delphside/programme#378 | docs/b.md | code | code | 40 | 9 | 3 | 2026-11-01 | 0 | 2 | 3 | 2 | 20k |", text)

    def test_a_count_weights_on_resume_and_missed_in_as_it_weights_the_rest(self):
        rec = record(rounds=(
            review.Round(1, (run(),), (finding("R1-1", ("reader",)),)),
            review.Round(2, (run(),), (finding("R2-1", ("reader",), count=3, on_resume=True, missed_in=1),
                                       finding("R2-2", ("reader",), count=2)))))
        c = counts(rec)
        self.expect("findings, on resume and missed in each count 3 for a finding of count 3", (6, 3, 3),
                    (c.findings, c.on_resume, c.missed))

    def test_outputs_per_round(self):
        c = counts(self.make())
        self.expect("by round", "R1 130k for 3 (43k each); R2 20k for 2 (10k each)",
                    c.value().split("By round: ")[1])

    def test_a_commit_ref_is_shortened_and_a_holder_has_no_rows(self):
        self.expect("short", "delphside/programme@aaaaaaa", short_ref(SHA))
        self.expect("a holder", [], document_rows(RECORDS["a recorded on holder"]))


class OneFenceRule(Cases):
    def test_a_tilde_fence_hides_a_footer_line_and_a_heading_like_a_backtick_one(self):
        self.expect("without_footers", "a\n~~~\n---\n~~~", owes.without_footers("a\n~~~\n---\n~~~"))
        self.expect("below", "~~~\n#### x\n~~~\n##### y", below("~~~\n#### x\n~~~\n#### y"))
        self.expect("the model reads fences by the same rule", True, review._FENCE is owes.FENCE)


class TheDocumentReviewsSection(Cases):
    def test_a_record_is_shown_as_its_view_with_its_headings_one_level_down(self):
        text = reviewed(RECORDS["several documents across two changes"])
        self.assertIn("#### delphside/programme#378 change 0", text)
        self.assertIn("##### docs/b.md", text)
        self.assertNotIn("<!-- review-record", text)

    def test_the_counts_say_what_they_count_and_the_removed_measures_are_gone(self):
        text = reviewed(RECORDS["one document"])
        self.assertIn("**This week:** material findings: reader 1; found by both reader and truth: 0; from a fix: 0, "
                      "of them crossed (only other reviewers made the finding fixed): 0; found on resume: 0; "
                      "missed by an earlier round: 0; found by the owner afterwards: 0. Missed: 0 of 1 findings missed "
                      "by an earlier round (0%). Cost: 60k tokens, about 60k per material finding.", text)
        for gone in ("round lines not read", "not costed", "cost figure(s)", "count marker(s)", "`doc:` field(s) not read",
                     "no `doc:` line"):
            self.assertNotIn(gone, text)

    def test_no_pull_request_with_a_record_says_so(self):
        self.expect("none", True, "No pull request merged this week recorded review rounds" in week())

    def test_a_week_with_nothing_found_still_reports_its_tokens(self):
        text = reviewed(record(rounds=(rnd(1, []),)))
        self.expect("cost", True, "Cost: 60k tokens." in text)

    def test_each_pull_request_has_its_own_summary_line(self):
        text = reviewed(RECORDS["one document"], RECORDS["two reviewers on one finding"])
        self.expect("one each", 2, text.count("material findings: ") - 1)

    def test_only_pull_requests_with_a_section_are_collected(self):
        prs = [MergedPullRequest("o/p", 1, "docs", "## Review rounds\n\n" + review.compose(for_change(record(), "o/p#1"))),
               MergedPullRequest("o/p", 2, "code", "Before: x")]
        self.expect("one", [1], [r.number for r in review_rounds(prs)])
        self.expect("and the other is unrecorded", [2], [n for _, n, _ in unrecorded(prs)])

    def test_a_search_that_did_not_answer_is_said_not_read_as_none(self):
        self.expect("unavailable", True, "Not available" in render(digest(reviews=None)))


class TheNotesHoldRecordsToo(Cases):
    def test_a_bullet_naming_a_change_is_the_notes_record_and_a_plain_note_is_not(self):
        notes = "- a note\n  more\n" + review.splice_note("", SHA, RECORDS["a commit on main"]).replace("\n\n", "\n")
        self.expect("records", 2, len(note_records(notes)))
        self.expect("one holds a commit record", 1, len(note_reviews(notes).commits))

    def test_an_unreadable_record_under_a_bullet_is_reported_with_its_reason(self):
        notes = f"- {SHA}\n  - R1 reader — x — y\n"
        got = note_reviews(notes)
        self.expect("unparsed", ([], [SHA]), (got.commits, [r for r, _ in got.unparsed]))
        self.expect("on the line", True, "Unparsed" in week(notes=notes))

    def test_a_bullet_with_nothing_under_it_is_a_note(self):
        self.expect("nothing", ([], [], []), (lambda g: (g.commits, g.later, g.unparsed))(note_reviews(f"- {SHA}\n")))

    def test_the_conclusion_is_left_to_notes_and_not_to_records(self):
        text = render(digest(), notes="- a note\n" + review.splice_note("", SHA, RECORDS["a commit on main"]))
        self.expect("one", 1, text.count(CONCLUDE))


class ProjectsClosedWithoutLessons(Cases):
    START = "2026-09-21T00:00:00Z"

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



class OwesNoRoundsByFiles(Cases):
    """A pull request with no *Review rounds* section whose changed files all owe
    none (docs/1.1 *what owes none*) is no finding and is not unrecorded; the
    files come from the programme file's `review_record` and `programme.submodule`."""

    NO_SECTION = "Just a body"
    MISSING = "there is no Review rounds section, or it is empty"

    def test_records_and_change_documents_owe_none(self):
        for files in (["records/2.4-weekly-digest/PRG_WD_2026_W50.md"],
                      ["applications/tile-lite-elite/3.1.6-profile.md", "records/2.3-activity-log.csv"]):
            self.expect(str(files), [], review.problems(self.NO_SECTION, files))
            self.expect("empty section too", [], review.problems("## Review rounds\n\n---\n", files))
            self.expect("and not unrecorded", [], unrecorded([pr(1, "")], {("o/p", 1): tuple(files)}))

    def test_a_pin_move_owes_none(self):
        self.expect("the submodule path alone", [], review.problems(self.NO_SECTION, ["programme"]))
        self.expect("unrecorded leaves it out", [], unrecorded([pr(1, "")], {("o/p", 1): ("programme",)}))
        self.expect("a path under it is not the pin", 1, len(review.problems(self.NO_SECTION, ["programme/docs/1.1.md"])))

    def test_a_runbook_under_applications_still_owes_a_record(self):
        files = ["applications/x/3.1.9-runbook-restore.md"]
        found = review.problems(self.NO_SECTION, files)
        self.expect("warned, naming it", True, len(found) == 1 and files[0] in found[0])
        self.expect("unrecorded keeps it", [1], [n for _, n, _ in unrecorded([pr(1, "")], {("o/p", 1): tuple(files)})])
        self.expect("case does not matter", 1, len(review.problems(self.NO_SECTION, ["records/Runbook.md"])))

    def test_one_file_that_owes_a_record_makes_the_pull_request_owe_one(self):
        files = ["records/a.md", "docs/1.1-programme-tooling.md", "scripts/board/digest.py", "docs/1.5.md", "README.md"]
        found = review.problems(self.NO_SECTION, files)
        self.expect("one finding", 1, len(found))
        self.expect("names the files that owe, up to three", True,
                    found[0].count("docs/1.1") == 1 and "scripts/board/digest.py" in found[0] and "docs/1.5.md" in found[0]
                    and "README.md" not in found[0] and "records/a.md" not in found[0])
        self.expect("unrecorded keeps it", [1], [n for _, n, _ in unrecorded([pr(1, "")], {("o/p", 1): tuple(files)})])

    def test_no_files_do_not_owe_none(self):
        self.expect("an empty list", [self.MISSING], review.problems(self.NO_SECTION, []))
        self.expect("unrecorded keeps it", [1], [n for _, n, _ in unrecorded([pr(1, "")], {("o/p", 1): ()})])

    def test_files_not_known_change_nothing(self):
        self.expect("none", [self.MISSING], review.problems(self.NO_SECTION))
        self.expect("none given", [self.MISSING], review.problems(self.NO_SECTION, None))
        self.expect("unrecorded without files", [1], [n for _, n, _ in unrecorded([pr(1, "")])])
        self.expect("a pull request whose files were unread stays unrecorded", [1, 2],
                    [n for _, n, _ in unrecorded([pr(1, ""), pr(2, "")], {("o/p", 3): ("records/a.md",)})])

    def test_a_section_is_judged_whatever_the_files(self):
        self.expect("a good record with code files", [], review.problems(body_with(record()), ["scripts/a.py"]))
        self.expect("a bad one with records", True,
                    bool(review.problems("## Review rounds\n\n- R1 reader — x — y", ["records/a.md"])))

    def test_the_setting_is_read_from_the_programme_file(self):
        from board import profile
        self.expect("prefixes", ["records/", "applications/"],
                    profile.programme_file().strings("review_record.owes_none_prefixes"))
