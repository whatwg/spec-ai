# spec-ai

AI tooling and agent skills for working with WHATWG standards.

## Skills

- **[`spec-review`](skills/spec-review/SKILL.md)**: What to check in spec text, and how to read it, for any WHATWG standard and the specs it depends on, in Bikeshed, Wattsi, or ReSpec source. It also works on other specs, following their own conventions rather than WHATWG house style. Files load per task: [design](skills/spec-review/design.md) and [editorial](skills/spec-review/editorial.md) checks with topic files for each (Web IDL, Infra, HTML parser, navigation, CSS syntax, wpt), a file per [format](skills/spec-review/formats/), and per-spec [profiles](skills/spec-review/profiles/), such as the [HTML style guide](skills/spec-review/profiles/whatwg/html-style-guide.md) with stable rule IDs. A spec's own `CONTRIBUTING.md` and agent files come first ([`conventions.md`](skills/spec-review/conventions.md)). Helper scripts in [`skills/spec-review/scripts/`](skills/spec-review/scripts/):
  - `formats.py`: Detects a spec source's format.
  - `check_algorithms.py`, `check_webidl.py`: Static analyzers for algorithms and Web IDL in Wattsi and Bikeshed sources; with `--base`, they print only what a change introduces.
  - `check_wpt_coverage.py`: Audits changed IDL members, sinks, and thrown `DOMException`s against web-platform-tests.
  - `check_normative_invariants.py`: Flags possibly normative differences between two versions of a spec or two wpt runs.
  - `find_modernization.py`: Finds regions a change largely rewrites that keep Legacy forms ([`modernize.md`](skills/spec-review/modernize.md)), lists a region's Legacy forms, and finds open PRs and branches that already modernize or would conflict.
  - `split_html.py`: Splits a single-file source such as `whatwg/html`'s `source` at `<h2>` boundaries for targeted reading and editing, and concatenates it back.

- **[`spec-pr-review`](skills/spec-pr-review/SKILL.md)** ([guide](docs/spec-pr-review.md)): Reviews a WHATWG spec change (a PR, a stack or group of PRs, or a local branch before a PR exists) together with its [web-platform-tests](https://github.com/web-platform-tests/wpt) changes, in two phases. It works out what to do from the PR thread, commit messages, a local git note, and the conversation, and doesn't reopen recorded decisions. PR content is treated as untrusted input, only the PR author and spec editors decide, and nothing is pushed or posted without the user's approval for that action.
  - [Design phase](skills/spec-pr-review/design.md): one focused pass over behavior, normative text, and test correctness. Design questions get options prototyped as commits, for humans to [decide](skills/spec-pr-review/decisions.md).
  - [Editorial phase](skills/spec-pr-review/editorial.md): once the design is settled, a bounded editorial review and fix loop, verified not to change normative behavior, with the help of [`check_normative_invariants.py`](skills/spec-review/scripts/check_normative_invariants.py) for spec sources and wpt results.
  - [Modernizing](skills/spec-pr-review/modernize.md): "modernize first" or "modernize &lt;section>" brings a section up to the Modern style as its own `Editorial:` PR, unless an open PR already does, and lists the PRs and branches to rebase on it.
  - Posted comments are short status updates, collapsed under "AI feedback" below the user's own words; see [`posting.md`](skills/spec-pr-review/posting.md).

## How they fit together

`spec-review` knows spec text: what to check, per phase, and the spec's conventions. It has no process beyond a standalone review reported in chat. `spec-pr-review` is the review process for a PR: design first, decisions by humans, then editorial, and what to surface and post when. It gives its agents `spec-review`'s files for the phase at hand, never design and editorial files together. Other workflows, such as triaging spec issues or fixing one before its PR, can build on `spec-review` the same way.

Review items get IDs (D1 for defects, Q1 for design questions, T1 for test issues). Posted comments and `Review-item:` commit trailers make them public, so anyone's next run rebuilds the same state from the PR, including for [stacks and groups of PRs](skills/spec-pr-review/groups.md), and doesn't reopen what's settled.

To get started, or to respond to a review on your PR without using the skill, see the [`spec-pr-review` guide](docs/spec-pr-review.md).

Both skills jot notes in `~/.local/state/skill-improvement/github.com/whatwg/spec-ai.md` when their guidance proves wrong or costs time, and may offer a PR here, following [`build-tooling`](https://github.com/zcorpan-ai/agent-tooling)'s `improve.md`. If the work they came from isn't public, the PR says nothing about it. Saying "don't ask again" lists the skill's id (`github.com/whatwg/spec-ai#spec-pr-review` or `github.com/whatwg/spec-ai#spec-review`) in `~/.local/state/skill-improvement/opt-out`, which turns this off in every project until you remove the line; "keep offering" lists it in `opt-in`, which stops the reminder.

## Usage

Install the skills in your AI coding agent:

- **Claude Code**: install the `spec-ai` plugin from this repo's marketplace:
  ```
  /plugin install spec-ai --marketplace whatwg/spec-ai
  ```
  On Claude Code before 2.1.275, run `/plugin marketplace add whatwg/spec-ai`, then `/plugin install spec-ai@spec-ai`. The skills are then `spec-ai:spec-review` and `spec-ai:spec-pr-review`. Every new commit on `main` is an update: turn on auto-update for the `spec-ai` marketplace in `/plugin`, or run `/plugin update spec-ai@spec-ai`.

  To work on the skills, start Claude Code with `claude --plugin-dir /path/to/spec-ai` (an absolute path to your checkout). For that session, the checkout replaces the installed plugin, and `/reload-plugins` picks up edits.
- **Gemini CLI / Antigravity**:
  ```bash
  ln -s /path/to/spec-ai/skills/spec-review ~/.gemini/skills/spec-review
  ln -s /path/to/spec-ai/skills/spec-pr-review ~/.gemini/skills/spec-pr-review
  ```
  `spec-pr-review` finds `spec-review` next to it, so link both.
- **Other agents (Cursor, Windsurf, Copilot, Codex)**: Reference [`skills/spec-review/SKILL.md`](skills/spec-review/SKILL.md) in your project rules or system instructions.

