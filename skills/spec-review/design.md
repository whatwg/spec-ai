# Design checks

What the text makes implementations do: behavior, normative requirements, and whether tests check
the right thing. Report each finding with a concrete case: the input or state, and the wrong
outcome. Topic files in `design/` add checks for specific areas.

## Algorithms

- **Branch-bound variables** (`ALGO-UNBOUND-VAR-OUTER-SCOPE`): a variable declared inside a
  conditional sub-step and read at the outer scope or in an "Otherwise" branch is unbound on paths
  where the branch didn't run. Declare it before the branch (e.g. "Let *fetchTimingInfo* be null."
  then "If ..., set *fetchTimingInfo* to ..."). A variable with more than one plausible binding is
  a design finding even though the fix is a wording change.
- **Construction order**: mutating a local after passing it to a constructor ("Create a parser
  whose scripting mode is *mode*", then "Set *mode* to ...") doesn't update the object. Compute
  all inputs first, or set the object's field explicitly.
- **Validate before destroying**: validation, parsing of options, and construction of
  dependencies that can throw run before any destructive mutation (clearing children, detaching
  nodes), so a throw leaves the tree untouched.
- **Using objects before they're linked**: don't query capabilities, policies, or settings on an
  object before its parts are linked (a new `Window` without its `Document`, a reused
  `about:blank` that still answers with the old document's policy). Capture raw values early (e.g.
  an unsafe shared current time) and derive the rest after linking.
- **Null and fallback paths**: when a step that ran unconditionally becomes guarded ("If
  *controller* is not null:"), list every input that now takes the other path, and check what it
  gets: state, entries, events. Each needs a deliberate outcome and a test.
- **Reactivity**: when an algorithm starts reading a new attribute, related element, computed
  style, or layout value, the update triggers (attribute change steps, insertion and removal
  steps, relevant mutations, environment changes) must fire on changes to every new input, under
  the same guards, setting the same auxiliary flags as existing triggers. For `<img>` and
  `<picture>`: filter `<source>` candidates before mutating persistent state, reset slots on
  fallback or removal, and update presentational hints before reading dimensions.
- **Re-entrancy**: after anything that can run author script (custom element constructors and
  reactions, script execution, synchronous events and callbacks), re-validate what the
  algorithm checked earlier: the target can be detached, the reference child moved, the node
  adopted into another document. Re-check before side-effectful element creation (which can start
  fetches or queue upgrades), not only before final insertion.

## Call sites

- **Every caller**: when an internal algorithm's parameters, return value, or behavior change,
  check every caller, in this spec and in specs that call it (Webdex,
  https://dontcallmedom.github.io/webdex/, or `webspec-index` lists them). A change applied to
  the flagship API only leaves siblings stale.
- **No masking defaults**: don't add an optional parameter with a default to an internal algorithm
  to avoid updating callers; the default silently covers callers no one considered. Make it
  required.
- **Matching contracts**: callers pass arguments in the helper's order and types; don't mix enums
  (`Legacy`, `Unsafe`, `Normal`) with booleans (`safe`).

## Cross-spec

- **Contracts in both directions**: parameter order, types, and boolean polarity agree between
  caller and callee, also across an open companion PR in the other spec (e.g. one side expecting
  a `throwIfMissing` flag the other implemented with the opposite meaning).
- **Sentinels, not strings**: pass the other spec's sentinel value itself, not a string literal
  naming it (`"Stream"` would take the string-conversion path).
- **Real sink names**: names passed to CSP and Trusted Types violation reporting are real,
  script-visible entry points (`"Element innerHTML"`, `"Range createContextualFragment"`), never
  synthetic ones (`"Sanitizer"`, `"HTMLParser"`).
- **Layering**: core algorithms stay agnostic of subsystems where possible; the subsystem (CSP,
  Trusted Types) defines a hook the core calls, rather than the core reaching into it.
- **Anchors**: links to another spec's definitions resolve to exported terms that exist there (or
  in its companion PR), with exact ids.

## Grammars and parsing

- **Divisors**: before dividing by a parsed value, check whether `0`, a percentage, or failure can
  reach it.
- **Grammar and parser agree**: when adding error recovery, the authoring grammar and the parse
  errors agree on which inputs are valid.
- **Serializers round-trip**: parsing a serializer's output gives back the same value, for every
  input the change affects.

## Compat

When the change alters existing web-exposed behavior, consider what existing content relies on.
Check what engines do (`browser-source` if available), which hints at that but doesn't show it,
and whether existing tests expect the old behavior; a change engines agree against needs a
stated reason.

## Scope of findings

Report problems the text introduces or exposes, and bugs in algorithms it touches, marked
pre-existing. A place a new rule or hook should reach but doesn't is the change's problem, even
in untouched text. Compare with the base before calling something introduced.
