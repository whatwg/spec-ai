# ReSpec

Many W3C specs: an `index.html` with a `respecConfig` script, rendered in the browser by
[ReSpec](https://respec.org/docs/).

## Reading

- `respecConfig` sets metadata (editors, `specStatus`, `xref` for cross-spec links).
- Links: `[=term=]` (concept), `{{Interface/member}}` (IDL), `[[SPEC]]` / `[[!SPEC]]`
  (informative / normative reference), and `<a>` with `data-cite` for other specs; terms come
  from `<dfn>` (`data-dfn-for`, `data-export`).
- Variables: `|name|`; algorithms are `<ol class="algorithm">` or similar.
- IDL: `<pre class="idl">`, plain IDL.
- Notes: `class="note"`, `class="example"`, `class="issue"`.

## Building and checking

Open the file in a browser, or `npx respec --src index.html --out out.html`; ReSpec reports link
and IDL errors in its pill menu or on the command line. No analyzers here run on ReSpec.
