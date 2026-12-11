# Bikeshed

Most specs: WHATWG standards other than HTML (one `.bs` file per repo, e.g. `dom.bs`,
`index.bs`), CSSWG drafts (`<spec>/Overview.bs`), most W3C and WICG specs, and HTML once it moves
over. Docs: https://speced.github.io/bikeshed/ (`docs/index.bs` in a speced/bikeshed checkout).

## Reading

- The `<pre class=metadata>` block at the top sets what the source means. `Markup Shorthands`
  turns syntax on or off (on by default: `[=dfn=]`, `{{IDL}}`, `<{element}>`, `'css'`, `|var|`,
  `[[biblio]]`, block Markdown; off: inline Markdown). With `markdown-block off` (e.g. HTML), blank
  lines don't make paragraphs. `Indent` sets the indent unit Markdown parsing uses.
- Autolinks: `[=term=]` (dfn), `[$op$]` (abstract-op), `{{Interface/member}}` (IDL),
  `<{element/attr}>` (markup), `'prop'`, `''value''`, `<<type>>` (CSS), `[:header:]` (HTTP),
  `[[!SPEC]]` / `[[SPEC]]` (normative / informative reference), `[[#id]]` (section). Inside:
  `for/term!!type|visible text`; `[=/term=]` means the term with no `for`. The inside is literal
  text. An `<a>` without `href` is a manual autolink (`lt`, `for`, `spec`, `data-link-type`
  attributes); `<l>` wraps a shorthand to add attributes. Bikeshed conjugates linking text
  ("snapping" links "snap").
- `link-for` on a container sets the default `for`; `<pre class=link-defaults>` picks among specs
  for ambiguous terms; `<pre class=anchors>` defines external anchors by hand.
- `<dfn>`: the type is an attribute (`interface`, `method`, `attribute`, `dict-member`,
  `element-attr`, `event`, `abstract-op`, ...; default `dfn`), and `for` namespaces it. Other
  specs can link to every type except `dfn` (and `cddl`) by default; `export` and `noexport`
  change that. `lt` sets the linking text; `local-lt` adds text that only links within the spec.
- Variables: `|name|` is `<var>name</var>`. `<div algorithm>` (or a heading with `algorithm`)
  scopes variables to the algorithm.
- IDL: `<pre class=idl>` or `<xmp class=idl>`, plain IDL text that Bikeshed parses and links.
- `Note: `, `Note, `, `Issue: `, `Advisement: `, `Assertion: ` paragraphs (via the Markdown
  processor) or `class=note` etc.; `class=example` containers.
- `include-if` / `exclude-if` are build-time conditionals. Many specs omit optional end tags
  (`</p>`, `</li>`, `</dd>`); check the spec before asking for them.

## Building and checking

- Build: `bikeshed spec <file.bs>` (local install), or the repo's `make` (WHATWG: `make` uses the
  remote build service, `make local` a local Bikeshed). `--die-on=warning` fails on warnings;
  `--line-numbers` maps messages to source lines.
- Link errors and warnings Bikeshed prints are findings when the change introduced them: compare
  with the base's output. Bikeshed warns about variables used once in an algorithm, so
  `ALGO-UNUSED-VAR` isn't run here; keep a used-once `<var ignore>` as Bikeshed needs (the
  `|var|` form can't take `ignore`).
- Analyzers, run in a checkout at the change. They detect the format, read Markdown lists, and
  skip rules that only fit Wattsi markup; `--help` lists the rules. The variable rules follow
  Infra: ignore them for specs that don't use it.
  - `scripts/check_algorithms.py <file.bs>` and `scripts/check_webidl.py <file.bs>`, with
    `--base <the change's base>`: they print only new findings (one on an edited line can show
    up again). They only read `<div algorithm>` and IDL blocks.
  - `scripts/check_wpt_coverage.py --spec-file <diff> --wpt-dir <wpt tests>`, with the change's
    diff (`git diff <base> <head> -- <file.bs>`) and the tests it should have.
- A single file too long to read whole can be split at `<h2` with `scripts/split_html.py`
  ([`wattsi.md`](wattsi.md) §Splitting).
