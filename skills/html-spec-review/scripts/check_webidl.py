#!/usr/bin/env python3
"""
Web IDL Static Analyzer for WHATWG HTML Specification.

Checks Web IDL blocks (<pre><code class="idl">) in HTML spec sources or diffs:
1. Rule 1: Cross-references inside Web IDL blocks must use <span>, NEVER <code>.
2. Rule 2: Optional dictionary arguments without required members must have default '= {}'.
3. Additional: Prohibits <var> tags inside IDL blocks, and flags multiple member declarations on a single line.
"""

import html
import re
import sys
import argparse
from pathlib import Path
from typing import List, Tuple, Dict, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base_compare  # noqa: E402


class IDLIssue:
    def __init__(self, filename: str, line_no: int, rule: str, message: str, snippet: str = ""):
        self.filename = filename
        self.line_no = line_no
        self.rule = rule
        self.message = message
        self.snippet = snippet

    def __str__(self):
        msg = f"{self.filename}:{self.line_no}: [{self.rule}] {self.message}"
        if self.snippet:
            msg += f"\n    Snippet: {self.snippet.strip()}"
        return msg


class WebIDLAnalyzer:
    def __init__(self):
        self.issues: List[IDLIssue] = []
        # Track known dictionaries and whether they have required members
        self.known_dictionaries: Dict[str, bool] = {}  # name -> has_required_members

    def extract_idl_blocks(self, content: str) -> List[Tuple[int, str]]:
        """Finds all <pre class="idl">...</pre> and <pre><code class="idl">...</code></pre> blocks with starting line numbers."""
        blocks = []
        pattern = re.compile(
            r'<pre(?:\s+class=["\']idl["\']>|\s*><code\s+class=["\']idl["\']>)(.*?)(?:</code>)?</pre>',
            re.DOTALL | re.IGNORECASE
        )
        for match in pattern.finditer(content):
            start_pos = match.start(1)
            line_no = content[:start_pos].count('\n') + 1
            blocks.append((line_no, match.group(1)))
        return blocks

    def analyze_dictionaries(self, idl_text: str):
        """Pre-scans IDL text to register dictionary names and required members."""
        dict_pattern = re.compile(
            r'dictionary\s+(\w+)(?:\s*:\s*\w+)?\s*\{([^}]*)\};',
            re.DOTALL
        )
        for match in dict_pattern.finditer(idl_text):
            dict_name = match.group(1)
            body = match.group(2)
            has_required = bool(re.search(r'\brequired\b', body))
            self.known_dictionaries[dict_name] = has_required

    def check_block(self, filename: str, block_start_line: int, block_text: str):
        # Blank out comments (keeping line numbers), since they can hold commented-out IDL
        block_text = re.sub(r'<!--.*?-->', lambda m: '\n' * m.group(0).count('\n'), block_text, flags=re.DOTALL)
        lines = block_text.split('\n')

        for idx, line in enumerate(lines):
            line_no = block_start_line + idx

            # Rule 1: No <code> in IDL cross-references (must use <span>)
            code_match = re.search(r'<code(?:\s+[^>]*)?>(.*?)</code>', line)
            if code_match:
                self.issues.append(IDLIssue(
                    filename, line_no, "IDL-XREF-SPAN",
                    "Cross-reference inside a Web IDL block uses <code> instead of <span>. In Web IDL blocks, always use <span>.",
                    line
                ))

            # Rule: No <var> in IDL blocks
            var_match = re.search(r'<var(?:\s+[^>]*)?>(.*?)</var>', line)
            if var_match:
                self.issues.append(IDLIssue(
                    filename, line_no, "IDL-NO-VAR",
                    "Parameter or type name in a Web IDL block is wrapped in <var>. Do not use <var> inside Web IDL.",
                    line
                ))

            # Rule 2: Optional dictionary arguments must have '= {}'
            # Matches patterns like: optional (<span>FooOptions</span> or ...) options
            # or optional FooOptions options;
            opt_dict_pattern = re.compile(
                r'optional\s+(?:\([^)]+\)|(?:<span>)?(\w+)(?:</span>)?)\s+(\w+)\s*([,;)])'
            )
            for m in opt_dict_pattern.finditer(line):
                full_param = m.group(0)
                raw_type = m.group(1)
                param_name = m.group(2)
                trailing_char = m.group(3)

                # Check if '= ...' is missing
                if '=' not in full_param:
                    # Check if the type is a known dictionary without required members,
                    # or follows the Options / Init / Config naming convention
                    type_str = line[m.start():m.end()]
                    is_candidate_dict = False

                    if raw_type and raw_type in self.known_dictionaries:
                        if not self.known_dictionaries[raw_type]:
                            is_candidate_dict = True
                    elif re.search(r'(?:Options|Init|Config)\b', type_str):
                        # Heuristic for dictionary names
                        is_candidate_dict = True

                    if is_candidate_dict:
                        self.issues.append(IDLIssue(
                            filename, line_no, "IDL-OPTIONAL-DICT-DEFAULT",
                            f"Optional dictionary argument '{param_name}' lacks default '= {{}}'. Optional dictionaries without required members must specify '= {{}}'.",
                            line
                        ))

            # Additional check: multiple member declarations on a single line (semicolons in middle)
            # Exclude lines that are comments or attribute/dictionary headers
            # Strip markup first: entities like '&lt;' and '&gt;' contain ';'
            clean_line = html.unescape(re.sub(r'<[^>]+>', '', line))
            clean_line = re.sub(r'//.*$', '', clean_line).strip()
            if clean_line.count(';') > 1 and not clean_line.startswith('for'):
                self.issues.append(IDLIssue(
                    filename, line_no, "IDL-SINGLE-MEMBER-PER-LINE",
                    "Multiple declarations on a single line in Web IDL block. Every member must be on its own line.",
                    line
                ))

    def analyze_content(self, filename: str, content: str) -> List[IDLIssue]:
        blocks = self.extract_idl_blocks(content)

        # First pass: collect dictionaries
        for _, block_text in blocks:
            self.analyze_dictionaries(block_text)

        # Second pass: check IDL rules
        for line_no, block_text in blocks:
            self.check_block(filename, line_no, block_text)

        return self.issues


def main():
    parser = argparse.ArgumentParser(description="Lint Web IDL blocks in WHATWG HTML specifications.")
    parser.add_argument("files", nargs="+", type=Path, help="HTML source files to inspect")
    parser.add_argument("--base", metavar="REV",
                        help="Report only findings new since the merge base of REV and HEAD "
                             "(e.g. origin/main); the files must be tracked, such as `source`")
    parser.add_argument("--fail-on-issue", action="store_true", default=True, help="Exit with non-zero status if issues are found")
    args = parser.parse_args()

    # One analyzer per side across all files, so definitions in one file count for the others.
    head, base = WebIDLAnalyzer(), WebIDLAnalyzer()
    commit = None
    for f in args.files:
        if not f.is_file():
            continue
        head.analyze_content(str(f), f.read_text(encoding='utf-8', errors='replace'))
        if args.base:
            commit = commit or base_compare.resolve_base(args.base, f)
            base.analyze_content(str(f), base_compare.base_content(commit, f))
    issues, matched = head.issues, 0
    if args.base:
        issues, matched = base_compare.new_issues(head.issues, base.issues)

    since = f" new since {commit[:12]} ({matched} also at base)" if commit else ""
    if issues:
        print(f"Found {len(issues)} Web IDL issue(s){since}:")
        for issue in issues:
            print(f"  {issue}")
        if args.fail_on_issue:
            sys.exit(1)
    else:
        print(f"Web IDL Analyzer: All checks passed. No issues found{since}.")
        sys.exit(0)


if __name__ == "__main__":
    main()
