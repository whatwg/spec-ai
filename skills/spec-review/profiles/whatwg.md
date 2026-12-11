# WHATWG standards

Applies to every `whatwg/*` standard; `whatwg/<repo>.md` adds per-repo facts.

- **Conventions**: whatwg/meta's [CONTRIBUTING.md](https://github.com/whatwg/meta/blob/main/CONTRIBUTING.md)
  (repos' own `CONTRIBUTING.md` usually just points there), the
  [WHATWG style guide](https://whatwg.org/style-guide), and [Infra](https://infra.spec.whatwg.org/)
  for algorithms and data structures. American English, Oxford commas.
- **Format**: Bikeshed, one `.bs` file per repo (HTML: Wattsi until it moves). Source lines wrap
  at 100 columns; most specs use `Indent: 1`, omit optional end tags (`</p>`, `</li>`), and mix
  `<var>` and `|var|`; follow the surrounding text.
- **Build**: `make` (remote build service), `make local` (local Bikeshed), `make deploy` (full
  checks); HTML uses whatwg/html-build.
- **Commits**: whatwg/meta's [COMMITTING.md](https://github.com/whatwg/meta/blob/main/COMMITTING.md):
  `Editorial: ` only for formatting, typos, or refactoring that doesn't change how the standard is
  understood (bug fixes and clarifications aren't editorial, even in non-normative text);
  `Meta: ` for tooling and contributor docs.
- **Tests**: normative changes come with a web-platform-tests PR, or a stated reason why testing
  isn't practical.
- **Other specs**: if a change alters exported definitions or algorithms, check who uses them
  (Webdex) and notify them.
