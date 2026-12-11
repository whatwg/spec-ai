# Wattsi

Used only by whatwg/html's `source` (until HTML moves to Bikeshed): HTML-like markup compiled by
[Wattsi](https://github.com/whatwg/wattsi) ([syntax](https://github.com/whatwg/wattsi/blob/main/Syntax.md)).
It isn't plain HTML; see `profiles/whatwg/html.md` for the repo.

## Reading

- `<span>term</span>` and `<i>term</i>` link to the `<dfn>` whose text matches (case-insensitive);
  `data-x="key"` links by key when the visible text differs. `<code>` links IDL, elements,
  attributes, and events the same way. `data-x-href` links outside the spec.
- `<dfn>` keys come from `data-x` or the text; typed attributes (`interface`, `attribute`,
  `element-attr`, ...) with `for`; `export` for other specs.
- `<var>` variables, scoped by `<div algorithm>` or `<div var-scope>`; `<var ignore>` for one use.
- IDL: `<pre><code class="idl">`, with links as `<span>`.
- `w-nodev` / `w-dev`: left out of / only in the Developer's Edition. `subdfn` marks a term whose
  main `<dfn>` is left out there.

## Splitting

`source` is over 160,000 lines. Before reading or editing it, split it at each `<h2` into
`split_source/` (`00_start.html`, then `<NN>_<id>.html`):

1. `python3 <skill-dir>/scripts/split_html.py split <path/to/source>`: adds `/split_source/` to
   `.git/info/exclude`. Split at the start of each task, after any checkout, and before starting
   read-only agents (they can't run it). It refuses to overwrite edits not yet concatenated
   unless given `--force`.
2. Read, search, and edit the section files.
3. `python3 <skill-dir>/scripts/split_html.py concat <path/to/source>` before building, diffing,
   or committing.

## Building and checking

- Lint and build with whatwg/html-build next to the checkout: `../html-build/lint.sh source`,
  `../html-build/build.sh` (`--docker` without a local Wattsi, `--fast` for iteration).
- Analyzers, run in a checkout at the change (`--help` lists the rules; some findings are false
  positives):
  - `scripts/check_algorithms.py source` and `scripts/check_webidl.py source` (concatenated,
    committed or not), with `--base <the change's base>`: they print only findings not at the
    merge base, since the merged text has hundreds. Don't filter full output by hand; for
    pre-existing findings in algorithms the change touches, run without `--base` on the split
    section file that holds them.
  - `scripts/check_wpt_coverage.py --spec-file <diff> --wpt-dir <wpt tests>`, with the change's
    diff (`git diff <base> <head> -- source`) and the tests it should have.
