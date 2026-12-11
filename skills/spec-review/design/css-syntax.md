# CSS syntax and microsyntaxes: design checks

- **Tokens, not strings**: match CSS component values by token type (`<ident-token>`,
  `<whitespace-token>`), not string prefixes, and say whether matching is ASCII
  case-insensitive. Adjacent component values needn't be separated by whitespace: comments are
  dropped during tokenization, and a function is one component value.
- See also `design.md` §Grammars and parsing, and `design/infra.md` for whitespace.
