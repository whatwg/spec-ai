# Web IDL: design checks

- **Dictionaries become maps**: past the IDL conversion, a dictionary argument is an Infra
  ordered map with no record of its dictionary type. "If *options* is a `FooOptions`" or "is a
  dictionary", where nothing else is possible, means nothing; test members with "exists" or use
  "with default". "is a dictionary" is fine for telling apart members of a union (e.g.
  `(DOMString or FooInit)`). Only platform objects keep type identity ("If *x* is a `Node`").
- **Variadics**: a trailing variadic argument (`any... args`) makes the preceding parameter
  optional.
- **Encapsulation**: a getter or `[NewObject]` method doesn't return an internal map or list by
  reference if script can observe mutations through it, or later calls expect it unchanged.
- **Exceptions**: what's thrown, its type, and the order of checks are observable; changing any of
  them is normative.
