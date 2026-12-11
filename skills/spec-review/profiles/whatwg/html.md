# whatwg/html

- **Format**: `source` is Wattsi ([`formats/wattsi.md`](../../formats/wattsi.md)) until HTML moves to
  Bikeshed (whatwg/html-build's experimental `--bikeshed` mode converts it); run
  `scripts/formats.py detect` on the checkout's spec file rather than assuming.
- **Conventions**: [CONTRIBUTING.md](https://github.com/whatwg/html/blob/main/.github/CONTRIBUTING.md)
  (source formatting, element hierarchy, algorithm markup, `<var>` and `var-scope`), then
  [`html-style-guide.md`](html-style-guide.md) (editorial phase only), with rule IDs and
  Modern / Accepted / Legacy / Obsolete rankings. HTML closes all end tags and wraps `<li>` text
  in `<p>`, unlike most other WHATWG specs. [`html.legacy.json`](html.legacy.json) holds the
  Legacy forms `find_modernization.py` looks for; change it with the style guide's rankings.
- **Wrapping**: after editing, run [`specfmt`](https://github.com/domfarolino/specfmt) in the
  checkout (`-f` for uncommitted changes; on someone else's branch, `--base-branch <the head you
  built on>`): it reflows only changed lines.
- **Build**: whatwg/html-build next to the checkout (`lint.sh`, `build.sh`); it needs `.git` to be
  a directory, so use `git clone --shared` rather than `git worktree` for a second checkout.
- **Developer's Edition**: implementer-only text is marked to be left out of it (`DEV-W-NODEV`);
  author-facing summaries of IDL members are `<dl class="domintro">` (`ELEM-DOMINTRO`).
- **Tests**: wpt's `html/` directory; conformance-checker tests go to `validator/validator`.
