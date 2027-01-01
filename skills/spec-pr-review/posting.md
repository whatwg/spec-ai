# Pushing and posting

## Approval

- Every push, comment, comment or PR description edit, and remote branch deletion needs the
  user's yes for that action: what (commits, branches, the comment text) and where (repo,
  branch, PR).
- A yes covers only what was listed when it was given. Branches or commits created later,
  another target, or changed comment text need a new yes. A "push" or "post" in the user's
  request covers only the targets and content it names.
- Push, post, and draft nothing while an agent or test run you started is still running, even
  if the user asks: say which are, and wait for them.
- Ask in one line where you can, e.g. "Push 3 commits (abc1234..def5678) to `foo` on
  `whatwg/html` (#123)?"

## Blocked writes

If an approved write is blocked by the user's setup (the agent's permission rules deny it, or
it fails with a permission or access error from the token, the remote, or a sandbox), don't
retry it or work around it. Other failures go by §Pushing. Give the user the commands for it
and the rest of what was approved, to run themselves, with how to run them in this session if
the agent supports that (under Claude Code, `! <command>`). Do the same when the user asks to
run them. A "no" to your question isn't a block: offer nothing.

- Write comment text to a file and pass its path (`gh pr comment <N> --body-file <path>`;
  `gh api -X PATCH … -F body=@<path>`), never inline.
- Give the push commands first, with the same rules as your own pushes, and the comment
  commands only once the user says they ran them and each target branch is at the commit you
  expect (`git ls-remote`); if one isn't, say which. After they post, go on as if you had.

## Pushing

- **The user's own PR**: the working branch to its PR branch.
- **Someone else's PR, the user a decider who can push to it** (write access to the spec repo,
  and the branch is in the spec repo or the PR allows edits by maintainers): ask `Push <n>
  commits to <PR branch>?`, offering a separate PR as the alternative.
- **Someone else's PR, otherwise**: offer to push the commits to the user's fork and open a
  separate PR.
- **A modernization PR** ([`modernize.md`](modernize.md)): a new branch
  `<prefix>modernize-<region id>` in the spec repo if the user can push there, else on their
  fork.
- A wpt PR goes by the same cases, with write access to wpt in place of the spec repo.
- **Proposal and prototype branches**: only to the user's fork, never to the spec's or wpt's own
  repo, even if the user can push there; only when a comment links their commits. When
  offering a comment with fixes or options not applied, ask whether to push their branches and
  link their commits or post without them. A draft can link them before they're pushed if you
  say next to it that they aren't pushed yet; push them after the yes, before posting. If
  there's no fork, offer to create one (`gh repo fork --remote=false`).
- Never push notes refs.

Right before pushing, confirm each target branch is still at the commit you built on, then
push as a fast-forward. Never force-push. If a branch moved, push and post nothing, and tell the
user. If a push fails, post nothing, and say which branches were pushed.

## Comments

Comments go on spec PRs only, never on wpt PRs, as a regular PR comment, not a review. The
user owns the comment:

- Draft it, show it, and ask for edits, e.g. "Edits? (`ok` to approve the draft)". Apply them,
  show the result, and ask again until `ok`. Hold words in a reply that are for the top of the
  comment for the next step, and ask when it's unclear whether they're an edit or for the top.
- Then ask for commentary, which is also the post approval, e.g. "Post to #123? Reply with your
  own words to put above the AI feedback, `post` to post as shown, or `cancel`." Name any
  question to the user on the thread that nobody has answered and the draft doesn't. Show held
  words as the commentary; their own words replace it. (Under Claude Code, ask with
  AskUserQuestion, with "Post as shown" and "Cancel" options.) If a reply declines in any words
  ("no", "stop", "wait"), post nothing, and ask if it could also be commentary (e.g. an answer
  to a question on the thread). If it reads as an instruction to you rather than text for the
  comment, post nothing: ask, or take it as an edit and go back to the edits.
- Post their commentary and final text unchanged.
- Right before pushing or posting anything that carries new IDs, refetch the thread. If IDs
  were posted since you numbered your new items, renumber them after the highest, with their
  branches and the trailers of your unpushed commits, and ask again with the change shown.
- Push what the comment refers to first: call a commit a fix only once it's on the PR branch.
- After posting, refetch, retrying a few seconds apart until the listing includes your
  comment (a listing that lags may also miss others). If an earlier comment took the same new
  IDs for other items, offer to edit yours to renumber, saying which pushed commits carry the
  old ID (posted IDs win over trailers), and rename your branches for those items (locally,
  and on the fork by pushing the new name and deleting the old).
- Mention these refetches only for what the user has to act on, such as a new comment your
  text didn't account for.
- Update rather than add: when the user's own comment on the PR goes stale (fixes applied,
  editorial commits pushed) and nobody has commented, reviewed, or approved since, offer to
  edit it (`gh api -X PATCH repos/<owner>/<repo>/issues/comments/<id>`). Otherwise, or for
  new items that need people's attention, post a new comment.
- Before editing a comment or PR description, fetch it again and apply your change to what's
  there now, keeping others' edits and bot-managed sections. If it changed since you drafted,
  show the difference.

Content: the user's commentary, if any, then everything you drafted in one
`<details><summary>AI feedback (<N> new items)</summary>`, closed at the very end, after the
"Reviewed commits" `<details>`. N counts the defects, questions, and test issues first raised in
this review ("1 new item", "no new items"). If the user's own instructions already put the comment
in a `<details>`, theirs replaces this one. Editing a comment keeps its commentary and N unless
the user changes them.

The draft starts with `Reviewed using spec-pr-review ([docs](https://github.com/whatwg/spec-ai/blob/main/docs/spec-pr-review.md#if-a-review-lands-on-your-pr)).`,
then groups items into these sections, omitting empty ones:

- **Todo for contributor**: spec items (`D<N>`, `Q<N>`) needing the author's action (open defects,
  unapplied proposed fixes, open questions needing the author's input or fix, or applied items
  awaiting the author's confirmation).
- **Todo for reviewer**: spec items (`D<N>`, `Q<N>`) needing a reviewer's or editor's decision or
  confirmation (open questions awaiting an editor's choice, or `Applied in <sha>, would like
  confirmation from <people>`), and editorial review if still pending (e.g. `Editorial review
  (waiting on Q1).` or `Editorial review.`).
- **Test issues**: `T<N>` items in their own section, with open or unapplied test issues first
  (noting who they wait on) and resolved test issues after them (in a `<details>` if there are
  also open ones).
- **What has been done**: resolved spec items (`Fixed in <sha>`, `Kept as is`, `Declined`,
  `Dropped`, `Deferred to #<N>`, `Moved to #<N> Q<M>`), and editorial review if completed
  (`Editorial review done at <sha>.`). Put items already resolved before this review in a
  `<details>` for book-keeping when there are newly resolved items too.

Within each section, put items first raised in this review first; items already raised on the
thread link the comments that raised them. For each item:

- the ID with a colon, not bold (e.g. "Q1: …"), and the problem with a short concrete case;
  for an item someone else raised, link their comments and name them without `@`;
- its state, in words that can't be mistaken:
  - `Fixed in <sha>`, only for a commit on the PR branch;
  - `Not applied: [proposed fix](https://github.com/<fork>/commit/<sha>)`, or without
    branches `Not applied: suggested fix: <what it changes, in one sentence>`; "Open, no fix
    yet";
  - `Applied in <sha>, would like confirmation from <people>`;
  - "Kept as is", "Declined", or "Dropped", with the reason in one sentence; `Deferred to
    #<N>`; `Moved to #<N> Q<M>`;
  - for a question: the question and one bullet per option, led by its letter (`- a. Keep as
    is: …`), with tradeoffs, the browsers that match it where [`design.md`](design.md) §5 asks
    for them, and prototype links, then the evidence in one `<details>` after the options.

Also:

- Backticks in this file only mark templates. In the comment, backtick code: element and
  attribute names (a bare `<a>` renders as HTML and vanishes), IDL, values, and file names. Write
  SHAs, `#<N>`, and `owner/repo#<N>` without backticks, or they don't autolink (backticks are
  fine as a link's text).
- Give links short Markdown text instead of a bare URL, e.g. `[proposed fix](<URL>)` or
  `[option b](<URL>)`. Commit URLs, which GitHub shortens, stay bare, except for fixes and
  options.
- Write every SHA in full (40 characters): GitHub shows autolinked SHAs short, and a short SHA
  can be ambiguous on GitHub. Take each from `git rev-parse` or the API, never by completing a
  short one yourself, and check that each resolves before showing the draft. Link same-repo
  commits by bare SHA and other repos' commits by full URL. The exception is the "Reviewed at"
  line below, whose wpt links show 7 characters.
- Link a fix or option that isn't applied by its commit on the fork, once pushed, never by its
  branch, which moves: one link per repo (e.g. `option b: [spec](<URL>), [test](<URL>)`), and for
  several commits the compare view `https://github.com/<fork>/compare/<base sha>...<head sha>`.
- Without branches, don't mention branches, prototypes, forks, or commits not on a PR branch;
  give what prototyping revealed as tradeoffs.
- Leave a blank line after every `<summary>…</summary>`, or GitHub doesn't render Markdown or
  autolink inside the `<details>`.
- Include test results only as evidence for an item, such as a browser behaving differently.
- No behavior delta list, summary of the change, editorial findings, cleanup, local paths, or
  praise. Address the people on the PR and ask; don't instruct the author.
- End with the "Reviewed at" line, collapsed, as in the template below: spec SHAs bare and
  full, wpt commits linked with their 7-character SHA as text. One `web-platform-tests/wpt#<N>
  at … on …` per open wpt PR, with its head and base (the merge base, as for the spec, not
  `master`'s tip); none if there are no tests. Keep its blank line:

  ```
  <details><summary>Reviewed commits</summary>

  Reviewed at <spec sha> on <base sha>, with web-platform-tests/wpt#<N> at [`<wpt head, 7 chars>`](https://github.com/web-platform-tests/wpt/commit/<wpt head sha>) on [`<wpt base, 7 chars>`](https://github.com/web-platform-tests/wpt/commit/<wpt base sha>), using spec-pr-review.
  </details>
  ```

  For tests already merged, the wpt part is instead the commit you ran:

  ```
  with web-platform-tests/wpt at [`<7 chars>`](https://github.com/web-platform-tests/wpt/commit/<sha>)
  ```

  Later runs rely on this line; if the user's edit removes it, say so.
- After a design review that found nothing, the AI feedback is the docs line, "No design issues
  found.", editorial review under **Todo for reviewer** or **What has been done**, and that
  `<details>`.
- In a group, see [`groups.md`](groups.md) §Posting.

## Shared infra

Once shared infra exists: run only when a person asked for it, name them in anything posted
(without `@`), label it as written by AI unless they edited it, and open editorial fixes as a
separate PR.
