"""`board-review-record.py`'s write commands: `round`, `owner`, `recorded-on` and `none-owed`.

The conditions are the helper's rules in #372's design and handover, not the code's: a Round
is only what the judgments list, the sizes are git's and `wc`'s, a refused write changes
nothing, and what is written is what `check` passes. `gh` is the `world.py` stub holding
pull request bodies and logging writes; git is a real repository built in a temporary directory.
"""

import contextlib
import io
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from board import review
from board.digest import Counts

from . import profiles
from .gitrepo import History
from .test_review_record_cli import _command
from .world import World

REPO = "fakeorg/programme"
OTHER_REPO = "fakeorg/widget"
PR = f"{REPO}#7"
SHA = "a" * 40
COMMIT = f"{REPO}@{SHA}"
BEFORE = "# Title\n\nSome text.\n\n"
AFTER = "\n\n## Other\n\nmore text\n"
BODY = BEFORE + "## Review rounds\n" + AFTER
FOOTER = "https://claude.ai/code/session_abc"

A_BASE = "".join(f"line {i} of the base\n" for i in range(1, 11))
A_NEW = A_BASE.replace("line 2 of the base", "line 2 changed words here").replace("line 8 of the base", "eight") + "an added line\n"
B_NEW = "a new file of seven words\nand a second line\n"


def findings_block(reviewer, estimate, findings):
    return f"Some prose.\n\n```json review-findings\n{json.dumps({'reviewer': reviewer, 'estimate': estimate, 'findings': findings})}\n```\n"


def finding(id, document="docs/a.md", rule="a rule", text="a text", grade="material", evidence="verified"):
    return dict(id=id, document=document, rule=rule, text=text, grade=grade, evidence=evidence)


READER = findings_block("reader", 80, [finding("1", rule="reader's rule", text="reader's text"),
                                       finding("2", grade="minor", text="a minor"),
                                       finding("3", text="the shared fault")])
TRUTH = findings_block("truth", 90, [finding("1", text="the shared fault, as truth saw it"),
                                     finding("2", document="docs/b.md", text="truth's own")])
CHANGE = findings_block("change", 70, [finding("1", document=None, text="a whole-review finding")])
REFERENCE = findings_block("reference", None, [])

JUDGMENTS = {
    "documents": [
        {"path": "docs/a.md", "change": PR, "type": "rule", "kind": "applied", "last_review": "2026-10-26", "terms_added": 1},
        {"path": "docs/b.md", "change": PR, "type": "code", "kind": "code", "last_review": "never", "terms_added": 0}],
    "runs": [
        {"reviewer": "reader", "scope": "docs/a.md", "tokens": 60000, "runs": 2},
        {"reviewer": "truth", "scope": "docs/b.md", "tokens": 5400, "runs": 1},
        {"reviewer": "change", "scope": None, "tokens": 80000, "runs": 2},
        {"reviewer": "reference", "scope": None, "tokens": 1500, "runs": 1}],
    "findings": [
        {"from": [["reader", "1"]], "rule": "1.5 *Roles by name*"},
        {"from": [["reader", "3"], ["truth", "1"]], "count": 2},
        {"from": [["truth", "2"]], "caused_by": "#0"},
        {"from": [["change", "1"]], "caused_by": "owner", "on_resume": True}]}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.world = World()
        self.world.add_pull(REPO, 7, body=BODY)
        self.world.add_pull(REPO, 8, body="# Other change\n")
        self.repo = History()
        self.addCleanup(self.repo.close)
        (self.repo.path / "docs").mkdir()
        (self.repo.path / "docs" / "a.md").write_text(A_BASE)
        self.repo.git("add", "-A")
        self.repo.commit("base")
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
        (self.repo.path / "docs" / "a.md").write_text(A_NEW)
        (self.repo.path / "docs" / "b.md").write_text(B_NEW)
        self.repo.git("add", "-A")
        self.repo.commit("change")
        self.at_head()

    def at_head(self, number=7, repo=None, history=None):
        """The pull request's head is this checkout's `HEAD`, as a pull request's is."""
        history = history or self.repo
        pull = self.world.pulls[(REPO if repo is None else repo, number)]
        pull["head"]["sha"] = history.git("rev-parse", "HEAD").strip()
        pull["base"]["sha"] = history.git("rev-parse", "refs/remotes/origin/main").strip()

    # -- running ----------------------------------------------------------
    def run_cmd(self, *argv, cwd=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("subprocess.run", self.world), profiles.inside(cwd or self.repo.path), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = _command().main(list(argv))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def file(self, name, text):
        path = self.dir / name
        path.write_text(text if isinstance(text, str) else json.dumps(text))
        return str(path)

    def reports(self, *texts):
        return [self.file(f"report{i}.md", t) for i, t in enumerate(texts)]

    def round_args(self, n=1, reports=(READER, TRUTH, CHANGE, REFERENCE), judgments=None, *extra, pr=PR):
        return ["round", "--pr", pr, "--round", str(n), "--reports", *self.reports(*reports), "--judgments",
                self.file(f"judgments{n}.json", JUDGMENTS if judgments is None else judgments), *extra]

    def body(self, number=7):
        return self.world.pulls[(REPO, number)]["body"]

    def record(self, number=7):
        return review.read(self.body(number))

    def writes(self):
        return self.world.body_writes()

    def first_round(self):
        code, out, err = self.run_cmd(*self.round_args())
        self.assertEqual((0, ""), (code, err), out)

    # -- the truth about git ---------------------------------------------
    def measured(self, path):
        words = int(subprocess.run(f"git show HEAD:{path} | wc -w", shell=True, cwd=self.repo.path,
                                   capture_output=True, text=True).stdout)
        diff = self.repo.git("diff", "-U0", "origin/main...HEAD", "--", path)
        numstat = self.repo.git("diff", "--numstat", "-U0", "origin/main...HEAD", "--", path).split()
        return words, int(numstat[0]) + int(numstat[1]), len(re.findall(r"^@@", diff, re.M))

    def checks(self, number=7):
        """`check`, the default command, on the pull request as written."""
        code, out, err = self.run_cmd("--pr", f"{REPO}#{number}", "--exit-code")
        self.assertEqual((0, ""), (code, err), out)
        self.assertTrue(out.startswith("ok review record"), out)


class TheRound(Fixture):
    def test_it_writes_the_round_from_the_reports_and_the_judgments(self):
        self.first_round()
        rec = self.record()
        self.assertEqual(PR, rec.change.ref)
        self.assertEqual((PR,), rec.changes)
        self.assertEqual(review.Owner("not reviewed", ()), rec.owner)
        self.assertEqual((1,), tuple(r.n for r in rec.rounds))
        found = rec.rounds[0].findings
        self.assertEqual([("R1-1", (("reader", 1),), "1.5 *Roles by name*", "reader's text", "docs/a.md", 1, None, False),
                          ("R1-2", (("reader", 1), ("truth", 1)), "a rule", "the shared fault", "docs/a.md", 2, None, False),
                          ("R1-3", (("truth", 1),), "a rule", "truth's own", "docs/b.md", 1, "R1-1", False),
                          ("R1-4", (("change", 1),), "a rule", "a whole-review finding", None, 1, "owner", True)],
                         [(f.id, f.reviewers, f.rule, f.text, f.document, f.count, f.caused_by, f.on_resume) for f in found])
        self.assertNotIn("a minor", self.body())
        self.assertEqual([None] * 4, [f.missed_in for f in found])

    def test_the_runs_take_their_tokens_from_the_judgments_and_their_estimates_from_the_reports(self):
        self.first_round()
        runs = [(r.reviewer, r.scope, r.tokens, r.runs, r.estimate) for r in self.record().rounds[0].runs]
        self.assertEqual([("reader", "docs/a.md", 60000, 2, 80), ("truth", "docs/b.md", 5400, 1, 90),
                          ("change", None, 80000, 2, 70), ("reference", None, 1500, 1, None)], runs)

    def test_the_documents_take_type_and_kind_from_the_judgments_and_their_size_from_git(self):
        self.first_round()
        docs = {d.path: d for d in self.record().documents}
        self.assertEqual(("rule", "applied", "2026-10-26", 1), (docs["docs/a.md"].type, docs["docs/a.md"].kind,
                                                                docs["docs/a.md"].last_review, docs["docs/a.md"].terms_added))
        self.assertEqual(("code", "code", "never"), (docs["docs/b.md"].type, docs["docs/b.md"].kind, docs["docs/b.md"].last_review))
        for path, d in docs.items():
            self.assertEqual(self.measured(path), (d.words, d.lines, d.places), path)
        self.assertEqual(3, docs["docs/a.md"].places)

    def test_a_second_round_keeps_a_documents_inputs_and_measures_it_again(self):
        self.first_round()
        (self.repo.path / "docs" / "a.md").write_text(A_NEW + "and one more line\n")
        self.repo.git("add", "-A")
        self.repo.commit("more")
        self.at_head()
        judgments = {"documents": [{"path": "docs/a.md", "change": PR, "type": "design", "kind": "new-rule",
                                    "last_review": "never", "terms_added": 9}],
                     "runs": [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1000, "runs": 1}],
                     "findings": []}
        code, _, err = self.run_cmd(*self.round_args(2, (READER,), judgments))
        self.assertEqual((0, ""), (code, err))
        a = {d.path: d for d in self.record().documents}["docs/a.md"]
        self.assertEqual(("rule", "applied", "2026-10-26", 1), (a.type, a.kind, a.last_review, a.terms_added))
        self.assertEqual(self.measured("docs/a.md"), (a.words, a.lines, a.places))

    def test_a_later_round_names_an_earlier_finding_as_the_cause(self):
        self.first_round()
        judgments = {"documents": [], "runs": [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1000, "runs": 1}],
                     "findings": [{"from": [["reader", "1"]], "caused_by": "R1-2", "missed_in": 1}]}
        code, _, err = self.run_cmd(*self.round_args(2, (READER,), judgments))
        self.assertEqual((0, ""), (code, err))
        f = self.record().rounds[1].findings[0]
        self.assertEqual(("R2-1", "R1-2", 1), (f.id, f.caused_by, f.missed_in))

    def test_a_judged_text_and_document_override_the_reviewers(self):
        judgments = json.loads(json.dumps(JUDGMENTS))
        judgments["findings"] = [{"from": [["reader", "1"]], "text": "my words", "document": "docs/b.md"}]
        judgments["runs"] = judgments["runs"][:2]
        code, _, err = self.run_cmd(*self.round_args(1, (READER, TRUTH), judgments))
        self.assertEqual((0, ""), (code, err))
        f = self.record().rounds[0].findings[0]
        self.assertEqual(("my words", "docs/b.md", "reader's rule"), (f.text, f.document, f.rule))

    def test_an_existing_round_is_refused_and_nothing_is_written(self):
        self.first_round()
        before, writes = self.body(), len(self.writes())
        code, _, err = self.run_cmd(*self.round_args(1))
        self.assertEqual(1, code)
        self.assertIn("round 1 is already in the record", err)
        self.assertEqual((before, writes), (self.body(), len(self.writes())))

    def test_the_first_round_on_a_section_owing_none_starts_the_record(self):
        self.run_cmd("none-owed", "--pr", PR, "--reason", "a typo")
        self.assertEqual("none", self.record().change.owes)
        self.first_round()
        self.assertEqual("rounds", self.record().change.owes)

    def test_the_first_round_on_a_body_with_no_section_adds_one_at_the_end(self):
        self.world.pulls[(REPO, 7)]["body"] = "# Title\n\nNo section here"
        self.first_round()
        self.assertTrue(self.body().startswith("# Title\n\nNo section here\n\n## Review rounds\n\n<!-- review-record "))
        self.checks()

    def test_an_unreadable_section_is_not_overwritten(self):
        self.world.pulls[(REPO, 7)]["body"] = BODY.replace("## Review rounds\n", "## Review rounds\n\n- R1 reader — a rule — text\n")
        kept = self.body()
        code, _, err = self.run_cmd(*self.round_args())
        self.assertEqual(1, code)
        self.assertIn("no review-record data block", err)
        self.assertEqual(kept, self.body())

    def test_a_review_recorded_on_another_change_takes_no_round_here(self):
        self.first_round()
        self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)
        before = self.body(8)
        code, _, err = self.run_cmd(*self.round_args(1, pr=f"{REPO}#8"))
        self.assertEqual(1, code)
        self.assertIn("recorded on", err)
        self.assertEqual(before, self.body(8))


class WhatItKeeps(Fixture):
    def test_every_other_byte_of_the_body_is_kept(self):
        self.first_round()
        body = self.body()
        self.assertTrue(body.startswith(BEFORE + "## Review rounds\n\n"))
        self.assertTrue(body.endswith(AFTER))
        self.assertEqual(AFTER, body[body.index("\n\n## Other"):])

    def test_a_footer_the_section_ends_with_is_kept_after_the_record(self):
        self.world.pulls[(REPO, 7)]["body"] = "## Review rounds\n\n---\n" + FOOTER + "\n"
        self.first_round()
        self.assertTrue(self.body().endswith("\n\n---\n" + FOOTER + "\n"), self.body())
        self.checks()

    def test_a_body_with_windows_line_endings_is_written_with_them(self):
        self.world.pulls[(REPO, 7)]["body"] = BODY.replace("\n", "\r\n")
        self.first_round()
        self.assertNotIn("\r\n\n", self.body())
        self.assertTrue(self.body().endswith(AFTER.replace("\n", "\r\n")))
        self.checks()

    def test_a_second_round_and_the_owner_leave_the_earlier_round_unchanged_in_the_data(self):
        self.first_round()
        first = self.record().rounds[0]
        data = lambda: json.loads(re.search(r"<!-- review-record (.*?) -->", self.body()).group(1))
        was = json.dumps(data()["rounds"][0], sort_keys=True)
        judgments = {"documents": [], "runs": [{"reviewer": "truth", "scope": "docs/a.md", "tokens": 700, "runs": 1}],
                     "findings": []}
        self.assertEqual(0, self.run_cmd(*self.round_args(2, (TRUTH,), judgments))[0])
        self.assertEqual(0, self.run_cmd("owner", "--finding", "1.5 *Roles by name*", "missed", "--count", "2",
                                         "--after-merge", "2026-12-01", "--pr", PR)[0])
        self.assertEqual(was, json.dumps(data()["rounds"][0], sort_keys=True))
        self.assertEqual(first, self.record().rounds[0])
        self.assertEqual(2, len(self.record().rounds))


class TheMeasuring(Fixture):
    def test_words_lines_and_places_are_what_wc_and_git_diff_say(self):
        self.first_round()
        for d in self.record().documents:
            self.assertEqual(self.measured(d.path), (d.words, d.lines, d.places), d.path)
        b = {d.path: d for d in self.record().documents}["docs/b.md"]
        self.assertEqual((10, 2, 1), (b.words, b.lines, b.places))

    def test_base_and_head_are_taken_from_the_flags(self):
        first = self.repo.git("rev-parse", "HEAD~1")
        self.assertEqual(0, self.run_cmd(*self.round_args(1, (READER, TRUTH, CHANGE, REFERENCE), None,
                                                          "--base", first, "--head", "HEAD"))[0])
        b = {d.path: d for d in self.record().documents}["docs/a.md"]
        self.assertEqual(self.measured("docs/a.md"), (b.words, b.lines, b.places))
        (self.repo.path / "docs" / "a.md").write_text(A_NEW + "x y z\n")
        self.repo.git("add", "-A")
        self.repo.commit("later")
        self.world.pulls[(REPO, 7)]["body"] = BODY
        self.assertEqual(0, self.run_cmd(*self.round_args(1, (READER, TRUTH, CHANGE, REFERENCE), None,
                                                          "--head", "HEAD~1"))[0])
        a = {d.path: d for d in self.record().documents}["docs/a.md"]
        self.assertEqual(len(A_NEW.split()), a.words)

    def test_another_repositorys_document_is_measured_in_its_own_checkout(self):
        other = History()
        self.addCleanup(other.close)
        (other.path / "x.md").write_text("one two\n")
        other.git("add", "-A")
        other.commit("base")
        other.git("update-ref", "refs/remotes/origin/main", "HEAD")
        (other.path / "x.md").write_text("one two three four five\nsix\n")
        other.git("add", "-A")
        other.commit("change")
        change = f"{OTHER_REPO}#3"
        self.world.add_pull(OTHER_REPO, 3, body="")
        self.at_head(3, OTHER_REPO, other)
        self.first_round()
        self.assertEqual(0, self.run_cmd("recorded-on", "--pr", change, "--holder", PR)[0])
        judgments = {"documents": [{"path": "x.md", "change": change, "type": "rule", "kind": "applied",
                                    "last_review": "never", "terms_added": 0}],
                     "runs": [{"reviewer": "reader", "scope": "x.md", "tokens": 900, "runs": 1}], "findings": []}
        args = self.round_args(2, (READER,), judgments)
        code, _, err = self.run_cmd(*args)
        self.assertEqual(1, code)
        self.assertIn(f"--repo-root {OTHER_REPO}=PATH", err)
        code, _, err = self.run_cmd(*args, "--repo-root", f"{OTHER_REPO}={other.path}")
        self.assertEqual((0, ""), (code, err))
        x = {d.path: d for d in self.record().documents}["x.md"]
        self.assertEqual((change, 6, 3, 1), (x.change, x.words, x.lines, x.places))
        # the documents already held are measured again, in this checkout
        a = {d.path: d for d in self.record().documents}["docs/a.md"]
        self.assertEqual(self.measured("docs/a.md"), (a.words, a.lines, a.places))

    def test_a_document_of_a_change_without_its_checkout_is_refused(self):
        judgments = json.loads(json.dumps(JUDGMENTS))
        judgments["documents"][1]["change"] = f"{OTHER_REPO}#3"
        code, _, err = self.run_cmd(*self.round_args(1, judgments=judgments))
        self.assertEqual(1, code)
        self.assertIn(f"--repo-root {OTHER_REPO}=PATH", err)
        self.assertEqual([], self.writes())

    def test_a_document_of_another_pull_request_in_this_repository_is_refused_for_want_of_its_checkout(self):
        other = History()
        self.addCleanup(other.close)
        (other.path / "c.md").write_text("one\n")
        other.git("add", "-A")
        other.commit("base")
        other.git("update-ref", "refs/remotes/origin/main", "HEAD")
        (other.path / "c.md").write_text("one two three\nfour\n")
        other.git("add", "-A")
        other.commit("change")
        self.at_head(8, REPO, other)
        self.first_round()
        self.assertEqual(0, self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)[0])
        judgments = {"documents": [{"path": "c.md", "change": f"{REPO}#8", "type": "rule", "kind": "applied",
                                    "last_review": "never", "terms_added": 0}],
                     "runs": [{"reviewer": "reader", "scope": "c.md", "tokens": 900, "runs": 1}], "findings": []}
        args = self.round_args(2, (READER,), judgments)
        before = self.body()
        code, _, err = self.run_cmd(*args)
        self.assertEqual(1, code, err)
        self.assertIn(f"--repo-root {REPO}=PATH", err)
        self.assertEqual(before, self.body(), "not measured in this checkout, which is this change's")
        code, _, err = self.run_cmd(*args, "--repo-root", f"{REPO}={other.path}")
        self.assertEqual((0, ""), (code, err))
        c = {d.path: d for d in self.record().documents}["c.md"]
        self.assertEqual((f"{REPO}#8", 4, 3, 1), (c.change, c.words, c.lines, c.places))

    def test_a_commit_recorded_on_a_holder_is_measured_as_that_commit_once_it_is_on_main(self):
        other = History()
        self.addCleanup(other.close)
        (other.path / "c.md").write_text("one\n")
        other.git("add", "-A")
        other.commit("base")
        (other.path / "c.md").write_text("one two three\nfour\n")
        other.git("add", "-A")
        other.commit("the commit")
        sha = other.git("rev-parse", "HEAD")
        other.git("update-ref", "refs/remotes/origin/main", sha)
        (other.path / "c.md").write_text("one two three\nfour\nlater work\n")
        other.git("add", "-A")
        other.commit("later")
        commit = f"{REPO}@{sha}"
        self.first_round()
        note = self.dir / "note.md"
        self.assertEqual(0, self.run_cmd("recorded-on", "--note", str(note), "--commit", commit, "--holder", PR)[0])
        judgments = {"documents": [{"path": "c.md", "change": commit, "type": "rule", "kind": "applied",
                                    "last_review": "never", "terms_added": 0}],
                     "runs": [{"reviewer": "reader", "scope": "c.md", "tokens": 900, "runs": 1}], "findings": []}
        code, _, err = self.run_cmd(*self.round_args(2, (READER,), judgments), "--repo-root", f"{REPO}={other.path}")
        self.assertEqual((0, ""), (code, err))
        c = {d.path: d for d in self.record().documents}["c.md"]
        self.assertEqual((commit, 3, 1), (c.change, c.lines, c.places))

    def test_a_document_missing_at_head_is_refused(self):
        judgments = json.loads(json.dumps(JUDGMENTS))
        judgments["documents"][1]["path"] = "docs/none.md"
        judgments["runs"][1]["scope"] = "docs/none.md"
        judgments["findings"][2] = {"from": [["truth", "1"]]}
        code, _, err = self.run_cmd(*self.round_args(1, judgments=judgments))
        self.assertEqual(1, code, "a path in neither the base nor the head is a refusal")
        self.assertIn("docs/none.md", err)
        self.assertIn("neither the base", err)
        self.assertEqual([], self.writes())


class WhatItRefuses(Fixture):
    def refused(self, *args, why, status=1):
        """Refused for a business reason, exit 1 (docs/1.10), or `status` 2 for a technical one."""
        before = self.body()
        code, out, err = self.run_cmd(*args)
        self.assertEqual(status, code, (out, err))
        self.assertIn(why, err)
        self.assertEqual("", out)
        self.assertEqual([], self.writes())
        self.assertEqual(before, self.body())

    def judged(self, **changes):
        out = json.loads(json.dumps(JUDGMENTS))
        out.update(changes)
        return out

    def test_a_judgment_naming_a_finding_no_report_holds(self):
        findings = [*JUDGMENTS["findings"], {"from": [["reader", "9"]]}]
        self.refused(*self.round_args(judgments=self.judged(findings=findings)), why="holds no finding '9'")

    def test_a_judgment_naming_a_reviewer_with_no_report(self):
        self.refused(*self.round_args(reports=(READER, TRUTH, CHANGE, REFERENCE), judgments=self.judged(
            findings=[{"from": [["reader", "1"]]}, {"from": [["change", "1"], ["reader", "1"]]}])), why="judged twice")
        self.refused(*self.round_args(reports=(READER,), judgments=self.judged(
            runs=JUDGMENTS["runs"][:1], findings=[{"from": [["truth", "1"]]}])), why="no report from the truth reviewer")

    def test_a_token_figure_that_is_not_a_whole_number(self):
        for figure in ("1,200k", 1.2, "1200", True, 0, -5):
            runs = json.loads(json.dumps(JUDGMENTS["runs"]))
            runs[0]["tokens"] = figure
            self.refused(*self.round_args(judgments=self.judged(runs=runs)), why="tokens")

    def test_a_malformed_findings_block(self):
        cases = {"none": "no block at all\n", "not closed": "```json review-findings\n{}\n",
                 "not json": "```json review-findings\n{nope}\n```\n",
                 "an unknown key": findings_block("reader", 80, []).replace('"findings"', '"extra": 1, "findings"'),
                 "a missing key": "```json review-findings\n" + json.dumps({"reviewer": "reader", "estimate": 80}) + "\n```\n",
                 "a bad grade": findings_block("reader", 80, [finding("1", grade="serious")]),
                 "an id twice": findings_block("reader", 80, [finding("1"), finding("1")]),
                 "no estimate from a reader": findings_block("reader", None, []),
                 "an estimate over 100": findings_block("reader", 101, []),
                 "a bad reviewer": findings_block("nobody", 50, [])}
        for name, text in cases.items():
            with self.subTest(name):
                self.refused(*self.round_args(reports=(text, TRUTH, CHANGE, REFERENCE)), why="report ")

    def test_the_last_findings_block_is_the_one_read(self):
        early = findings_block("reader", 10, [finding("1", text="an early draft")])
        code, _, err = self.run_cmd(*self.round_args(reports=(early + "\nAfter thought.\n" + READER, TRUTH, CHANGE, REFERENCE)))
        self.assertEqual((0, ""), (code, err))
        self.assertEqual(80, self.record().rounds[0].runs[0].estimate)

    def test_a_report_with_no_run(self):
        self.refused(*self.round_args(judgments=self.judged(runs=JUDGMENTS["runs"][:3])), why="reference reviewer has a report")

    def test_a_record_load_would_refuse(self):
        cases = {"a type that is none": self.judged(documents=[{**JUDGMENTS["documents"][0], "type": "essay"}, JUDGMENTS["documents"][1]]),
                 "a cause that is no finding": self.judged(findings=[{"from": [["reader", "1"]], "caused_by": "R5-5"}]),
                 "a cause from the entry's own": self.judged(findings=[{"from": [["reader", "1"]], "caused_by": "#0"}]),
                 "a cause past the list": self.judged(findings=[{"from": [["reader", "1"]], "caused_by": "#4"}]),
                 "a finding on a document not listed": self.judged(findings=[{"from": [["reader", "1"]], "document": "docs/z.md"}]),
                 "round 0 with a reader": None}
        for name, judgments in cases.items():
            if judgments is None:
                continue
            with self.subTest(name):
                self.refused(*self.round_args(judgments=judgments), why="")
        self.refused(*self.round_args(0), why="round 0 is the reference reviewer's")

    def test_a_long_body_is_written_whole(self):
        """The helper sets no length of its own: GitHub refuses a body it finds too long."""
        padding = "x" * 200_000
        self.world.pulls[(REPO, 7)]["body"] = BODY + padding
        code, _, err = self.run_cmd(*self.round_args())
        self.assertEqual((0, 1), (code, len(self.writes())), err)
        self.assertIn(padding, self.body())
        self.assertEqual(1, len(review.read(self.body()).rounds))

    def test_an_unreadable_judgments_file(self):
        self.refused("round", "--pr", PR, "--round", "1", "--reports", *self.reports(READER),
                     "--judgments", str(self.dir / "nothing.json"), why="cannot read the judgments", status=2)


class TheOwner(Fixture):
    def setUp(self):
        super().setUp()
        self.first_round()

    def test_reviewed_none(self):
        self.assertEqual(0, self.run_cmd("owner", "--none", "--pr", PR)[0])
        self.assertEqual(review.Owner("reviewed, none", ()), self.record().owner)
        self.checks()

    def test_not_reviewed_is_the_start_and_may_be_set_again(self):
        self.run_cmd("owner", "--none", "--pr", PR)
        self.assertEqual(0, self.run_cmd("owner", "--not-reviewed", "--pr", PR)[0])
        self.assertEqual("not reviewed", self.record().owner.result)

    def test_a_finding_makes_the_result_findings_and_another_is_added(self):
        self.assertEqual(0, self.run_cmd("owner", "--finding", "1.2 §2", "a miss", "--pr", PR)[0])
        self.assertEqual(0, self.run_cmd("owner", "--finding", "1.5", "late", "--count", "3",
                                         "--after-merge", "2026-12-01", "--pr", PR)[0])
        self.assertEqual(review.Owner("findings", (review.OwnerFinding("1.2 §2", "a miss", 1, None),
                                                   review.OwnerFinding("1.5", "late", 3, "2026-12-01"))), self.record().owner)
        self.checks()

    def test_a_result_is_not_set_over_findings(self):
        self.run_cmd("owner", "--finding", "r", "t", "--pr", PR)
        before = self.body()
        code, _, err = self.run_cmd("owner", "--none", "--pr", PR)
        self.assertEqual(1, code)
        self.assertIn("findings are recorded", err)
        self.assertEqual(before, self.body())

    def test_after_merge_goes_only_with_a_finding(self):
        self.assertEqual(64, self.run_cmd("owner", "--none", "--after-merge", "2026-12-01", "--pr", PR)[0])
        self.assertEqual(64, self.run_cmd("owner", "--finding", "r", "t", "--after-merge", "soon", "--pr", PR)[0])
        self.assertEqual(64, self.run_cmd("owner", "--pr", PR)[0])
        self.assertEqual(64, self.run_cmd("owner", "--none", "--not-reviewed", "--pr", PR)[0])

    def test_a_finding_run_again_is_not_added_again_and_says_it_was_there(self):
        argv = ["owner", "--finding", "1.2 §2", "a miss", "--after-merge", "2026-12-01", "--pr", PR]
        self.assertEqual(0, self.run_cmd(*argv)[0])
        writes = len(self.writes())
        code, out, err = self.run_cmd(*argv)
        self.assertEqual((0, ""), (code, err))
        self.assertIn("already holds this finding", out)
        self.assertNotIn("wrote review record", out)
        self.assertEqual(writes, len(self.writes()), "nothing is written for it")
        self.assertEqual(1, len(self.record().owner.findings))
        self.assertEqual(1, Counts().add(self.record()).owner)
        # another text, rule or date is another finding
        for other in (["--finding", "1.2 §2", "another miss"], ["--finding", "1.5", "a miss"],
                      ["--finding", "1.2 §2", "a miss"]):
            self.assertEqual(0, self.run_cmd("owner", *other, "--pr", PR)[0])
        self.assertEqual(4, len(self.record().owner.findings))

    def test_there_must_be_a_review_to_set_a_result_on(self):
        code, _, err = self.run_cmd("owner", "--none", "--pr", f"{REPO}#8")
        self.assertEqual(1, code)
        self.assertIn("no review of rounds", err)


class NoneOwedAndRecordedOn(Fixture):
    def test_none_owed_writes_a_change_owing_none(self):
        self.assertEqual(0, self.run_cmd("none-owed", "--pr", PR, "--reason", "a record only")[0])
        rec = self.record()
        self.assertEqual(("none", "a record only", (PR,)), (rec.change.owes, rec.change.reason, rec.changes))
        self.assertEqual("## Review rounds\n\n<!-- review-record " + review.dump(rec) + " -->\n\nNone owed: a record only",
                         self.body()[len(BEFORE):self.body().index("\n\n## Other")])
        self.checks()

    def test_none_owed_is_refused_where_the_section_holds_rounds(self):
        self.first_round()
        before = self.body()
        code, _, err = self.run_cmd("none-owed", "--pr", PR, "--reason", "x")
        self.assertEqual(1, code)
        self.assertIn("already holds rounds", err)
        self.assertEqual(before, self.body())

    def test_recorded_on_writes_both_changes_the_holder_first(self):
        self.first_round()
        self.assertEqual(0, self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)[0])
        mine = self.record(8)
        self.assertEqual((f"{REPO}#8", PR, ()), (mine.change.ref, mine.holder, mine.changes))
        self.assertEqual((PR, f"{REPO}#8"), self.record().changes)
        self.assertEqual([f"repos/{REPO}/pulls/7", f"repos/{REPO}/pulls/8"], [w[1] for w in self.writes()[-2:]])
        self.checks(7)
        self.checks(8)

    def test_recorded_on_twice_adds_the_change_once(self):
        self.first_round()
        self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)
        self.assertEqual(0, self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)[0])
        self.assertEqual((PR, f"{REPO}#8"), self.record().changes)

    def test_recorded_on_is_refused_where_this_change_holds_rounds(self):
        self.first_round()
        self.world.pulls[(REPO, 8)]["body"] = self.body()
        before = self.body(8)
        code, _, err = self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)
        self.assertEqual(1, code)
        self.assertEqual(before, self.body(8))
        self.assertIn("already holds rounds", err)

    def test_recorded_on_a_holder_with_no_review_is_refused_and_writes_nothing(self):
        code, _, err = self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)
        self.assertEqual(1, code)
        self.assertIn("no review of rounds", err)
        self.assertEqual([], self.writes())

    def test_a_holder_written_and_this_change_refused_is_put_back(self):
        self.first_round()
        held = self.body()
        self.world.refuse_writes.add("pulls/8")
        code, _, err = self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)
        self.assertEqual(2, code)
        self.assertEqual(held, self.body(7))
        self.assertEqual("# Other change\n", self.body(8))


class WhatItSends(Fixture):
    def test_each_command_patches_the_pull_request_with_the_body_it_would_leave(self):
        steps = [("none-owed", ["none-owed", "--pr", PR, "--reason", "r"]),
                 ("round", self.round_args()),
                 ("owner", ["owner", "--none", "--pr", PR])]
        for name, argv in steps:
            with self.subTest(name):
                before = len(self.writes())
                self.assertEqual(0, self.run_cmd(*argv)[0])
                method, path, payload = self.writes()[-1]
                self.assertEqual(before + 1, len(self.writes()))
                self.assertEqual(("PATCH", f"repos/{REPO}/pulls/7", {"body": self.body()}), (method, path, payload))
                self.assertEqual({"body"}, set(payload))
                self.assertEqual(review.read(payload["body"]), self.record())
                self.checks()

    def test_a_refused_write_exits_2_and_a_failed_one_exits_75_and_neither_changes_the_body(self):
        for fragment, err, code in (("refuse", "HTTP 403", 2), ("fail", "HTTP 502: bad gateway", 75)):
            with self.subTest(fragment):
                self.world.refuse_writes.clear()
                self.world.fail_writes.clear()
                if fragment == "refuse":
                    self.world.refuse_writes.add("pulls/7")
                else:
                    self.world.fail_writes["pulls/7"] = err
                before = self.body()
                got, _, message = self.run_cmd(*self.round_args())
                self.assertEqual(code, got, message)
                self.assertTrue(message.strip(), "a reason is given")
                self.assertEqual(before, self.body())

    def test_a_pull_request_that_is_not_there_is_exit_2(self):
        code, _, err = self.run_cmd("none-owed", "--pr", f"{REPO}#99", "--reason", "r")
        self.assertEqual(2, code)
        self.assertIn("no pull request", err)

    def test_a_pull_request_read_that_fails_is_not_a_write(self):
        self.world.fail_reads["pulls/7"] = "HTTP 503"
        self.assertEqual(75, self.run_cmd("none-owed", "--pr", PR, "--reason", "r")[0])
        self.assertEqual([], self.writes())

    def test_the_place_is_given_one_way_or_the_other(self):
        self.assertEqual(64, self.run_cmd("none-owed", "--reason", "r")[0])
        self.assertEqual(64, self.run_cmd("none-owed", "--pr", PR, "--note", "n.md", "--commit", COMMIT, "--reason", "r")[0])
        self.assertEqual(64, self.run_cmd("none-owed", "--note", "n.md", "--reason", "r")[0])
        self.assertEqual(64, self.run_cmd("none-owed", "--pr", "7", "--reason", "r")[0])
        self.assertEqual(64, self.run_cmd("none-owed", "--note", "n.md", "--commit", "o/r@abc", "--reason", "r")[0])


class TheNoteForACommit(Fixture):
    def note(self, text="# Week 50\n\nSome text.\n"):
        path = self.dir / "note.md"
        path.write_text(text)
        return path

    def commit_ref(self):
        """The change commit as a straight-to-main change, by its real sha."""
        return f"{REPO}@{self.repo.git('rev-parse', 'HEAD')}"

    def test_a_round_is_written_under_the_commits_bullet_and_reads_back(self):
        path, commit = self.note(), self.commit_ref()
        judgments = json.loads(json.dumps(JUDGMENTS))
        for d in judgments["documents"]:
            d["change"] = commit
        args = [*self.round_args(1, judgments=judgments, pr=PR)]
        args[args.index("--pr"):args.index("--pr") + 2] = ["--note", str(path), "--commit", commit]
        code, _, err = self.run_cmd(*args)
        self.assertEqual((0, ""), (code, err))
        text = path.read_text()
        self.assertTrue(text.startswith("# Week 50\n\nSome text.\n\n- " + commit + "\n  <!-- review-record "), text)
        rec = review.current_note(text, commit)
        self.assertEqual(commit, rec.change.ref)
        self.assertEqual(4, len(rec.rounds[0].findings))
        self.assertEqual([], self.writes())
        for line in text.splitlines()[text.splitlines().index("- " + commit) + 1:]:
            self.assertTrue(line == "" or line.startswith("  "), line)

    def test_a_commit_is_measured_as_that_commit_even_once_it_is_on_main(self):
        # origin/main is at the commit and HEAD is ahead of it: merge-base...HEAD would be empty
        sha = self.repo.git("rev-parse", "HEAD")
        self.repo.git("update-ref", "refs/remotes/origin/main", sha)
        (self.repo.path / "docs" / "a.md").write_text(A_NEW + "later work, not this commit\n")
        self.repo.git("add", "-A")
        self.repo.commit("later")
        commit, path = f"{REPO}@{sha}", self.note()
        judgments = json.loads(json.dumps(JUDGMENTS))
        for d in judgments["documents"]:
            d["change"] = commit
        args = self.round_args(1, judgments=judgments)
        args[args.index("--pr"):args.index("--pr") + 2] = ["--note", str(path), "--commit", commit]
        code, _, err = self.run_cmd(*args)
        self.assertEqual((0, ""), (code, err))
        for d in review.current_note(path.read_text(), commit).documents:
            numstat = self.repo.git("show", "--numstat", "--format=", "-U0", sha, "--", d.path).split()
            hunks = len(re.findall(r"^@@", self.repo.git("show", "--format=", "-U0", sha, "--", d.path), re.M))
            words = int(subprocess.run(f"git show {sha}:{d.path} | wc -w", shell=True, cwd=self.repo.path,
                                       capture_output=True, text=True).stdout)
            self.assertEqual((words, int(numstat[0]) + int(numstat[1]), hunks), (d.words, d.lines, d.places), d.path)
            self.assertGreater(d.lines, 0, d.path)

    def test_a_second_command_replaces_the_entry_and_leaves_the_rest_of_the_note(self):
        path = self.note("- delphside/programme@" + "b" * 40 + "\n  other entry\n\n- " + COMMIT + "\n\nclosing words\n")
        self.assertEqual(0, self.run_cmd("none-owed", "--note", str(path), "--commit", COMMIT, "--reason", "first")[0])
        self.assertEqual(0, self.run_cmd("none-owed", "--note", str(path), "--commit", COMMIT, "--reason", "r")[0])
        text = path.read_text()
        self.assertTrue(text.startswith("- delphside/programme@" + "b" * 40 + "\n  other entry\n\n- " + COMMIT + "\n  <!-- review-record"))
        self.assertTrue(text.endswith("\nclosing words\n"), text)
        self.assertEqual("r", review.current_note(text, COMMIT).change.reason)
        self.assertEqual("none", review.current_note(text, COMMIT).change.owes)

    def test_a_missing_note_is_made(self):
        path = self.dir / "new.md"
        self.assertEqual(0, self.run_cmd("none-owed", "--note", str(path), "--commit", COMMIT, "--reason", "r")[0])
        self.assertTrue(path.read_text().startswith("- " + COMMIT + "\n  <!-- review-record "))

    def test_an_owner_result_goes_under_the_same_bullet(self):
        path, commit = self.note(), self.commit_ref()
        judgments = json.loads(json.dumps(JUDGMENTS))
        for d in judgments["documents"]:
            d["change"] = commit
        args = self.round_args(1, judgments=judgments)
        args[args.index("--pr"):args.index("--pr") + 2] = ["--note", str(path), "--commit", commit]
        self.run_cmd(*args)
        self.assertEqual(0, self.run_cmd("owner", "--none", "--note", str(path), "--commit", commit)[0])
        self.assertEqual("reviewed, none", review.current_note(path.read_text(), commit).owner.result)


class TheNoteForAnOwnerFindingAfterAMerge(Fixture):
    def setUp(self):
        super().setUp()
        self.first_round()
        self.path = self.dir / "note.md"
        self.path.write_text("# Week 51\n\nSome text.\n")

    def finding(self, *extra, date="2026-12-08"):
        return self.run_cmd("owner", "--pr", PR, "--finding", "1.5", "late", "--after-merge", date,
                            "--note", str(self.path), *extra)

    def test_the_pull_request_is_written_and_the_record_goes_under_its_bullet(self):
        code, _, err = self.finding("--count", "2")
        self.assertEqual((0, ""), (code, err))
        text = self.path.read_text()
        self.assertTrue(text.startswith("# Week 51\n\nSome text.\n\n- " + PR + "\n  <!-- review-record "), text)
        self.assertEqual(self.record(), review.current_note(text, PR))
        self.assertEqual(review.Owner("findings", (review.OwnerFinding("1.5", "late", 2, "2026-12-08"),)),
                         self.record().owner)
        for line in text.splitlines()[text.splitlines().index("- " + PR) + 1:]:
            self.assertTrue(line == "" or line.startswith("  "), line)
        self.checks()

    def test_a_second_finding_replaces_the_bullet_and_keeps_the_rest_of_the_note(self):
        self.assertEqual(0, self.finding()[0])
        self.path.write_text(self.path.read_text() + "\nclosing words\n")
        self.assertEqual(0, self.run_cmd("owner", "--pr", PR, "--finding", "1.2", "again", "--after-merge",
                                         "2026-12-09", "--note", str(self.path))[0])
        text = self.path.read_text()
        self.assertEqual(1, text.count("- " + PR + "\n"))
        self.assertNotIn("stale", text)
        self.assertTrue(text.endswith("\nclosing words\n"), text)
        self.assertEqual(2, len(review.current_note(text, PR).owner.findings))

    def test_a_missing_note_is_made(self):
        path = self.dir / "new.md"
        self.assertEqual(0, self.run_cmd("owner", "--pr", PR, "--finding", "r", "t", "--after-merge", "2026-12-08",
                                         "--note", str(path))[0])
        self.assertTrue(path.read_text().startswith("- " + PR + "\n  <!-- review-record "))

    def test_a_refused_or_failed_pull_request_write_leaves_the_note_untouched(self):
        before = self.path.read_text()
        for fail, code in ((self.world.refuse_writes, 2), (self.world.fail_writes, 75)):
            with self.subTest(code):
                self.world.refuse_writes.clear()
                self.world.fail_writes.clear()
                if code == 2:
                    fail.add("pulls/7")
                else:
                    fail["pulls/7"] = "HTTP 502: bad gateway"
                self.assertEqual(code, self.finding()[0])
                self.assertEqual(before, self.path.read_text())

    def test_the_note_goes_with_a_pull_request_only_for_a_finding_after_a_merge(self):
        n = str(self.path)
        for argv in (["owner", "--none", "--pr", PR, "--note", n],
                     ["owner", "--not-reviewed", "--pr", PR, "--note", n],
                     ["owner", "--finding", "r", "t", "--pr", PR, "--note", n],
                     ["none-owed", "--pr", PR, "--reason", "r", "--note", n],
                     ["recorded-on", "--pr", PR, "--holder", f"{REPO}#8", "--note", n],
                     self.round_args(1) + ["--note", n],
                     ["owner", "--finding", "r", "t", "--after-merge", "2026-12-08", "--pr", PR, "--note", n,
                      "--commit", COMMIT]):
            with self.subTest(argv[:3]):
                before = self.body()
                self.assertEqual(64, self.run_cmd(*argv)[0])
                self.assertEqual(before, self.body())
                self.assertEqual("# Week 51\n\nSome text.\n", self.path.read_text())

    def test_a_note_that_cannot_be_written_after_the_pull_request_is_exit_3_and_a_rerun_is_safe(self):
        path = self.dir / "gone" / "note.md"
        argv = ["owner", "--pr", PR, "--finding", "1.5", "late", "--after-merge", "2026-12-08", "--note", str(path)]
        code, _, err = self.run_cmd(*argv)
        self.assertEqual(3, code, err)
        self.assertIn(f"{PR} is written", err)
        self.assertIn("run the same command again", err)
        self.assertEqual(1, len(self.record().owner.findings))
        path.parent.mkdir()
        code, out, err = self.run_cmd(*argv)
        self.assertEqual((0, ""), (code, err), out)
        self.assertIn("already holds this finding", out)
        self.assertEqual(1, len(self.record().owner.findings), "the finding is not added twice")
        self.assertEqual(self.record(), review.current_note(path.read_text(), PR))

    def test_the_digest_counts_the_bullet_the_command_wrote(self):
        from board.digest import note_reviews
        self.assertEqual(0, self.finding("--count", "3")[0])
        got = note_reviews(self.path.read_text())
        self.assertEqual([PR], [ref for ref, _ in got.later])
        self.assertEqual([], got.unparsed)
        record = got.later[0][1]
        inside = Counts().add(record, ("2026-12-07", "2026-12-14"))
        self.assertEqual((3, 0), (inside.owner, inside.tokens))
        self.assertEqual(0, Counts().add(record, ("2026-12-14", "2026-12-20")).owner)
        self.assertEqual([], note_reviews(self.path.read_text(), [PR]).later)


class TheCheckIsUnchanged(Fixture):
    def test_check_is_the_default_and_a_named_command(self):
        self.first_round()
        self.checks()
        for flags in (["check", "--pr", PR, "--exit-code"], ["--pr", PR]):
            code, out, err = self.run_cmd(*flags)
            self.assertEqual((0, ""), (code, err), flags)
            self.assertTrue(out.startswith("ok review record"), out)

    def test_each_write_leaves_a_body_the_check_passes(self):
        for argv in (["none-owed", "--pr", PR, "--reason", "r"], self.round_args(), ["owner", "--none", "--pr", PR],
                     ["owner", "--finding", "r", "t", "--pr", PR]):
            self.assertEqual(0, self.run_cmd(*argv)[0], argv)
            self.checks()
            self.assertEqual([], review.problems(self.body(), None))


class SeveralReportsFromOneReviewer(Fixture):
    """A reader and a truth for each document, each with its own report and estimate."""

    A_READER = findings_block("reader", 80, [finding("1", text="reader on a")])
    B_READER = findings_block("reader", 60, [finding("1", document="docs/b.md", text="reader on b"),
                                             finding("2", document="docs/b.md", text="second")])

    def go(self, runs=None, findings=None, reports=None):
        judgments = {"documents": JUDGMENTS["documents"],
                     "runs": runs if runs is not None else [
                         {"reviewer": "reader", "scope": "docs/a.md", "tokens": 100, "runs": 1, "report": "a-reader.md"},
                         {"reviewer": "reader", "scope": "docs/b.md", "tokens": 200, "runs": 1, "report": "b-reader.md"}],
                     "findings": findings if findings is not None else [
                         {"from": [["reader", "a-reader.md#1"]]},
                         {"from": [["reader", "b-reader.md#1"], ["reader", "b-reader.md#2"]]}]}
        files = [self.file("a-reader.md", self.A_READER), self.file("b-reader.md", self.B_READER)] if reports is None else reports
        return self.run_cmd("round", "--pr", PR, "--round", "1", "--reports", *files,
                            "--judgments", self.file("j.json", judgments))

    def refused(self, why, **kw):
        before = self.body()
        code, _, err = self.go(**kw)
        self.assertEqual(1, code, err)
        self.assertIn(why, err)
        self.assertEqual((before, []), (self.body(), self.writes()))

    def test_each_run_takes_its_estimate_from_the_report_it_names(self):
        code, _, err = self.go()
        self.assertEqual((0, ""), (code, err))
        rnd = self.record().rounds[0]
        self.assertEqual([("docs/a.md", 80), ("docs/b.md", 60)], [(r.scope, r.estimate) for r in rnd.runs])
        self.assertEqual(["reader on a", "reader on b"], [f.text for f in rnd.findings])
        self.assertEqual((("reader", 1),), rnd.findings[1].reviewers)
        self.checks()

    def test_a_plain_id_is_ambiguous(self):
        self.refused("ambiguous", findings=[{"from": [["reader", "1"]]}])

    def test_a_run_without_its_report_is_refused_where_there_are_several(self):
        runs = [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1, "runs": 1}]
        self.refused("has 2 reports", runs=runs)

    def test_a_run_naming_no_such_report_is_refused(self):
        runs = [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1, "runs": 1, "report": "nope.md"}]
        self.refused("names the report 'nope.md'", runs=runs)

    def test_a_report_no_run_names_is_refused(self):
        runs = [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1, "runs": 1, "report": "a-reader.md"}]
        self.refused("named by no run", runs=runs, findings=[])

    def test_a_finding_not_in_the_named_report_is_refused(self):
        self.refused("holds no finding", findings=[{"from": [["reader", "a-reader.md#2"]]}])

    def test_a_reviewers_only_report_needs_no_name(self):
        runs = [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1, "runs": 1, "report": "a-reader.md"}]
        code, _, err = self.go(runs=runs, findings=[{"from": [["reader", "1"]]}],
                               reports=[self.file("a-reader.md", self.A_READER)])
        self.assertEqual((0, ""), (code, err))
        self.assertEqual(80, self.record().rounds[0].runs[0].estimate)


OLD = "- R1 reader — a rule — text"


class ReplacingAnOldFormSection(Fixture):
    """`--replace-old`: a section that is no record is replaced, with the old text printed; a record never is."""

    def setUp(self):
        super().setUp()
        self.old_form()

    def old_form(self):
        self.world.pulls[(REPO, 7)]["body"] = BODY.replace("## Review rounds\n", f"## Review rounds\n\n{OLD}\n")
        self.old = self.body()

    def test_without_the_flag_the_refusal_stays_and_names_the_flag(self):
        for name, argv in (("round", self.round_args()), ("none-owed", ["none-owed", "--pr", PR, "--reason", "r"])):
            with self.subTest(name):
                code, _, err = self.run_cmd(*argv)
                self.assertEqual(1, code)
                self.assertIn("--replace-old", err)
                self.assertNotIn("the helper writes one", err)
                self.assertEqual(self.old, self.body())

    def test_with_the_flag_a_round_replaces_it_and_the_old_text_is_printed_first(self):
        code, _, err = self.run_cmd(*self.round_args(), "--replace-old")
        self.assertEqual(0, code, err)
        self.assertIn(OLD, err)
        self.assertEqual(1, len(self.record().rounds))
        self.assertNotIn(OLD, self.body())
        self.assertTrue(self.body().startswith(BEFORE + "## Review rounds\n\n<!-- review-record "))
        self.assertTrue(self.body().endswith(AFTER))
        self.checks()

    def test_with_the_flag_none_owed_and_recorded_on_replace_it_too(self):
        code, _, err = self.run_cmd("none-owed", "--pr", PR, "--reason", "a typo", "--replace-old")
        self.assertEqual((0, True), (code, OLD in err))
        self.assertEqual("none", self.record().change.owes)
        self.world.pulls[(REPO, 8)]["body"] = BODY.replace("## Review rounds\n", f"## Review rounds\n\n{OLD}\n")
        self.world.pulls[(REPO, 7)]["body"] = BODY
        self.first_round()
        code, _, err = self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR, "--replace-old")
        self.assertEqual((0, True), (code, OLD in err))
        self.assertEqual(PR, self.record(8).holder)

    def test_a_record_is_never_replaced_by_the_flag_even_a_broken_one(self):
        self.world.pulls[(REPO, 7)]["body"] = BODY
        self.first_round()
        good = self.body()
        broken = {"hand-edited view": good.replace("- R1 reader", "- R1 truth"),
                  "version 1": good.replace('"version":2', '"version":1'),
                  "not json": good.replace('{"change"', '{"change"x')}
        for name, text in broken.items():
            with self.subTest(name):
                self.world.pulls[(REPO, 7)]["body"] = text
                code, _, err = self.run_cmd("none-owed", "--pr", PR, "--reason", "r", "--replace-old")
                self.assertEqual(1, code, err)
                self.assertEqual(text, self.body())
                self.assertNotIn("replacing the old-form", err)
        self.world.pulls[(REPO, 7)]["body"] = good
        self.assertEqual(0, self.run_cmd("owner", "--none", "--pr", PR, "--replace-old")[0])
        self.assertEqual("reviewed, none", self.record().owner.result, "on a record the flag changes nothing")

    def test_in_a_note_too(self):
        path = self.dir / "note.md"
        path.write_text(f"- {COMMIT}\n  {OLD}\n\nclosing\n")
        argv = ["none-owed", "--note", str(path), "--commit", COMMIT, "--reason", "r"]
        code, _, err = self.run_cmd(*argv)
        self.assertEqual((1, True), (code, "--replace-old" in err))
        self.assertIn(OLD, path.read_text())
        code, _, err = self.run_cmd(*argv, "--replace-old")
        self.assertEqual((0, True), (code, OLD in err))
        text = path.read_text()
        self.assertNotIn(OLD, text)
        self.assertTrue(text.endswith("closing\n"))
        self.assertEqual("none", review.current_note(text, COMMIT).change.owes)


class TheMeasuringIsFromThePullRequest(Fixture):
    """A pull request's documents are measured against its own base and head, read by REST, not the
    checkout's `HEAD` or `origin/main` (#372 R9, round 3)."""

    def other_change(self, merged=False):
        other = History()
        self.addCleanup(other.close)
        (other.path / "x.md").write_text("one two\n")
        other.git("add", "-A")
        other.commit("base")
        other.git("update-ref", "refs/remotes/origin/main", "HEAD")
        (other.path / "x.md").write_text("one two three four five\nsix\n")
        other.git("add", "-A")
        other.commit("change")
        change = f"{OTHER_REPO}#3"
        self.world.add_pull(OTHER_REPO, 3, body="")
        self.at_head(3, OTHER_REPO, other)
        self.world.pulls[(OTHER_REPO, 3)]["merged"] = merged
        self.first_round()
        self.run_cmd("recorded-on", "--pr", change, "--holder", PR)
        judgments = {"documents": [{"path": "x.md", "change": change, "type": "rule", "kind": "applied",
                                    "last_review": "never", "terms_added": 0}],
                     "runs": [{"reviewer": "reader", "scope": "x.md", "tokens": 900, "runs": 1}], "findings": []}
        return other, change, judgments

    def x(self):
        return {d.path: d for d in self.record().documents}["x.md"]

    def test_a_checkout_at_another_commit_is_measured_at_the_pull_requests_head(self):
        want = self.want()
        self.repo.git("checkout", "-q", "--detach", "HEAD~1")
        self.assertEqual((0, ""), self.run_cmd(*self.round_args())[::2])
        self.assertEqual(want, self.got())

    def want(self):
        return {path: self.measured(path) for path in ("docs/a.md", "docs/b.md")}

    def got(self):
        return {d.path: (d.words, d.lines, d.places) for d in self.record().documents}

    def test_a_local_origin_main_that_has_moved_does_not_change_the_base(self):
        want = self.want()
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertEqual((0, ""), self.run_cmd(*self.round_args())[::2])
        self.assertEqual(want, self.got())

    def test_a_head_the_checkout_cannot_fetch_is_a_failure_naming_it_and_writes_nothing(self):
        self.world.pulls[(REPO, 7)]["head"]["sha"] = "f" * 40
        code, _, err = self.run_cmd(*self.round_args())
        self.assertEqual(2, code, err)
        self.assertIn("has no commit ffffffffffff", err)
        self.assertEqual([], self.writes())

    def test_no_base_or_head_in_the_json_is_refused(self):
        del self.world.pulls[(REPO, 7)]["base"]["sha"]
        code, _, err = self.run_cmd(*self.round_args())
        self.assertEqual(1, code, err)
        self.assertIn("no base and head", err)

    def test_another_pull_requests_document_is_measured_from_its_own_head_whatever_its_checkout_is_at(self):
        other, change, judgments = self.other_change()
        other.git("checkout", "-q", "--detach", "HEAD~1")
        other.git("update-ref", "refs/remotes/origin/main", "HEAD")
        code, _, err = self.run_cmd(*self.round_args(2, (READER,), judgments), "--repo-root", f"{OTHER_REPO}={other.path}")
        self.assertEqual((0, ""), (code, err))
        self.assertEqual((6, 3, 1), (self.x().words, self.x().lines, self.x().places))

    def test_a_base_flag_without_head_names_the_base_for_this_change(self):
        head = self.repo.git("rev-parse", "HEAD").strip()
        code, _, err = self.run_cmd(*self.round_args(), "--base", head)
        self.assertEqual(0, code, err)
        self.assertEqual({"docs/a.md": 0, "docs/b.md": 0}, {d.path: d.lines for d in self.record().documents},
                         "measured from the --base given, not the pull request's base")

    def test_a_head_the_checkout_lacks_is_fetched_from_origin_and_measured(self):
        clone = self.dir / "clone"
        subprocess.run(["git", "clone", "-q", "--no-local", str(self.repo.path), str(clone)], check=True,
                       capture_output=True)
        (self.repo.path / "docs" / "a.md").write_text(A_NEW + "a later line\n")
        self.repo.git("add", "-A")
        self.repo.commit("later")
        self.at_head()
        head = self.repo.git("rev-parse", "HEAD").strip()
        lacks = subprocess.run(["git", "-C", str(clone), "cat-file", "-e", head], capture_output=True)
        self.assertNotEqual(0, lacks.returncode, "the clone lacks the pull request's head")
        want = self.want()
        code, _, err = self.run_cmd(*self.round_args(), cwd=clone)
        self.assertEqual((0, ""), (code, err))
        self.assertEqual(want, self.got())

    def test_the_head_flag_still_names_the_commit_for_this_change(self):
        pr_head = self.repo.git("rev-parse", "HEAD").strip()
        (self.repo.path / "docs" / "a.md").write_text(A_NEW + "a later line\n")
        self.repo.git("add", "-A")
        self.repo.commit("later")
        want = self.want()
        code, _, err = self.run_cmd(*self.round_args(1, (READER, TRUTH, CHANGE, REFERENCE), None, "--head", "HEAD"))
        self.assertEqual((0, ""), (code, err))
        self.assertEqual(want, self.got(), "measured at the commit --head names")
        self.repo.git("checkout", "-q", "--detach", pr_head)
        self.assertNotEqual(want, self.want(), "the pull request's own head measures differently")

    def test_a_base_flag_names_the_base_for_this_change_only(self):
        other, change, judgments = self.other_change()
        here = self.repo.git("rev-parse", "HEAD").strip()
        code, _, err = self.run_cmd(*self.round_args(2, (READER,), judgments), "--repo-root",
                                    f"{OTHER_REPO}={other.path}", "--base", here)
        self.assertEqual((0, ""), (code, err))
        self.assertEqual((6, 3, 1), (self.x().words, self.x().lines, self.x().places))

    def test_a_base_the_checkout_lacks_is_fetched_from_origin_and_measured(self):
        clone = self.dir / "clone"
        subprocess.run(["git", "clone", "-q", "--no-local", str(self.repo.path), str(clone)], check=True,
                       capture_output=True)
        fork = self.repo.git("rev-parse", "HEAD").strip()
        (self.repo.path / "docs" / "b.md").write_text(B_NEW + "a base line\n")
        self.repo.git("add", "-A")
        self.repo.commit("a base the clone lacks")
        self.repo.git("branch", "base-side")
        base = self.repo.git("rev-parse", "HEAD").strip()
        self.repo.git("checkout", "-q", "--detach", fork)
        (self.repo.path / "docs" / "a.md").write_text(A_NEW + "a head line\n")
        self.repo.git("add", "-A")
        self.repo.commit("a head the clone lacks")
        self.world.pulls[(REPO, 7)]["base"]["sha"] = base
        self.world.pulls[(REPO, 7)]["head"]["sha"] = self.repo.git("rev-parse", "HEAD").strip()
        code, _, err = self.run_cmd(*self.round_args(), cwd=clone)
        self.assertEqual((0, ""), (code, err))
        a_md = {d.path: d for d in self.record().documents}["docs/a.md"]
        self.assertEqual((1, 1), (a_md.lines, a_md.places), "measured from the fork, not the base")

    def test_the_documents_of_a_merged_change_keep_their_earlier_sizes(self):
        want = self.want()
        self.first_round()
        self.assertEqual(want, self.got())
        self.world.pulls[(REPO, 7)]["merged"] = True
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD")      # the merge: the base is now the head
        self.world.pulls[(REPO, 7)]["base"]["sha"] = self.repo.git("rev-parse", "HEAD").strip()
        self.assertEqual((0, ""), self.run_cmd(*self.round_args(2, (READER,), {
            "documents": [], "runs": [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1, "runs": 1}],
            "findings": []}))[::2])
        self.assertEqual(want, self.got())

    def test_the_documents_of_another_merged_change_keep_their_earlier_sizes(self):
        other, change, judgments = self.other_change()
        roots = ("--repo-root", f"{OTHER_REPO}={other.path}")
        self.assertEqual(0, self.run_cmd(*self.round_args(2, (READER,), judgments), *roots)[0])
        self.assertEqual((6, 3, 1), (self.x().words, self.x().lines, self.x().places))
        self.world.pulls[(OTHER_REPO, 3)]["merged"] = True
        other.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.world.pulls[(OTHER_REPO, 3)]["base"]["sha"] = other.git("rev-parse", "HEAD").strip()
        self.assertEqual(0, self.run_cmd(*self.round_args(3, (READER,), {"documents": [], "runs": judgments["runs"],
                                                                       "findings": []}), *roots)[0])
        self.assertEqual((6, 3, 1), (self.x().words, self.x().lines, self.x().places))

    def test_a_document_first_seen_after_its_change_merged_is_measured(self):
        other, change, judgments = self.other_change(merged=True)
        code, _, err = self.run_cmd(*self.round_args(2, (READER,), judgments), "--repo-root", f"{OTHER_REPO}={other.path}")
        self.assertEqual((0, ""), (code, err))
        self.assertEqual((6, 3, 1), (self.x().words, self.x().lines, self.x().places))


class SeveralReportsOfOneRun(Fixture):
    """A resumed check's report is given with the first, and both are the one run."""
    FIRST = findings_block("reader", 80, [finding("1", text="the first check")])
    RESUMED = findings_block("reader", 60, [finding("1", text="found on resume"), finding("2", text="and another")])

    def go(self, runs, findings=None):
        judgments = {"documents": JUDGMENTS["documents"][:1], "runs": runs,
                     "findings": findings if findings is not None else [
                         {"from": [["reader", "first.md#1"]]},
                         {"from": [["reader", "resumed.md#1"], ["reader", "resumed.md#2"]], "on_resume": True}]}
        files = [self.file("first.md", self.FIRST), self.file("resumed.md", self.RESUMED)]
        return self.run_cmd("round", "--pr", PR, "--round", "1", "--reports", *files,
                            "--judgments", self.file("j.json", judgments))

    def run_of(self, names, runs=2):
        return [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 100, "runs": runs, "report": names}]

    def test_one_run_names_both_reports_and_takes_the_first_ones_estimate(self):
        code, _, err = self.go(self.run_of(["first.md", "resumed.md"]))
        self.assertEqual((0, ""), (code, err))
        rnd = self.record().rounds[0]
        self.assertEqual([("reader", "docs/a.md", 2, 80)], [(r.reviewer, r.scope, r.runs, r.estimate) for r in rnd.runs])
        self.assertEqual(["the first check", "found on resume"], [f.text for f in rnd.findings])
        self.checks()

    def test_the_runs_must_be_at_least_the_number_of_reports(self):
        before = self.body()
        code, _, err = self.go(self.run_of(["first.md", "resumed.md"], runs=1))
        self.assertEqual(1, code, err)
        self.assertIn("runs", err)
        self.assertEqual((before, []), (self.body(), self.writes()))

    def test_a_report_named_twice_or_by_two_runs_is_refused(self):
        code, _, err = self.go(self.run_of(["first.md", "first.md"]))
        self.assertEqual((1, True), (code, "twice" in err))
        two = [{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1, "runs": 1, "report": ["first.md"]},
               {"reviewer": "reader", "scope": None, "tokens": 1, "runs": 2, "report": ["first.md", "resumed.md"]}]
        code, _, err = self.go(two)
        self.assertEqual((1, True), (code, "two runs" in err))

    def test_a_plain_name_still_names_one_report(self):
        code, _, err = self.go([{"reviewer": "reader", "scope": "docs/a.md", "tokens": 1, "runs": 1, "report": "first.md"},
                                {"reviewer": "reader", "scope": None, "tokens": 1, "runs": 1, "report": "resumed.md"}])
        self.assertEqual((0, ""), (code, err))
        self.assertEqual(2, len(self.record().rounds[0].runs))


class TwoIndependentChangeReviewers(Fixture):
    """R12: a second, independent reviewer of the same reviewer and scope is a run of ordinal 2, whose findings
    take the ordinal of the run naming their report."""
    FIRST = findings_block("change", 80, [finding("1", document=None, text="both made it"),
                                          finding("2", document=None, text="only the first")])
    SECOND = findings_block("change", 60, [finding("1", document=None, text="both made it, as the second saw it"),
                                           finding("2", document=None, text="only the second")])

    def runs(self, **second):
        return [{"reviewer": "change", "scope": None, "tokens": 50000, "runs": 1, "report": "c1.md"},
                {"reviewer": "change", "scope": None, "tokens": 40000, "runs": 1, "report": "c2.md", "ordinal": 2, **second}]

    def go(self, runs=None, findings=None, reports=("c1.md", "c2.md")):
        texts = {"c1.md": self.FIRST, "c2.md": self.SECOND}
        judgments = {"documents": JUDGMENTS["documents"][:1], "runs": runs if runs is not None else self.runs(),
                     "findings": findings if findings is not None else [
                         {"from": [["change", "c1.md#1"], ["change", "c2.md#1"]]},
                         {"from": [["change", "c1.md#2"]]},
                         {"from": [["change", "c2.md#2"]]}]}
        files = [self.file(name, texts[name]) for name in reports]
        return self.run_cmd("round", "--pr", PR, "--round", "1", "--reports", *files,
                            "--judgments", self.file("j.json", judgments))

    def test_a_finding_from_both_is_one_finding_with_both_pairs_and_one_from_the_second_alone_has_its_ordinal(self):
        code, _, err = self.go()
        self.assertEqual((0, ""), (code, err))
        rnd = self.record().rounds[0]
        self.assertEqual([("change", 1, 80), ("change", 2, 60)], [(r.reviewer, r.ordinal, r.estimate) for r in rnd.runs])
        self.assertEqual([(("change", 1), ("change", 2)), (("change", 1),), (("change", 2),)],
                         [f.reviewers for f in rnd.findings])
        self.assertEqual(["both made it", "only the first", "only the second"], [f.text for f in rnd.findings])
        self.assertIn("(also change 2)", self.body())
        self.assertIn("- R1 change 2 — a rule — only the second", self.body())
        self.assertIn("change 2 40k, 60%", self.body())
        self.checks()

    def test_an_ordinal_left_out_is_1_and_the_same_ordinal_twice_is_refused(self):
        runs = self.runs()
        del runs[1]["ordinal"]
        before = self.body()
        code, _, err = self.go(runs=runs)
        self.assertEqual(1, code, err)
        self.assertIn("written once for its reviewer, scope and ordinal", err)
        self.assertEqual((before, []), (self.body(), self.writes()))

    def test_an_ordinal_gap_is_refused(self):
        code, _, err = self.go(runs=self.runs(ordinal=3))
        self.assertEqual(1, code, err)
        self.assertIn("no gap", err)
        self.assertEqual([], self.writes())

    def test_runs_of_two_ordinals_that_name_no_report_are_refused(self):
        runs = [{k: v for k, v in r.items() if k != "report"} for r in self.runs()]
        code, _, err = self.go(runs=runs)
        self.assertEqual(1, code, err)
        self.assertIn("a run says which", err)
        code, _, err = self.go(runs=runs, reports=("c1.md",))
        self.assertEqual(1, code, err)
        self.assertIn("is named by two runs", err)
        self.assertEqual([], self.writes())

    def test_a_report_the_runs_name_no_run_for_is_refused(self):
        code, _, err = self.go(runs=self.runs()[:1], findings=[{"from": [["change", "c1.md#1"]]}])
        self.assertEqual(1, code, err)
        self.assertIn("named by no run", err)

    def test_the_helpers_text_describes_the_ordinal(self):
        text = _command().__doc__
        self.assertIn("`ordinal`", text)
        self.assertIn("second, independent reviewer of the same reviewer and scope", text)


class Repairing(Fixture):
    def edited(self):
        self.first_round()
        good = self.body()
        bad = good.replace("- R1 reader", "- R1 truth", 1)
        self.assertNotEqual(good, bad)
        self.world.pulls[(REPO, 7)]["body"] = bad
        code, out, _ = self.run_cmd("--pr", PR, "--exit-code")
        self.assertEqual(1, code, out)
        return good, bad

    def test_a_hand_edited_view_is_written_again_from_the_data(self):
        good, _ = self.edited()
        edited = self.body()
        code, out, err = self.run_cmd("repair", "--pr", PR)
        self.assertEqual(0, code, err)
        self.assertIn("the section read", err, "what it replaces is shown, as --replace-old shows it")
        self.assertIn(review.section(edited).strip().split("\n")[-1], err)
        self.assertEqual(good, self.body())
        self.checks()
        self.assertEqual(1, len(self.writes()) - 1)    # the round's write and this one

    def test_a_view_that_matches_is_left_alone(self):
        self.first_round()
        n = len(self.writes())
        code, out, err = self.run_cmd("repair", "--pr", PR)
        self.assertEqual((0, ""), (code, err))
        self.assertIn("nothing to repair", out)
        self.assertEqual(n, len(self.writes()))

    def test_anything_but_a_readable_block_is_refused_saying_the_data_cannot_be_repaired(self):
        self.first_round()
        good = self.body()
        cases = {"broken data": good.replace('"version":2', '"version":1'),
                 "not json": good.replace('{"change"', '{"change"x'),
                 "no block": BODY.replace("## Review rounds\n", "## Review rounds\n\n- R1 reader — a rule — text\n"),
                 "no section": "# Title\n",
                 "two blocks": good.replace("\n\n- R1", "\n\n<!-- review-record {} -->\n- R1", 1)}
        for name, text in cases.items():
            with self.subTest(name):
                self.world.pulls[(REPO, 7)]["body"] = text
                n = len(self.writes())
                code, _, err = self.run_cmd("repair", "--pr", PR)
                self.assertEqual(1, code, err)
                self.assertIn("cannot be repaired by the helper", err)
                self.assertEqual((text, n), (self.body(), len(self.writes())))

    def test_a_commits_note_is_repaired_too(self):
        path = self.dir / "note.md"
        judgments = json.loads(json.dumps(JUDGMENTS))
        commit = f"{REPO}@{self.repo.git('rev-parse', 'HEAD')}"
        for d in judgments["documents"]:
            d["change"] = commit
        args = self.round_args(1, judgments=judgments)
        args[args.index("--pr"):args.index("--pr") + 2] = ["--note", str(path), "--commit", commit]
        self.assertEqual(0, self.run_cmd(*args)[0])
        good = path.read_text()
        path.write_text(good.replace("- R1 reader", "- R1 truth", 1))
        code, _, err = self.run_cmd("repair", "--note", str(path), "--commit", commit)
        self.assertEqual(0, code, err)
        self.assertIn("the section read", err)
        self.assertEqual(good, path.read_text())


class Sizes(Fixture):
    """A document with no words, and one the change deletes, are recorded."""

    def go(self, path, change=PR):
        judgments = {"documents": [{"path": path, "change": change, "type": "rule", "kind": "applied",
                                    "last_review": "never", "terms_added": 0}],
                     "runs": [{"reviewer": "reader", "scope": path, "tokens": 100, "runs": 1}], "findings": []}
        return self.run_cmd(*self.round_args(1, (READER,), judgments))

    def test_an_empty_document_is_recorded_with_no_words(self):
        (self.repo.path / "docs" / "empty.md").write_text("")
        self.repo.git("add", "-A")
        self.repo.commit("an empty file")
        self.at_head()
        code, _, err = self.go("docs/empty.md")
        self.assertEqual((0, ""), (code, err))
        d = {d.path: d for d in self.record().documents}["docs/empty.md"]
        self.assertEqual((0, 0, 0), (d.words, d.lines, d.places))
        self.checks()

    def test_a_document_the_change_deletes_is_recorded_with_its_removed_lines(self):
        self.repo.git("rm", "-q", "docs/a.md")
        self.repo.commit("delete it")
        self.at_head()
        code, _, err = self.go("docs/a.md")
        self.assertEqual((0, ""), (code, err))
        d = {d.path: d for d in self.record().documents}["docs/a.md"]
        self.assertEqual((0, len(A_BASE.splitlines()), 1), (d.words, d.lines, d.places))
        self.checks()

    def test_a_path_in_neither_the_base_nor_the_head_is_refused(self):
        code, _, err = self.go("docs/never.md")
        self.assertEqual(1, code)
        self.assertIn("neither the base", err)
        self.assertEqual([], self.writes())


class LeavingAHolder(Fixture):
    def held_by(self, number, holder=PR):
        self.world.pulls[(REPO, number)]["body"] = BODY if number != 8 else "# Other change\n"
        self.assertEqual(0, self.run_cmd("recorded-on", "--pr", f"{REPO}#{number}", "--holder", holder)[0])

    def test_none_owed_takes_the_change_out_of_the_old_holders_changes_first(self):
        self.first_round()
        self.held_by(8)
        self.assertEqual((PR, f"{REPO}#8"), self.record().changes)
        n = len(self.writes())
        self.assertEqual(0, self.run_cmd("none-owed", "--pr", f"{REPO}#8", "--reason", "a typo")[0])
        self.assertEqual((PR,), self.record().changes)
        self.assertEqual("none", self.record(8).change.owes)
        self.assertEqual([f"repos/{REPO}/pulls/7", f"repos/{REPO}/pulls/8"], [w[1] for w in self.writes()[n:]])
        self.checks(7)
        self.checks(8)

    def test_recorded_on_another_holder_leaves_the_first(self):
        self.first_round()
        self.world.add_pull(REPO, 9, body=BODY)
        self.at_head(9)
        judgments = json.loads(json.dumps(JUDGMENTS))
        for d in judgments["documents"]:
            d["change"] = f"{REPO}#9"
        self.assertEqual(0, self.run_cmd(*self.round_args(1, judgments=judgments, pr=f"{REPO}#9"))[0])
        self.held_by(8)
        self.assertEqual(0, self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", f"{REPO}#9")[0])
        self.assertEqual((PR,), self.record().changes)
        self.assertEqual((f"{REPO}#9", f"{REPO}#8"), self.record(9).changes)
        self.assertEqual(f"{REPO}#9", self.record(8).holder)

    def test_a_failed_pivot_puts_the_old_holder_back(self):
        self.first_round()
        self.held_by(8)
        held = self.body(7)
        self.world.refuse_writes.add("pulls/8")
        self.assertEqual(2, self.run_cmd("none-owed", "--pr", f"{REPO}#8", "--reason", "r")[0])
        self.assertEqual(held, self.body(7))

    def test_a_failed_undo_names_the_rerun_that_repairs_it(self):
        self.first_round()
        self.held_by(8)
        original, seen = self.world.write, []

        def write(args, kw):
            path = args[args.index("-X") + 2]
            if path.endswith("pulls/7"):
                seen.append(path)
                if len(seen) > 1:
                    return self.world.done(1, err="HTTP 403")
            if path.endswith("pulls/8"):
                return self.world.done(1, err="HTTP 403")
            return original(args, kw)
        self.world.write = write
        code, _, err = self.run_cmd("none-owed", "--pr", f"{REPO}#8", "--reason", "a typo")
        self.assertEqual(2, code)
        self.assertIn(f"board-review-record.py none-owed --pr '{REPO}#8' --reason 'a typo'", err)
        self.assertIn("again", err)
        self.world.write = original
        self.assertEqual(0, self.run_cmd("none-owed", "--pr", f"{REPO}#8", "--reason", "a typo")[0], "the rerun finishes it")
        self.assertEqual((PR,), self.record().changes)


class TheNoteBulletThatIsNoRecord(Fixture):
    def setUp(self):
        super().setUp()
        self.first_round()
        self.path = self.dir / "note.md"
        self.path.write_text(f"- {PR}\n  stale\n\nclosing words\n")

    def finding(self, *extra):
        return self.run_cmd("owner", "--pr", PR, "--finding", "1.5", "late", "--after-merge", "2026-12-08",
                            "--note", str(self.path), *extra)

    def test_it_is_refused_without_the_flag_and_nothing_is_written(self):
        before = self.body()
        code, _, err = self.finding()
        self.assertEqual(1, code, err)
        self.assertIn("--replace-old", err)
        self.assertEqual(before, self.body())
        self.assertIn("stale", self.path.read_text())

    def test_with_the_flag_it_is_replaced_and_the_old_text_printed(self):
        code, _, err = self.finding("--replace-old")
        self.assertEqual(0, code, err)
        self.assertIn("stale", err)
        self.assertNotIn("stale", self.path.read_text())
        self.assertTrue(self.path.read_text().endswith("closing words\n"))


class TheDigestReadsTheNoteItIsGiven(Fixture):
    def test_a_note_written_into_a_weeks_draft_is_read_through_the_digests_own_functions(self):
        from board import digest
        path = self.dir / "draft.md"
        path.write_text(digest.draft("DIGEST_2026_W50", "2026-12-07"))
        commit = f"{REPO}@{self.repo.git('rev-parse', 'HEAD')}"
        judgments = json.loads(json.dumps(JUDGMENTS))
        for d in judgments["documents"]:
            d["change"] = commit
        args = self.round_args(1, judgments=judgments)
        args[args.index("--pr"):args.index("--pr") + 2] = ["--note", str(path), "--commit", commit]
        self.assertEqual(0, self.run_cmd(*args)[0])
        self.assertEqual(0, self.run_cmd("owner", "--note", str(path), "--commit", commit, "--none")[0])
        notes = digest.notes_of(path.read_text())
        self.assertTrue(notes.startswith(f"- {commit}"), notes)
        self.assertNotIn(digest.PLACEHOLDER, notes)
        got = digest.note_reviews(notes)
        self.assertEqual(([commit], []), ([ref for ref, _ in got.commits], got.unparsed))
        self.assertEqual("reviewed, none", got.commits[0][1].owner.result)


class TheRerunIsTheCommandAsTyped(Fixture):
    """When a holder cannot be put back, the command named to finish the job is the one that was typed."""

    def failing_undo(self, change_path):
        """Writes to the holder (pull 7) fail from its second; those to `change_path` always do."""
        original, seen = self.world.write, []

        def write(args, kw):
            path = args[args.index("-X") + 2]
            if path.endswith("pulls/7"):
                seen.append(path)
                if len(seen) > 1:
                    return self.world.done(1, err="HTTP 403")
            if change_path and path.endswith(change_path):
                return self.world.done(1, err="HTTP 403")
            return original(args, kw)
        self.world.write = write

    def test_the_pull_request_form_carries_the_holder(self):
        self.first_round()
        self.failing_undo("pulls/8")
        code, _, err = self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)
        self.assertEqual(2, code)
        self.assertIn(f"board-review-record.py recorded-on --pr '{REPO}#8' --holder '{PR}'", err)

    def test_the_note_form_carries_the_note_the_commit_and_the_holder(self):
        self.first_round()
        self.failing_undo(None)
        note = self.dir / "no-such-dir" / "note.md"
        code, _, err = self.run_cmd("recorded-on", "--note", str(note), "--commit", COMMIT, "--holder", PR)
        self.assertEqual(2, code, err)
        self.assertIn(f"board-review-record.py recorded-on --note {note} --commit {COMMIT} --holder '{PR}'", err)
        self.assertNotIn(f"--pr", err.split("run `")[1])

    def test_replace_old_is_carried(self):
        self.first_round()
        self.run_cmd("recorded-on", "--pr", f"{REPO}#8", "--holder", PR)
        self.failing_undo("pulls/8")
        code, _, err = self.run_cmd("none-owed", "--pr", f"{REPO}#8", "--reason", "a typo", "--replace-old")
        self.assertEqual(2, code, err)
        self.assertIn(f"none-owed --pr '{REPO}#8' --reason 'a typo' --replace-old", err)


class TheNoteBulletOfAPullRequestIsRepaired(Fixture):
    def setUp(self):
        super().setUp()
        self.first_round()
        self.path = self.dir / "note.md"
        self.assertEqual(0, self.run_cmd("owner", "--pr", PR, "--finding", "1.5", "late", "--after-merge",
                                         "2026-12-08", "--note", str(self.path))[0])
        self.good = self.path.read_text()
        head, _, view = self.good.rpartition("late")      # the last one is in the view, after the data block
        self.path.write_text(head + "later" + view)
        self.assertNotEqual(self.good, self.path.read_text())

    def test_repair_with_pr_and_note_writes_the_bullets_view_again(self):
        code, _, err = self.run_cmd("repair", "--pr", PR, "--note", str(self.path))
        self.assertEqual(0, code, err)
        self.assertIn("the section read", err)
        self.assertEqual(self.good, self.path.read_text())

    def test_the_owner_command_works_again_after_it(self):
        self.run_cmd("repair", "--pr", PR, "--note", str(self.path))
        self.assertEqual(0, self.run_cmd("owner", "--pr", PR, "--finding", "1.2", "again", "--after-merge",
                                         "2026-12-09", "--note", str(self.path))[0])

    def test_a_pr_bullet_without_a_data_block_is_replaced_with_the_flag(self):
        self.path.write_text(f"- {PR}\n  stale\n")
        code, _, err = self.run_cmd("owner", "--pr", PR, "--finding", "1.5", "late", "--after-merge", "2026-12-08",
                                    "--note", str(self.path), "--replace-old")
        self.assertEqual(0, code, err)
        self.assertNotIn("stale", self.path.read_text())

    def test_a_record_for_another_change_is_refused_by_repair_and_nothing_is_written(self):
        # the pull request's own record copied onto #8 (hand edit of the view too)
        self.world.pulls[(REPO, 8)]["body"] = self.world.pulls[(REPO, 7)]["body"].replace("- R1 reader", "- R1 truth", 1)
        before, n = self.body(8), len(self.writes())
        code, _, err = self.run_cmd("repair", "--pr", f"{REPO}#8")
        self.assertEqual(1, code, err)
        self.assertIn(f"the record is for {PR}", err)
        self.assertEqual((before, n), (self.body(8), len(self.writes())))
        text = self.path.read_text()
        code, _, err = self.run_cmd("repair", "--pr", f"{REPO}#8", "--note", str(self.path))
        self.assertEqual(1, code, err)
        self.assertEqual(text, self.path.read_text())


class TheRecordBelongsToItsChange(Fixture):
    def test_one_predicate_for_the_check_the_digest_and_repair_and_it_ignores_case(self):
        self.first_round()
        rec = self.record()
        self.assertTrue(review.belongs_to(rec, PR.upper().replace("FAKEORG", "fakeorg")))
        self.assertTrue(review.belongs_to(rec, PR))
        self.assertFalse(review.belongs_to(rec, f"{REPO}#8"))
        self.assertIn(PR, review.not_for(rec, f"{REPO}#8"))
        self.assertEqual([review.not_for(rec, f"{REPO}#8")], review.problems(self.body(), None, f"{REPO}#8"))

    def test_a_commit_record_copied_under_a_second_bullet_is_not_counted_and_is_listed_as_unparsed(self):
        from board import digest
        commit = f"{REPO}@{self.repo.git('rev-parse', 'HEAD')}"
        other = f"{REPO}@{'b' * 40}"
        judgments = json.loads(json.dumps(JUDGMENTS))
        for d in judgments["documents"]:
            d["change"] = commit
        path = self.dir / "note.md"
        args = self.round_args(1, judgments=judgments)
        args[args.index("--pr"):args.index("--pr") + 2] = ["--note", str(path), "--commit", commit]
        self.assertEqual(0, self.run_cmd(*args)[0])
        text = path.read_text()
        record_lines = text.split(f"- {commit}\n", 1)[1]
        path.write_text(text + f"\n- {other}\n{record_lines}")
        got = digest.note_reviews(path.read_text())
        self.assertEqual([commit], [ref for ref, _ in got.commits])
        self.assertEqual([other], [ref for ref, _ in got.unparsed])
        self.assertIn("not for this change", got.unparsed[0][1])
