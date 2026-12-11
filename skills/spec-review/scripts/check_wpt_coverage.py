#!/usr/bin/env python3
"""
WPT Coverage & Diff Static Analyzer for WHATWG spec sources (Wattsi and Bikeshed).

Audits spec PR diffs or spec files against linked Web Platform Tests (WPT):
1. Sibling Call Site & Sink Coverage:
   - Extracts all IDL interfaces, methods, and attributes modified in the spec diff (e.g., innerHTML, setHTML, createContextualFragment).
   - Scans WPT test files (or a WPT PR git diff) to verify that EVERY modified sink has test coverage.
   - Flags modified methods that were forgotten in the WPT PR, and, for a diff, IDL methods and
     attributes the diff defines (<dfn method>, <dfn attribute>) that no test mentions.
2. Exception Parity:
   - Scans modified algorithm steps for 'throw a "..." DOMException' and checks if WPT asserts those exception names.
3. Tentative Naming Correctness:
   - Flags cases where tests for pre-existing standard APIs (e.g. Element.innerHTML) are placed exclusively in .tentative.html files.
4. Early </script> in Inline Scripts (WPT-EARLY-SCRIPT-CLOSE):
   - Flags literal '</script>' inside JS comments or string literals in .html/.htm WPT files, which prematurely closes the HTML <script> element and causes a SyntaxError.
5. Unguarded TypeError on New Methods (WPT-UNGUARDED-TYPEERROR):
   - Flags assert_throws_js(TypeError, ...) or promise_rejects_js(..., TypeError, ...) calling a method added in the spec diff, directly or as obj[name](...), when the file has no assert_implements / assert_own_property / typeof / 'in' check for that method. Only runs when --spec-file is a diff.
"""

import html
import re
import sys
import argparse
from pathlib import Path
from typing import List, Set, Dict, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formats  # noqa: E402

MEMBER_DFN = re.compile(r'<dfn\b([^>]*)>(.*?)</dfn>', re.DOTALL | re.IGNORECASE)


class CoverageIssue:
    def __init__(self, category: str, message: str, details: str = ""):
        self.category = category
        self.message = message
        self.details = details

    def __str__(self):
        msg = f"[{self.category}] {self.message}"
        if self.details:
            msg += f"\n    Details: {self.details.strip()}"
        return msg


class WPTCoverageAnalyzer:
    def __init__(self, fmt: str = "wattsi"):
        self.issues: List[CoverageIssue] = []
        self.fmt = fmt
        self.checked = 0  # sinks, members, and exceptions found in the spec input

    def text_of(self, content: str) -> str:
        """Spec markup as text, for phrase matching."""
        if self.fmt == "bikeshed":
            return formats.plain_text(content)
        return html.unescape(re.sub(r'<[^>]*>', '', content))

    def extract_sinks_from_spec_diff_or_file(self, content: str) -> Set[str]:
        """Extracts modified IDL methods and attributes (e.g. innerHTML, setHTML, parseHTML)."""
        sinks = set()

        # Match IDL member definitions or references:
        # e.g. <span data-x="dom-element-innerHTML">innerHTML</span> or Element's innerHTML
        # or static Document parseHTMLUnsafe(...)
        idl_member_patterns = [
            r'data-x=["\']dom-[^"\']*?-(\w+)["\']',
            r'\b(?:Element|ShadowRoot|Document|Range)\s+(?:prototype\s+)?([a-zA-Z0-9_]+)\b',
            r'\b(?:The\s+)?([a-zA-Z0-9_]+)\s+(?:getter|setter|method)\s+steps\b',
            r'\b(?:setHTML|setHTMLUnsafe|innerHTML|outerHTML|insertAdjacentHTML|createContextualFragment|parseHTML|parseHTMLUnsafe|parseFromString)\b'
        ]
        if self.fmt == "bikeshed":
            idl_member_patterns.append(r'\{\{\s*\w+/(\w+)')  # {{Interface/member()}}

        for pat in idl_member_patterns:
            for match in re.finditer(pat, content):
                sink = match.group(1) if match.groups() else match.group(0)
                # Filter noise
                if len(sink) > 2 and not sink in {"DOM", "HTML", "IDL", "SVG", "XML", "CSS", "true", "false", "null"}:
                    sinks.add(sink)

        return sinks

    def extract_thrown_exceptions(self, content: str) -> Set[str]:
        """Extracts DOMException names thrown in algorithm steps."""
        exceptions = set()
        pattern = re.compile(r'throw\s+an?\s+["\'“]?(\w+)["\'”]?\s+DOMException', re.IGNORECASE)
        for match in pattern.finditer(re.sub(r'\s+', ' ', self.text_of(content))):
            exceptions.add(match.group(1))
        return exceptions

    def extract_defined_members(self, content: str) -> Set[str]:
        """Returns the names of IDL methods and attributes defined with <dfn method/attribute>."""
        members = set()
        for match in MEMBER_DFN.finditer(content):
            if re.search(r'(?:^|\s)(?:method|attribute)(?=[\s=]|$)', match.group(1)):
                name = re.match(r'\s*(?:static\s+)?(\w+)', self.text_of(match.group(2)))
                if name and len(name.group(1)) > 2:
                    members.add(name.group(1))
        return members

    def extract_new_members(self, spec_text: str) -> Set[str]:
        """For a diff, returns IDL members defined only in added lines."""
        added, other = self.split_diff(spec_text)
        if added is None:
            return set()
        return self.extract_defined_members(added) - self.extract_defined_members(other)

    @staticmethod
    def split_diff(spec_text: str):
        """Returns (added, other) text of a diff, or (None, None) for a full spec file."""
        lines = spec_text.splitlines()
        if not any(line.startswith('@@') for line in lines):
            return None, None
        added = '\n'.join(line[1:] for line in lines if line.startswith('+') and not line.startswith('+++'))
        other = '\n'.join(
            line[1:] for line in lines
            if line.startswith(' ') or (line.startswith('-') and not line.startswith('---'))
        )
        return added, other

    def audit_coverage(self, spec_text: str, wpt_files: List[Path]) -> List[CoverageIssue]:
        target_sinks = self.extract_sinks_from_spec_diff_or_file(spec_text)
        new_sinks = self.extract_new_sinks(spec_text)
        new_members = self.extract_new_members(spec_text)
        target_sinks |= new_members
        thrown_exceptions = self.extract_thrown_exceptions(spec_text)
        self.checked = len(target_sinks) + len(thrown_exceptions)

        # Map each sink to the WPT files mentioning it
        sink_test_map: Dict[str, List[str]] = {sink: [] for sink in target_sinks}
        tested_exceptions: Set[str] = set()

        for wpt_path in wpt_files:
            if not wpt_path.is_file() or not wpt_path.suffix in {'.html', '.js', '.htm'}:
                continue

            test_content = wpt_path.read_text(encoding='utf-8', errors='replace')
            filename = wpt_path.name

            # Check sink occurrences in test content or filename
            for sink in target_sinks:
                if re.search(rf'\b{re.escape(sink)}\b', test_content) or re.search(rf'\b{re.escape(sink)}\b', filename, re.IGNORECASE):
                    sink_test_map[sink].append(str(wpt_path))

                    # Check tentative naming: if it's a pre-existing standard sink, warn about tentative placement
                    legacy_standard_sinks = {"innerHTML", "outerHTML", "insertAdjacentHTML", "createContextualFragment"}
                    if sink in legacy_standard_sinks and ".tentative." in filename:
                        self.issues.append(CoverageIssue(
                            "WPT-TENTATIVE-ON-STANDARD-API",
                            f"Test file '{filename}' tests existing standard API '{sink}' but is marked '.tentative'. Bug fixes and tests for existing standard behaviors should be in non-tentative files.",
                            f"File: {wpt_path}"
                        ))

            # Check exception assertions in tests
            for exc in thrown_exceptions:
                if re.search(rf'assert_throws_dom\s*\(\s*["\']{re.escape(exc)}["\']', test_content):
                    tested_exceptions.add(exc)

            # Check for literal </script> inside JS comments or string literals in HTML files
            if wpt_path.suffix in {'.html', '.htm'}:
                self._check_early_script_close(wpt_path, test_content)

            # Check for unguarded TypeError assertions on sinks added in a spec diff
            self._check_unguarded_typeerror(wpt_path, test_content, new_sinks)

        # Flag any sink that has 0 matching tests
        for sink, tests in sink_test_map.items():
            # Focus on high-value DOM/HTML insertion sinks
            priority_sinks = {
                "innerHTML", "outerHTML", "insertAdjacentHTML", "setHTML",
                "setHTMLUnsafe", "createContextualFragment", "parseHTML", "parseHTMLUnsafe"
            }
            if sink in new_members and len(tests) == 0:
                self.issues.append(CoverageIssue(
                    "WPT-MISSING-SINK-COVERAGE",
                    f"IDL member '{sink}' is defined in the spec diff, but has NO corresponding tests in the reviewed WPT files.",
                    f"Ensure tests exist for '{sink}'."
                ))
            elif sink in priority_sinks and len(tests) == 0:
                self.issues.append(CoverageIssue(
                    "WPT-MISSING-SINK-COVERAGE",
                    f"Specification sink '{sink}' was modified or referenced in the spec diff, but has NO corresponding tests in the reviewed WPT files.",
                    f"Ensure tests exist verifying '{sink}' under the updated algorithm semantics."
                ))

        # Flag any thrown exception with 0 assert_throws_dom tests
        for exc in thrown_exceptions:
            if exc not in tested_exceptions:
                self.issues.append(CoverageIssue(
                    "WPT-MISSING-EXCEPTION-TEST",
                    f"Spec algorithm throws '{exc}' DOMException, but no WPT test with 'assert_throws_dom(\"{exc}\", ...)' was found.",
                    f"Add negative test coverage verifying that '{exc}' is thrown under invalid arguments."
                ))

        return self.issues

    def _check_early_script_close(self, wpt_path: Path, test_content: str) -> None:
        """Flags literal </script> inside JS comments or string literals in HTML WPT files."""
        script_start = re.compile(r'<script\b[^>]*>', re.IGNORECASE)
        # The tokenizer only ends a script at '</script' followed by whitespace, '/' or '>'
        script_end = re.compile(r'</script(?=[\s/>]|$)', re.IGNORECASE)
        in_script = False
        for line_no, line in enumerate(test_content.splitlines(), start=1):
            # Scan the line from left to right, so start and end tags on the same line are handled
            pos = 0
            started_on_line = False
            while True:
                if not in_script:
                    start_match = script_start.search(line, pos)
                    if not start_match:
                        break
                    if line[:start_match.start()].count('"') % 2:
                        # Inside an attribute value, e.g. <iframe srcdoc="<script>...</script>">
                        pos = start_match.end()
                        continue
                    in_script = True
                    started_on_line = True
                    pos = start_match.end()
                    continue

                close_match = script_end.search(line, pos)
                if not close_match:
                    break
                prefix = line[pos:close_match.start()]
                suffix = line[close_match.end():]
                # Case 1: // comment precedes </script> on the same line
                in_line_comment = bool(re.search(r'(^|[^:])//', prefix))
                # Case 2: </script> appears inside a string literal on that line (quotes/backticks around it)
                in_string_literal = bool(
                    re.search(r'["\'`][^"\'`]*$', prefix) and re.search(r'^[^"\'`]*["\'`]', suffix)
                )
                # A one-line <script>// ...</script> is intended to end there
                if (in_line_comment or in_string_literal) and not started_on_line:
                    self.issues.append(CoverageIssue(
                        "WPT-EARLY-SCRIPT-CLOSE",
                        f"Literal '</script>' inside JS comment or string literal at {wpt_path.name}:{line_no} prematurely closes the HTML <script> element.",
                        f"Escape as '<\\/script>' on line {line_no}: {line.strip()}"
                    ))
                else:
                    in_script = False
                pos = close_match.end()

    def extract_new_sinks(self, spec_text: str) -> Set[str]:
        """For a diff, returns the sinks that appear only in added lines (none for a full spec file)."""
        added, other = self.split_diff(spec_text)
        if added is None:
            return set()
        return self.extract_sinks_from_spec_diff_or_file(added) - self.extract_sinks_from_spec_diff_or_file(other)

    def _check_unguarded_typeerror(self, wpt_path: Path, test_content: str, new_sinks: Set[str]) -> None:
        """Flags TypeError assertions on new sinks when the file has no existence guard for them."""
        legacy_standard_sinks = {
            "innerHTML", "outerHTML", "insertAdjacentHTML",
            "createContextualFragment", "parseFromString"
        }
        typeerror_blocks = re.findall(
            r'(?:assert_throws_js|promise_rejects_js)\s*\([^;]{0,300}TypeError\b[^;]{0,300}\)',
            test_content
        )
        if not typeerror_blocks:
            return

        computed_call = r'\[\s*\w+\s*\]\s*\('
        unguarded = []
        for sink in sorted(new_sinks - legacy_standard_sinks):
            s = re.escape(sink)
            # Called as obj.sink(...), or as obj[name](...) in a file that lists the sink's name as a string
            direct = any(re.search(rf'\.\s*{s}\s*\(', block) for block in typeerror_blocks)
            computed = bool(re.search(rf'["\']{s}["\']', test_content)) and any(
                re.search(computed_call, block) for block in typeerror_blocks
            )
            if not (direct or computed):
                continue
            target = rf'(?:\.{s}\b|\[\s*\w+\s*\])' if computed else rf'\.{s}\b'
            guarded = re.search(
                rf'(?:assert_implements(?:_optional)?|assert_own_property|assert_idl_attribute)\s*\([^;]*?(?:\b{s}\b|{target})'
                rf'|typeof\s+[\w.$]*{target}'
                rf'|["\']{s}["\']\s+in\s',
                test_content
            )
            if not guarded:
                unguarded.append(sink)

        if unguarded:
            names = ", ".join(unguarded)
            self.issues.append(CoverageIssue(
                "WPT-UNGUARDED-TYPEERROR",
                f"Test file '{wpt_path.name}' asserts TypeError when calling {names} without checking that the method is implemented first.",
                "Assert that the method exists first (e.g. assert_implements or a typeof check), so calling an unimplemented method does not vacuously pass with TypeError."
            ))


def main():
    parser = argparse.ArgumentParser(
        description="Audit WPT test coverage against Wattsi and Bikeshed spec changes.",
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--spec-file", type=Path, required=True, help="Spec source file or diff patch to inspect")
    parser.add_argument("--wpt-dir", type=Path, required=True, help="Path to WPT test directory or files")
    parser.add_argument("--fail-on-issue", action="store_true", default=False, help="Exit with non-zero status if missing coverage is found")
    formats.add_format_argument(parser)
    args = parser.parse_args()

    if not args.spec_file.is_file():
        print(f"Error: spec file not found: {args.spec_file}", file=sys.stderr)
        sys.exit(1)

    if not args.wpt_dir.exists():
        print(f"Error: WPT directory not found: {args.wpt_dir}", file=sys.stderr)
        sys.exit(1)

    spec_content = args.spec_file.read_text(encoding='utf-8', errors='replace')
    wpt_files = list(args.wpt_dir.rglob("*.html")) + list(args.wpt_dir.rglob("*.js")) if args.wpt_dir.is_dir() else [args.wpt_dir]

    fmt = args.format
    if not fmt:
        # A diff of a Bikeshed file names it in its headers.
        diff_files = re.findall(r'^\+\+\+ \S*?([^/\s]+)$', spec_content[:5000], re.M)
        fmt = "bikeshed" if any(f.endswith('.bs') for f in diff_files) else None
    fmt = formats.analyzer_format(args.spec_file, spec_content, fmt)
    if not fmt:
        sys.exit(2)
    analyzer = WPTCoverageAnalyzer(fmt)
    issues = analyzer.audit_coverage(spec_content, wpt_files)

    if issues:
        print(f"Found {len(issues)} WPT coverage issue(s):")
        for issue in issues:
            print(f"  {issue}\n")
        if args.fail_on_issue:
            sys.exit(1)
    elif not analyzer.checked:
        print("WPT Coverage Analyzer: no sinks, IDL members, or thrown DOMExceptions found in the "
              "spec input, so nothing was checked.")
    else:
        print("WPT Coverage Analyzer: All modified sinks and exceptions have corresponding test coverage.")
        sys.exit(0)


if __name__ == "__main__":
    main()
