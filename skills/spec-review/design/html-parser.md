# HTML parser, tree construction, and fragment parsing: design checks

- **Snapshot before mutating**: capture tree-dependent values (appropriate place for inserting a
  node, current node, stack of open elements, insertion parent) in a variable before steps that
  insert, push, or move nodes. Re-evaluating the insertion location after inserting an element
  resolves to the new element's contents.
- **Adoption agency algorithm**: it creates elements from tokens, clones formatting elements,
  and reparents subtrees. For tree-builder or sanitization changes, check that AAA's element
  creation goes through the new checks, that a rejected or removed node can't leave `lastNode`
  without a parent (check before "remove", reset it to null), and that reparenting can't append an
  element to itself after an inner loop moved it.
- **Speculative parsing**: if the tree builder would block or drop a node or attribute, the
  speculative parser must too, or skip that subtree; otherwise speculative fetches (`<img>`,
  `<script>`, `<base>`) happen first.
- **Root and duplicate tags**: the initial `<html>` and `<body>` can be created by dedicated
  steps, and duplicate `<html>`/`<body>` start tags merge attributes into open elements without
  generic insertion. New tree-builder policies (sanitization, CSP hooks) need to cover both.
- **`<template>`**: setting content on a template (`innerHTML`, `setHTML`, streaming, positional
  insertion) targets its template contents. Use one shared helper for the target rather than
  checks at each call site.
- **Four parser contexts**: changes to shared algorithms (create an element for a token, prepare
  the script element, the end, AAA) hold for the document parser, fragment parsers, the
  speculative parser, and the XML parser.
- **Fragment parsing callers**: a change to the fragment parsing algorithm or "set and filter
  HTML" applies to all of these, across HTML, DOM, and DOM Parsing: `Element` and `ShadowRoot`
  `innerHTML`, `outerHTML`, `insertAdjacentHTML()`, `Range`'s `createContextualFragment()`,
  `DOMParser`'s `parseFromString()`, `Document.parseHTML()`/`parseHTMLUnsafe()`, `Element`
  `setHTML()`/`setHTMLUnsafe()`, `ShadowRoot` `setHTMLUnsafe()`, and streaming variants.
- **Tests for context-sensitive cases**, where the change touches them or engines differ:
  `<template>` (target is `content`), table contexts (foster parenting), `<select>` and
  `<optgroup>`, `<script>` in the HTML and SVG namespaces, and XML documents; scripts not running
  in safe modes (`<script>`, `<img onerror>`, SVG scripts); custom element and declarative shadow
  root timing; text node coalescing (`childNodes.length`).
