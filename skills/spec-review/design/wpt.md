# web-platform-tests: design checks

Review the tests with the spec change: they show which branches and siblings the change missed.
Conformance-checker tests (content models, authoring conformance) go to `validator/validator`,
not wpt's `conformance-checkers/`.

## Coverage

- Every branch (`If`, `Otherwise`, switch arms, each thrown exception), behavior delta,
  error-precedence change, and permutation the change specifically alters needs a test that can
  fail. Every sibling caller the change modifies needs one too, not just the flagship API.
- Before calling a behavior untested, `git grep` its identifiers across all of wpt, and say what
  you searched.
- Don't flag further permutations or option combinations for a covered branch unless one hits a
  distinct untested branch or shows engines diverge; don't demand the Cartesian product of
  independent options. Missing tests for behavior the change doesn't alter are optional, not
  test issues.
- New options and modes: test each explicit value, the default (`{}` or omitted), and the
  combinations the change makes interact.
- Negative tests: exact exception names (`assert_throws_dom("SyntaxError", ...)`), a throw that
  leaves the tree untouched where the spec validates first, and detached nodes.
- For Wattsi and Bikeshed specs, `scripts/check_wpt_coverage.py --spec-file <spec or diff>
  --wpt-dir <wpt>` lists changed sinks and thrown `DOMException`s without tests, and related
  problems; treat its output as leads.

## Correctness

- Expectations follow the spec, not an engine; reject tests that encode a known engine bug.
- `.tentative` is for features not yet in a standard; tests for changes to existing standard APIs
  are not tentative.
- **Masking negative tests**: no part of the invalid input should select the expected outcome if
  a buggy parser accepted part of it.
- **Can't fail**: subtests that pass in a browser without the change may not reach the branch
  (calling a missing method also throws `TypeError`; an unrelated rule returns early). Guard new
  methods with `assert_implements` or similar.
- **Stalls**: waits and cleanups that depend on the behavior under test time out, so one failure
  doesn't stall the file.
- Flakiness and leaked state between tests; a literal `</script>` inside an inline script.
- A failing test is a finding only if it contradicts the spec, can't fail, is flaky, leaks state,
  or stalls the file; otherwise it's an implementation gap.
