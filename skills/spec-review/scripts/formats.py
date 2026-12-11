#!/usr/bin/env python3
"""Spec source formats: detect a file's format, and shared Bikeshed parsing for the analyzers.

  formats.py detect FILE...   print `<format> FILE` per file: wattsi, bikeshed, respec,
                              ecmarkup, or unknown
"""

import html
import re
import sys
from pathlib import Path

FORMATS = ("wattsi", "bikeshed", "respec", "ecmarkup", "unknown")

# Wattsi `source` starts with an editor-notes comment warning that the file isn't HTML.
WATTSI_HEADER = re.compile(r"\A<!--[^\n]*fill-column|\A<!DOCTYPE html>\s*<!--\s*EDITOR NOTES")
BIKESHED_METADATA = re.compile(r"<pre\b[^>]*\bclass=[\"']?metadata\b", re.I)

WATTSI_IDL = re.compile(r'<pre>\s*<code class="?idl"?[^>]*>(.*?)</code>\s*</pre>', re.S)
BIKESHED_IDL = re.compile(
    r"<(pre|xmp)\b[^>]*\bclass=(?:\"[^\"]*\bidl\b[^\"]*\"|'[^']*\bidl\b[^']*'|idl\b)[^>]*>"
    r"(.*?)</\1>", re.S)

# Bikeshed autolink shorthands. IDL ones render as code.
IDL_SHORTHAND = re.compile(r"\{\{(.*?)\}\}", re.S)
TEXT_SHORTHANDS = [
    re.compile(r"\[=(.*?)=\]", re.S),
    re.compile(r"\[\$(.*?)\$\]", re.S),
    re.compile(r"<\{(.*?)\}>", re.S),
    re.compile(r"''(.*?)''", re.S),
]
SHORTHANDS = [IDL_SHORTHAND] + TEXT_SHORTHANDS
BIKESHED_VAR = re.compile(r"\|(\w[\w -]*?)\|")
# Link and link-wrapper tags without an href (Bikeshed manual autolinks).
AUTOLINK_TAG = re.compile(r"</?(?:a(?![^>]*\bhref=)|l)\b[^>]*>", re.I)


def detect(path, text=None):
    """Return the format of the spec source at PATH (TEXT is its content, if already read)."""
    path = Path(path)
    if text is None:
        text = path.read_text(encoding="utf-8", errors="replace")
    head = text[:20000]
    if path.suffix == ".bs" or BIKESHED_METADATA.search(head):
        return "bikeshed"
    if path.suffix == ".emu" or "<emu-clause" in head:
        return "ecmarkup"
    if "respecConfig" in head:
        return "respec"
    if path.name == "source" or WATTSI_HEADER.search(head):
        return "wattsi"
    return "unknown"


def analyzer_format(path, text, override=None):
    """Return the format an analyzer should parse PATH as: "wattsi" or "bikeshed", or None for
    formats the analyzers don't support. Unrecognized files (e.g. split_source/ sections) are
    treated as Wattsi."""
    fmt = override or detect(path, text)
    if fmt == "unknown":
        return "wattsi"
    if fmt not in ("wattsi", "bikeshed"):
        print(f"Skipping {path}: the analyzers don't support {fmt} sources", file=sys.stderr)
        return None
    return fmt


def add_format_argument(parser):
    parser.add_argument("--format", choices=["wattsi", "bikeshed"],
                        help="source format (default: detected per file)")


def link_text(inner):
    """Return what a Bikeshed autolink renders: `for/term!!type|text` -> text or term."""
    if "|" in inner:
        return inner.rsplit("|", 1)[1]
    inner = inner.split("!!", 1)[0]
    return inner.rstrip("/").rsplit("/", 1)[-1] if "/" in inner.rstrip("/") else inner


def normalize_bikeshed(src):
    """Rewrite Bikeshed markup into the Wattsi-like shape the analyzers parse, keeping line
    numbers: `|x|` becomes `<var>x</var>`, `{{X}}` becomes `<code>X</code>`, other shorthands
    become their text, manual autolink tags (`<a>` without `href`, `<l>`) are dropped, and
    Markdown lists get list tags unless the metadata turns block Markdown off."""
    def keep_lines(repl):
        def sub(m):
            out, lines = repl(m), m.group(0).split("\n")
            if len(lines) == 1:
                return out
            # Keep the line count, and the next line's indentation (Markdown nests by it).
            indent = re.match(r"[ \t]*", lines[-1]).group(0)
            return out.replace("\n", " ") + "\n" * (len(lines) - 1) + indent
        return sub

    src = IDL_SHORTHAND.sub(keep_lines(lambda m: f"<code>{link_text(m.group(1))}</code>"), src)
    for pattern in TEXT_SHORTHANDS[:-1]:
        src = pattern.sub(keep_lines(lambda m: link_text(m.group(1))), src)
    # `''value''` within a line only: `''` is common elsewhere when CSS shorthands are off.
    src = re.sub(r"''([^'\n]+)''", lambda m: link_text(m.group(1)), src)
    src = BIKESHED_VAR.sub(r"<var>\1</var>", src)
    src = AUTOLINK_TAG.sub("", src)
    return src if MD_BLOCK_OFF.search(src[:20000]) else markdown_lists(src)


MD_MARKER = re.compile(r"^([ \t]*)(\d+\.|[*+-])[ \t]+")
MD_BLOCK_OFF = re.compile(r"^Markup Shorthands:.*\bmarkdown-block\s+(?:off|no|false)\b", re.M | re.I)
LITERAL_START = re.compile(r"<(pre|xmp|script|style)\b", re.I)


def markdown_lists(src):
    """Turn Markdown list markers into <ol>/<ul> and <li data-md> tags (Bikeshed's mark for
    Markdown-generated elements) on the same line, nesting by indentation, so list depth can be
    tracked as in HTML. Skips <pre>, <xmp>, and scripts."""
    out, stack, literal = [], [], None  # stack of (indent, "ol" or "ul")
    for line in src.split("\n"):
        if literal:
            out.append(line)
            if re.search(rf"</{literal}>", line, re.I):
                literal = None
            continue
        m = MD_MARKER.match(line)
        indent = len((m.group(1) if m else line[:len(line) - len(line.lstrip())]).expandtabs(4))
        # End tags go at the end of the previous line, since the analyzers track list depth by
        # line and apply a line's end tags after reading it.
        closers = ""
        if m or line.strip():
            while stack and (stack[-1][0] > indent or (not m and stack[-1][0] >= indent)):
                closers += f"</{stack.pop()[1]}>"
        if m:
            kind = "ol" if m.group(2)[0].isdigit() else "ul"
            if stack and stack[-1][0] == indent and stack[-1][1] != kind:
                closers += f"</{stack.pop()[1]}>"
            opener = ""
            if not stack or stack[-1][0] < indent:
                stack.append((indent, kind))
                opener = f"<{kind}>"
            line = m.group(1) + opener + "<li data-md>" + line[m.end():]
        if closers:
            if out:
                out[-1] += closers
            else:
                line = closers + line
        out.append(line)
        start = LITERAL_START.search(line)
        if start and not re.search(rf"</{start.group(1)}>", line[start.end():], re.I):
            literal = start.group(1).lower()
    return "\n".join(out)


def plain_text(markup):
    """Return markup as text: shorthands and `|x|` rendered, tags dropped, entities decoded."""
    for pattern in SHORTHANDS:
        markup = pattern.sub(lambda m: link_text(m.group(1)), markup)
    text = html.unescape(re.sub(r"<[^>]*>", "", markup))
    return BIKESHED_VAR.sub(r"\1", text)


def main(argv):
    if len(argv) < 2 or argv[0] != "detect" or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    for name in argv[1:]:
        path = Path(name)
        if not path.is_file():
            print(f"error: {name} isn't a file", file=sys.stderr)
            return 2
        print(f"{detect(path)} {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
