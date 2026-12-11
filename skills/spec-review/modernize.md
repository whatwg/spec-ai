# Modernizing

The surrounding text sets the style for a small change ([`conventions.md`](conventions.md)).
When a change rewrites much of a region, or edits a short algorithm, that's a chance to bring
the rest of it up to the Modern style. This is one question for the people deciding, not a
finding per form. It isn't a phase file: whoever runs the review (a single reader or the calling
skill) raises the question, and an agent doing the modernization reads §Doing it.

Modern means the form a profile's style guide ranks Modern, or, for a spec without one, the form
its own docs endorse or its newer sections use consistently, each cited. Never another spec's
house style. Without that evidence there's nothing to modernize.

## In a review

Run `scripts/find_modernization.py <file> --base <the change's base> --head <the change's head>`
(add `--pr <N>` for a PR) in the user's checkout: it only reads, and there it finds the repo's
open PRs, the user's branches, and the profile's `<repo>.legacy.json`. Without a data file, look
for Legacy forms in the regions it lists by hand.

- **Blocked**: an open editorial PR or branch already modernizes text the change edits, in any
  region. Say the change should land after it and be rebased onto it, and don't offer to
  modernize that region or report its Legacy forms.
- **Candidates**: one question per region: "§X is largely rewritten (or: algorithm Y is short)
  and keeps N Legacy forms (e.g. a, b). Modernize it?", with the cost: the number of forms and
  the PRs and branches under Conflicts. Options:
  - a separate `Editorial:` PR first (the default where the repo squash-merges, as WHATWG does,
    since a separate commit wouldn't survive the merge);
  - in this change, as its own commits;
  - a follow-up;
  - leave it.

  If the change has landed, only a follow-up or leaving it remain. Until someone says yes, don't
  report the region's Legacy forms one by one. Once someone says no, don't ask again.
- **Legacy forms in added lines**: these are editorial findings ([`editorial.md`](editorial.md)
  §Change scope), not a modernization question.

## Doing it

- **Scope.** Only the agreed region. `find_modernization.py <file> --region <heading id or
  START-END>` lists its forms; the editorial files cover what a regex can't find.
- **Editorial only.** Rewrite only forms whose rewrite can't change behavior. When the Modern
  form needs a choice the old text didn't make (a task source or global for a bare "queue a
  task", replacing "spin the event loop", a navigable for a browsing context), it's a design
  question, not part of the modernization.
- **Names.** Rename a variable everywhere in its algorithm. Rename a definition only together
  with all its links, and keep its old anchor working the way the spec does (e.g. Bikeshed's
  `oldids`). Before renaming an exported one, check who links to it (`webspec-index` or Webdex).
- **Commits.** One commit per kind of rewrite (preambles, variable names, flags), so each is easy
  to check. Rewrap only the lines you change.
- **Verify** that it's editorial: `check_normative_invariants.py spec <base> HEAD`, a fresh
  agent comparing each algorithm before and after, the format's analyzers, and the build.
