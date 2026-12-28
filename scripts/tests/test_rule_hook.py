"""The rule hook: delphside/programme#432 `test-design.md`, S1 to S16.

Each case runs the hook as Claude Code does, a process given one JSON input
whose shape is a recording of Claude Code 2.1.358 (T1, 2026-12-27). S3 reads the
register's own `triggers.toml`, since the patterns there are what it tests; the
rest use a register of the test's own, so no wording breaks them.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = Path(os.environ.get("HOOK_UNDER_TEST") or ROOT / ".claude/hooks/rule-hook.py")

TRIGGERS = r"""
[release]
means = "before a release"
fires-on = [{command = 'turpin release( |$)'}]
[push]
means = "before a push"
skill = "pushing"
fires-on = [{command = 'git push( |$)'}]
[both]
means = "when pushing or releasing"
fires-on = [{trigger = "push", holds = 'both'}, {tool = 'Agent'}]
[loop-a]
means = "never"
fires-on = [{trigger = "loop-b"}]
[loop-b]
means = "never"
fires-on = [{trigger = "loop-a"}]
[document]
means = "before writing a document"
paths = ["**/*.md"]
[test]
means = "before writing a test"
paths = ["**/tests/**"]
[commit]
means = "when committing"
fires-on = [{command = 'git( -[Cc] \S+)* commit( |$)'}]
[silent]
means = "never noticed"
"""
RULES = """
[one]
rule = "Release rule one."
cases = ["Its first case.", "Its second case."]
when = "release"
level = "reminder"
[two]
rule = "Push rule two."
when = ["push", "release"]
level = "reminder"
[three]
rule = "Both rule three."
when = "both"
level = "gate"
[four]
rule = "Document rule four."
when = "document"
level = "reminder"
[five]
rule = "Test rule five."
when = "test"
level = "reminder"
[six]
rule = "Commit rule six."
when = "commit"
level = "reminder"
"""
O1 = "allowed in silence"
O2 = "refused with the rules"
O3 = "allowed with a notice"


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.prog = self.tmp / "prog"
        (self.prog / ".claude/hooks").mkdir(parents=True)
        (self.prog / "config/rules").mkdir(parents=True)
        shutil.copy(HOOK, self.prog / ".claude/hooks/rule-hook.py")
        self.register(TRIGGERS, RULES)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.env = {**os.environ, "RULE_HOOK_STATE": str(self.state), "HOME": str(self.tmp)}
        self.said = ""

    def register(self, triggers, rules):
        (self.prog / "config/rules/triggers.toml").write_text(triggers)
        (self.prog / "config/rules/rules.toml").write_text(rules)

    def run_hook(self, stdin, **env):
        run = subprocess.run([sys.executable, str(self.prog / ".claude/hooks/rule-hook.py")], input=stdin,
                             capture_output=True, text=True, env={**self.env, **env}, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        if not run.stdout.strip():
            return O1, ""
        out = json.loads(run.stdout)["hookSpecificOutput"]
        if out.get("permissionDecision") == "deny":
            self.assertIn("added context", out["permissionDecisionReason"])
            return O2, out["additionalContext"]     # another hook's reason may take this one's place
        self.assertNotIn("permissionDecision", out, "a notice must leave the usual permissions alone")
        return O3, out["additionalContext"]

    def payload(self, call, agent=None, session="s1", cwd=None):
        tool, given = call if isinstance(call, tuple) else ("Bash", {"command": call, "description": "x"})
        return json.dumps({"session_id": session, "cwd": str(cwd or self.tmp), "hook_event_name": "PreToolUse",
                           "permission_mode": "default", "tool_name": tool, "tool_input": given,
                           "tool_use_id": "toolu_1", **({"agent_id": agent, "agent_type": "x"} if agent else {})})

    def call(self, call, agent=None, session="s1", cwd=None, **env):
        outcome, self.said = self.run_hook(self.payload(call, agent, session, cwd), **env)
        return outcome

    def start(self, source, session="s1"):
        return self.run_hook(json.dumps({"session_id": session, "cwd": str(self.tmp),
                                         "hook_event_name": "SessionStart", "source": source}))[0]

    def repo(self, name="repo"):
        path = self.tmp / name
        path.mkdir()
        self.git(path, "init", "-q")
        (path / "code.py").write_text("x\n")
        self.git(path, "add", ".")
        self.git(path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "start")
        return path

    def git(self, path, *args):
        subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)


class WhatACallFires(Case):
    def test_a_call_that_fires_nothing_passes_in_silence(self):                       # S1
        for call in ("ls", "", ("Read", {"file_path": "/a.md"}), ("mcp__x__read", {"q": "turpin release"})):
            self.assertEqual(self.call(call), O1, call)
        self.assertEqual(list(self.state.iterdir()), [])

    def test_a_trigger_refuses_once_then_stays_silent(self):                          # S2
        self.assertEqual(self.call("turpin release"), O2)
        for part in ("before a release", "Release rule one.", "Its first case.", "Its second case.",
                     "Push rule two.", "The same call will now go through"):
            self.assertIn(part, self.said)
        self.assertNotIn("Both rule three.", self.said)
        self.assertEqual(self.call("turpin release"), O1)
        self.assertEqual(self.call("turpin release --other"), O1)
        for mark in self.state.rglob("*"):
            os.utime(mark, (time.time() - 90000,) * 2)
        self.assertEqual(self.call("turpin release"), O1)

    FORMS = ["turpin release", "ls && turpin release", "ls; turpin release", "ls | turpin release",
             "ls\nturpin release", "cd /tmp && turpin release", "X=1 turpin release", "X='a b' turpin release",
             "env X=1 turpin release", "sudo turpin release", "sudo -u me turpin release",
             "timeout 60 turpin release", "timeout -k 5 60 turpin release",
             "./scripts/deliver/turpin release", "N=$(turpin release)", 'echo "$(turpin release)"',
             'echo "a $(turpin release "$(x)") b"', "(turpin release)", "cat <(turpin release)",
             "read x < <(turpin release)", "echo `turpin release`", "if turpin release; then x; fi",
             "for i in 1 2; do turpin release; done", "while ! turpin release; do x; done",
             "turpin \\\n  release", "# don't stop\nturpin release", "x 2>&1 && turpin release",
             "cat > f <<'E'\nit's text\nE\nturpin release", "cat <<A <<-B\n1\nA\n2\n\tB\nturpin release",
             "echo 'open", "{ turpin release; }", 'x "$(y)" && turpin release', "x $(y (z)) ; turpin release",
             "git add x && x -m \"$(cat <<'E'\ndon't (\nE\n)\" && turpin release", "x $(y # don't\n) && turpin release",
             "x $'it\\'s' && turpin release", "x ) ; turpin release", "bash ./deliver/turpin release",
             "ls | xargs -n1 turpin release", "nice turpin release"]

    def test_a_trigger_is_seen_wherever_the_shell_runs_it(self):                      # S4
        for i, form in enumerate(self.FORMS):
            if form == "echo 'open":        # an unclosed quote is read to its end, and fires nothing
                self.assertEqual(self.call(form, session=f"s{i}"), O1)
                continue
            with self.subTest(form):
                self.assertEqual(self.call(form, session=f"s{i}"), O2)

    def test_text_that_only_mentions_a_trigger_is_silent(self):                       # S5
        for form in ('git commit-x -m "now turpin release it"', "echo 'x; turpin release'", "echo turpin release",
                     "grep 'turpin release' f", "ls # turpin release", "# a; turpin release\nls",
                     "cat > f <<'E'\nturpin release\nE", "gh x --input - <<E\nturpin release\nE",
                     "turpin release-notes", "my-turpin release", "cat turpin-release.md", "bash -c 'turpin release'",
                     "C='turpin release'; $C"):
            with self.subTest(form):
                self.assertEqual(self.call(form), O1)

    def test_one_refusal_carries_everything_the_call_fires(self):                     # S6
        self.assertEqual(self.call("git push both && turpin release"), O2)
        for rule in ("Release rule one.", "Both rule three."):
            self.assertEqual(self.said.count(rule), 1)
        for means in ("before a release", "before a push", "when pushing or releasing"):
            self.assertIn(means, self.said)
        self.assertEqual(self.call("git push both && turpin release"), O1)
        self.assertEqual(self.call("git push", session="s2"), O2)
        self.assertEqual(self.call("git push both", session="s2"), O2)
        self.assertNotIn("before a push", self.said)
        self.assertIn("Both rule three.", self.said)

    def test_rules_too_long_for_one_refusal_come_in_the_next(self):
        long = "".join(f'[long-{i}]\nrule = "{i} {"word " * 500}end."\nwhen = "{w}"\nlevel = "reminder"\n'
                       for i, w in enumerate(("release", "release", "push", "both")))
        self.register(TRIGGERS, RULES + long)
        call, shown = "git push both && turpin release", []
        for more in (True, False):
            self.assertEqual(self.call(call), O2)
            self.assertLess(len(self.said), 9000)
            self.assertEqual("again for the rest" in self.said, more)
            self.assertEqual("will now go through" in self.said, not more)
            shown.append(self.said)
        self.assertEqual(self.call(call), O1)
        for i in range(4):
            self.assertEqual(sum(f"{i} word" in s for s in shown), 1)

    def test_the_refusal_names_the_triggers_skill(self):                              # S15
        self.call("git push")
        self.assertIn("`pushing` skill", self.said)
        self.call("turpin release")
        self.assertNotIn("skill", self.said)

    def test_a_new_trigger_needs_no_new_wiring(self):                                 # S16
        self.register(TRIGGERS + "[new]\nmeans = \"when new\"\nfires-on = [{tool = 'mcp__new__.*'}]\n",
                      RULES + '[seven]\nrule = "New rule."\nwhen = "new"\nlevel = "reminder"\n')
        self.assertEqual(self.call(("mcp__new__act", {})), O2)
        self.assertIn("New rule.", self.said)

    def test_a_value_is_read_from_the_file_the_call_names(self):
        (self.tmp / "sub").mkdir()
        (self.tmp / "sub/body").write_text("both")
        for i, form in enumerate(("git push --input sub/body", "cd sub && git push --input=body",
                                  "git push -F x=@sub/body")):
            self.call(form, session=f"s{i}")
            self.assertIn("Both rule three.", self.said, form)
        self.call("git push --input absent", session="s9")
        self.assertNotIn("Both rule three.", self.said)


class WhoHasBeenShown(Case):
    def test_each_agent_is_shown_a_trigger_for_itself(self):                          # S7
        for session, order in (("s1", (None, "a1", "a2")), ("s2", ("a1", None, "a2"))):
            for agent in order:
                self.assertEqual(self.call("git push", agent, session), O2)
            for agent in order:
                self.assertEqual(self.call("git push", agent, session), O1)

    def test_a_summary_makes_the_main_threads_triggers_due_again(self):               # S8
        self.assertEqual(self.start("compact"), O1)
        for agent in (None, "a1"):
            self.call("git push", agent)
        for source in ("resume", "startup"):
            self.assertEqual(self.start(source), O1)
        self.assertEqual(self.call("git push"), O1)
        self.start("compact", "s2")
        self.assertEqual(self.call("git push"), O1)
        self.start("compact")
        self.assertEqual(self.call("git push"), O2)
        self.assertEqual(self.call("git push"), O1)
        self.assertEqual(self.call("git push", "a1"), O1)
        self.assertEqual(self.call("git push", session="a-cleared-session"), O2)

    def test_calls_side_by_side_never_both_miss_the_rules(self):                      # S9
        pairs = {"one trigger": (("git push", None), ("git push", None), 1),
                 "two triggers": (("git push", None), ("turpin release", None), 2),
                 "two agents": (("git push", None), ("git push", "a1"), 2)}
        with ThreadPoolExecutor(2) as pool:
            for name, (one, two, refused) in pairs.items():
                for i in range(20):
                    session = f"{name}-{i}"
                    inputs = [self.payload(c, a, session) for c, a in (one, two)]
                    got = [o for o, _ in pool.map(self.run_hook, inputs)]
                    self.assertGreaterEqual(got.count(O2), refused, name)
                    self.assertNotIn(O3, got)
                    for text in inputs:
                        self.assertEqual(self.run_hook(text)[0], O1, name)


class WhenTheHookFails(Case):
    def faults(self):
        config = self.prog / "config/rules"
        triggers, rules = config / "triggers.toml", config / "rules.toml"
        yield "no triggers", triggers.unlink, True
        yield "no register", rules.unlink, False
        yield "triggers unreadable", lambda: triggers.write_text("[["), True
        yield "register unreadable", lambda: rules.write_text("[["), False
        yield "a trigger with no meaning", lambda: triggers.write_text(TRIGGERS.replace("means", "mean")), False
        yield "a bad pattern", lambda: triggers.write_text(TRIGGERS.replace("turpin release", "turpin (")), True

    def test_a_broken_hook_lets_the_call_through_and_says_so(self):                   # S10
        for name, break_it, quiet_too in self.faults():
            with self.subTest(name):
                self.register(TRIGGERS, RULES)
                break_it()
                session = name.replace(" ", "-")
                self.assertEqual(self.call("turpin release", session=session), O3)
                self.assertIn("rules.toml", self.said)
                self.assertEqual(self.call("turpin release", session=session), O1)
                self.assertEqual(self.call("turpin release", "a1", session=session), O3)
                if quiet_too:
                    self.assertEqual(self.call("ls", session=session + "-quiet"), O3)
                    self.assertEqual(self.call("turpin release", session=session + "-quiet"), O1)
                self.register(TRIGGERS, RULES)
                self.assertEqual(self.call("turpin release", session=session + "-new"), O2)
                self.assertEqual(self.call("turpin release", session=session), O2)

    def test_input_it_cannot_read_lets_the_call_through(self):                        # S10
        for text in ("", "{", "[]", "null"):
            self.assertEqual(self.run_hook(text)[0], O3, text)
        self.assertEqual(self.run_hook('{"session_id": "s", "tool_name": "Bash", "tool_input": null}')[0], O1)

    def test_unwritable_state_never_refuses(self):                                    # S10
        (self.tmp / "file").write_text("")
        for i in range(3):
            self.assertEqual(self.call("turpin release", RULE_HOOK_STATE=str(self.tmp / "file")), O3)
        shared = self.state / f"rule-hook-{os.getuid()}"
        shared.mkdir()
        shared.chmod(0o777)
        self.assertEqual(self.call("turpin release"), O3)
        shared.chmod(0o700)
        self.assertEqual(self.call("turpin release"), O2)

    def test_it_stops_itself_at_its_deadline(self):                                   # S11
        os.mkfifo(self.tmp / "slow")
        began = time.monotonic()
        self.assertEqual(self.call("git push --input slow", RULE_HOOK_SECONDS="0.5"), O3)
        self.assertLess(time.monotonic() - began, 3)
        self.assertIn("time limit", self.said)
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        (bin_ / "git").write_text(f"#!/bin/sh\necho $$ > {self.tmp}/pid\nexec sleep 20\n")
        (bin_ / "git").chmod(0o755)
        slow = {"PATH": f"{bin_}:{os.environ['PATH']}", "RULE_HOOK_SECONDS": "1"}
        self.assertEqual(self.call("git commit", session="s2", **slow), O3)
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.tmp / "pid").read_text()), 0)
        (bin_ / "git").write_text("#!/bin/sh\nsleep 0.5\n")
        self.assertEqual(self.call("git commit", session="s3", **{**slow, "RULE_HOOK_SECONDS": "5"}), O2)

    def test_it_makes_no_network_call(self):                                          # S12
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        for name in ("gh", "curl", "wget", "ssh", "git"):
            (bin_ / name).write_text(f'#!/bin/sh\necho "{name} $*" >> {self.tmp}/called\n')
            (bin_ / name).chmod(0o755)
        for i, call in enumerate(("git push both", "turpin release", "gh api x", "curl x", "git commit")):
            self.call(call, session=f"s{i}", PATH=f"{bin_}:{os.environ['PATH']}")
        lines = (self.tmp / "called").read_text().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"^git --no-optional-locks -C \S+ status ")

    def test_its_state_holds_no_text_from_the_call(self):                             # S13
        self.assertEqual(self.call("git push MARKER"), O2)
        marks = [p for p in self.state.rglob("*")]
        self.assertEqual([p.name for p in marks if p.is_file()], ["push"])
        self.assertFalse([p for p in marks if "MARKER" in str(p) or p.is_file() and p.stat().st_size])

    def test_a_strange_session_id_stays_inside_the_state_folder(self):
        self.assertEqual(self.call("git push", "../../a", "../../../s"), O2)
        self.assertEqual({p.name for p in self.tmp.iterdir()}, {"prog", "state"})


class AtACommit(Case):
    def test_a_commit_shows_the_rules_of_the_files_it_changes(self):                  # S14
        changes = {"nothing": ([], []), "code": (["src/a.py"], []), "a document": (["docs/a.md"], ["Document"]),
                   "a test": (["x/tests/a.py"], ["Test"]), "both": (["top.md", "tests/b.md"], ["Document", "Test"])}
        for i, (name, (files, expected)) in enumerate(changes.items()):
            for staged in (False, True):
                with self.subTest(name, staged=staged):
                    repo = self.repo(f"r{i}{staged}")
                    for f in files:
                        (repo / f).parent.mkdir(parents=True, exist_ok=True)
                        (repo / f).write_text("new\n")
                    if staged:
                        self.git(repo, "add", ".")
                    self.assertEqual(self.call("git commit -m x", session=repo.name, cwd=repo), O2)
                    self.assertIn("Commit rule six.", self.said)
                    for rule in ("Document", "Test"):
                        self.assertEqual(f"{rule} rule" in self.said, rule in expected)
                    self.assertEqual(self.call("git commit -m x", session=repo.name, cwd=repo), O1)

    def test_a_file_that_cannot_be_read_does_not_lose_the_rules(self):
        self.register((ROOT / "config/rules/triggers.toml").read_text(), (ROOT / "config/rules/rules.toml").read_text())
        self.assertEqual(self.call("gh api -X POST repos/o/r/issues -f title=x -F body=@" + "n" * 5000), O2)

    def test_a_commit_finds_its_repository(self):                                     # S14
        repo = self.repo()
        (repo / "a b.md").write_text("new\n")
        for i, form in enumerate((f"git -C {repo} commit -am x", f"cd {repo} && git add 'a b.md' && git commit -m x",
                                  "cd repo; git commit -a", "git -C repo -c a=b commit",
                                  f"cd {repo}; (cd /tmp && ls) && git commit -a", f"cd {repo}; N=$(cd /tmp; ls); git commit -a",
                                  f'cd {repo}; N="$(cd /tmp; ls)"; git commit -a',
                                  f"cd {repo}; N=`cd /tmp; ls`; git commit -a", "(cd repo && git commit -a)")):
            self.assertEqual(self.call(form, session=f"s{i}"), O2)
            self.assertIn("Document rule four.", self.said, form)
        for i, form in enumerate(("echo x >> docs/a.md && git -C repo2 commit -am x",
                                  "sed -i s/a/b/ docs/a.md; cd repo2; git commit -a")):
            (self.tmp / "repo2").exists() or self.repo("repo2")
            self.assertEqual(self.call(form, session=f"same-call-{i}"), O2)      # changed by the call itself
            self.assertIn("Document rule four.", self.said, form)
        self.assertEqual(self.call("git -C repo2 commit -m 'about a.md and more'", session="only-text"), O2)
        self.assertNotIn("Document rule four.", self.said)
        self.assertEqual(self.call("git commit", session="none"), O2)       # no repository here
        self.assertNotIn("Document rule four.", self.said)


class TheRealTriggers(Case):
    """Table C: every trigger, on its calls and on their nearest misses."""

    API = "gh api -X POST repos/o/r"
    STATE = API + '/issues/5/issue-field-values --input - <<E\n{"issue_field_values": [{"field_id": 4, "value":%s}]}\nE'

    def github(name):
        return f"mcp__github__{name}", {"owner": "o", "repo": "r"}

    TABLE = {
        "name-an-issue": (
            [("mcp__hearthbot__post_message", {"text": "x"}), github("add_issue_comment"), "gh issue comment 5 -b x",
             "gh -R o/r issue comment 5 -b x", "gh issue reopen 5 -c x", "gh api graphql -f query='mutation {addComment(x)}'",
             API + "/issues/5/comments -f body=x", "gh api repos/o/r/issues/5/comments -F body=@f",
             'gh api "repos/$R/issues/$n/comments" -f body="a b"', API + "/pulls/5/comments/7/replies -f body=x",
             "git commit -m x"],
            ["gh issue view 5", "gh api repos/o/r/issues/5/comments", github("issue_read"),
             "gh api repos/o/r/issues/5/comments --jq '.[] | -f'"]),
        "raise-or-edit-an-issue": (
            ["gh api graphql -f query='mutation {updateIssue(x)}'", "gh api graphql -f query='mutation {addSubIssue(x)}'", API + "/issues/5/sub_issues -F sub_issue_id=7",
             API + "/issues/5/dependencies/blocked_by -F issue_id=7", "gh issue create -t x", "gh issue edit 5", API + "/issues -f title=x", "gh api repos/o/r/issues -f title=x",
             "gh api -X PATCH repos/o/r/issues/5 -F body=@f", "gh api repos/o/r/issues/5 --method PATCH -f state=closed",
             'gh api -X PATCH "repos/$REPO/issues/$N" -F body=@f', github("issue_write")],
            ["gh api graphql -f query='{issue(number: 5) {title}}'", "gh api repos/o/r/issues/5", "gh api -X GET repos/o/r/issues -f state=open", github("list_issues"),
             "gh api 'repos/o/r/issues?state=open'", API + "/issues/5/comments -f body=x"]),
        "record-a-decision": (
            [API + "/issues -f type=Decision", API + "/issues -f type='Decision'", "gh issue create --type Decision",
             API + '/issues --input - <<E\n{"type":"Decision"}\nE', API + '/issues --input - <<E\n{"type": "Decision"}\nE',
             ("mcp__github__issue_write", {"type": "Decision"})],
            [API + "/issues -f type=Requirement -f title='A Decision'", "gh issue create --type Requirement -t Decision",
             API + '/issues --input - <<E\n{"type": "Requirement", "title": "Decision"}\nE',
             ("mcp__github__issue_write", {"type": "Requirement", "title": "Decision"})]),
        "plan-a-project": (
            [API + "/issues -f type=Project", "gh issue create --type Project",
             "read N < <(gh api -X POST repos/o/r/issues -f type=Project)", API + "/issues --input project.json",
             API + '/issues --input - <<E\n{"type":"Project"}\nE', ("mcp__github__issue_write", {"type": "Project"})],
            [API + "/issues -f type=Requirement -f body='A Project'", API + "/issues --input requirement.json"]),
        "set-a-field-or-milestone": (
            ["gh api graphql -f query='mutation($i: ID!) {setIssueFieldValue(input: {issueId: $i}) {x}}'",
             STATE % '"Scope"', "gh api -X PATCH repos/o/r/issues/5 -F milestone=3", "gh issue edit 5 -m 1.2.3",
             "gh api -X DELETE repos/o/r/issues/5/issue-field-values/77", "gh api -X POST repos/o/r/milestones -f title=2026.12.27-1",
             'gh api --method PATCH "repos/{owner}/{repo}/milestones/$n" -f title="$new"',
             ("mcp__github__issue_write", {"issue_fields": [{"field_name": "x"}]})],
            ["gh api 'repos/o/r/milestones?state=open'", "gh api repos/o/r/milestones/7", "gh api repos/o/r/issues/5/issue-field-values", "gh api -X PATCH repos/o/r/issues/5 -f title=x"]),
        "design-a-project": (
            [("mcp__github__issue_write", {"issue_fields": [{"field_option_name": "Design and Test Approach"}]}),
             STATE % '"Design and Test Approach"', STATE % ' "Design and Test Approach"',
             API + "/issues/5/issue-field-values --input design.json"],
            [STATE % '"Scope"', API + "/issues/5/comments -f body='value: Design and Test Approach'"]),
        "ship-a-change": (
            ["turpin build abc", "turpin deploy preview abc", "./programme/scripts/deliver/turpin deploy rehearsal x",
             STATE % '"Deployment"'],
            ["turpin list", STATE % '"Post-deployment"']),
        "change-or-read-production": (
            ["turpin deploy production 1.2.3", "turpin release", "turpin rollback", "ssh host", "scp f host:"],
            ["turpin deploy preview abc", "ssh-add", "git remote add o ssh://h/r"]),
        "branch-or-push": (
            ["git switch -c x", "git switch -q -c x", "git checkout -b x", "git checkout -q -B x origin/main",
             "git checkout -bx", "git checkout -qb x", "git switch -qc x", "git branch -f x main", "xargs -I {} git push {}", "xargs -n 1 git push", "xargs -d '\\n' -n 1 git push", "nice -n 5 git push", "nice git push", "git switch --create=x", "git branch x", "git worktree add ../x -b x", "git pull origin main",
             "git merge main", "git push", "git -C /d push", "git -C /d -c a=b push -u origin x"],
            ["git branch --show-current", "git branch", "git worktree list", "git switch main", "git switch my-cool-branch", "git checkout my-box", "git checkout -- b", "git stash push", "git merge-base a b", "git log"]),
        "commit": (
            ["git commit", "git commit -qam x", "git -C /d commit"],
            ["git log --grep commit", "git commit-tree x"]),
        "open-or-land-a-pull-request": (
            ["gh pr create", "gh pr merge 5", API + "/pulls -f title=x",
             "gh api -X PUT repos/o/r/pulls/5/merge -f merge_method=rebase",
             "gh api -X POST repos/o/r/pulls/5/ccr/ready_for_review", "programme/scripts/deliver/create-pr.sh x",
             "bash programme/scripts/deliver/create-pr.sh x", "gh api graphql -f query='mutation {mergePullRequest(x)}'",
             github("create_pull_request"), github("merge_pull_request")],
            ["gh api repos/o/r/pulls/5", API + "/pulls/5/comments -f body=x", github("pull_request_read"),
             "gh pr view 5"]),
        "launch-an-agent": (
            [("Agent", {"prompt": "x"})], [("SendMessage", {"to": "Agent"}), ("Read", {"file_path": "Agent"})]),
        "finish-a-thread": (
            [("mcp__hearthbot__set_thread_resolved", {"resolved": True})],
            [("mcp__hearthbot__set_thread_reminder", {"days": 1})]),
        "write-a-document": (
            ["git -C doc commit"], ["git -C code commit", ("Read", {"file_path": "doc/a.md"})]),
        "write-a-test-or-check": (["git -C test commit"], ["git -C code commit", "git -C doc commit"]),
    }

    def setUp(self):
        super().setUp()
        self.real = tomllib.loads((ROOT / "config/rules/triggers.toml").read_text())
        self.register((ROOT / "config/rules/triggers.toml").read_text(),
                      (ROOT / "config/rules/rules.toml").read_text())
        (self.tmp / "project.json").write_text('{"type": "Project"}')
        (self.tmp / "requirement.json").write_text('{"type": "Requirement", "body": "Project"}')
        (self.tmp / "design.json").write_text('[{"field_id": 1, "value": "Design and Test Approach"}]')
        for name, file in (("doc", "a.md"), ("code", "a.rs"), ("test", "tests/a.rs")):
            f = self.repo(name) / file
            f.parent.mkdir(exist_ok=True)
            f.write_text("x")

    def test_each_trigger_fires_on_its_calls_and_not_on_their_nearest_misses(self):  # S3
        n = 0
        for name, (on, off) in self.TABLE.items():
            words = f"These rules apply {self.real[name]['means']}."
            for calls, expected in ((on, True), (off, False)):
                for call in calls:
                    n += 1
                    with self.subTest(name, call=call):
                        outcome = self.call(call, session=f"s{n}")
                        self.assertNotEqual(outcome, O3, self.said)
                        self.assertLess(len(self.said), 9000, "Claude Code would cut it short")
                        self.assertEqual(words in self.said, expected)

    def test_no_refusal_is_longer_than_claude_code_shows(self):
        call = ("git -C doc commit && git -C test commit && git push && turpin deploy production x && "
                + self.STATE % '"Design and Test Approach"' + "\n" + self.API + "/issues -f type=Project\n"
                + self.API + "/pulls -f title=x")
        for turn in range(9):
            run = subprocess.run([sys.executable, str(self.prog / ".claude/hooks/rule-hook.py")],
                                 input=self.payload(call), capture_output=True, text=True, env=self.env)
            if not run.stdout:
                break
            self.assertLess(len(run.stdout), 10000)
        self.assertGreater(turn, 1)
        self.assertLess(turn, 8)

    def test_every_trigger_has_a_way_to_be_noticed_or_stays_in_claude_md(self):
        prompted = {n for n, t in self.real.items() if "fires-on" in t or "paths" in t}
        self.assertEqual(prompted, set(self.TABLE))
        shown = (ROOT / "CLAUDE.md").read_text()
        for name in self.real.keys() - prompted:
            self.assertIn(f"<!-- rules when: {name} -->", shown)


if __name__ == "__main__":
    unittest.main()
