"""Tests for find_modernization.py on a small fixture repo (no network: --offline).

Run: python3 -m unittest discover -s skills/spec-review/scripts/tests
"""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import find_modernization as fm  # noqa: E402

FORMS = {"forms": [
    {"rule": "ALG-PREAMBLE", "tier": "Legacy", "match": "text",
     "pattern": "(?<!must )\\b[Rr]un the following steps:"},
    {"rule": "VAR-CAMELCASE", "tier": "Legacy", "match": "markup", "name": True,
     "pattern": "<var>[a-z]+(?: [a-z]+)+</var>"},
    {"rule": "VAR-THIS", "tier": "Legacy", "match": "text", "scope": "algorithm",
     "pattern": "\\bthis element\\b"},
]}


def algorithm(name, steps, preamble="run the following steps:"):
    body = "\n".join(f"   <li><p>{s}</p></li>" for s in steps)
    return f"  <div algorithm>\n  <p>To <dfn>{name}</dfn>, {preamble}</p>\n  <ol>\n{body}\n  </ol>\n  </div>\n"


BASE = (
    "<!DOCTYPE html><!-- EDITOR NOTES -->\n"
    "  <h3 id=\"intro\">Intro</h3>\n"
    "  <p>Contexts in which this element can be used: anywhere.</p>\n"
    "  <h3 id=\"short\">Short</h3>\n"
    + algorithm("do a thing", ["Let <var>the thing</var> be 1.", "Return this element."])
    + "  <h3 id=\"long\">Long</h3>\n"
    + algorithm("do more", [f"Step {i} on <var>old name</var> unique text {i}." for i in range(40)])
    + "  <h4 id=\"long-sub\">Long sub</h4>\n  <p>Sub text.</p>\n"
)


class FixtureRepo:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "T")
        (self.dir / "legacy.json").write_text(json.dumps(FORMS))
        self.commit(BASE, "base")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.dir), *args], check=True,
                              capture_output=True, text=True).stdout

    def commit(self, text, message):
        (self.dir / "source").write_text(text)
        self.git("add", "source")
        self.git("commit", "-q", "-m", message)

    def run(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = fm.main([str(self.dir / "source"), "--offline", "--legacy",
                              str(self.dir / "legacy.json"), *args])
        return status, out.getvalue()


class SpacesTest(unittest.TestCase):
    def test_flexible_spaces(self):
        self.assertEqual(fm.flexible_spaces("(?<!must )run the [ \\t]x\\ y"),
                         "(?<!must )run\\s+the\\s+[ \\t]x\\ y")


class ModernizationTest(unittest.TestCase):
    def setUp(self):
        self.repo = FixtureRepo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def test_short_algorithm_edited_once(self):
        self.repo.commit(BASE.replace("Return this element.", "Return 2."), "edit")
        status, out = self.repo.run("--base", "HEAD^")
        self.assertEqual(status, 1)
        self.assertIn("algorithm do a thing in Short", out)
        self.assertIn("ALG-PREAMBLE Legacy x1", out)
        self.assertIn("VAR-CAMELCASE Legacy x1", out)
        self.assertNotIn("VAR-THIS", out)  # the edited line is skipped

    def test_comments_dont_count_toward_short(self):
        steps = [f"Step {i}." for i in range(25)]
        comment = "  <!-- a\n  long\n  comment -->\n" * 4
        text = BASE.replace("  <h3 id=\"long\">", algorithm("commented", steps).replace(
            "  <ol>\n", comment + "  <ol>\n") + "  <h3 id=\"long\">")
        self.repo.commit(text, "add")
        self.repo.commit(text.replace("Step 3.", "Step three."), "edit")
        status, out = self.repo.run("--base", "HEAD^")
        self.assertIn("algorithm commented", out)

    def test_text_lines(self):
        lines = ["<p>a</p>", "  <!-- x -->", "", "<!-- start", "middle", "end --> <p>b</p>",
                 "<p>c</p> <!-- d -->"]
        self.assertEqual(fm.text_lines(lines), {1, 6, 7})

    def test_long_algorithm_below_threshold(self):
        self.repo.commit(BASE.replace("unique text 3.", "changed text 3."), "edit")
        status, out = self.repo.run("--base", "HEAD^")
        self.assertEqual(status, 0, out)

    def test_long_algorithm_rewritten(self):
        text = BASE
        for i in range(30):
            text = text.replace(f"unique text {i}.", f"new text {i}.")
        self.repo.commit(text, "rewrite")
        status, out = self.repo.run("--base", "HEAD^")
        self.assertEqual(status, 1)
        # The section is the candidate; the algorithm inside it isn't listed separately.
        self.assertIn("- Long (lines", out)
        self.assertNotIn("algorithm do more", out)

    def test_legacy_in_added_lines(self):
        self.repo.commit(BASE.replace("Sub text.", "To x, run the following steps:"), "add")
        status, out = self.repo.run("--base", "HEAD^")
        self.assertIn("Legacy forms in added lines", out)
        self.assertIn("ALG-PREAMBLE", out)

    def test_region_mode_and_scope(self):
        status, out = self.repo.run("--region", "short")
        self.assertEqual(status, 1)
        self.assertIn("VAR-THIS Legacy x1", out)
        status, out = self.repo.run("--region", "intro")
        self.assertIn("none found", out)  # "this element" outside an algorithm

    def test_region_includes_subsections(self):
        region = fm.find_region(BASE.split("\n"), "long")
        lines = BASE.split("\n")
        self.assertIn("Sub text.", "\n".join(lines[region["start"] - 1:region["end"]]))

    def test_generated_heading_id(self):
        lines = ["  <h4>The <dfn element><code>base</code></dfn> element</h4>", "  <p>x</p>"]
        self.assertEqual(fm.find_region(lines, "the-base-element")["start"], 1)

    def test_blocked_by_modernizing_branch(self):
        self.repo.git("checkout", "-q", "-b", "modernize")
        self.repo.commit(BASE.replace("<var>the thing</var>", "<var>theThing</var>"),
                         "Editorial: modernize")
        self.repo.git("checkout", "-q", "main")
        self.repo.commit(BASE.replace("Return this element.", "Return 2."), "edit")
        status, out = self.repo.run("--base", "HEAD^")
        self.assertIn("Blocked", out)
        self.assertIn("branch modernize", out)

    def test_normative_branch_removing_legacy_only_conflicts(self):
        self.repo.git("checkout", "-q", "-b", "normative")
        self.repo.commit(BASE.replace("Let <var>the thing</var> be 1.", "Return 1."), "Change it")
        self.repo.git("checkout", "-q", "main")
        self.repo.commit(BASE.replace("Return this element.", "Return 2."), "edit")
        status, out = self.repo.run("--base", "HEAD^")
        self.assertNotIn("Blocked", out)
        self.assertIn("Conflicts: branch normative", out)

    def test_pr_own_branch_left_out(self):
        self.repo.git("checkout", "-q", "-b", "pr-7")
        self.repo.commit(BASE.replace("Return this element.", "Return 3."), "Editorial: x")
        self.repo.git("checkout", "-q", "main")
        status, out = self.repo.run("--region", "short", "--pr", "7")
        self.assertNotIn("pr-7", out)

    def test_conflicting_branch(self):
        self.repo.git("checkout", "-q", "-b", "other")
        self.repo.commit(BASE.replace("Return this element.", "Return 3."), "other")
        self.repo.git("checkout", "-q", "main")
        status, out = self.repo.run("--region", "short")
        self.assertIn("Conflicts: branch other", out)
        self.assertNotIn("Blocked", out)


if __name__ == "__main__":
    unittest.main()
