# Modernize

Bring a region up to the spec's Modern style as its own `Editorial:` PR, with no normative change.
This runs when the user asks ("modernize first", "modernize <section>"), or when a decider picks
the separate-PR option of a modernization question ([`design.md`](design.md) §5). For what
counts as Modern and how to rewrite it, use `spec-review`'s `modernize.md`.

1. **Region**: the section or algorithm the user named, or the question's region. In the user's
   checkout (it only reads, and sees their branches and the repo's remote), run `spec-review`'s
   `scripts/find_modernization.py <file> --head <the remote base branch, e.g. origin/main>
   --region <heading id, or the algorithm's START-END lines in the whole file>`.
2. **Blocked**: if it lists an open PR or branch that already modernizes the region, stop. Report
   it and offer to review that PR instead, or to wait. A change touching the region lands after it.
3. **Branch**: `modernize-<region id>` ([`git.md`](git.md) §Names), in a shared clone
   ([`git.md`](git.md) §Checkouts), from the tip of the remote base branch, not from a PR, so it
   can land first.
4. **Rewrite** as `spec-review`'s `modernize.md` §Doing it says, with its `conventions.md`, the
   format file, the profiles (with the style guide), `editorial.md`, and the `editorial/` topic
   files that fit. Prefix each commit `Editorial: `. Title the PR `Editorial: modernize <region>`.
5. **Rounds**: as in [`editorial.md`](editorial.md) §Rounds, scoped to the region, with B as
   the base commit, and without the test runs, since no test changes. Then rerun the script:
   every Legacy form it still lists needs a reason (e.g. a choice that would be normative, now
   a separate question).
6. **Conflicts**: fetch the branch back to the checkout, rerun the script there with `--head
   <the branch>`, then deal with each PR and branch it lists under Conflicts:
   - for the user's own branches, and the PR under review if it's theirs, offer to rebase them
     onto the modernization branch now or after it lands. If a rebase conflicts in normative text
     or tests, abort it and ask;
   - for other people's PRs, list them in the PR description. The cross-reference shows on their
     PRs. Comment on them only if the user asks ([`posting.md`](posting.md)).
   - If this started from a PR review, link the new PR in that review's modernization item.
     That PR then lands after it.
7. **Finish** as in [`git.md`](git.md) §Finish, keeping one commit per kind of rewrite. Offer
   the push and the PR ([`posting.md`](posting.md)). The description says what was modernized,
   "No normative changes.", how that was verified, and the PRs that will need a rebase.
