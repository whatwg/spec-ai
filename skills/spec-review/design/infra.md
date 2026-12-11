# Infra: design checks

- **Clones are shallow**: Infra's list and map "clone" copy entries, not nested lists, maps, or
  objects. Mutating a nested collection in a clone (e.g. a config's `elements` list) mutates the
  original. Where the text promises isolation from script, deep-copy or rebuild.
- **ASCII whitespace is one code point**: grammars say "one or more" or "zero or more" ASCII
  whitespace explicitly.
