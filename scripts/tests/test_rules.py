"""rules.py: the register is the master, and its check fails closed.

The cases are the rules of the design (records/2.5-changes/process-definition/
432-rule-register/design.md, *A rule block*) and the project's test approach,
not the code. Each builds its own repository: a register of two rules, one
document that is their home, CLAUDE.md and one skill. Each refusal is followed
by the same check passing once its reason is removed.
"""

import contextlib
import importlib.util
import io
import os
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "rules", Path(__file__).resolve().parents[1] / "docs" / "rules.py")
rules = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rules)

RULES = '''[serve-the-project]
rule = "The rules serve the project."
when = "always"
level = "recall"

[cite-with-title]
rule = "Name an issue by its number and its title."
cases = ["A trailer takes no title.", "A subject stays as it is."]
when = "raise"
level = "gate"
enforced-by = ["scripts/cite.py"]
'''
TRIGGERS = '''[always]
means = "any work"

[raise]
means = "raising an issue"
skill = "triage"
description = "Raise an issue. Use when raising one."
'''
DOC = '''# 1.5 Writing

## Citing: an issue

Before.

<!-- rule: cite-with-title -->
<!-- /rule -->

After.

## Who serves

<!-- rule: serve-the-project -->
<!-- /rule -->
'''
OBLIGATIONS = '''STEP = "met"
OBLIGATIONS = (Obligation("title-set", "a title"),)
OTHER = Requirement("a-word")
'''
CLAUDE = "# Rules\n\n<!-- rules when: always -->\n<!-- /rules -->\n"
SKILL = '''---
name: triage
description: old words
---

# Triage

<!-- rules when: raise -->
<!-- /rules -->

The procedure.
'''


class World(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.top = Path(self._dir.name) / "repo"
        for name, text in {rules.RULES: RULES, rules.TRIGGERS: TRIGGERS, "docs/1.5-writing.md": DOC,
                           "CLAUDE.md": CLAUDE, ".claude/skills/triage/SKILL.md": SKILL,
                           "scripts/cite.py": "",
                           rules.MISSED: "date,rule,level,shown,noticed-by,where,acted-on\n",
                           rules.OBLIGATIONS: OBLIGATIONS}.items():
            self.put(name, text)
        self.git("init", "-q")
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--write"))

    def put(self, name, text):
        (self.top / name).parent.mkdir(parents=True, exist_ok=True)
        (self.top / name).write_text(text)

    def get(self, name):
        return (self.top / name).read_text()

    def swap(self, name, old, new):
        text = self.get(name)
        self.assertIn(old, text)
        self.put(name, text.replace(old, new, 1))

    def git(self, *args, date=None):
        env = {**os.environ, **({"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else {})}
        subprocess.run(["git", "-C", str(self.top), "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, env=env)

    def commit(self, date=None):
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "x", date=date)

    def run_rules(self, flag, root=None):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = rules.main([flag, "--root", str(root or self.top)])
        return code, err.getvalue()

    def refused_then_passes(self, name, old, new, says, status=1):
        """The change is refused with `says`, by --check and --write; undone, the check passes."""
        before = self.get(name)
        self.swap(name, old, new)
        for flag in ("--check", "--write"):
            code, err = self.run_rules(flag)
            self.assertEqual(status, code, (flag, err))
            self.assertIn(says, err)
        self.put(name, before)
        self.assertEqual((0, ""), self.run_rules("--check"))


class Filling(World):
    def test_a_document_holds_the_rule_and_its_cases(self):
        self.assertIn("Before.\n\n<!-- rule: cite-with-title -->\n**Name an issue by its number and its title.**\n\n"
                      "- A trailer takes no title.\n"
                      "- A subject stays as it is.\n<!-- /rule -->\n\nAfter.\n", self.get("docs/1.5-writing.md"))

    def test_a_trigger_block_links_each_rule_to_its_home(self):
        self.assertIn("- **The rules serve the project.** ([1.5](docs/1.5-writing.md#who-serves))",
                      self.get("CLAUDE.md"))
        self.assertIn("([1.5](../../../docs/1.5-writing.md#citing-an-issue))\n  - A trailer takes no title.",
                      self.get(".claude/skills/triage/SKILL.md"))

    def test_a_skills_description_comes_from_its_trigger(self):
        self.assertIn('description: "Raise an issue. Use when raising one."\n---', self.get(".claude/skills/triage/SKILL.md"))

    def test_text_outside_the_blocks_is_untouched(self):
        def outside(text):
            out, keep = [], True
            for line in text.split("\n"):
                keep = keep or line.startswith("<!-- /")
                if keep:
                    out.append(line)
                keep = keep and not line.startswith("<!-- rule")
            return out
        self.assertEqual(outside(DOC), outside(self.get("docs/1.5-writing.md")))
        self.assertTrue(self.get(".claude/skills/triage/SKILL.md").endswith("<!-- /rules -->\n\nThe procedure.\n"))

    def test_writing_twice_changes_nothing(self):
        before = {f: f.read_bytes() for f in self.top.rglob("*.md")}
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertEqual(before, {f: f.read_bytes() for f in self.top.rglob("*.md")})

    def test_a_case_alone_follows_its_rule(self):
        self.swap(rules.RULES, ', "A subject stays as it is."', "")
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertIn("\n**Name an issue by its number and its title.** A trailer takes no title.\n<!--",
                      self.get("docs/1.5-writing.md"))
        self.assertIn("title.** A trailer takes no title. ([1.5](../../../docs/1.5-writing.md#citing-an-issue))\n<!--",
                      self.get(".claude/skills/triage/SKILL.md"))

    def test_an_example_in_inline_code_is_no_block(self):
        self.put("docs/1.6-other.md", "# 1.6\n\nBetween `<!-- rule: ID -->` and ``<!-- /rule -->``.\n")
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_record_may_quote_a_block(self):
        for name in ("records/2.1-old.md", "applications/app/3.1.1-old.md"):
            self.put(name, "<!-- rule: long-gone -->\n")
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_rule_with_two_triggers_is_shown_at_each(self):
        self.swap(rules.RULES, 'when = "raise"', 'when = ["always", "raise"]')
        self.assertEqual((0, ""), self.run_rules("--write"))
        for name in ("CLAUDE.md", ".claude/skills/triage/SKILL.md"):
            self.assertIn("**Name an issue by its number", self.get(name))

    def test_an_indented_block_stays_indented(self):
        for pad in ("  ", "\t"):
            self.swap("docs/1.5-writing.md", self.get("docs/1.5-writing.md").split("## Who serves\n")[1],
                      f"\n- An item.\n\n{pad}<!-- rule: serve-the-project -->\n{pad}<!-- /rule -->\n")
            self.assertEqual((0, ""), self.run_rules("--write"))
            self.assertIn(f"{pad}<!-- rule: serve-the-project -->\n{pad}**The rules serve the project.**\n{pad}<!--",
                          self.get("docs/1.5-writing.md"))

    def test_a_hash_in_a_code_fence_is_no_heading(self):
        text = self.get("docs/1.5-writing.md")
        for before, after in (("```bash", "```"), ("~~~", "~~~"), ("````markdown\n```sh", "```\n````"), ("````\n```", "````"),
                              ("- ```sh", "  ```"), ("1. > ```sh", "   > ```"),
                              ("```\n```sh", "```"), ("```\n- ```", "```"), ("```\n> ```", "```")):
            fence = f"{before}\n# a comment\n{after}\n"
            self.swap("docs/1.5-writing.md", "## Who serves\n", f"{fence}\n## Who serves\n\n{fence}")
            self.assertEqual((0, ""), self.run_rules("--check"), before)
            self.put("docs/1.5-writing.md", text)

    def test_inline_code_that_opens_a_line_hides_no_heading(self):
        self.swap("docs/1.5-writing.md", "## Who serves\n", "```code``` is inline.\n\n## Who serves\n")
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_document_deleted_and_not_yet_committed_is_passed_over(self):
        self.put("docs/1.6-other.md", "# 1.6\n")
        self.commit()
        (self.top / "docs/1.6-other.md").unlink()
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_write_that_fails_leaves_the_file_whole(self):
        before = self.get("CLAUDE.md")
        self.swap(rules.RULES, "serve the project", "serve it")
        with unittest.mock.patch.object(rules.os, "replace", side_effect=OSError("full")):
            self.assertEqual(2, self.run_rules("--write")[0])
        self.assertEqual(before, self.get("CLAUDE.md"))
        self.assertEqual([], list(self.top.rglob("*.rules-tmp")))

    def test_a_write_keeps_a_files_permissions(self):
        (self.top / "CLAUDE.md").chmod(0o640)
        self.swap(rules.RULES, "serve the project", "serve it")
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertIn("serve it", self.get("CLAUDE.md"))
        self.assertEqual(0o640, (self.top / "CLAUDE.md").stat().st_mode & 0o777)

    def test_line_endings_outside_a_block_are_kept(self):
        path = self.top / "docs/1.5-writing.md"
        path.write_bytes(path.read_bytes().replace(b"After.\n", b"After.\r\n").replace(b"its title", b"x"))
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertIn(b"After.\r\n", path.read_bytes())

    def test_a_link_in_a_heading_is_left_out_of_its_anchor(self):
        self.swap("docs/1.5-writing.md", "## Who serves", "## Who [serves](x.md)")
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_description_with_marks_yaml_reads_stays_one_string(self):
        self.swap(rules.TRIGGERS, "Raise an issue.", "Raise: an issue #1, \\\"so\\\".")
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertIn('description: "Raise: an issue #1, \\"so\\". Use when raising one."\n---',
                      self.get(".claude/skills/triage/SKILL.md"))
        self.assertEqual((0, ""), self.run_rules("--check"))


class Stale(World):
    def stale_then_written(self, name, old, new):
        self.swap(name, old, new)
        code, err = self.run_rules("--check")
        self.assertEqual(1, code)
        self.assertIn("differs from the register", err)
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_hand_edit_inside_a_block(self):
        self.stale_then_written("docs/1.5-writing.md", "its number and its title", "its number")

    def test_a_hand_edit_of_a_description(self):
        self.stale_then_written(".claude/skills/triage/SKILL.md", "Raise an issue.", "Raise things.")

    def test_a_change_of_the_register_reaches_every_copy(self):
        self.stale_then_written(rules.RULES, "its number and its title", "its title")
        for name in ("docs/1.5-writing.md", ".claude/skills/triage/SKILL.md"):
            self.assertIn("**Name an issue by its title.**", self.get(name))


class Refusals(World):
    def test_a_missing_or_unknown_field(self):
        self.refused_then_passes(rules.RULES, 'level = "recall"\n', "", "serve-the-project: no `level`")
        self.refused_then_passes(rules.RULES, 'level = "recall"\n', 'level = "recall"\nlevle = "x"\n', "unknown field `levle`")
        self.refused_then_passes(rules.RULES, '"The rules serve the project."', '""', "`rule` is empty")

    def test_an_unknown_trigger_or_level(self):
        self.refused_then_passes(rules.RULES, 'when = "always"', 'when = "alwys"', "unknown trigger `alwys`")
        self.refused_then_passes(rules.RULES, '"recall"', '"memory"', "unknown level `memory`")

    def test_a_gate_with_no_enforcer_and_an_enforcer_that_does_not_exist(self):
        self.refused_then_passes(rules.RULES, 'enforced-by = ["scripts/cite.py"]\n', "", "has `enforced-by`")
        self.refused_then_passes(rules.RULES, "scripts/cite.py", "scripts/none.py", "`scripts/none.py`, which is no script")

    def test_what_may_enforce_a_rule(self):
        for name in (".github/workflows/ci.yml", "scripts/deliver/turpin", ".githooks/sub/pre-commit"):
            self.put(name, "#!/bin/sh\n")
        self.put("scripts/deliver/notes", "words\n")
        for good in ("title-set", "github:branch protection", ".github/workflows/ci.yml", "scripts/deliver/turpin",
                     ".githooks/sub/pre-commit"):
            self.swap(rules.RULES, "scripts/cite.py", good)
            self.assertEqual((0, ""), self.run_rules("--check"), good)
            self.swap(rules.RULES, good, "scripts/cite.py")
        for bad in ("met", "a-word", "no-such", "github:", "/etc/passwd", "docs/1.5-writing.md", "scripts/../docs/1.5-writing.md",
                    "scripts/README.md", "scripts/deliver/notes", "scripts/../scripts/cite.py"):
            self.put("scripts/README.md", "")
            self.refused_then_passes(rules.RULES, "scripts/cite.py", bad, f"`{bad}`, which is no script")
        self.swap(rules.RULES, "scripts/cite.py", "title-set")
        self.refused_then_passes(rules.OBLIGATIONS, "STEP =", "STEP = (", "obligations.py: cannot be read", 2)

    def test_a_rule_left_to_memory_has_no_enforcer(self):
        for level in ("recall", "reminder"):
            self.refused_then_passes(rules.RULES, 'level = "recall"', f'level = "{level}"\nenforced-by = ["scripts/cite.py"]',
                                     "only those, has `enforced-by`")

    def test_text_that_would_damage_a_document(self):
        for bad, says in (('"""a\nb"""', "has a line break"), ('"a\\u2028b"', "has a line break"), ('"a <!-- b"', "holds `<!--`"),
                          ('"a ``` b"', "holds"), ('"~~~"', "holds"), ('" "', "`"), ('" a"', "space at an end")):
            self.refused_then_passes(rules.RULES, '"The rules serve the project."', bad, says)
            self.refused_then_passes(rules.RULES, '"A trailer takes no title."', bad, says)
            self.refused_then_passes(rules.TRIGGERS, '"any work"', bad, says)
            self.refused_then_passes(rules.TRIGGERS, '"Raise an issue. Use when raising one."', bad, says)

    def test_a_wrong_id_type_or_stray_value(self):
        self.refused_then_passes(rules.RULES, "[serve-the-project]", "[Serve_it]", "an id is lower-case words")
        self.refused_then_passes(rules.RULES, "[serve-the-project]", "stray = 1\n[serve-the-project]", "stray: is a value outside any table")
        self.refused_then_passes(rules.RULES, 'when = "always"', "when = 3", "`when` is empty or of the wrong type")
        self.refused_then_passes(rules.RULES, 'when = "always"', "when = []", "`when` is empty or of the wrong type")
        self.refused_then_passes(rules.RULES, 'when = "always"', 'when = "always"\nagreed = "banana"', "`agreed` is empty or of")
        self.refused_then_passes(rules.TRIGGERS, 'means = "any work"', 'means = "any work"\nmeens = "x"', "unknown field `meens`")

    def test_a_replaced_rule(self):
        for old, says in (("cite-with-title", "still in the register"), ("nobody", "never been in the register")):
            self.refused_then_passes(rules.RULES, 'when = "always"', f'when = "always"\nreplaces = ["{old}"]', says)

    def test_a_block_where_none_is_filled(self):
        for name in ("README.md", ".claude/agents/reader.md", ".claude/skills/triage/more.md", "docs/templates/1.5-t.md", "docs/notes.md"):
            for block, says in (("rule: serve-the-project", "in a numbered document only"),
                                ("rules when: always", "is for CLAUDE.md and the skills")):
                self.put(name, "# T\n")
                self.refused_then_passes(name, "# T\n", f"# T\n\n<!-- {block} -->\n{rules.CLOSE[block.split(':')[0]]}\n",
                                         says)
        self.refused_then_passes("docs/1.5-writing.md", "Before.", "<!-- rules when: always -->\n<!-- /rules -->", "is for CLAUDE.md and the skills")

    def test_a_home_nothing_can_link_to(self):
        self.refused_then_passes("docs/1.5-writing.md", "Before.", "## Who serves", "is under no heading, or one whose name")
        self.refused_then_passes("docs/1.5-writing.md", "# 1.5 Writing\n\n## Citing: an issue\n", "", "is under no heading")

    def test_a_document_that_cannot_be_read(self):
        path = self.top / "docs/1.5-writing.md"
        text = path.read_bytes()
        path.write_bytes(text + b"\xff")
        code, err = self.run_rules("--check")
        self.assertEqual(2, code)
        self.assertIn("docs/1.5-writing.md: cannot be read", err)
        path.write_bytes(text)
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_file_name_that_is_not_utf_8_cannot_be_judged(self):
        with open(os.path.join(os.fsencode(self.top), b"\xff.md"), "w"):
            pass
        self.assertEqual(2, self.run_rules("--check")[0])

    def test_no_home_two_homes_and_an_unknown_rule(self):
        self.refused_then_passes("docs/1.5-writing.md", "<!-- rule: serve-the-project -->\n**The rules serve the project.**\n<!-- /rule -->",
                                 "", "serve-the-project: no home")
        self.refused_then_passes("docs/1.5-writing.md", "Before.", "<!-- rule: serve-the-project -->\n<!-- /rule -->", "two homes")
        self.refused_then_passes("docs/1.5-writing.md", "Before.", "<!-- rule: nobody -->\n<!-- /rule -->", "unknown rule `nobody`")

    def test_a_block_that_never_closes_or_is_misspelt(self):
        self.refused_then_passes("CLAUDE.md", "<!-- /rules -->", "", "has no closing comment")
        self.refused_then_passes("CLAUDE.md", "<!-- /rules -->", "<!-- /rule -->", "closes no block")
        self.refused_then_passes("CLAUDE.md", "<!-- rules when: always -->", "<!-- rules: always -->", "is not a block's comment")
        self.refused_then_passes("CLAUDE.md", "<!-- rules when: always -->", "<!--rules when: always-->", "is not a block's comment")
        self.refused_then_passes("CLAUDE.md", "<!-- /rules -->", "<!-- rules when: always -->\n<!-- /rules -->", "opens inside another")
        for bad in ("> <!-- rules when: always -->", "- <!-- rule: x -->", "text <!-- /rules -->", "```sh\n<!-- rule: x --> #\n```"):
            self.refused_then_passes("CLAUDE.md", "# Rules\n", f"# Rules\n\n{bad}\n", "is not a block's comment")
        self.refused_then_passes("CLAUDE.md", "# Rules\n", "# Rules\n\n- ```sh\n  x\n  ```\n\n<!-- rule: x -->\n<!-- /rule -->\n",
                                 "unknown rule `x`")
        self.refused_then_passes("CLAUDE.md", "when: always", "when: alwys", "unknown trigger `alwys`")

    def test_a_rule_that_reaches_claude_nowhere(self):
        self.refused_then_passes("CLAUDE.md", self.get("CLAUDE.md"), "# Rules\n", "serve-the-project: reaches Claude nowhere")
        self.refused_then_passes(rules.RULES, 'level = "gate"\nenforced-by = ["scripts/cite.py"]', 'level = "recall"',
                                 "cite-with-title: is left to recall")

    def test_a_skill_without_its_block(self):
        self.refused_then_passes(".claude/skills/triage/SKILL.md", "<!-- rules when: raise -->", "<!-- rules when: always -->",
                                 "has no `rules when: raise` block")

    def test_a_skill_that_is_missing_or_whose_description_cannot_be_filled(self):
        self.refused_then_passes(rules.TRIGGERS, 'skill = "triage"', 'skill = "triaje"', "the skill `triaje`, which does not exist")
        line = 'description: "Raise an issue. Use when raising one."\n'
        for bad in ("", "description: >\n  Raise.\n", "description: >\n\n  Raise.\n", "description: |\n  Raise.\n",
                    "description: Raise\n  an issue.\n", "description: Raise\n\n  an issue.\n", "description: Raise\n\tan issue.\n",
                    "description:\n  Raise.\n", line + line, line + "other: x\n'description': x\n"):
            self.refused_then_passes(".claude/skills/triage/SKILL.md", line, bad, "needs one `description`, on one line")
        self.refused_then_passes(".claude/skills/triage/SKILL.md", "\n---\n\n#", "\nother: x\n\n#", "needs one `description`")

    def test_a_trigger_with_a_skill_and_no_rules_needs_no_block(self):
        self.put(rules.TRIGGERS, self.get(rules.TRIGGERS) + '\n[spare]\nmeans = "x"\nskill = "triage"\n')
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_description_with_no_skill_or_a_skill_described_twice(self):
        self.refused_then_passes(rules.TRIGGERS, 'means = "any work"', 'means = "any work"\ndescription = "D."', "no `skill` to give it to")
        self.refused_then_passes(rules.TRIGGERS, 'means = "any work"',
                                 'means = "any work"\nskill = "triage"\ndescription = "D."', "describes the skill `triage` too")

    def test_a_register_missing_empty_or_not_toml(self):
        for name in (rules.RULES, rules.TRIGGERS):
            text = self.get(name)
            for bad, status, says in ((None, 2, "cannot be read"), ("", 1, "holds nothing"), ("[x\n", 1, "is not TOML")):
                (self.top / name).unlink() if bad is None else self.put(name, bad)
                code, err = self.run_rules("--check")
                self.assertEqual(status, code, (name, bad))
                self.assertIn(says, err)
                self.put(name, text)
            self.assertEqual((0, ""), self.run_rules("--check"))


class RetiredIds(World):
    EXTRA = '\n[gone]\nrule = "Old."\nwhen = "always"\nlevel = "recall"\n'
    BLOCK = "\n<!-- rule: gone -->\n<!-- /rule -->\n"

    def add(self, name="gone"):
        for f, text in ((rules.RULES, self.EXTRA), ("docs/1.5-writing.md", self.BLOCK)):
            self.put(f, self.get(f) + text.replace("gone", name))

    def retire(self):
        """Add the rule, commit, remove it, commit: the state after which its id is retired."""
        clean = {f: self.get(f) for f in (rules.RULES, "docs/1.5-writing.md")}
        self.add()
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.commit()
        self.restore(clean)
        self.commit()
        return clean

    def restore(self, clean):
        for f, text in clean.items():
            self.put(f, text)
        self.assertEqual((0, ""), self.run_rules("--write"))

    def reuse(self, header="[gone]"):
        self.add()
        self.swap(rules.RULES, '"Old."', '"New."')
        self.swap(rules.RULES, "[gone]", header)

    def assert_retired(self, says=None):
        code, err = self.run_rules("--check")
        self.assertEqual(1, code, says)
        self.assertIn("gone: this id was retired", err)

    def test_a_retired_id_is_refused_and_a_new_one_passes(self):
        clean = self.retire()
        for header in ("[gone]", '["gone"]', "[gone] # again", "[ gone ]"):
            self.reuse(header)
            self.assert_retired(header)
            self.commit()
            self.assert_retired(header)
            self.restore(clean)
            self.commit()
        self.add("fresh")
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_a_revert_restores_the_rule_which_may_then_be_reworded(self):
        self.retire()
        self.git("revert", "--no-commit", "HEAD")
        self.assertEqual((0, ""), self.run_rules("--check"))
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--check"))
        self.swap(rules.RULES, '"Old."', '"Old, reworded."')
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_an_id_retired_on_another_branch_is_seen_after_the_merge(self):
        self.git("checkout", "-q", "-b", "side")
        self.retire()
        self.git("checkout", "-q", "-")
        self.put("other", "")
        self.commit()
        self.git("merge", "-q", "--no-edit", "side")
        self.reuse()
        self.assert_retired()

    def test_an_id_dropped_by_a_merge_itself_is_seen(self):
        clean = {f: self.get(f) for f in (rules.RULES, "docs/1.5-writing.md")}
        self.git("checkout", "-q", "-b", "side")
        self.add()
        self.commit()
        self.git("checkout", "-q", "-")
        self.swap(rules.RULES, "[serve", "# note\n[serve")
        self.commit()
        self.git("merge", "-q", "--no-commit", "side")
        self.restore(clean)
        self.swap(rules.RULES, "[serve", "# other\n[serve")
        self.commit()
        self.reuse()
        self.assert_retired()

    def test_a_rule_a_merge_keeps_reworded_is_live(self):
        self.add()
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.commit()
        self.git("checkout", "-q", "-b", "side")
        self.git("revert", "--no-edit", "HEAD")
        self.git("checkout", "-q", "-")
        self.swap(rules.RULES, '"Old."', '"Reworded."')
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.commit()
        self.git("merge", "-q", "-s", "ours", "--no-edit", "side")
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_commits_dated_out_of_order_are_read_in_order(self):
        clean = {f: self.get(f) for f in (rules.RULES, "docs/1.5-writing.md")}
        self.add()
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.commit("2030-01-01T00:00:00")
        added = {f: self.get(f) for f in clean}
        self.restore(clean)
        self.commit("2030-01-03T00:00:00")
        self.git("checkout", "-q", "-b", "side")
        self.put("other", "")
        self.commit("2030-01-04T00:00:00")
        self.git("checkout", "-q", "-")
        self.restore(added)
        self.commit("2030-01-02T00:00:00")
        self.git("merge", "-q", "--no-edit", "side", date="2030-01-05T00:00:00")
        self.swap(rules.RULES, '"Old."', '"Reworded."')
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_a_rule_reworded_as_a_broken_register_is_mended_is_live(self):
        self.put(rules.RULES, "[x\n")
        self.commit()
        self.put(rules.RULES, RULES.replace("serve the project", "serve it"))
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_a_merge_does_not_clear_a_wrong_reuse(self):
        self.retire()
        self.git("checkout", "-q", "-b", "side")
        self.reuse()
        self.commit()
        self.assert_retired("tip")
        self.git("checkout", "-q", "-")
        self.git("merge", "-q", "--no-ff", "--no-edit", "side")
        self.assert_retired("merge")
        self.put("other", "")
        self.commit()
        self.assert_retired("after")

    def test_a_rule_retired_on_two_branches_comes_back_as_either_had_it(self):
        clean = {f: self.get(f) for f in (rules.RULES, "docs/1.5-writing.md")}
        self.add()
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.commit()
        self.git("checkout", "-q", "-b", "side")
        self.swap(rules.RULES, '"Old."', '"Reworded."')
        self.commit()
        self.restore(clean)
        self.commit()
        self.git("checkout", "-q", "-")
        self.restore(clean)
        self.commit()
        self.git("merge", "-q", "--no-ff", "--no-edit", "side")
        self.add()
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.swap(rules.RULES, '"Old."', '"Reworded."')
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_restyling_a_live_header_retires_nothing(self):
        self.swap(rules.RULES, "[serve-the-project]", "[serve-the-project] # note")
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_replaced_rule_that_was_removed_passes(self):
        self.retire()
        self.swap(rules.RULES, 'when = "always"', 'when = "always"\nreplaces = ["gone"]')
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_past_version_that_cannot_be_read_counts_as_the_one_before(self):
        clean = {f: self.get(f) for f in (rules.RULES, "docs/1.5-writing.md")}
        for n, bad in enumerate((b"[x\n", b"# \xff\n")):
            self.add()
            self.swap(rules.RULES, "[gone]", f"[gone{n}]")
            self.commit()
            (self.top / rules.RULES).write_bytes(bad)
            self.commit()
            for f, text in clean.items():
                self.put(f, text)
            self.commit()
            self.assertEqual((0, ""), self.run_rules("--check"))
            self.reuse()
            self.swap(rules.RULES, "[gone]", f"[gone{n}]")
            self.assertIn(f"gone{n}: this id was retired", self.run_rules("--check")[1])
            for f, text in clean.items():
                self.put(f, text)

    def test_moving_a_rule_within_the_file_retires_nothing(self):
        one, two = RULES.split("\n[cite")
        self.put(rules.RULES, "[cite" + two + "\n" + one)
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_a_shallow_clone_is_refused_and_a_full_one_passes(self):
        self.commit()
        for depth, code in ((["--depth=1"], 2), ([], 0)):
            to = Path(self._dir.name) / f"clone{code}"
            subprocess.run(["git", "clone", "-q", *depth, f"file://{self.top}", str(to)], check=True, capture_output=True)
            self.assertEqual(code, self.run_rules("--check", to)[0])


    def test_a_past_rule_whose_wording_was_no_text_stops_nothing(self):
        clean = {f: self.get(f) for f in (rules.RULES, "docs/1.5-writing.md")}
        self.add()
        self.swap(rules.RULES, '"Old."', '["Old."]')
        self.commit()
        self.restore(clean)
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--check"))
        self.reuse()
        self.assert_retired()

    def test_a_folder_that_is_no_repository_cannot_be_judged(self):
        shutil.rmtree(self.top / ".git")
        code, err = self.run_rules("--check")
        self.assertEqual(2, code)
        self.assertIn("git ls-files failed", err)


class Usage(World):
    def test_a_bad_flag_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as e:
            self.run_rules("--chekc")
        self.assertEqual(64, e.exception.code)


class Listing(World):
    def test_each_rule_shows_its_level_and_what_enforces_it(self):
        text = rules.listing(rules.Register(self.top))
        self.assertIn("| `cite-with-title` | raise | gate | scripts/cite.py | 0 |", text)
        self.assertIn("| `serve-the-project` | always | recall | nothing | 0 |", text)
        self.assertIn("2 rules: 1 recall, 0 reminder, 0 check, 1 gate", text)

    def test_a_miss_counts_at_the_rules_present_level(self):                           # S20
        for rows, expected in (
                ("2026-12-27,cite-with-title,gate,yes,owner,x,\n2026-12-28,cite-with-title,gate,no,owner,x,\n",
                 "2, 1 though shown"),
                ("2026-12-27,cite-with-title,gate,no,owner,x,\n2026-12-20,cite-with-title,reminder,yes,owner,x,\n",
                 "1, 0 though shown"),
                ("2026-12-20,cite-with-title,gate,yes,owner,x,2026-12-21 reworded\n"
                 "2026-12-22,cite-with-title,gate,unknown,owner,x,\n", "1, 0 though shown"),
                ("2026-12-20,cite-with-title,recall,yes,owner,x,\n", "0")):
            self.put(rules.MISSED, "date,rule,level,shown,noticed-by,where,acted-on\n" + rows)
            self.assertIn(f"| scripts/cite.py | {expected} |", rules.listing(rules.Register(self.top)))


class Prompts(World):
    """A trigger that software notices."""

    PATH_RULE = ".claude/rules/file.md"

    def setUp(self):
        super().setUp()
        self.put(rules.TRIGGERS, TRIGGERS + """
[file]
means = "before writing a file"
skill = "triage"
paths = ["**/*.md", "docs/**"]
""")
        self.put(rules.RULES, RULES + """
[say-what-is]
rule = "Say what is the case."
cases = ["A first case.", "A second case."]
when = "file"
level = "reminder"
""")
        self.put("docs/1.5-writing.md", DOC + "\n## Saying\n\n<!-- rule: say-what-is -->\n<!-- /rule -->\n")
        self.put(".claude/skills/triage/SKILL.md", SKILL + "\n<!-- rules when: file -->\n<!-- /rules -->\n")
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_a_path_rule_is_written_from_the_register(self):                           # S19
        self.assertEqual(self.get(self.PATH_RULE), """---
paths:
  - "**/*.md"
  - "docs/**"
---

# Rules that apply before writing a file

<!-- Written by scripts/docs/rules.py from config/rules/: change the rule there. -->

The `triage` skill holds the procedure.

- **Say what is the case.** ([1.5](../../docs/1.5-writing.md#saying))
  - A first case.
  - A second case.
""")
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_path_rule_edited_deleted_or_left_over_is_refused_until_written(self):   # S19
        def edited():
            self.swap(self.PATH_RULE, "Say what", "Say all that")

        def deleted():
            (self.top / self.PATH_RULE).unlink()

        for change, name in ((edited, self.PATH_RULE), (deleted, self.PATH_RULE),
                             (lambda: self.put(".claude/rules/gone.md", "x"), ".claude/rules/gone.md"),
                             (lambda: self.put(".claude/rules/a/b.txt", "x"), ".claude/rules/a/b.txt")):
            with self.subTest(name):
                before = self.get(self.PATH_RULE)
                change()
                code, err = self.run_rules("--check")
                self.assertEqual(1, code)
                self.assertIn(name, err)
                self.assertEqual((0, ""), self.run_rules("--write"))
                self.assertEqual((0, ""), self.run_rules("--check"))
                self.assertEqual(before, self.get(self.PATH_RULE))

    def test_a_trigger_that_loses_its_paths_loses_its_path_rule(self):
        self.swap(rules.TRIGGERS, 'paths = ["**/*.md", "docs/**"]\n', "")
        self.assertEqual(1, self.run_rules("--check")[0])
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertFalse((self.top / self.PATH_RULE).exists())

    def test_a_rule_with_a_prompt_is_not_left_to_recall(self):                         # S19
        self.refused_then_passes(rules.RULES, 'when = "file"\nlevel = "reminder"', 'when = "file"\nlevel = "recall"',
                                 "say-what-is: is left to recall, and its trigger `file` has a prompt")

    def test_a_prompt_is_enough_to_reach_claude(self):
        self.put(".claude/skills/triage/SKILL.md", SKILL)
        self.swap(rules.TRIGGERS, 'means = "before writing a file"\nskill = "triage"\n', 'means = "before writing a file"\n')
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.refused_then_passes(rules.TRIGGERS, 'paths = ["**/*.md", "docs/**"]\n', "", "say-what-is: reaches Claude nowhere")

    def test_what_fires_a_trigger_can_be_read_by_the_hook(self):                       # S19
        add = 'means = "before writing a file"\n'
        good = add + """fires-on = [{tool = 'A|B'}, {command = 'x ', holds = 'y'}]\n"""
        self.swap(rules.TRIGGERS, add, good)
        self.swap(rules.TRIGGERS, 'means = "any work"\n', 'means = "any work"\n\n[led]\nmeans = "led"\nfires-on = [{trigger = "file"}]\n')
        self.assertEqual((0, ""), self.run_rules("--write"))
        for old, new, says in (
                ("'A|B'", "'A|('", "file: `fires-on` has a pattern that cannot be read, `A|(`"),
                ("holds = 'y'", "holds = '['", "file: `fires-on` has a pattern that cannot be read, `[`"),
                ("{tool = 'A|B'}", "{tool = 'A', command = 'b'}", "without exactly one of"),
                ("{tool = 'A|B'}", "{holds = 'A'}", "without exactly one of"),
                ("{tool = 'A|B'}", "{tool = 'A', hold = 'b'}", "with an unknown field"),
                ("{tool = 'A|B'}", "'A'", "not a table of texts"),
                ("{tool = 'A|B'}", "{tool = 1}", "not a table of texts"),
                ("""[{tool = 'A|B'}, {command = 'x ', holds = 'y'}]""", "[]", "`fires-on` is empty"),
                ('{trigger = "file"}', '{trigger = "nothing"}', "led: `fires-on` names `nothing`"),
                ('{trigger = "file"}', '{trigger = "raise"}', "led: `fires-on` names `raise`"),
                ('"docs/**"]', '"docs/*.{md,txt}"]', "`paths` has braces"),
                ('"docs/**"]', "1]", "`paths`")):
            with self.subTest(new):
                self.refused_then_passes(rules.TRIGGERS, old, new, says)


class Missed(World):
    HEAD = "date,rule,level,shown,noticed-by,where,acted-on\n"
    GOOD = '2026-12-27,cite-with-title,reminder,yes,owner,"a comment, in o/r#5",\n'

    def test_a_row_must_name_a_rule_a_level_and_a_date(self):                          # S20
        self.put(rules.MISSED, self.HEAD + self.GOOD)
        self.assertEqual((0, ""), self.run_rules("--check"))
        for old, new, says in (
                ("cite-with-title", "cite-with-tilte", "missed-rules.csv:2: `cite-with-tilte` has never been a rule"),
                ("reminder", "remind", "unknown level `remind`"),
                ("2026-12-27", "27 Dec", "`27 Dec` is not a date"),
                ("2026-12-27", "20261227", "`20261227` is not a date"),
                ("yes", "maybe", "`shown` is yes, no, unknown, not `maybe`"),
                ("owner", "", "`noticed-by` is empty"),
                (",owner", "", "does not have 7 values"),
                ('o/r#5"', 'o/r#5",more,', "does not have 7 values"),
                ("shown,", "seen,", "its first line is not")):
            with self.subTest(new):
                self.refused_then_passes(rules.MISSED, old, new, says)

    def test_a_retired_rule_keeps_its_misses(self):                                    # S20
        self.put(rules.MISSED, self.HEAD + self.GOOD)
        self.put(rules.RULES, RULES.split("[cite-with-title]")[0])
        self.swap("docs/1.5-writing.md", self.get("docs/1.5-writing.md").split("## Citing")[1].split("After.")[0], "")
        self.swap(".claude/skills/triage/SKILL.md", "<!-- rules when: raise -->", "<!-- rules when: raise -->")
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.assertEqual((0, ""), self.run_rules("--check"))

    def test_a_record_that_is_missing_cannot_be_judged(self):
        (self.top / rules.MISSED).unlink()
        self.assertEqual(2, self.run_rules("--check")[0])


if __name__ == "__main__":
    unittest.main()
