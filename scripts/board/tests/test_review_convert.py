"""`board/review-convert.py`, the one-off conversion of old-form review records to the model's form.

From docs/1.11's list of the forms the digest also read, and the model's rules, not from the
converter's code. No network: every REST read and write is stubbed, and the W47 to W50 pull
requests are fixtures, fetched once by REST (`fixtures/w47-50/`)."""

import contextlib
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

from board import review
from board.digest import Counts

from .cases import Cases

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "review-convert.py"


def load():
    spec = importlib.util.spec_from_file_location("review_convert_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module          # a dataclass looks its module up
    spec.loader.exec_module(module)
    return module


rc = load()

REF = "delphside/programme#400"
DOC = ("- doc: docs/a.md; type rule; words 100; change applied; lines 3; places 1; "
       "last review never; terms added 0")
COST = "- R1 cost: reader 60k, 80%, 2 runs; truth 50k, 70%"
OWNER = "- owner — not reviewed"


def body(*lines, before="Before: x\n\n", after=""):
    return f"{before}## Review rounds\n\n" + "\n".join(lines) + "\n" + after


def converted(*lines, ref=REF, others=None):
    out = rc.convert_one(ref, {ref: body(*lines), **(others or {})})
    return out


def same_counts(case, lines, ref=REF):
    """The conversion gives the counts the old parser gave the same text."""
    out = converted(*lines, ref=ref)
    case.expect("converted", ("converted", []), (out.status, out.reasons))
    case.expect("the model's check passes it", [], review.problems(out.body))
    old = rc.RoundCount().add(rc._section_text(body(*lines)), rounds=True)
    new = Counts().add(out.record)
    case.expect("the same counts", old.summary().rsplit("; round lines not read", 1)[0], new.summary())
    case.expect("the same tokens", old.tokens, new.tokens / 1000)
    return out.record


class EachFormDocs1_11SaysItAlsoReadsConvertsAndPasses(Cases):
    def test_markers_before_the_dash(self):
        r = same_counts(self, [DOC, "- R1 reader (on resume) — 1.5 *x* — a text (count 2)", COST, OWNER])
        f = r.rounds[0].findings[0]
        self.expect("fields", ((("reader", 1),), True, 2, "a text"), (f.reviewers, f.on_resume, f.count, f.text))

    def test_a_finding_both_reviewers_made_as_reader_and_r1_truth(self):
        r = same_counts(self, [DOC, "- R1 reader and R1 truth — 1.5 *x* — a text", COST, OWNER])
        self.expect("a set", (("reader", 1), ("truth", 1)), r.rounds[0].findings[0].reviewers)

    def test_also_with_notes_that_name_no_reviewer(self):
        r = same_counts(self, [DOC, "- R1 reader — 1.5 *x* — a text (also truth, a note)", COST, OWNER])
        self.expect("credited to both", (("reader", 1), ("truth", 1)), r.rounds[0].findings[0].reviewers)

    def test_an_also_inside_another_marker(self):
        r = same_counts(self, [DOC, "- R1 truth — r — t", COST,
                               "- R2 reader — 1.5 *x* — a break (from a fix to R1 truth; also truth)",
                               "- R2 cost: reader 60k, 80%; truth 50k, 70%", OWNER])
        f = r.rounds[1].findings[0]
        self.expect("both reviewers, a fix to R1-1", ((("reader", 1), ("truth", 1)), "R1-1", "a break"),
                    (f.reviewers, f.caused_by, f.text))

    def test_lines_without_the_hyphen_that_opens_them(self):
        same_counts(self, ["doc: docs/a.md; type rule; words 100; change applied; lines 3; places 1; last review never; "
                           "terms added 0", "R1 reader — r — t", "R1 cost: reader 60k, 80%", "R2 none",
                           "R2 cost: reader 30k, 90%", "owner — reviewed, none"])

    def test_a_finding_whose_text_is_none_material_is_no_finding_and_r_n_none_material_is_none(self):
        r = same_counts(self, [DOC, "- R1 reader — r — t", "- R1 cost: reader 60k, 80%",
                               "- R2 reader — none material (minor: x)", "- R2 cost: reader 30k, 90%",
                               "- R3 — none material", "- R3 cost: reader 20k, 90%", OWNER])
        self.expect("rounds with no finding", [(1, 1), (2, 0), (3, 0)], [(x.n, len(x.findings)) for x in r.rounds])

    def test_an_owner_line_with_a_note_in_brackets(self):
        for line, want in (("- owner — not reviewed (rules agreed)", "not reviewed"),
                           ("- owner — reviewed, none (x)", "reviewed, none"),
                           ("- owner — none", "reviewed, none"), ("- owner — reviewed — none", "reviewed, none")):
            r = same_counts(self, [DOC, "- R1 reader — r — t", "- R1 cost: reader 60k, 80%", line])
            self.expect(line, want, r.owner.result)

    def test_count_markers_before_and_after_the_dash_and_on_an_owner_line(self):
        r = same_counts(self, [DOC, "- R1 reader (count 3) — r — t", "- R1 reader — r — u (count 2)",
                               "- R1 cost: reader 60k, 80%",
                               "- owner — 1.5 — he found it (count 2) (after merge, 2026-12-01)"])
        self.expect("weights", [3, 2], [f.count for f in r.rounds[0].findings])
        self.expect("the owner's finding, after the merge", (2, "2026-12-01", "findings"),
                    (r.owner.findings[0].count, r.owner.findings[0].after_merge, r.owner.result))

    def test_a_marker_for_a_fix_on_resume_and_missed_in(self):
        r = same_counts(self, [DOC, "- R1 reader — r — t", COST,
                               "- R2 truth — r — u (from a fix to R1 reader) (on resume) (missed in R1)",
                               "- R2 cost: truth 40k, 80%", OWNER])
        f = r.rounds[1].findings[0]
        self.expect("fields", ("R1-1", True, 1, "u"), (f.caused_by, f.on_resume, f.missed_in, f.text))

    def test_a_fix_to_the_owner(self):
        r = same_counts(self, [DOC, "- R1 truth — r — t (from a fix to owner)", COST, OWNER])
        self.expect("owner", "owner", r.rounds[0].findings[0].caused_by)

    def test_round_0_of_the_reference_reviewer_has_no_estimate(self):
        r = same_counts(self, [DOC, "- R0 reference — r — t", "- R0 cost: reference 12k",
                               "- R1 none", "- R1 cost: reader 10k, 90%", OWNER])
        self.expect("a run with no estimate", (0, None, 1), (r.rounds[0].n, r.rounds[0].runs[0].estimate, r.rounds[0].runs[0].runs))

    def test_cost_lines_before_the_first_heading_and_under_each_heading(self):
        lines = ["- R1 cost: change 80k, 85%, 2 runs", "- R1 change — 1.10 *x* — a rule twice", "",
                 "#### docs/a.md", DOC, "- R1 reader — r — t", "- R1 cost: reader 10k, 90%", "",
                 "#### scripts/b.py",
                 "- doc: scripts/b.py; type code; words 9; change code; lines 1; places 1; last review never; terms added 0",
                 "- R1 none", "- R1 cost: reader 5k, 90%", OWNER]
        r = same_counts(self, lines)
        self.expect("scopes", [("docs/a.md", "reader"), ("scripts/b.py", "reader"), (None, "change")],
                    sorted(((x.scope, x.reviewer) for x in r.rounds[0].runs), key=str))
        self.expect("a finding goes to its heading's document, the change reviewer's to the whole review",
                    [("change", None), ("reader", "docs/a.md")],
                    sorted((f.reviewers[0][0], f.document) for f in r.rounds[0].findings))

    def test_none_owed_becomes_a_change_owing_none_with_its_text_as_the_reason(self):
        for text, reason in (("None owed: a record only.", "a record only."), ("- None owed", "no reason given"),
                             ("None owed — the pin moves", "the pin moves")):
            out = rc.convert_one(REF, {REF: body(text)})
            self.expect(text, ("converted", "none", reason, []),
                        (out.status, out.record.change.owes, out.record.change.reason, review.problems(out.body)))

    def test_recorded_on_alone_becomes_a_record_held_by_that_pull_request(self):
        out = rc.convert_one(REF, {REF: body("Recorded on delphside/tile-lite-elite#9, one review of both.")})
        self.expect("held", ("converted", "delphside/tile-lite-elite#9", []),
                    (out.status, out.record.holder, review.problems(out.body)))

    def test_recorded_on_with_lines_of_its_own_is_merged_into_its_holder_and_both_pass(self):
        holder, other = "delphside/programme#400", "delphside/tile-lite-elite#9"
        bodies = {holder: body(DOC, "- R1 reader — r — t", COST, OWNER),
                  other: body(f"Recorded on {holder}",
                              "- doc: scripts/b.py; type code; words 9; change code; lines 1; places 1; last review never; "
                              "terms added 0", "- R1 truth — 1.10 *x* — a rule twice", OWNER)}
        by = {o.ref: o for o in rc.convert_all(bodies)}
        self.expect("both converted", ("converted", "converted"), (by[holder].status, by[other].status))
        rec = by[holder].record
        self.expect("one review over both changes", (holder, other), rec.changes)
        self.expect("the other's document is its own", [(holder, "docs/a.md"), (other, "scripts/b.py")],
                    [(d.change, d.path) for d in rec.documents])
        self.expect("its finding is in the round", [(("reader", 1),), (("truth", 1),)], [f.reviewers for f in rec.rounds[0].findings])
        self.expect("the other is held by the holder", holder, by[other].record.holder)
        for o in by.values():
            self.expect("passes the check", [], review.problems(o.body))
        total = Counts().add(by[holder].record).add(by[other].record)
        self.expect("counted once", {"reader": 1, "truth": 1}, dict(total.by_reviewer))

    def test_a_holder_left_untouched_leaves_the_pull_request_recorded_on_it_untouched(self):
        holder, other = "delphside/programme#400", "delphside/tile-lite-elite#9"
        bodies = {holder: body(DOC, "- R1 reader — r — t", "- R1 cost: reader 60k, 80%", "- R1 oops: shaped like a round line"),
                  other: body(f"Recorded on {holder}")}
        by = {o.ref: o for o in rc.convert_all(bodies)}
        self.expect("neither converted", ("untouched", "untouched"), (by[holder].status, by[other].status))

    def test_an_old_record_that_the_model_already_reads_is_left_alone(self):
        good = review.compose(RECORD)
        out = rc.convert_one(REF, {REF: f"## Review rounds\n\n{good}\n"})
        self.expect("already", "already", out.status)

    def test_the_footer_a_body_ends_with_is_kept(self):
        out = rc.convert_one(REF, {REF: body("None owed: x", after="\n---\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n")})
        self.assertIn("🤖 Generated with", out.body)
        self.expect("passes", [], review.problems(out.body))

    def test_everything_outside_the_section_is_kept(self):
        out = rc.convert_one(REF, {REF: body("None owed: x", before="# T\n\nText\n\n", after="\n## Other\n\nmore\n")})
        self.assertTrue(out.body.startswith("# T\n\nText\n\n## Review rounds\n\n"))
        self.assertTrue(out.body.endswith("\n## Other\n\nmore\n"))


RECORD = rc.review.Record(review.VERSION, review.Change(REF, "none", "x"), None, (REF,), (), (), None)


class AnOldRecordTheOldParserCannotFullyReadIsReportedAndLeftUntouched(Cases):
    CASES = {
        "a round line no pattern reads": [DOC, "- R1 reader — r — t", COST, "- R1: prose with a round number", OWNER],
        "a table row under a round": [DOC, "- R1 reader — r — t", COST, "| R1 | none |", OWNER],
        "a cost line with no estimate": [DOC, "- R1 reader — r — t", "- R1 cost: reader 60k", OWNER],
        "a cost figure that is no k": [DOC, "- R1 reader — r — t", "- R1 cost: reader 1,200k, 80%", OWNER],
        "a cost line for a reviewer the model lacks": [DOC, "- R1 reader — r — t", "- R1 cost: change-reviewer 60k, 80%", OWNER],
        "a cost line for a one-word reviewer the model lacks": [DOC, "- R1 reader — r — t", "- R1 cost: fable 60k, 80%", OWNER],
        "a finding by a reviewer the model lacks": [DOC, "- R1 change-reviewer — r — t", "- R1 cost: change 60k, 80%", OWNER],
        "a finding in a round with no cost": [DOC, "- R1 reader — r — t", OWNER],
        "a doc: field missing": ["- doc: docs/a.md; type rule", "- R1 reader — r — t", "- R1 cost: reader 60k, 80%", OWNER],
        "no owner line": [DOC, "- R1 reader — r — t", "- R1 cost: reader 60k, 80%"],
        "an owner line in neither form": [DOC, "- R1 reader — r — t", "- R1 cost: reader 60k, 80%", "- owner — change agreed in the chat"],
        "a count marker not in form": [DOC, "- R1 reader — r — t (count x)", "- R1 cost: reader 60k, 80%", OWNER],
        "a fix to a finding the record does not hold": [DOC, "- R1 reader — r — t (from a fix to R1 truth)", "- R1 cost: reader 60k, 80%", OWNER],
        "a bare fix": [DOC, "- R1 reader — r — t (from a fix)", "- R1 cost: reader 60k, 80%", OWNER],
        "a heading of the wrong level": ["### docs/a.md", DOC, "- R1 reader — r — t", "- R1 cost: reader 60k, 80%", OWNER],
        "no document": ["- R1 reader — r — t", "- R1 cost: reader 60k, 80%", OWNER],
        "prose only": ["The reviewers found about 20 points, all fixed."],
    }

    def test_each_is_untouched_with_a_reason(self):
        for name, lines in self.CASES.items():
            out = rc.convert_one(REF, {REF: body(*lines)})
            self.expect(name, ("untouched", True, None), (out.status, bool(out.reasons), out.body))

    def test_the_old_records_kept_as_fixtures_are_each_reported_and_left_untouched(self):
        # delphside/programme#124 and #89 as merged, 1.1's example before CI-12, and W46's markers before the dash:
        # each has a line no pattern reads, no owner line or no `doc:` line.
        for name in ("pr124-body.txt", "pr89-body.txt", "docs-1.1-example-before.txt", "w46-marked-before-the-dash.txt"):
            text = (HERE / "fixtures" / "reviews" / name).read_text()
            text = text if "## Review rounds" in text else "## Review rounds\n\n" + text
            out = rc.convert_one(REF, {REF: text})
            self.expect(name, ("untouched", True), (out.status, bool(out.reasons)))

    def test_the_command_prints_the_reasons_and_never_writes_it(self):
        bad = body(DOC, "- R1 reader — r — t", COST, "- R1: prose with a round number", OWNER)
        with Stubs({REF: bad}) as s:
            done = s.run("--pr", REF, "--write")
        self.expect("exit 0, nothing written", (0, []), (done.code, s.patch.call_args_list))
        self.assertIn("left untouched", done.out)
        self.assertIn("a line shaped like a round line is not read: - R1: prose with a round number", done.out)

    def test_it_is_never_half_converted(self):
        # a record with several unread lines reports each, and the body stays as it was
        bad = body(DOC, "- R1 reader — r — t", "- R1 cost: reader 60k", "- R1: unread", OWNER)
        out = rc.convert_one(REF, {REF: bad})
        self.expect("two reasons or more", True, len(out.reasons) >= 2)
        self.expect("no new body", None, out.body)


class Result:
    def __init__(self, code, out, err):
        self.code, self.out, self.err = code, out, err


class Stubs:
    """`rest_get`, `rest_list` and `rest_patch` stubbed: `bodies` are the open pull requests."""

    def __init__(self, bodies):
        self.bodies = bodies

    def __enter__(self):
        def get(path):
            ref = path.replace("repos/", "", 1).replace("/pulls/", "#")
            return {"body": self.bodies[ref]} if ref in self.bodies else None

        def lst(path):
            repo = path.split("/pulls")[0].replace("repos/", "")
            return [{"number": int(r.split("#")[1]), "body": b} for r, b in self.bodies.items() if r.startswith(repo + "#")]

        self.patch = mock.Mock()
        self.stack = contextlib.ExitStack()
        for name, value in (("rest_get", get), ("rest_list", lst), ("rest_patch", self.patch)):
            self.stack.enter_context(mock.patch.object(rc, name, value))
        self.stack.enter_context(mock.patch.object(rc.profile, "repository_name", return_value="delphside/programme"))
        self.stack.enter_context(mock.patch.object(rc.profile, "watched_repositories", return_value=("delphside/tile-lite-elite",)))
        return self

    def __exit__(self, *exc):
        self.stack.close()

    def run(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rc.main(list(argv))
        return Result(code, out.getvalue(), err.getvalue())


class TheCommand(Cases):
    GOOD = body(DOC, "- R1 reader — r — t", COST, OWNER, after="\n## Other\n\nmore\n")
    OTHER = "delphside/tile-lite-elite#9"

    def test_pr_prints_the_new_section_and_writes_nothing_without_write(self):
        with Stubs({REF: self.GOOD}) as s:
            done = s.run("--pr", REF)
        self.expect("exit 0", (0, 0), (done.code, s.patch.call_count))
        self.assertIn("would convert", done.out)
        self.assertIn("<!-- review-record ", done.out)

    def test_pr_with_write_patches_the_body_through_rest_with_the_rest_of_it_kept(self):
        with Stubs({REF: self.GOOD}) as s:
            done = s.run("--pr", REF, "--write")
        self.expect("one write", (0, 1), (done.code, s.patch.call_count))
        path, payload = s.patch.call_args.args
        self.expect("to the pull request", "repos/delphside/programme/pulls/400", path)
        self.expect("the body reads and keeps the rest", (True, [], True),
                    (review.read(payload["body"]).change.ref == REF, review.problems(payload["body"]),
                     payload["body"].endswith("## Other\n\nmore\n")))

    def test_open_converts_every_open_pull_request_in_the_repositories_the_digest_reads(self):
        none = body("None owed: a record")
        with Stubs({REF: self.GOOD, self.OTHER: none, "delphside/tile-lite-elite#10": "no section"}) as s:
            done = s.run("--open", "--write")
        self.expect("two written", (0, 2), (done.code, s.patch.call_count))
        self.expect("one has no section", True, "delphside/tile-lite-elite#10: no Review rounds section" in done.out)

    def test_open_without_write_changes_nothing(self):
        with Stubs({REF: self.GOOD}) as s:
            s.run("--open")
        self.expect("no write", 0, s.patch.call_count)

    def test_a_pull_request_recorded_on_one_still_in_the_old_form_waits_for_it(self):
        other = body(f"Recorded on {REF}")
        with Stubs({REF: self.GOOD, self.OTHER: other}) as s:
            done = s.run("--pr", self.OTHER, "--write")
        self.expect("not written", 0, s.patch.call_count)
        self.assertIn("convert that one first", done.out)

    def test_a_pull_request_recorded_on_a_holder_that_converts_in_the_same_run_converts_in_that_run(self):
        # the dependent is listed first: the programme's pull requests are read before the other repository's
        dependent = "delphside/programme#300"
        with Stubs({dependent: body(f"Recorded on {self.OTHER}"), self.OTHER: self.GOOD}) as s:
            done = s.run("--open", "--write")
        self.expect("both written, the holder first", (0, ["repos/delphside/tile-lite-elite/pulls/9",
                                                         "repos/delphside/programme/pulls/300"]),
                    (done.code, [c.args[0] for c in s.patch.call_args_list]))
        self.assertNotIn("convert that one first", done.out)
        written = {c.args[0]: c.args[1]["body"] for c in s.patch.call_args_list}
        self.expect("the dependent holds the holder's ref", self.OTHER,
                    review.read(written["repos/delphside/programme/pulls/300"]).holder)

    def test_a_blip_exits_75_and_a_refusal_2_and_a_crash_70_through_profile_run(self):
        import runpy
        from board.sources import Unavailable

        def run_as_main(error):
            with mock.patch("board.sources.rest_list", side_effect=error), \
                    mock.patch("board.profile.repository_name", return_value="delphside/programme"), \
                    mock.patch("board.profile.watched_repositories", return_value=()), \
                    mock.patch.object(sys, "argv", ["review-convert.py", "--open"]), \
                    contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    runpy.run_path(str(SCRIPT), run_name="__main__")
            return caught.exception.code
        self.expect("a transient failure", 75, run_as_main(Unavailable("HTTP 502", transient=True)))
        self.expect("a refusal", 2, run_as_main(Unavailable("HTTP 403")))
        self.expect("an unexpected error", 70, run_as_main(RuntimeError("boom")))

    def test_no_such_pull_request_exits_2(self):
        with Stubs({}) as s:
            done = s.run("--pr", REF)
        self.expect("2", 2, done.code)

    def test_the_script_says_it_is_one_off(self):
        self.assertIn("ONE-OFF", SCRIPT.read_text().split('"""')[1])

    def test_the_docstring_gives_the_designs_migration_steps(self):
        doc = SCRIPT.read_text().split('"""')[1]
        for fragment in ("the Friday before", "--open\n       --write", "--replace-old", "removed once no open pull request holds"):
            self.assertIn(fragment, doc)


class TheW47ToW50RecordsConvertedOnce(Cases):
    """The pull requests the W47 to W50 digests counted (`records/2.4-weekly-digest/PRG_WD_2026_W47.md`
    to `W50.md`), their *Review rounds* sections fetched by REST on 2026-12-14 and kept verbatim, converted,
    and read by the digest.

    What the reports state, as corrected, cannot all be reproduced, and the test asserts the part that can:

    - the old parser, run on the bodies as they are now, gives the reports' figure for a reviewer or for the
      tokens where nothing in the body has changed since the report (W49 whole; the others in part);
    - the converter converts a record only when every line of it is read, and the digest then gives its
      counts exactly as the old parser gave them (`same_counts`, over every converted record);
    - what it leaves untouched, and why, is the gap between the reports' figures and the converted ones."""

    # What each report states under *This week* and *Bang for buck*, and whether today's bodies
    # still give it through the old parser. `None` is a figure the bodies no longer give.
    REPORTED = {
        47: dict(reader=98, truth=106, change=7, both=22, crossed=3, on_resume=20, missed=5, tokens=1795),
        48: dict(reader=12, change=1, from_fix=0, crossed=0, on_resume=0, missed=0),
        49: dict(reader=33, truth=32, change=25, both=5, from_fix=3, crossed=1, on_resume=3, missed=3, tokens=8584),
        50: dict(reader=73, from_fix=52, on_resume=0, missed=5, tokens=22072),
    }
    # How many of the week's records convert in full.
    CONVERTED = {47: 0, 48: 0, 49: 6, 50: 14}

    @classmethod
    def week(cls, n):
        data = json.loads((HERE / "fixtures" / "w47-50" / f"w{n}.json").read_text())
        return {p["ref"]: "## Review rounds\n\n" + p["section"] + "\n" for p in data["pull_requests"]}

    def old(self, bodies):
        total = rc.RoundCount()
        for ref, b in bodies.items():
            text = rc._section_text(b)
            if text and not rc._no_record_of_its_own(text):
                total.add(text, rounds=True)
        return total

    def test_the_old_parser_on_the_fixtures_gives_each_reproducible_figure_of_the_reports(self):
        for n, want in self.REPORTED.items():
            c = self.old(self.week(n))
            got = dict(reader=c.by_reviewer["reader"], truth=c.by_reviewer["truth"], change=c.by_reviewer["change"],
                       both=c.both, from_fix=c.from_fix, crossed=c.crossed, on_resume=c.on_resume, missed=c.missed,
                       tokens=round(c.tokens))
            self.expect(f"W{n}", want, {k: got[k] for k in want})

    def test_the_figures_that_cannot_be_reproduced_are_the_ones_the_bodies_no_longer_give(self):
        # W48's truth 9 and tokens 876k, W47's change-reviewer 3, W50's change 20 and truth 113 differ now:
        # a body was edited after its report. The reports' own corrections by hand are not repeated here.
        c = {n: self.old(self.week(n)) for n in (47, 48, 50)}
        self.expect("W48 truth", 10, c[48].by_reviewer["truth"])
        self.expect("W48 tokens", 1376, round(c[48].tokens))
        self.expect("W47 change-reviewer", 2, c[47].by_reviewer["change-reviewer"])
        self.expect("W50 change and truth", (21, 114), (c[50].by_reviewer["change"], c[50].by_reviewer["truth"]))

    def test_each_record_converted_gives_the_digest_the_counts_the_old_parser_gave_and_passes_the_check(self):
        for n in (47, 48, 49, 50):
            bodies = self.week(n)
            for out in rc.convert_all(bodies):
                if out.status != "converted" or out.record.holder is not None or out.record.change.owes != "rounds":
                    continue
                with self.subTest(out.ref):
                    self.expect("passes", [], review.problems(out.body))
                    old = rc.RoundCount().add(rc._section_text(bodies[out.ref]), rounds=True)
                    new = Counts().add(out.record)
                    self.expect("counts", (old.summary().rsplit("; round lines not read", 1)[0], round(old.tokens * 1000)),
                                (new.summary(), new.tokens))

    def test_how_many_of_each_weeks_records_convert_whole_and_what_the_digest_gives_for_them(self):
        for n, count in self.CONVERTED.items():
            outs = rc.convert_all(self.week(n))
            self.expect(f"W{n} records converted", count,
                        sum(o.status == "converted" and o.record.holder is None and o.record.change.owes == "rounds"
                            for o in outs))
        c49 = Counts()
        for o in rc.convert_all(self.week(49)):
            if o.status == "converted":
                c49.add(o.record)
        self.expect("W49, the six", ({"change": 13, "reader": 20, "truth": 20}, 4600000),
                    (dict(c49.by_reviewer), c49.tokens))
        c50 = Counts()
        for o in rc.convert_all(self.week(50)):
            if o.status == "converted":
                c50.add(o.record)
        self.expect("W50, the fourteen", ({"change": 4, "reader": 19, "truth": 31}, 5159000),
                    (dict(c50.by_reviewer), c50.tokens))

    def test_what_is_left_untouched_says_why_and_the_commonest_reason_is_a_cost_line_with_no_estimate(self):
        reasons = [r for n in (49, 50) for o in rc.convert_all(self.week(n)) if o.status == "untouched" for r in o.reasons]
        self.expect("an estimate", True, sum("gives no completeness estimate" in r for r in reasons) > 10)
        self.expect("every untouched one gives a reason", True,
                    all(o.reasons for n in (47, 48, 49, 50) for o in rc.convert_all(self.week(n)) if o.status == "untouched"))


# --------------------------------------------------------------------------
# R12: --upgrade, version 1 records to version 2
# --------------------------------------------------------------------------

def v1_block(record):
    """The JSON of `record` as version 1 wrote it: no `ordinal`, a finding's reviewers plain names."""
    data = json.loads(review.dump(record))
    data["version"] = 1
    for rnd in data["rounds"]:
        for run in rnd["runs"]:
            del run["ordinal"]
        for f in rnd["findings"]:
            f["reviewers"] = [who for who, _ in f["reviewers"]]
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def v1_section(record):
    return f"<!-- review-record {v1_block(record)} -->\n\n{review.render(record)}"


def v1_body(record, before="# T\n\nText\n\n", after="\n\n## Other\n\nmore\n"):
    return before + "## Review rounds\n\n" + v1_section(record) + after


def a_record(ref=REF):
    from .test_review import Round, finding, record, run
    return record(change=review.Change(ref, "rounds", None), changes=(ref,),
                  documents=(review.Document("docs/a.md", ref, "rule", "applied", 3026, 38, 6, "2026-10-26", 0),),
                  rounds=(Round(1, (run(), run("truth", tokens=70000, runs=1)),
                                (finding(reviewers=("reader", "truth")), finding("R1-2", ("truth",), caused_by="R1-1"))),))


OLD_VIEWS = {
    "several documents across two changes": '- R1 change — 1.5 *Roles by name* — "you" in a table cell\n- R1 cost: change 80k, 85%, 2 runs\n\n#### docs/a.md\n- doc: docs/a.md; type rule; words 3026; change applied; lines 38; places 6; last review 2026-10-26; terms added 0; in delphside/programme#378\n- R1 reader — 1.5 *Roles by name* — "you" in a table cell\n- R1 cost: reader 60k, 80%, 2 runs\n- R2 none\n- R2 cost: reader 60k, 80%, 2 runs\n\n#### docs/b.md\n- doc: docs/b.md; type code; words 3026; change code; lines 38; places 6; last review never; terms added 0; in delphside/tile-lite-elite#700\n- R1 truth — 1.5 *Roles by name* — "you" in a table cell\n- R1 cost: truth 5.4k, 90%\n\n- owner — not reviewed',
    "caused by another finding and by the owner": '- doc: docs/a.md; type rule; words 3026; change applied; lines 38; places 6; last review 2026-10-26; terms added 0\n- R1 reader — 1.5 *Roles by name* — "you" in a table cell\n- R1 reader — 1.5 *Roles by name* — "you" in a table cell (from a fix to R1 reader)\n- R1 cost: reader 60k, 80%, 2 runs\n- R2 reader — 1.5 *Roles by name* — "you" in a table cell (from a fix to R1 reader)\n- R2 reader — 1.5 *Roles by name* — "you" in a table cell (from a fix to owner)\n- R2 cost: reader 60k, 80%, 2 runs\n- owner — not reviewed',
    "two reviewers on one finding": '- doc: docs/a.md; type rule; words 3026; change applied; lines 38; places 6; last review 2026-10-26; terms added 0\n- R1 reader — 1.5 *Roles by name* — "you" in a table cell (also truth)\n- R1 cost: reader 60k, 80%, 2 runs; truth 70k, 80%\n- owner — not reviewed',
}


class UpgradingAVersion1Record(Cases):
    def test_a_version_1_pull_request_body_is_upgraded_and_every_other_byte_kept(self):
        rec = a_record()
        old = v1_body(rec)
        self.expect("it is refused as it stands", True, bool(review.problems(old)))
        out = rc.upgrade_one(REF, old)
        self.expect("converted", "converted", out.status)
        self.expect("the model reads it", ([], rec), (review.problems(out.body), review.read(out.body)))
        self.expect("the data is version 2 with ordinal 1 and pairs", True,
                    '"version":2' in out.body and '"ordinal":1' in out.body and '["reader",1],["truth",1]' in out.body)
        self.expect("only the data block moved", old.replace(v1_block(rec), review.dump(rec)), out.body)

    def test_a_footer_and_text_around_the_section_are_kept(self):
        rec = a_record()
        old = v1_body(rec, after="\n\n---\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n")
        out = rc.upgrade_one(REF, old)
        self.assertIn("🤖 Generated with", out.body)
        self.expect("passes", [], review.problems(out.body))

    def test_a_version_2_record_is_left_alone_so_a_second_run_changes_nothing(self):
        out = rc.upgrade_one(REF, v1_body(a_record()))
        again = rc.upgrade_one(REF, out.body)
        self.expect("already", "already", again.status)
        self.expect("no body to write", None, again.body)

    def test_a_held_record_and_a_none_owed_record_upgrade(self):
        from .test_review import RECORDS
        held, none = RECORDS["a recorded on holder"], RECORDS["a change owing none with a reason"]
        for name, rec in {"held": held, "none owed": none}.items():
            out = rc.upgrade_one(rec.change.ref, v1_body(rec))
            self.expect(name, ("converted", rec, []), (out.status, review.read(out.body), review.problems(out.body)))
            self.assertIn('"version":2', out.body)

    def test_a_block_that_does_not_load_as_version_2_is_reported_and_left_untouched(self):
        rec = a_record()
        for name, old in {"an unknown key": v1_body(rec).replace('"version":1', '"version":1,"extra":1'),
                          "a finding by a reviewer the model lacks": v1_body(rec).replace('["reader","truth"]', '["nobody"]'),
                          "a version 3": v1_body(rec).replace('"version":1', '"version":3'),
                          "no block": "## Review rounds\n\n- R1 reader — r — t\n"}.items():
            out = rc.upgrade_one(REF, old)
            self.expect(name, ("untouched", None), (out.status, out.body))
            self.assertTrue(out.reasons, name)

    def test_the_bytes_outside_the_json_are_kept_with_blank_lines_around_the_footers(self):
        rec = a_record()
        footers = "\n\n---\nhttps://claude.ai/code/session_x\n\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_\n"
        for name, old in {"footers after a section at the end": v1_body(rec, after=footers),
                          "footers then a heading": v1_body(rec, after=footers + "\n## Other\n\nmore\n"),
                          "carriage returns": v1_body(rec, after=footers).replace("\n", "\r\n")}.items():
            out = rc.upgrade_one(REF, old)
            self.expect(name, "converted", out.status)
            self.expect(name + ": every byte but the JSON", old.replace(v1_block(rec), review.dump(rec)), out.body)
            self.expect(name + ": it reads", ([], rec), (review.problems(out.body), review.read(out.body)))

    def test_a_record_whose_view_is_not_the_one_it_renders_is_left_untouched(self):
        rec = a_record()
        old = v1_body(rec).replace("- R1 reader", "- R1 reader (edited)")
        out = rc.upgrade_one(REF, old)
        self.expect("untouched, no body", ("untouched", None), (out.status, out.body))

    def test_the_view_of_a_fixture_record_upgraded_is_byte_for_byte_the_one_version_1_rendered(self):
        # the views are literals derived by running `scripts/board/review.py` as it was at 6924637a on each
        # fixture's version 1 form
        from .test_review import RECORDS
        for name, view in OLD_VIEWS.items():
            data = json.loads(v1_block(RECORDS[name]))
            self.expect(name, view, review.render(rc.upgrade_json(json.dumps(data))))

    def test_a_body_with_no_section_has_nothing_to_upgrade(self):
        self.expect("none", "none", rc.upgrade_one(REF, "# T\n").status)


class UpgradingANoteFile(Cases):
    def note(self):
        a = a_record("delphside/programme@" + "a" * 40)
        b = a_record(REF)
        return (a, b, "# Notes\n\n- delphside/programme@" + "a" * 40 + "\n"
                + "\n".join("  " + l if l else "" for l in v1_section(a).split("\n")) + "\n\n- " + REF + "\n"
                + "\n".join("  " + l if l else "" for l in v1_section(b).split("\n")) + "\n")

    def test_each_note_record_is_upgraded_and_the_rest_of_the_file_kept(self):
        a, b, text = self.note()
        new, outcomes = rc.upgrade_note(text)
        self.expect("both converted", ["converted", "converted"], [o.status for o in outcomes])
        self.expect("each reads back", (a, b), (review.current_note(new, a.change.ref), review.current_note(new, REF)))
        self.expect("only the data blocks moved", text.replace(v1_block(a), review.dump(a)).replace(v1_block(b), review.dump(b)), new)
        again, outcomes = rc.upgrade_note(new)
        self.expect("a second run changes nothing", (new, ["already", "already"]), (again, [o.status for o in outcomes]))

    def test_the_command_writes_the_file_only_with_write(self):
        import tempfile
        _, _, text = self.note()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "notes.md"
            path.write_text(text)
            with Stubs({}) as s:
                done = s.run("--upgrade", "--note", str(path))
            self.expect("printed, not written", (0, text, True), (done.code, path.read_text(), "would convert" in done.out))
            with Stubs({}) as s:
                done = s.run("--upgrade", "--note", str(path), "--write")
            self.expect("written", (0, True, 0), (done.code, path.read_text() != text and '"version":2' in path.read_text(),
                                                  s.patch.call_count))
            before = path.read_text()
            with Stubs({}) as s:
                s.run("--upgrade", "--note", str(path), "--write")
            self.expect("a second run changes nothing", before, path.read_text())

    def test_note_and_merged_since_need_upgrade(self):
        with Stubs({}) as s, self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                s.run("--note", "x.md")


class TheUpgradeCommand(Cases):
    OTHER = "delphside/tile-lite-elite#9"

    def test_pr_prints_without_write_and_patches_with_it(self):
        old = v1_body(a_record())
        with Stubs({REF: old}) as s:
            done = s.run("--upgrade", "--pr", REF)
        self.expect("printed", (0, 0, True), (done.code, s.patch.call_count, "would convert" in done.out))
        with Stubs({REF: old}) as s:
            done = s.run("--upgrade", "--pr", REF, "--write")
        self.expect("patched once", (0, 1), (done.code, s.patch.call_count))
        path, payload = s.patch.call_args.args
        self.expect("to the pull request, a record that reads", ("repos/delphside/programme/pulls/400", [], 2),
                    (path, review.problems(payload["body"]), review.read(payload["body"]).version))

    def test_open_upgrades_each_open_pull_request_and_leaves_a_version_2_alone(self):
        v2 = rc.upgrade_one(self.OTHER, v1_body(a_record(self.OTHER))).body
        with Stubs({REF: v1_body(a_record()), self.OTHER: v2}) as s:
            done = s.run("--upgrade", "--open", "--write")
        self.expect("one written", (0, ["repos/delphside/programme/pulls/400"]),
                    (done.code, [c.args[0] for c in s.patch.call_args_list]))
        self.assertIn(f"{self.OTHER}: already in the model's form", done.out)

    def test_a_block_that_does_not_load_is_reported_and_not_written(self):
        with Stubs({REF: v1_body(a_record()).replace('"version":1', '"version":1,"extra":1')}) as s:
            done = s.run("--upgrade", "--open", "--write")
        self.expect("not written", (0, 0), (done.code, s.patch.call_count))
        self.assertIn("left untouched", done.out)

    def test_merged_since_upgrades_the_pull_requests_merged_on_or_after_the_date_and_the_digest_reads_them(self):
        from board.digest import review_rounds
        from board.sources import MergedPullRequest
        merged = (MergedPullRequest("delphside/programme", 400, "t", v1_body(a_record())),
                  MergedPullRequest("delphside/tile-lite-elite", 9, "t2", v1_body(a_record(self.OTHER))))
        seen = []

        def merged_pull_requests(since):
            seen.append(since)
            return merged
        with Stubs({}) as s, mock.patch.object(rc, "merged_pull_requests", merged_pull_requests):
            done = s.run("--upgrade", "--merged-since", "2026-12-14", "--write")
        self.expect("the digest's source, asked once from the date", ["2026-12-14"], seen)
        self.expect("both patched", (0, ["repos/delphside/programme/pulls/400", "repos/delphside/tile-lite-elite/pulls/9"]),
                    (done.code, [c.args[0] for c in s.patch.call_args_list]))
        bodies = {c.args[0]: c.args[1]["body"] for c in s.patch.call_args_list}
        prs = [MergedPullRequest("delphside/programme", 400, "t", bodies["repos/delphside/programme/pulls/400"]),
               MergedPullRequest("delphside/tile-lite-elite", 9, "t2", bodies["repos/delphside/tile-lite-elite/pulls/9"])]
        reviewed = review_rounds(prs)
        self.expect("the digest reads the upgraded records", [("delphside/programme", 400), ("delphside/tile-lite-elite", 9)],
                    [(r.repository, r.number) for r in reviewed])
        self.expect("with their counts", 4, sum(Counts().add(r.record).findings for r in reviewed))

    def test_merged_since_is_not_main_only_so_it_does_not_ask_the_main_only_source(self):
        from board.sources import MergedPullRequest
        with Stubs({}) as s, mock.patch.object(rc, "merged_pull_requests", lambda since: (
                MergedPullRequest("delphside/programme", 400, "t", v1_body(a_record())),)):
            done = s.run("--upgrade", "--merged-since", "2026-12-14")
        self.expect("printed only", (0, 0, True), (done.code, s.patch.call_count, "would convert" in done.out))
        self.assertFalse(hasattr(rc, "merged_since"))

    def test_merged_since_with_a_repository_unread_exits_2_and_names_it(self):
        from board.sources import MergedPullRequest, MergedPullRequests
        found = MergedPullRequests((MergedPullRequest("delphside/programme", 400, "t", v1_body(a_record())),))
        found.unread = ("delphside/dark-portal",)
        with Stubs({}) as s, mock.patch.object(rc, "merged_pull_requests", lambda since: found):
            done = s.run("--upgrade", "--merged-since", "2026-12-14")
        self.expect("not complete", 2, done.code)
        self.assertIn("delphside/dark-portal", done.err)

    def test_a_bad_date_is_refused(self):
        with Stubs({}) as s, self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            s.run("--upgrade", "--merged-since", "14 Dec")

    def test_a_bad_pr_is_a_usage_error_and_a_missing_note_an_error_with_no_traceback(self):
        with Stubs({}) as s:
            with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(io.StringIO()):
                s.run("--upgrade", "--pr", "BAD")
            self.expect("usage error", 64, raised.exception.code)
            done = s.run("--upgrade", "--note", "/nonexistent/MISSING.md")
        self.expect("an error", 2, done.code)
        self.assertIn("cannot read", done.err)
        self.assertNotIn("Traceback", done.err)

    def test_the_docstring_says_the_upgrade_is_the_second_one_off(self):
        doc = SCRIPT.read_text().split('"""')[1]
        for fragment in ("is the second one-off (R12", "goes with step 5", "--upgrade --merged-since"):
            self.assertIn(fragment, doc)


if __name__ == "__main__":
    unittest.main()
