"""`board-review-record.py`: a check run to report, so it exits 0 whatever it finds."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from board import sources
from board.digest import record_problems

from .cli import run

COMMAND = "board/board-review-record.py"
GOOD = ("## Review rounds\n\n- doc: docs/a.md; type rule; words 5; change applied; lines 1; places 1; "
        "last review never; terms added 0\n- R1 none\n- R1 cost: reader 5k\n- owner — not reviewed\n")


class TheCommand(unittest.TestCase):
    def test_a_good_body_on_stdin_is_ok(self):
        for flags in ((), ("--exit-code",)):
            done = run(COMMAND, *flags, stdin=GOOD)
            self.assertEqual((0, ""), (done.returncode, done.stderr), flags)
            self.assertTrue(done.stdout.startswith("ok review record"), done.stdout)

    def test_none_owed_is_ok(self):
        done = run(COMMAND, "--exit-code", stdin="## Review rounds\n\nNone owed: a record\n")
        self.assertEqual(0, done.returncode)

    def test_findings_are_warned_and_exit_0(self):
        done = run(COMMAND, stdin="no section here")
        self.assertEqual(0, done.returncode)
        self.assertEqual("WARN review record: " + record_problems("no section here")[0] + "\n", done.stdout)

    def test_findings_exit_1_with_exit_code(self):
        done = run(COMMAND, "--exit-code", stdin=GOOD.replace("- owner — not reviewed\n", ""))
        self.assertEqual(1, done.returncode)
        self.assertEqual(["WARN review record: there is no owner line"], done.stdout.splitlines())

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
        self.assertEqual((0, ["ok review record: nothing the digest would leave unread"]), (code, lines))
        self.assertEqual(["gh", "api", "repos/o/r/pulls/7/files?per_page=100&page=1"], seen[0])
        self.assertEqual(["gh", "api", "repos/o/r/pulls/7"], seen[1])

    def test_the_files_are_read_by_rest_and_judge_a_missing_section(self):
        def files(names):
            def gh(args, **kw):
                data = [{"filename": n} for n in names] if "/files" in args[-1] else {"body": "no section"}
                return mock.Mock(returncode=0, stdout=json.dumps(data), stderr="")
            return gh
        self.assertEqual((0, ["ok review record: nothing the digest would leave unread"]),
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


if __name__ == "__main__":
    unittest.main()
