"""`board-review-record.py`: a check run to report, so it exits 0 whatever it finds."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from board import sources
from board import review

from .cli import run
from .test_review import RECORDS, block_of, body_with, data_of, record, two_change_runs

COMMAND = "board/board-review-record.py"
GOOD = body_with(record(), before="", after="")
OK = "ok review record: the data block reads and its view matches"
class TheCommand(unittest.TestCase):
    def test_a_good_body_on_stdin_is_ok(self):
        for flags in ((), ("--exit-code",)):
            done = run(COMMAND, *flags, stdin=GOOD)
            self.assertEqual((0, ""), (done.returncode, done.stderr), flags)
            self.assertTrue(done.stdout.startswith("ok review record"), done.stdout)

    def test_a_change_owing_none_is_ok_with_its_data_block(self):
        done = run(COMMAND, "--exit-code", stdin=body_with(RECORDS["a change owing none with a reason"]))
        self.assertEqual((0, OK + "\n"), (done.returncode, done.stdout))

    def test_each_good_record_passes(self):
        for name, rec in RECORDS.items():
            done = run(COMMAND, "--exit-code", stdin=body_with(rec))
            self.assertEqual((0, ""), (done.returncode, done.stderr), name)
            self.assertEqual(OK + "\n", done.stdout, name)

    def test_each_refusal_is_exit_1_and_passes_once_its_cause_is_removed(self):
        rec = record()
        good = body_with(rec)
        block = block_of(rec)
        view = review.render(rec)
        old_forms = {
            "markers before the dash": "- R1 reader (on resume) — a rule — text",
            "a finding both reviewers made": "- R1 reader and R1 truth — a rule — text",
            "also with notes": "- R1 reader — a rule — text (also truth, a note)",
            "an also inside another marker": "- R1 reader — a rule — text (from a fix to R3 reader; also truth)",
            "no hyphen opening the line": "R3 none",
            "none material": "- R2 reader — none material (minor: x)",
            "R<n> — none material": "- R2 — none material",
            "an owner line with a note": "owner — not reviewed (rules agreed)",
            "None owed": "None owed: a record",
            "Recorded on": "Recorded on delphside/programme#1",
            "a doc line": "- doc: docs/a.md; type rule; words 5; change applied; lines 1; places 1; last review never; terms added 0",
        }
        cases = {
            "visible text edited by hand": (good.replace("- R1 reader", "- R1 truth"), good),
            "no data block": ("## Review rounds\n\n" + view, good),
            "two data blocks": (good.replace(block, block + "\n" + block), good),
            "unreadable JSON": (good.replace('"version":2', '"version":'), good),
            "version 1": (good.replace('"version":2', '"version":1'), good),
        }
        for name, line in old_forms.items():
            cases["the old form: " + name] = ("## Review rounds\n\n" + line + "\n", good)
        for name, (bad, fixed) in cases.items():
            for flags in ((), ("--exit-code",)):
                done = run(COMMAND, *flags, stdin=bad)
                self.assertEqual(1 if flags else 0, done.returncode, (name, done.stdout, done.stderr))
                self.assertTrue(done.stdout.startswith("WARN review record: "), (name, done.stdout))
                self.assertNotIn("ok review record", done.stdout, name)
            done = run(COMMAND, "--exit-code", stdin=fixed)
            self.assertEqual((0, OK + "\n"), (done.returncode, done.stdout), name)

    def test_an_unexpected_exception_is_a_non_zero_exit_and_never_ok(self):
        with mock.patch.object(review, "read", side_effect=RuntimeError("boom")), \
                mock.patch("builtins.print") as out, mock.patch("traceback.print_exc"), \
                mock.patch("sys.stdin") as stdin:
            stdin.read.return_value = GOOD
            from board import profile
            code = profile.run(_command().main, ["--exit-code"])
        self.assertNotEqual(0, code)
        self.assertFalse([c for c in out.call_args_list if "ok review record" in str(c)])

    def test_an_unexpected_exception_in_the_command_process_exits_non_zero_without_ok(self):
        import os
        import subprocess
        import sys
        top = Path(__file__).resolve().parents[2]
        code = ("import sys, runpy; from board import review\n"
                "def boom(*a, **k): raise RuntimeError('boom')\n"
                "review.read = boom\n"
                "sys.argv = ['board-review-record.py', '--exit-code']\n"
                "runpy.run_path('board/board-review-record.py', run_name='__main__')")
        done = subprocess.run([sys.executable, "-c", code], input=GOOD, capture_output=True, text=True, cwd=top,
                              env=os.environ.copy())
        self.assertNotEqual(0, done.returncode)
        self.assertNotIn("ok review record", done.stdout)

    def test_the_digests_parser_is_no_longer_the_check(self):
        source = (Path(__file__).resolve().parents[1] / "board-review-record.py").read_text()
        self.assertNotIn("record_problems", source.split('"""')[2])

    def test_findings_are_warned_and_exit_0(self):
        done = run(COMMAND, stdin="no section here")
        self.assertEqual(0, done.returncode)
        self.assertEqual("WARN review record: " + review.problems("no section here")[0] + "\n", done.stdout)

    def test_findings_exit_1_with_exit_code(self):
        done = run(COMMAND, "--exit-code", stdin=GOOD.replace("- owner — not reviewed", "- owner — reviewed"))
        self.assertEqual(1, done.returncode)
        self.assertEqual(1, len(done.stdout.splitlines()))
        self.assertIn("edited by hand", done.stdout)

    def test_files_from_a_file_judge_a_missing_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            for lines, code in (("records/a.md\n\n  \nprogramme\n", 0), ("records/a.md\nscripts/a.py\n", 1),
                                ("", 1), ("\n\n", 1)):
                path = Path(tmp) / "files.txt"
                path.write_text(lines)
                done = run(COMMAND, "--files-from", str(path), "--exit-code", stdin="no section")
                self.assertEqual(code, done.returncode, (lines, done.stdout, done.stderr))
            path.write_text("records/a.md\nscripts/a.py\nscripts/b.py\n")
            done = run(COMMAND, "--files-from", str(path), stdin="no section")
            self.assertEqual(0, done.returncode)
            self.assertIn("scripts/a.py, scripts/b.py", done.stdout)
            self.assertNotIn("records/a.md", done.stdout)

    def test_it_runs_as_the_workflow_runs_it(self):
        """From the repository's top, with the `PROGRAMME_CONFIG` and the jq filter
        that `review-record.yml` itself sets and uses."""
        import os
        import re
        import shutil
        import subprocess
        import sys

        import yaml
        top = Path(__file__).resolve().parents[3]
        workflow = yaml.safe_load((top / ".github" / "workflows" / "review-record.yml").read_text())
        step = next(st for st in workflow["jobs"]["check"]["steps"] if st.get("name") == "Check the record")
        self.assertEqual("config/programme.toml", step["env"].get("PROGRAMME_CONFIG"))
        filter_ = re.search(r"--jq '([^']*)'", step["run"]).group(1)
        # The filter reads what `sources.pull_files` reads: each file and the name a renamed one had.
        self.assertEqual(".[] | .filename, (.previous_filename // empty)", filter_)
        if shutil.which("jq"):
            listing = json.dumps([{"filename": "records/b.md", "previous_filename": "docs/a.md"}, {"filename": "programme"}])
            names = subprocess.run(["jq", "-r", filter_], input=listing, capture_output=True, text=True).stdout
            self.assertEqual("records/b.md\ndocs/a.md\nprogramme\n", names)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PROGRAMME_")}
        env["PROGRAMME_CONFIG"] = step["env"]["PROGRAMME_CONFIG"]
        with tempfile.TemporaryDirectory() as tmp:
            files = Path(tmp) / "files.txt"
            files.write_text("records/2.4-weekly-digest/a.md\n")
            done = subprocess.run([sys.executable, "scripts/board/board-review-record.py", "--files-from", str(files),
                                   "--exit-code"], input="no section", capture_output=True, text=True, cwd=top, env=env)
        self.assertEqual((0, ""), (done.returncode, done.stderr), done.stdout)

    def test_the_workflow_step_reads_a_body_longer_than_an_environment_variable(self):
        """The step's own script, run by bash with a stubbed `gh`. Linux refuses one
        environment string of 128 KiB, and a pull request's body can be longer."""
        import os
        import shutil
        import subprocess

        import yaml
        if not (shutil.which("jq") and shutil.which("bash")):
            self.skipTest("needs jq and bash, which the workflow's runner has")
        top = Path(__file__).resolve().parents[3]
        workflow = yaml.safe_load((top / ".github" / "workflows" / "review-record.yml").read_text())
        step = next(st for st in workflow["jobs"]["check"]["steps"] if st.get("name") == "Check the record")
        script = (step["run"].replace("${{ github.repository }}", "delphside/programme")
                  .replace("${{ github.event.pull_request.number }}", "378")
                  .replace("scripts/board/", f"{top}/scripts/board/"))
        self.assertNotIn("${{", script)
        long = "x" * (128 * 1024) + "\n\n" + GOOD
        for name, body, code, says in (("a long body", long, 0, OK),
                                       ("no body", None, 1, "there is no Review rounds section")):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                here = Path(tmp)
                (here / "event.json").write_text(json.dumps({"pull_request": {"body": body}}))
                gh = here / "gh"
                gh.write_text("#!/bin/sh\necho scripts/a.py\n")
                gh.chmod(0o755)
                env = {k: v for k, v in os.environ.items() if not k.startswith("PROGRAMME_")}
                env.update({k: body or "" if "pull_request.body" in v else v for k, v in step["env"].items()},
                           PROGRAMME_CONFIG=str(top / step["env"]["PROGRAMME_CONFIG"]),
                           PATH=f"{here}{os.pathsep}{env['PATH']}", GITHUB_EVENT_PATH=str(here / "event.json"),
                           GITHUB_STEP_SUMMARY=str(here / "summary.md"))
                done = subprocess.run(["bash", "-e", "-c", script], capture_output=True, text=True, cwd=here, env=env)
                self.assertEqual(code, done.returncode, done.stdout + done.stderr)
                self.assertIn(says, (here / "report.txt").read_text())

    def test_without_files_a_missing_section_is_still_a_finding(self):
        done = run(COMMAND, "--exit-code", stdin="no section")
        self.assertEqual((1, "WARN review record: there is no Review rounds section, or it is empty\n"),
                         (done.returncode, done.stdout))

    def test_a_files_from_file_that_cannot_be_read_is_exit_2(self):
        done = run(COMMAND, "--files-from", "/nonexistent/files.txt", stdin=GOOD)
        self.assertEqual(2, done.returncode)
        self.assertIn("/nonexistent/files.txt", done.stderr)
        self.assertEqual("", done.stdout)

    def test_a_bad_flag_or_pr_is_a_usage_error(self):
        self.assertEqual(64, run(COMMAND, "--nonsense").returncode)
        self.assertEqual(64, run(COMMAND, "--pr", "17").returncode)
        self.assertEqual(64, run(COMMAND, "--ref", "17").returncode)

    def test_a_pull_request_number_is_never_0_for_the_check_and_for_the_writes(self):
        self.assertEqual(64, run(COMMAND, "--pr", "o/r#0").returncode)
        self.assertEqual(64, run(COMMAND, "--ref", "o/r#0").returncode)
        self.assertEqual(64, run(COMMAND, "none-owed", "--pr", "o/r#0", "--reason", "x").returncode)
        self.assertEqual(64, run(COMMAND, "recorded-on", "--pr", "o/r#1", "--holder", "o/r#0").returncode)

    def test_ref_refuses_a_record_written_for_another_change(self):
        for flags, code in ((("--ref", "delphside/programme#378"), 0), (("--ref", "delphside/programme#379"), 1), ((), 0)):
            done = run(COMMAND, "--exit-code", *flags, stdin=GOOD)
            self.assertEqual(code, done.returncode, (flags, done.stdout))
            if code:
                self.assertIn("WARN review record: the record is for delphside/programme#378", done.stdout)
            else:
                self.assertEqual(OK + "\n", done.stdout)

    def test_the_workflow_gives_the_check_the_pull_request_it_runs_for(self):
        import yaml
        top = Path(__file__).resolve().parents[3]
        text = (top / ".github" / "workflows" / "review-record.yml").read_text()
        step = next(st for st in yaml.safe_load(text)["jobs"]["check"]["steps"] if st.get("name") == "Check the record")
        self.assertIn('--ref "${{ github.repository }}#${{ github.event.pull_request.number }}"', step["run"])
        self.assertNotIn("parser", text)


def _command():
    path = Path(__file__).resolve().parents[1] / "board-review-record.py"
    spec = importlib.util.spec_from_file_location("board_review_record", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReadingAPullRequest(unittest.TestCase):
    """`main` is called in this process so the one command, `gh`, can be stubbed."""

    def call(self, gh, *argv):
        with mock.patch.object(sources.subprocess, "run", gh), mock.patch("builtins.print") as out:
            code = _command().main(list(argv))
        return code, [c.args[0] for c in out.call_args_list if not c.kwargs]

    def test_the_body_is_read_by_rest(self):
        seen = []

        def gh(args, **kw):
            seen.append(args)
            data = [{"filename": "scripts/a.py"}] if "/files" in args[-1] else {"body": GOOD}
            return mock.Mock(returncode=0, stdout=json.dumps(data), stderr="")
        code, lines = self.call(gh, "--pr", "o/r#7", "--exit-code")
        self.assertEqual((0, [OK]), (code, lines))
        self.assertEqual(["gh", "api", "repos/o/r/pulls/7/files?per_page=100&page=1"], seen[0])
        self.assertEqual(["gh", "api", "repos/o/r/pulls/7"], seen[1])

    def test_the_files_are_read_by_rest_and_judge_a_missing_section(self):
        def files(names):
            def gh(args, **kw):
                data = [{"filename": n} for n in names] if "/files" in args[-1] else {"body": "no section"}
                return mock.Mock(returncode=0, stdout=json.dumps(data), stderr="")
            return gh
        self.assertEqual((0, [OK]),
                         self.call(files(["records/a.md", "programme"]), "--pr", "o/r#7", "--exit-code"))
        code, lines = self.call(files(["records/a.md", "scripts/a.py"]), "--pr", "o/r#7", "--exit-code")
        self.assertEqual(1, code)
        self.assertIn("scripts/a.py", lines[0])
        self.assertNotIn("records/a.md", lines[0])

    def test_files_that_cannot_be_read_cannot_judge(self):
        def refused(args, **kw):
            if "/files" in args[-1]:
                return mock.Mock(returncode=1, stdout="", stderr="HTTP 403: refused")
            return mock.Mock(returncode=0, stdout=json.dumps({"body": "no section"}), stderr="")
        self.assertEqual(2, self.call(refused, "--pr", "o/r#7", "--exit-code")[0])

    def test_a_refused_read_cannot_judge(self):
        def refused(args, **kw):
            return mock.Mock(returncode=1, stdout="", stderr="HTTP 403: refused")
        self.assertEqual(2, self.call(refused, "--pr", "o/r#7")[0])

    def test_a_read_that_timed_out_may_be_retried(self):
        def slow(args, **kw):
            raise sources.subprocess.TimeoutExpired(args, 30)
        self.assertEqual(75, self.call(slow, "--pr", "o/r#7")[0])

    def test_a_missing_pull_request_cannot_judge(self):
        def missing(args, **kw):
            return mock.Mock(returncode=1, stdout="", stderr="HTTP 404: Not Found")
        self.assertEqual(2, self.call(missing, "--pr", "o/r#7")[0])


class TheOrdinalsOfRuns(unittest.TestCase):
    """R12: the check on a record with a second, independent reviewer of the same reviewer and scope."""

    @staticmethod
    def body_of(data, rec):
        """A body whose data block is `data` and whose view is that of the good record `rec`."""
        return ("## Review rounds\n\n<!-- review-record " + json.dumps(data, sort_keys=True, separators=(",", ":"))
                + " -->\n\n" + review.render(rec))

    def passes(self, body, name):
        done = run(COMMAND, "--exit-code", stdin=body)
        self.assertEqual((0, OK + "\n"), (done.returncode, done.stdout), name)

    def refused(self, body, name):
        done = run(COMMAND, "--exit-code", stdin=body)
        self.assertEqual(1, done.returncode, (name, done.stdout))
        self.assertTrue(done.stdout.startswith("WARN review record: "), (name, done.stdout))
        return done.stdout

    def test_a_body_with_two_change_runs_passes(self):
        self.passes(body_with(two_change_runs()), "two change runs")

    def test_each_new_refusal_is_exit_1_and_passes_once_its_cause_is_removed(self):
        rec = two_change_runs()
        good = data_of(rec)

        def broken(edit):
            data = json.loads(json.dumps(good))
            edit(data["rounds"][0])
            return data
        cases = {
            "a run repeated with the same reviewer, scope and ordinal":
                (broken(lambda r: r["runs"][2].update(ordinal=1)), "written once for its reviewer, scope and ordinal"),
            "an ordinal gap":
                (broken(lambda r: (r["runs"][2].update(ordinal=3),
                                   r["findings"][1].update(reviewers=[["change", 1], ["change", 3]]),
                                   r["findings"][2].update(reviewers=[["change", 3]]))), "with no gap"),
            "a finding naming a reviewer and ordinal with no run":
                (broken(lambda r: r["runs"].pop()), "change 2 has no run"),
        }
        for name, (data, reason) in cases.items():
            self.assertIn(reason, self.refused(self.body_of(data, rec), name))
            self.passes(self.body_of(good, rec), name)

    def test_a_hand_edit_of_the_change_2_line_in_the_view_is_refused_and_restoring_it_passes(self):
        good = body_with(two_change_runs())
        for name, edited in {"its reviewer": good.replace("- R1 change 2 —", "- R1 change —"),
                             "its text": good.replace("- R1 change 2 — 1.5", "- R1 change 2 — 1.6")}.items():
            self.assertIn("edited by hand", self.refused(edited, name))
            self.passes(good, name)

    def test_a_version_1_block_is_refused(self):
        data = data_of(two_change_runs())
        data["version"] = 1
        self.assertIn("only version 2 is read", self.refused(self.body_of(data, two_change_runs()), "version 1"))
        self.passes(body_with(two_change_runs()), "version 2")


if __name__ == "__main__":
    unittest.main()
