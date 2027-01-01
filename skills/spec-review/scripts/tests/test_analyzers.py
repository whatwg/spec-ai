"""Tests for the analyzers on small Wattsi and Bikeshed fixtures.

Run: python3 -m unittest discover -s skills/spec-review/scripts/tests
"""

import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_algorithms  # noqa: E402
import check_webidl  # noqa: E402
import check_wpt_coverage  # noqa: E402
import formats  # noqa: E402


def algo_rules(src, fmt):
    issues = check_algorithms.AlgorithmAnalyzer().analyze_content("f", textwrap.dedent(src), fmt)
    return sorted((i.rule, i.line_no) for i in issues)


def idl_rules(src, fmt):
    issues = check_webidl.WebIDLAnalyzer().analyze_content("f", textwrap.dedent(src), fmt)
    return sorted(i.rule for i in issues)


class DetectTest(unittest.TestCase):
    def detect(self, name, text):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / name
            path.write_text(text)
            return formats.detect(path)

    def test_formats(self):
        self.assertEqual(self.detect("dom.bs", "<h1>DOM</h1>"), "bikeshed")
        self.assertEqual(self.detect("Overview.html", "<pre class=metadata>\nTitle: x\n</pre>"),
                         "bikeshed")
        self.assertEqual(self.detect("source", "<!-- -*- mode: Text; fill-column: 100 -*-"),
                         "wattsi")
        self.assertEqual(self.detect("index.html", "<script>var respecConfig = {};</script>"),
                         "respec")
        self.assertEqual(self.detect("spec.emu", "<emu-clause id=x>"), "ecmarkup")
        self.assertEqual(self.detect("04_intro.html", "<h2>Intro</h2>"), "unknown")


class NormalizeTest(unittest.TestCase):
    def test_shorthands_keep_lines(self):
        src = "Let |x| be [=the\n  result=] of {{Foo/bar()}}.\nnext"
        out = formats.normalize_bikeshed(src)
        self.assertEqual(out.count("\n"), src.count("\n"))
        self.assertIn("<var>x</var>", out)
        self.assertIn("<code>bar()</code>", out)
        self.assertTrue(out.endswith("\nnext"))

    def test_markdown_lists(self):
        src = textwrap.dedent("""\
            1. a
                1. b
            1. c
            </div>""")
        lines = formats.normalize_bikeshed(src).split("\n")
        self.assertEqual(lines[0], "<ol><li data-md>a")
        self.assertEqual(lines[1], "    <ol><li data-md>b</ol>")
        self.assertEqual(lines[2], "<li data-md>c</ol>")
        self.assertEqual(lines[3], "</div>")

    def test_markdown_block_off(self):
        src = "<pre class=metadata>\nMarkup Shorthands: markdown-block off\n</pre>\n1. a"
        self.assertTrue(formats.normalize_bikeshed(src).endswith("\n1. a"))


class AlgorithmsBikeshedTest(unittest.TestCase):
    def test_markdown_lifecycle(self):
        src = """\
            <div algorithm>
            To <dfn>foo</dfn> given |input|:

            1. Let |a| be 1.
            1. If |input| is true:
                1. Let |b| be 2.
            1. Return |b|.
            1. Set |c| to 3.
            1. Let |a| be 4.
            </div>"""
        self.assertEqual(algo_rules(src, "bikeshed"), [
            ("ALGO-DUPLICATE-LET", 9),
            ("ALGO-UNBOUND-VAR-OUTER-SCOPE", 7),
            ("ALGO-UNDECLARED-SET", 8),
        ])

    def test_html_lists_without_end_tags(self):
        src = """\
            <div algorithm>
            <p>To <dfn>foo</dfn> given <var>input</var>:

            <ol>
             <li><p>If <var>input</var> is true, then:
              <ol>
               <li><p>Let <var>b</var> be 2.
              </ol>

             <li><p><a for=list>For each</a> <var>item</var> in <var>b</var>:
             <li><p>Return <var>b</var>
            </ol>
            </div>"""
        self.assertEqual(algo_rules(src, "bikeshed"), [
            ("ALGO-LIST-OF", 10),
            ("ALGO-STEP-PUNCTUATION", 11),
            ("ALGO-UNBOUND-VAR-OUTER-SCOPE", 10),
        ])

    def test_step_punctuation_exceptions(self):
        src = """\
            <div algorithm>
            <ol>
             <li><p>Return <var>x</var>. [[!INFRA]]
             <li><p>Read it. (Do nothing.)
            </ol>
            <ol>
             <li>A digit
            </ol>
            </div>"""
        self.assertEqual(algo_rules(src, "bikeshed"), [])

    def test_wattsi_only_rules_skipped(self):
        src = """\
            <div algorithm>
            <ol>
             <li><p>Assert: <var>x</var> is 1.
             <li><p>Otherwise, continue.
             <li><p>Let <var>unused</var> be 1.
            </ol>
            </div>"""
        self.assertEqual(algo_rules(src, "bikeshed"), [])
        self.assertIn("ALGO-ASSERT-SPAN", [r for r, _ in algo_rules(src, "wattsi")])


class AlgorithmsWattsiTest(unittest.TestCase):
    def test_switch_cases_without_ol(self):
        # Variables in a switch's cases aren't parameters, even before the first <ol>.
        src = """\
            <div algorithm>
            <p>To <dfn>foo</dfn> given <var>input</var>:</p>
            <dl class="switch">
             <dt>A</dt>
             <dd>
              <p>Let <var>target</var> be 1.</p>
              <p>Return <var>target</var>.</p>
             </dd>
             <dt>B</dt>
             <dd>
              <p>Let <var>input</var> be 2.</p>
              <ol>
               <li><p>Return <var>input</var>.</p></li>
              </ol>
             </dd>
            </dl>
            </div>"""
        self.assertEqual(algo_rules(src, "wattsi"), [("ALGO-DUPLICATE-LET", 11)])

    def test_rules(self):
        src = """\
            <div algorithm>
            <p>To <dfn>foo</dfn>:</p>
            <ol>
             <li><p>Let <var>x</var> be 1</p></li>
             <li><p>Return <var>x</var>.</p></li>
            </ol>
            </div>"""
        self.assertEqual(algo_rules(src, "wattsi"), [("ALGO-STEP-PUNCTUATION", 4)])


class WebIDLTest(unittest.TestCase):
    def test_bikeshed(self):
        src = """\
            <pre class=idl>
            typedef (sequence<ByteString> or record<ByteString, ByteString>) HeadersInit;
            dictionary FooOptions {
              boolean bar = false;
            };
            interface Foo {
              constructor(optional HeadersInit init);
              undefined go(optional FooOptions options);
            };
            </pre>"""
        self.assertEqual(idl_rules(src, "bikeshed"), ["IDL-OPTIONAL-DICT-DEFAULT"])

    def test_wattsi_code_xref(self):
        src = """\
            <pre><code class="idl">interface <dfn interface>Foo</dfn> {
              undefined go(<code>Node</code> node);
            };</code></pre>"""
        self.assertEqual(idl_rules(src, "wattsi"), ["IDL-XREF-SPAN"])


class WPTCoverageTest(unittest.TestCase):
    def test_exceptions(self):
        wattsi = 'throw an <span>"<code>InvalidStateError</code>"</span> <code>DOMException</code>'
        bikeshed = '[=throw=] a "{{SyntaxError}}"\n{{DOMException}}'
        self.assertEqual(check_wpt_coverage.WPTCoverageAnalyzer("wattsi")
                         .extract_thrown_exceptions(wattsi), {"InvalidStateError"})
        self.assertEqual(check_wpt_coverage.WPTCoverageAnalyzer("bikeshed")
                         .extract_thrown_exceptions(bikeshed), {"SyntaxError"})

    def test_new_members(self):
        diff = textwrap.dedent("""\
            @@ -1,2 +1,3 @@
             <p>The <dfn method for=Foo><code>old()</code></dfn> method steps are:
            +<p>The <dfn method for=Foo><code>fresh(|x|)</code></dfn> method steps are:
            +<dfn export id=concept-attribute-map for=Foo>attribute map</dfn>
            """)
        analyzer = check_wpt_coverage.WPTCoverageAnalyzer("bikeshed")
        self.assertEqual(analyzer.extract_new_members(diff), {"fresh"})
        issues = analyzer.audit_coverage(diff, [])
        self.assertEqual([i.category for i in issues], ["WPT-MISSING-SINK-COVERAGE"])


if __name__ == "__main__":
    unittest.main()
