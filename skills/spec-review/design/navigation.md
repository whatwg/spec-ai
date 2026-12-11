# Navigation and document creation: design checks

- **Non-fetch documents**: when a navigation step becomes conditional on a fetch (e.g. "If
  *navigationParams*'s fetch controller is not null"), check each document that has none, and
  what it now gets (timing entries, policies, events):
  1. `about:srcdoc` and `about:blank`
  2. `javascript:` URL documents
  3. error pages the user agent generates
  4. synthetic responses (`<object>`, `<embed>`, `multipart/x-mixed-replace` parts)
  5. aborted traversals
  Give each fallback a synthetic value or a stated omission, with tests.
- **Window and document linking**: a new `Window` has no `Document` yet, and a reused initial
  `about:blank` answers with the old document's permissions policy; don't read
  cross-origin-isolation or policy values through either before the new document is linked.
