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
import subprocess
import tempfile
import unittest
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
cases = ["A trailer takes no title."]
when = "raise"
level = "gate"
enforced-by = ["tool/cite.py"]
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
                           "tool/cite.py": ""}.items():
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

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.top), "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "x")

    def run_rules(self, flag, root=None):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = rules.main([flag, "--root", str(root or self.top)])
        return code, err.getvalue()

    def refused_then_passes(self, name, old, new, says):
        """The change is refused with `says`, by --check and --write; undone, the check passes."""
        before = self.get(name)
        self.swap(name, old, new)
        for flag in ("--check", "--write"):
            code, err = self.run_rules(flag)
            self.assertEqual(1, code, flag)
            self.assertIn(says, err)
        self.put(name, before)
        self.assertEqual((0, ""), self.run_rules("--check"))


class Filling(World):
    def test_a_document_holds_the_rule_and_its_cases(self):
        self.assertIn("Before.\n\n<!-- rule: cite-with-title -->\n**Name an issue by its number and its title.**\n\n"
                      "- A trailer takes no title.\n<!-- /rule -->\n\nAfter.\n", self.get("docs/1.5-writing.md"))

    def test_a_trigger_block_links_each_rule_to_its_home(self):
        self.assertIn("- **The rules serve the project.** ([1.5](docs/1.5-writing.md#who-serves))",
                      self.get("CLAUDE.md"))
        self.assertIn("([1.5](../../../docs/1.5-writing.md#citing-an-issue))\n  - A trailer takes no title.",
                      self.get(".claude/skills/triage/SKILL.md"))

    def test_a_skills_description_comes_from_its_trigger(self):
        self.assertIn("description: Raise an issue. Use when raising one.\n---", self.get(".claude/skills/triage/SKILL.md"))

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

    def test_a_block_in_a_code_fence_is_an_example(self):
        self.put("docs/1.6-other.md", "# 1.6\n\n```markdown\n<!-- rule: no-such -->\n```\n")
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
        self.refused_then_passes(rules.RULES, 'enforced-by = ["tool/cite.py"]\n', "", "has `enforced-by`")
        self.refused_then_passes(rules.RULES, "tool/cite.py", "tool/none.py", "`tool/none.py`, which is no file")

    def test_no_home_two_homes_and_an_unknown_rule(self):
        self.refused_then_passes("docs/1.5-writing.md", "<!-- rule: serve-the-project -->\n**The rules serve the project.**\n<!-- /rule -->",
                                 "", "serve-the-project: no home")
        self.refused_then_passes("docs/1.5-writing.md", "Before.", "<!-- rule: serve-the-project -->\n<!-- /rule -->", "two homes")
        self.refused_then_passes("docs/1.5-writing.md", "Before.", "<!-- rule: nobody -->\n<!-- /rule -->", "unknown rule `nobody`")

    def test_a_block_that_never_closes_or_is_misspelt(self):
        self.refused_then_passes("CLAUDE.md", "<!-- /rules -->", "", "has no closing comment")
        self.refused_then_passes("CLAUDE.md", "<!-- /rules -->", "<!-- /rule -->", "closes no block")
        self.refused_then_passes("CLAUDE.md", "<!-- rules when: always -->", "<!-- rules: always -->", "is not a block's comment")

    def test_a_rule_that_reaches_claude_nowhere(self):
        self.refused_then_passes("CLAUDE.md", self.get("CLAUDE.md"), "# Rules\n", "serve-the-project: reaches Claude nowhere")
        self.refused_then_passes(rules.RULES, 'level = "gate"\nenforced-by = ["tool/cite.py"]', 'level = "recall"',
                                 "cite-with-title: is left to recall")

    def test_a_skill_without_its_block(self):
        self.refused_then_passes(".claude/skills/triage/SKILL.md", "<!-- rules when: raise -->", "<!-- rules when: always -->",
                                 "has no `rules when: raise` block")

    def test_a_description_with_no_skill_or_a_skill_described_twice(self):
        self.refused_then_passes(rules.TRIGGERS, 'means = "any work"', 'means = "any work"\ndescription = "D."', "no `skill` to give it to")
        self.refused_then_passes(rules.TRIGGERS, 'means = "any work"',
                                 'means = "any work"\nskill = "triage"\ndescription = "D."', "describes the skill `triage` too")

    def test_a_register_missing_empty_or_not_toml(self):
        for name in (rules.RULES, rules.TRIGGERS):
            text = self.get(name)
            for bad in (None, "", "[x\n"):
                (self.top / name).unlink() if bad is None else self.put(name, bad)
                self.assertEqual(1, self.run_rules("--check")[0], (name, bad))
                self.put(name, text)
            self.assertEqual((0, ""), self.run_rules("--check"))


class RetiredIds(World):
    EXTRA = '\n[gone]\nrule = "Old."\nwhen = "always"\nlevel = "recall"\n'
    BLOCK = "\n<!-- rule: gone -->\n<!-- /rule -->\n"

    def add(self, name="gone"):
        for f, text in ((rules.RULES, self.EXTRA), ("docs/1.5-writing.md", self.BLOCK)):
            self.put(f, self.get(f) + text.replace("gone", name))

    def test_a_retired_id_is_refused_and_a_new_one_passes(self):
        clean = {f: self.get(f) for f in (rules.RULES, "docs/1.5-writing.md")}
        self.add()
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.commit()
        for f, text in clean.items():
            self.put(f, text)
        self.assertEqual((0, ""), self.run_rules("--write"))
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--check"))
        self.add()
        code, err = self.run_rules("--check")
        self.assertEqual(1, code)
        self.assertIn("gone: this id was retired", err)
        self.commit()
        self.assertEqual(1, self.run_rules("--check")[0])
        for f, text in clean.items():
            self.put(f, text)
        self.add("fresh")
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_moving_a_rule_within_the_file_retires_nothing(self):
        one, two = RULES.split("\n[cite")
        self.put(rules.RULES, "[cite" + two + "\n" + one)
        self.commit()
        self.assertEqual((0, ""), self.run_rules("--write"))

    def test_a_shallow_clone_is_refused_and_a_full_one_passes(self):
        self.commit()
        for depth, code in ((["--depth=1"], 1), ([], 0)):
            to = Path(self._dir.name) / f"clone{code}"
            subprocess.run(["git", "clone", "-q", *depth, f"file://{self.top}", str(to)], check=True, capture_output=True)
            self.assertEqual(code, self.run_rules("--check", to)[0])


class Listing(World):
    def test_each_rule_shows_its_level_and_what_enforces_it(self):
        text = rules.listing(rules.Register(self.top))
        self.assertIn("| `cite-with-title` | raise | gate | tool/cite.py |", text)
        self.assertIn("| `serve-the-project` | always | recall | nothing |", text)
        self.assertIn("2 rules: 1 recall, 0 reminder, 0 check, 1 gate", text)


if __name__ == "__main__":
    unittest.main()
