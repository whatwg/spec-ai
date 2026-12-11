# Editorial checks

Wording, markup, and style, without changing what the text requires. The spec's conventions
([`conventions.md`](conventions.md)) override everything here; the rules marked *Infra* apply to
specs that use Infra. A finding whose fix could change what an implementation does or what a test
checks is a design finding, not an editorial one.

## Variables (*Infra*)

- "Let *x* be ..." declares; "Set *x* to ..." reassigns (`VAR-LET-SET`). Flag "Set" without an
  earlier "Let", a second "Let" for the same name in one algorithm (also in exclusive branches;
  rename one), and a lowercase "let" that reassigns an outer variable or parameter. A fresh "Let"
  inside a separate closure (a callback, a queued task) is a new scope. "Let *x* be null" before
  branches that each set it is the required hoisting idiom, not a defect.
- Every declared variable is used later (`ALGO-UNUSED-VAR`); after renaming a parameter, no step
  still uses the old name. Mark intentionally unused ones as the format says (`<var ignore>`).
- After reassigning *x*, don't refer to "the original *x*"; keep it in its own variable first.

## Phrasing (*Infra*)

- Conjugate algorithm links inline and pass arguments with "given": "the result of
  [=getting the popcorn=] given *args*", not "the result of calling get the popcorn with".
- Assertions link Infra's "Assert"; `continue` and `break` link their definitions; the receiver is
  linked "this". The markup depends on the format and profile.
- Iterate with "For each *item* of *list*", never "in" (`ALGO-LIST-OF`).
- Inline consequence: "If *x* is true, then return." Block consequence: "If *x* is true:" and a
  nested list, without "then". Three or more long conditions: "If any (all) of the following are
  true:" (`FLOW-ANY-ALL`).
- Later branches: "Otherwise, if ..., then ..."; fallback: "Otherwise, ..." or "Otherwise:",
  without restating the negated condition. Inline choice: "*a* if *condition*; otherwise *b*".
- "Return" exits an algorithm; "abort these steps" exits substeps or parallel steps
  (`FLOW-RETURN`).
- Omit "the string" before string literals (`XREF-STRING-LITERAL`).
- Link a negative phrase to its own definition where one exists ("scripting is disabled"), not to
  the positive one. Capitalize states and modes as defined.

## Prose

- When removing an item from a list in prose, keep "and"/"or" before the new last item.
- Non-normative text that the change makes false gets updated: introductions, notes, warnings,
  examples, and author-facing summaries of a member (e.g. HTML's `domintro`), including the
  exceptions they say a member throws.

## Change scope

- Don't touch what the change isn't about: no drive-by rewrapping, reformatting, or refactoring
  of distant text. It hides the real change, conflicts with other PRs, and risks normative
  regressions.
- In text the change does touch, fix bugs, markup mistakes, and forms the profile calls Obsolete
  rather than perpetuating them. New algorithms and sections follow the Modern style; a single
  step added to a Legacy algorithm follows the surrounding style. Don't report Legacy forms in
  text the change didn't rewrite: modernizing a region is one question
  ([`modernize.md`](modernize.md)).
- Substantial cleanup of touched text goes in its own `Editorial:` commit before the behavioral
  one; never mix editorial cleanup with behavior changes in one commit.

## Source layout

Line length, wrapping tool (e.g. `specfmt`), indentation, and end tags follow the repo
([`conventions.md`](conventions.md)). Flag only clearly unwrapped prose (a line well over the
limit, a paragraph on one line), not a one- or two-character overrun.
