"""`board/review.py`: the review model, its data, its view and its reading of a body."""

import json
import unittest
from dataclasses import replace

from board import owes
from board.review import (Change, Document, Finding, Owner, OwnerFinding, Record, RecordError, Round, Run, compose,
                          dump, holds_section, leave_holder, load, note_ref, old_form, parse_judgments, problems, read,
                          render, section)

PR, OTHER = "delphside/programme#378", "delphside/tile-lite-elite#700"
SHA = "delphside/programme@" + "a" * 40


def doc(path="docs/a.md", change=PR, **kw):
    fields = dict(path=path, change=change, type="rule", kind="applied", words=3026, lines=38, places=6,
                  last_review="2026-10-26", terms_added=0)
    return Document(**{**fields, **kw})


def run(reviewer="reader", scope="docs/a.md", tokens=60000, runs=2, estimate=80, ordinal=1):
    return Run(reviewer, ordinal, scope, tokens, runs, estimate)


def finding(id="R1-1", reviewers=("reader",), document="docs/a.md", **kw):
    reviewers = tuple(r if isinstance(r, tuple) else (r, 1) for r in reviewers)
    fields = dict(id=id, reviewers=reviewers, rule="1.5 *Roles by name*", text="\"you\" in a table cell",
                  document=document, count=1, caused_by=None, on_resume=False, missed_in=None)
    return Finding(**{**fields, **kw})


def record(**kw):
    fields = dict(version=2, change=Change(PR, "rounds", None), holder=None, changes=(PR,), documents=(doc(),),
                  rounds=(Round(1, (run(),), (finding(),)),), owner=Owner("not reviewed", ()))
    return Record(**{**fields, **kw})


def for_change(rec, ref):
    """The record as the one written for the change `ref`, wherever it named `PR`."""
    return replace(rec, change=replace(rec.change, ref=ref), changes=tuple(ref if c == PR else c for c in rec.changes),
                   documents=tuple(replace(d, change=ref) if d.change == PR else d for d in rec.documents))


def body_with(rec, before="# Title\n\nText\n\n", after="\n\n## Other\n\nmore\n"):
    return before + "## Review rounds\n\n" + compose(rec) + after


def block_of(rec):
    return f"<!-- review-record {dump(rec)} -->"


RECORDS = {
    "one document": record(),
    "several documents across two changes": record(
        changes=(PR, OTHER),
        documents=(doc("docs/a.md"), doc("docs/b.md", change=OTHER, type="code", kind="code", last_review="never")),
        rounds=(Round(1, (run(scope="docs/a.md"), run("truth", "docs/b.md", 5400, 1, 90), run("change", None, 80000, 2, 85)),
                        (finding(), finding("R1-2", ("truth",), "docs/b.md"), finding("R1-3", ("change",), None))),
                Round(2, (run(scope="docs/a.md"),), ()))),
    "a recorded on holder": record(change=Change(OTHER, "rounds", None), holder=PR, changes=(), documents=(),
                                   rounds=(), owner=None),
    "round 0 by reference with no estimate": record(
        rounds=(Round(0, (run("reference", estimate=None, runs=1),), (finding("R0-1", ("reference",)),)),
                Round(1, (run(),), ()))),
    "a finding with count 3": record(rounds=(Round(1, (run(),), (finding(count=3),)),)),
    "caused by another finding and by the owner": record(
        rounds=(Round(1, (run(),), (finding(), finding("R1-2", caused_by="R1-1"))),
                Round(2, (run(),), (finding("R2-1", caused_by="R1-2"), finding("R2-2", caused_by="owner"))))),
    "on resume": record(rounds=(Round(1, (run(),), (finding(on_resume=True),)),)),
    "missed in": record(rounds=(Round(1, (run(),), ()), Round(2, (run(),), (finding("R2-1", missed_in=1),)))),
    "two reviewers on one finding": record(
        rounds=(Round(1, (run(), run("truth", tokens=70000, runs=1)), (finding(reviewers=("reader", "truth")),)),)),
    "a change owing none with a reason": record(change=Change(PR, "none", "a record only"), documents=(), rounds=(),
                                               owner=None),
    "owner findings with after_merge": record(owner=Owner("findings", (
        OwnerFinding("1.5 *Roles by name*", "a miss", 2, "2026-12-01"), OwnerFinding("1.2 §2", "another", 1, None)))),
    "owner reviewed, none": record(owner=Owner("reviewed, none", ())),
    "a commit on main": record(change=Change(SHA, "rounds", None), changes=(SHA,), documents=(doc(change=SHA),)),
}


class TheModelRoundTrips(unittest.TestCase):
    def test_each_record_loads_back_from_its_dump_and_reads_back_from_its_body(self):
        for name, rec in RECORDS.items():
            with self.subTest(name):
                self.assertEqual(rec, load(dump(rec)))
                self.assertEqual(rec, read(body_with(rec)))
                self.assertEqual("", "\n".join(problems(body_with(rec), None)))

    def test_a_dump_is_one_line_of_sorted_keys(self):
        text = dump(record())
        self.assertNotIn("\n", text)
        self.assertEqual(text, json.dumps(json.loads(text), sort_keys=True, separators=(",", ":")))

    def test_a_finding_text_holding_an_arrow_round_trips_and_the_comment_ends_only_at_its_own(self):
        for text in ("a --> b", "x --!> y", "-->-->", "<!-- review-record {} -->"):
            with self.subTest(text):
                rec = record(rounds=(Round(1, (run(),), (finding(text=text),)),))
                data = dump(rec)
                self.assertNotIn("-->", data)
                self.assertNotIn("--!>", data)
                self.assertNotIn("<!--", data)
                body = body_with(rec)
                self.assertEqual(1, section(body).count("<!-- review-record"))
                self.assertEqual(text, read(body).rounds[0].findings[0].text)
                self.assertEqual(rec, read(body))

    def test_a_dump_refuses_a_record_that_is_no_valid_one(self):
        with self.assertRaises(RecordError):
            dump(record(documents=()))


class TheViewHoldsNoDataSyntax(unittest.TestCase):
    def test_render_holds_no_brace_and_no_comment_opening_from_the_data(self):
        nasty = '{"a": 1} <!-- x --> }'
        rec = record(rounds=(Round(1, (run(),), (finding(rule=nasty, text=nasty),)),),
                     owner=Owner("findings", (OwnerFinding(nasty, nasty, 1, None),)),
                     documents=(doc(path="docs/a.md"),))
        view = render(rec)
        for bad in ("{", "}", "<!--", "-->"):
            self.assertNotIn(bad, view)
        self.assertEqual(rec, read(body_with(rec)))

    def test_render_is_the_same_for_the_same_data(self):
        for rec in RECORDS.values():
            self.assertEqual(render(rec), render(load(dump(rec))))

    def test_the_view_gives_1_1s_lines(self):
        rec = RECORDS["several documents across two changes"]
        view = render(rec)
        self.assertIn("- R1 cost: change 80k, 85%, 2 runs", view.splitlines())
        self.assertIn("#### docs/b.md", view)
        self.assertIn("- R1 truth — 1.5 *Roles by name* — \"you\" in a table cell", view)
        self.assertIn("- R1 cost: truth 5.4k, 90%", view)
        self.assertIn("- R2 none", view)
        self.assertTrue(view.endswith("- owner — not reviewed"))
        self.assertNotIn("1 runs", view)

    def test_a_single_document_has_no_heading(self):
        self.assertNotIn("####", render(RECORDS["one document"]))

    def test_the_markers(self):
        view = render(RECORDS["caused by another finding and by the owner"])
        self.assertIn("(from a fix to R1 reader)", view)
        self.assertIn("(from a fix to owner)", view)
        self.assertIn("(count 3)", render(RECORDS["a finding with count 3"]))
        self.assertIn("(on resume)", render(RECORDS["on resume"]))
        self.assertIn("(missed in R1)", render(RECORDS["missed in"]))
        self.assertIn("(also truth)", render(RECORDS["two reviewers on one finding"]))
        self.assertIn("(after merge, 2026-12-01)", render(RECORDS["owner findings with after_merge"]))
        self.assertEqual("None owed: a record only", render(RECORDS["a change owing none with a reason"]))
        self.assertEqual(f"Recorded on {PR}", render(RECORDS["a recorded on holder"]))


def data_of(rec):
    return json.loads(dump(rec))


def refused(data):
    with unittest.TestCase().assertRaises(RecordError) as caught:
        load(json.dumps(data))
    return str(caught.exception)


class LoadRefuses(unittest.TestCase):
    def test_another_version(self):
        data = data_of(record())
        for version in (1, 3):
            with self.subTest(version):
                data["version"] = version
                self.assertIn("only version 2 is read", refused(data))

    def test_a_version_that_is_equal_to_1_but_is_not_the_whole_number_1(self):
        for version in (True, 1.0, "1"):
            with self.subTest(version):
                data = data_of(record())
                data["version"] = version
                self.assertIn("version", refused(data))
        for version in (True, 1.0):
            body = body_with(record()).replace('"version":2', f'"version":{json.dumps(version)}')
            self.assertEqual(1, len(problems(body)), version)

    def test_unknown_missing_and_mistyped_keys(self):
        data = data_of(record())
        self.assertIn("unknown key extra", refused({**data, "extra": 1}))
        self.assertIn("missing key owner", refused({k: v for k, v in data.items() if k != "owner"}))
        data["documents"][0]["words"] = "3026"
        self.assertIn("words", refused(data))
        data = data_of(record())
        data["documents"][0]["lines"] = True
        self.assertIn("lines", refused(data))
        data = data_of(record())
        data["rounds"][0]["findings"][0]["on_resume"] = "no"
        self.assertIn("on_resume", refused(data))

    def test_text_that_is_not_json_or_repeats_a_key(self):
        with self.assertRaises(RecordError):
            load("{not json")
        with self.assertRaises(RecordError):
            load('{"version": 1, "version": 1}')
        with self.assertRaises(RecordError):
            load("[]")

    def test_the_rules_between_fields(self):
        base = data_of(record())

        def broken(path, value):
            data = json.loads(json.dumps(base))
            target = data
            for step in path[:-1]:
                target = target[step]
            target[path[-1]] = value
            return refused(data)
        self.assertIn("estimate", broken(("rounds", 0, "runs", 0, "estimate"), None))
        self.assertIn("estimate", broken(("rounds", 0, "runs", 0, "estimate"), 101))
        self.assertIn("document", broken(("documents", 0, "change"), "o/r#9"))
        self.assertIn("no run", broken(("rounds", 0, "findings", 0, "reviewers"), [["truth", 1]]))
        self.assertIn("no run", broken(("rounds", 0, "findings", 0, "reviewers"), [["reader", 2]]))
        self.assertIn("sorted", broken(("rounds", 0, "findings", 0, "reviewers"), []))
        self.assertIn("is in round", broken(("rounds", 0, "findings", 0, "id"), "R2-1"))
        self.assertIn("no finding", broken(("rounds", 0, "findings", 0, "caused_by"), "R1-9"))
        self.assertIn("itself", broken(("rounds", 0, "findings", 0, "caused_by"), "R1-1"))
        self.assertIn("missed_in", broken(("rounds", 0, "findings", 0, "missed_in"), 1))
        self.assertIn("not one of the documents", broken(("rounds", 0, "findings", 0, "document"), "x.md"))
        self.assertIn("owner", broken(("owner", "findings"), [{"rule": "r", "text": "t", "count": 1, "after_merge": None}]))
        self.assertIn("last_review", broken(("documents", 0, "last_review"), "2026-13-45"))
        self.assertIn("reason", broken(("change", "reason"), "why"))

    def test_round_0_and_order(self):
        data = data_of(RECORDS["round 0 by reference with no estimate"])
        data["rounds"][0]["runs"][0]["reviewer"] = "reader"
        data["rounds"][0]["runs"][0]["estimate"] = 80
        self.assertIn("round 0", refused(data))
        data = data_of(RECORDS["missed in"])
        data["rounds"].reverse()
        self.assertIn("order", refused(data))

    def test_a_holder_with_anything_of_its_own(self):
        data = data_of(RECORDS["a recorded on holder"])
        data["changes"] = [OTHER]
        self.assertIn("holder", refused(data))

    def test_a_change_owing_none_with_documents(self):
        data = data_of(RECORDS["a change owing none with a reason"])
        data["changes"].append(OTHER)
        self.assertIn("owing none", refused(data))

    def test_a_cause_that_leads_round(self):
        data = data_of(record(rounds=(Round(1, (run(),), (finding(), finding("R1-2"))),)))
        data["rounds"][0]["findings"][0]["caused_by"] = "R1-2"
        data["rounds"][0]["findings"][1]["caused_by"] = "R1-1"
        self.assertIn("back to itself", refused(data))


class SectionAndRead(unittest.TestCase):
    def test_section_runs_to_the_next_level_2_heading_and_not_a_level_4_one(self):
        body = "intro\n## Review rounds\nx\n#### a.md\ny\n\n## Next\nz"
        self.assertEqual("x\n#### a.md\ny", section(body))
        self.assertIsNone(section("## Other\nx"))
        self.assertIsNone(section(None))
        self.assertEqual("x", section("## review rounds\r\nx\r\n"))

    def test_a_footer_after_the_view_is_no_part_of_it(self):
        rec = record()
        body = "## Review rounds\n\n" + compose(rec) + "\n\n---\n\nhttps://claude.ai/code/session_abc\n"
        self.assertEqual(rec, read(body))

    def test_a_footer_like_line_inside_the_view_is_a_hand_edit_and_is_refused(self):
        rec = record()
        view = render(rec).split("\n")
        for line in ("---", "https://claude.ai/code/session_abc", "🤖 Generated with [Claude Code](https://claude.com/claude-code)"):
            with self.subTest(line):
                edited = "\n".join([view[0], line, *view[1:]])
                body = "## Review rounds\n\n" + block_of(rec) + "\n\n" + edited + "\n"
                self.assertEqual(1, len(problems(body)))
                self.assertIn("edited by hand", problems(body)[0])
        self.assertEqual("a\nb", owes.without_trailing_footers("a\nb\n\n---\n\nhttps://claude.ai/code/session_x\n"))
        self.assertEqual("a\n---\nb", owes.without_trailing_footers("a\n---\nb"))

    def test_windows_line_endings_read(self):
        rec = record()
        self.assertEqual(rec, read(body_with(rec).replace("\n", "\r\n")))

    def test_read_refuses_with_a_reason(self):
        rec = record()
        good = body_with(rec)
        cases = {
            "visible text edited by hand": good.replace("- R1 reader", "- R1 truth"),
            "no data block": "## Review rounds\n\n" + render(rec),
            "two data blocks": "## Review rounds\n\n" + block_of(rec) + "\n" + block_of(rec) + "\n\n" + render(rec),
            "unreadable JSON": good.replace('{"change"', '{"change"x'),
            "version 1": good.replace('"version":2', '"version":1'),
            "text before the block": "## Review rounds\n\nnote\n\n" + compose(rec),
            "no section": "# t\n\nbody",
            "an empty section": "## Review rounds\n\n---\n",
        }
        for name, body in cases.items():
            with self.subTest(name), self.assertRaises(RecordError):
                read(body)

    def test_problems_names_the_cause(self):
        self.assertIn("edited by hand", problems(body_with(record()).replace("- R1 reader", "- R1 truth"))[0])
        self.assertIn("no review-record data block", problems("## Review rounds\n\n- R1 none\n")[0])

    def test_a_record_for_another_change_is_refused_where_the_change_is_given(self):
        body = body_with(record())
        self.assertEqual([], problems(body, None, PR))
        self.assertEqual([], problems(body, None, PR.upper()))
        found = problems(body, None, "delphside/programme#379")
        self.assertEqual(1, len(found))
        self.assertIn(PR, found[0])
        self.assertIn("delphside/programme#379", found[0])
        self.assertEqual([], problems(body), "without a ref it is judged as before")
        self.assertEqual(1, len(problems("text", None, PR)), "no section is still a finding")

    def test_the_one_test_for_an_empty_section_and_for_an_old_form_one(self):
        rec = record()
        self.assertFalse(holds_section("no section"))
        self.assertFalse(holds_section("## Review rounds\n\n---\n"))
        self.assertTrue(holds_section("## Review rounds\n\n- R1 reader — a — b\n"))
        self.assertEqual("- R1 reader — a — b", old_form("## Review rounds\n\n- R1 reader — a — b\n\n---\n"))
        self.assertIsNone(old_form("## Review rounds\n\n---\n"))
        self.assertIsNone(old_form(body_with(rec)))
        self.assertIsNone(old_form(body_with(rec).replace("- R1 reader", "- R1 truth")), "a record, hand-edited, is no old form")
        self.assertIsNone(old_form("## Review rounds\n\n<!-- review-record {nope} -->\n"))

    def test_a_note_bullet_is_one_form(self):
        self.assertEqual(SHA, note_ref(f"- {SHA}"))
        self.assertEqual(PR, note_ref(f"- {PR}  "))
        for line in (f"  - {PR}", f"- {PR} x", "- delphside/programme#0", "- x", "-  " + PR):
            with self.subTest(line):
                self.assertIsNone(note_ref(line))

    def test_problems_for_no_section_is_judged_by_the_files(self):
        self.assertEqual(["there is no Review rounds section, or it is empty"], problems("text"))
        self.assertEqual([], problems("text", ["records/a.md", "programme"]))
        found = problems("text", ["records/a.md", "scripts/a.py"])
        self.assertEqual(1, len(found))
        self.assertIn("scripts/a.py", found[0])
        self.assertNotIn("records/a.md", found[0])
        self.assertEqual(1, len(problems(None, [])))


if __name__ == "__main__":
    unittest.main()


class JudgmentsNameReports(unittest.TestCase):
    def runs(self, **kw):
        return parse_judgments({"documents": [], "findings": [], "runs": [
            {"reviewer": "reader", "scope": None, "tokens": 5, "runs": 1, **kw}]}).runs[0]

    def test_a_report_is_a_name_or_a_list_of_names_and_none_is_none(self):
        self.assertEqual(("a.md",), self.runs(report="a.md").reports)
        self.assertEqual(("a.md", "b.md"), self.runs(report=["a.md", "b.md"], runs=2).reports)
        self.assertEqual((), self.runs().reports)

    def test_the_runs_are_at_least_the_number_of_reports(self):
        with self.assertRaises(RecordError) as caught:
            self.runs(report=["a.md", "b.md"])
        self.assertIn("runs", str(caught.exception))

    def test_an_empty_list_a_repeated_name_and_a_non_name_are_refused(self):
        for bad in ([], ["a.md", "a.md"], [1], 3):
            with self.subTest(bad), self.assertRaises(RecordError):
                self.runs(report=bad, runs=2)


class LeavingAHolderModel(unittest.TestCase):
    def test_the_change_is_taken_out_and_a_holder_that_does_not_list_it_is_left(self):
        holder = record(changes=(PR, OTHER), documents=(doc(),))
        self.assertEqual((PR,), leave_holder(holder, OTHER).changes)
        self.assertIsNone(leave_holder(holder, "delphside/programme#1"))
        self.assertIsNone(leave_holder(None, OTHER))

    def test_a_change_a_document_belongs_to_cannot_be_taken_out(self):
        holder = record(changes=(PR, OTHER), documents=(doc(), doc("b.md", change=OTHER)))
        with self.assertRaises(RecordError) as caught:
            leave_holder(holder, OTHER)
        self.assertIn("cannot be taken out", str(caught.exception))

    def test_a_document_with_no_words_is_a_record(self):
        rec = record(documents=(doc(words=0),))
        self.assertEqual(rec, load(dump(rec)))


# A second, independent change reviewer over the whole review (R12): ordinals 1 and 2, scope null.
def two_change_runs(**kw):
    fields = dict(rounds=(Round(1, (run(), run("change", None, 50000, 1, 80), run("change", None, 40000, 1, 70, ordinal=2)),
                                (finding(),
                                 finding("R1-2", (("change", 1), ("change", 2)), None),
                                 finding("R1-3", (("change", 2),), None),
                                 finding("R1-4", ("reader",), "docs/a.md", caused_by="R1-3"))),))
    return record(**{**fields, **kw})


V1_VIEW_OF_TWO_REVIEWERS = """\
- doc: docs/a.md; type rule; words 3026; change applied; lines 38; places 6; last review 2026-10-26; terms added 0
- R1 reader — 1.5 *Roles by name* — "you" in a table cell (also truth)
- R1 cost: reader 60k, 80%, 2 runs; truth 70k, 80%
- owner — not reviewed"""


class TheOrdinalOfARun(unittest.TestCase):
    """R12: the model's rules for `ordinal`, from the design's *A second, independent reviewer*."""

    def test_two_runs_of_one_reviewer_and_scope_with_ordinals_1_and_2_are_a_record(self):
        rec = two_change_runs()
        self.assertEqual(rec, load(dump(rec)))
        self.assertEqual((("change", 1), ("change", 2)), rec.rounds[0].findings[1].reviewers)

    def test_a_run_repeated_with_the_same_reviewer_scope_and_ordinal_is_refused_until_removed(self):
        data = data_of(two_change_runs())
        runs = data["rounds"][0]["runs"]
        runs[2]["ordinal"] = 1
        self.assertIn("a run is written once for its reviewer, scope and ordinal", refused(data))
        runs[2]["ordinal"] = 2
        self.assertEqual(two_change_runs(), load(json.dumps(data)))

    def test_ordinals_of_one_reviewer_and_scope_run_from_1_with_no_gap(self):
        data = data_of(two_change_runs())
        data["rounds"][0]["runs"][2]["ordinal"] = 3
        data["rounds"][0]["findings"][1]["reviewers"] = [["change", 1], ["change", 3]]
        data["rounds"][0]["findings"][2]["reviewers"] = [["change", 3]]
        self.assertIn("run 1 to 2 with no gap", refused(data))
        data["rounds"][0]["runs"][2]["ordinal"] = 2
        data["rounds"][0]["findings"][1]["reviewers"] = [["change", 1], ["change", 2]]
        data["rounds"][0]["findings"][2]["reviewers"] = [["change", 2]]
        load(json.dumps(data))
        lone = data_of(record())
        lone["rounds"][0]["runs"][0]["ordinal"] = 2
        lone["rounds"][0]["findings"][0]["reviewers"] = [["reader", 2]]
        self.assertIn("no gap", refused(lone))

    def test_ordinals_are_counted_for_each_scope_apart(self):
        rec = record(rounds=(Round(1, (run(scope="docs/a.md"), run(scope="docs/b.md")), ()),),
                     documents=(doc("docs/a.md"), doc("docs/b.md")))
        self.assertEqual(rec, load(dump(rec)))

    def test_a_finding_naming_a_reviewer_and_ordinal_with_no_run_is_refused_until_the_run_is_there(self):
        data = data_of(two_change_runs())
        runs = data["rounds"][0]["runs"]
        removed = runs.pop()
        self.assertIn("change 2 has no run in round 1", refused(data))
        runs.append(removed)
        load(json.dumps(data))

    def test_a_finding_names_a_run_of_its_round_whatever_its_scope(self):
        rec = record(rounds=(Round(1, (run(scope="docs/a.md"),), (finding(document=None),)),))
        self.assertEqual(rec, load(dump(rec)))

    def test_ordinal_and_a_reviewer_pair_are_whole_and_required(self):
        data = data_of(two_change_runs())
        del data["rounds"][0]["runs"][0]["ordinal"]
        self.assertIn("missing key ordinal", refused(data))
        for bad in (0, True, "1", 1.5, None):
            with self.subTest(bad):
                data = data_of(two_change_runs())
                data["rounds"][0]["runs"][0]["ordinal"] = bad
                self.assertIn("ordinal", refused(data))
        for bad in ("reader", ["reader"], ["reader", 1, 2], ["reader", 0], [1, "reader"]):
            with self.subTest(bad):
                data = data_of(record())
                data["rounds"][0]["findings"][0]["reviewers"] = [bad]
                self.assertIn("reviewers", refused(data))

    def test_the_pairs_are_written_sorted_and_without_a_repeat(self):
        data = data_of(two_change_runs())
        data["rounds"][0]["findings"][1]["reviewers"] = [["change", 2], ["change", 1]]
        self.assertIn("sorted", refused(data))
        data["rounds"][0]["findings"][1]["reviewers"] = [["change", 1], ["change", 1]]
        self.assertIn("sorted", refused(data))

    def test_round_0_is_the_reference_reviewer_ordinal_1_only(self):
        data = data_of(RECORDS["round 0 by reference with no estimate"])
        data["rounds"][0]["runs"][0]["ordinal"] = 1
        load(json.dumps(data))
        data["rounds"][0]["runs"].append(dict(data["rounds"][0]["runs"][0], ordinal=2))
        self.assertIn("round 0", refused(data))
        data = data_of(RECORDS["round 0 by reference with no estimate"])
        data["rounds"][0]["findings"][0]["reviewers"] = [["reference", 2]]
        self.assertIn("round 0", refused(data))

    def test_a_version_1_record_is_refused(self):
        data = data_of(record())
        data["version"] = 1
        for run_ in data["rounds"][0]["runs"]:
            del run_["ordinal"]
        data["rounds"][0]["findings"][0]["reviewers"] = ["reader"]
        self.assertIn("only version 2 is read", refused(data))


class TheViewOfAnOrdinal(unittest.TestCase):
    def test_ordinal_1_is_written_by_its_name_as_version_1_wrote_it(self):
        two = record(rounds=(Round(1, (run(), run("truth", tokens=70000, runs=1)), (finding(reviewers=("reader", "truth")),)),))
        self.assertEqual(V1_VIEW_OF_TWO_REVIEWERS, render(two))

    def test_ordinal_2_is_the_name_and_ordinal_in_each_place_the_view_names_a_reviewer(self):
        lines = render(two_change_runs()).split("\n")
        self.assertIn("- R1 change — 1.5 *Roles by name* — \"you\" in a table cell (also change 2)", lines)
        self.assertIn("- R1 change 2 — 1.5 *Roles by name* — \"you\" in a table cell", lines)
        self.assertTrue(any(l.startswith("- R1 cost: ") and "; change 2 40k, 70%" in l for l in lines), lines)
        fixed = [l for l in lines if "from a fix to" in l][0]
        self.assertIn("(from a fix to R1 change 2)", fixed)

    def test_a_fix_to_a_finding_both_made_names_each_with_its_ordinal(self):
        rec = two_change_runs()
        f = rec.rounds[0].findings
        rec = replace(rec, rounds=(replace(rec.rounds[0], findings=(*f[:3], replace(f[3], caused_by="R1-2"))),))
        self.assertIn("(from a fix to R1 change, change 2)", render(rec))

    def test_a_record_with_an_ordinal_2_reads_back_from_its_body_and_a_hand_edit_of_its_line_is_refused(self):
        rec = two_change_runs()
        body = body_with(rec)
        self.assertEqual(rec, read(body))
        self.assertEqual([], problems(body))
        edited = body.replace("- R1 change 2 —", "- R1 change —")
        self.assertNotEqual(body, edited)
        self.assertEqual(1, len(problems(edited)))
        self.assertIn("edited by hand", problems(edited)[0])
