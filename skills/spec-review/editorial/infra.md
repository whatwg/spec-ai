# Infra: editorial checks

Use Infra's vocabulary, linked as the format does it (`VAL-LIST-OPS`, `VAL-MAP-OPS`,
`DFN-STRUCT`, `FLOW-FOR-EACH`).

- **Lists**: literal « "a", "b" »; destructuring "Let « *a*, *b* » be *list*"; zero-based
  *list*[0]; "size", never "length" or "count"; verbs append, extend *A* with *B*, prepend,
  replace ... within, insert ... into ... before *index*, remove ... from, contains, is empty.
- **Maps**: literal «[ "a" → 1 ]»; *map*["key"], "*map*["key"] with default 0", "exists"; set
  *map*[*key*] to *value*, remove, clear, getting the keys or values, size.
- **Structs and tuples**: "a struct whose *item* is *value*"; tuples (*a*, *b*), accessed by
  name or index.
- **Loops**: "For each *item* of *items*:", "For each *key* → *value* of *map*:", "While
  *condition*:", with linked continue and break.
- New state: "Each X has a TYPE *name*, initially VALUE", as a boolean, not a "flag"
  (`STATE-DECLARATION`, `DFN-NO-FLAGS`).
