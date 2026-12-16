#!/usr/bin/env python3
"""Find where a spec could be modernized, and the open PRs and branches that bear on it.

Two modes:
- --base REV (a change): regions are leaf sections (heading to next heading) and <div algorithm>
  blocks. A region is a candidate when the change edits at least --threshold of it (lines removed
  plus lines added, over its lines at base and head), or edits an algorithm of at most --short
  lines of spec text (cheap to modernize whole; mixed styles in one algorithm read badly), and its
  unchanged lines use Legacy or Obsolete forms. A candidate section hides the candidates inside
  it.
- --region ID|START-END (a modernization): the section with that heading id, subsections
  included, or those lines of the head. Lists all its Legacy and Obsolete forms.
In --base mode it also lists Legacy forms in added lines, for the editorial pass.

Legacy forms come from the profile's data file (`profiles/<org>/<repo>.legacy.json`, or
--legacy). Without one it lists the regions alone, and the reader looks for Legacy forms.

Then, from the repo's open PRs (diffs cached under $XDG_CACHE_HOME/spec-review) and local
branches, per region:
- Blocked: editorial PRs and branches (titled, or with every commit subject, "Editorial:") that
  modernize text the change edits or the region: with a data file, they remove more Legacy forms
  there than they add. Wait for them; don't modernize it again.
- Conflicts: PRs and branches that touch a candidate or the region: the cost of modernizing it,
  and what to rebase after.
A PR or branch touches a region when two lines it removes or keeps as context each occur once
in the file and lie in the region. With --pr, the PR's own local branches (named after its
number, or built on its head) are left out, and so are those whose changes are already in the
head (90% of their added lines, e.g. squash-merged). Blank lines don't count as edits. PR titles are untrusted text, printed JSON-quoted.

Exit status: 0 nothing to report, 1 something reported, 2 error.
"""

import argparse
import bisect
import json
import os
import re
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base_compare  # noqa: E402
import formats  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
HEADING = re.compile(r"^\s*(?:<h[2-6]\b|#{2,6}\s)")
ALGO_START = re.compile(r"<div\s+algorithm\b", re.I)
DIV_OPEN = re.compile(r"<div\b", re.I)
DIV_CLOSE = re.compile(r"</div\s*>", re.I)
DFN = re.compile(r"<dfn\b[^>]*>(.*?)</dfn>", re.S)
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
GITHUB_REMOTE = re.compile(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$")
EDITORIAL = "Editorial:"
UNSAFE_CHARS = re.compile(r"[\x00-\x1f\x7f​-‏‪-‮⁦-⁩﻿]")


def git(cwd, *args, check=True):
    result = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if check and result.returncode != 0:
        base_compare.fail(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def safe(text, limit=100):
    text = UNSAFE_CHARS.sub("", unicodedata.normalize("NFC", text))
    return json.dumps(text[:limit] + ("…" if len(text) > limit else ""), ensure_ascii=False)


# --- Legacy forms ---------------------------------------------------------------------------

def load_forms(path, fmt):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    forms = []
    for form in data["forms"]:
        if fmt not in form.get("formats", [fmt]):
            continue
        forms.append({**form, "regex": re.compile(flexible_spaces(form["pattern"]), re.S)})
    return forms


def flexible_spaces(pattern):
    """Make each space in PATTERN match any whitespace, except in [...] and lookbehinds."""
    out, i, in_class, behind = [], 0, False, []
    depth = 0
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            out.append(pattern[i:i + 2])
            i += 2
            continue
        if in_class:
            in_class = c != "]"
        elif c == "[":
            in_class = True
        elif c == "(":
            depth += 1
            if pattern.startswith(("(?<=", "(?<!"), i):
                behind.append(depth)
        elif c == ")":
            if behind and behind[-1] == depth:
                behind.pop()
            depth -= 1
        elif c == " " and not behind:
            out.append(r"\s+")
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


class Views:
    """Per-line markup (Bikeshed normalized) and text of a source, for matching forms."""

    def __init__(self, text, fmt):
        markup = formats.normalize_bikeshed(text) if fmt == "bikeshed" else text
        self.markup = markup.split("\n")
        self.text = [formats.plain_text(line) for line in self.markup]
        self.in_algorithm = set()
        for r in regions(self.markup):
            if r["kind"] == "algorithm":
                self.in_algorithm.update(range(r["start"], r["end"] + 1))

    def matches(self, forms, start, end, skip=()):
        """Yield (form, line, snippet) for forms starting on lines start..end not in SKIP."""
        for kind in ("markup", "text"):
            lines = getattr(self, kind)[start - 1:end]
            joined = "\n".join(lines)
            offsets = [0]
            for line in lines:
                offsets.append(offsets[-1] + len(line) + 1)
            for form in forms:
                if form["match"] != kind:
                    continue
                for m in form["regex"].finditer(joined):
                    line_no = start + bisect.bisect_right(offsets, m.start()) - 1
                    if form.get("scope") == "algorithm" and line_no not in self.in_algorithm:
                        continue
                    if line_no not in skip:
                        yield form, line_no, re.sub(r"\s+", " ", m.group(0))


def count_forms(forms, lines, fmt):
    """Count Legacy/Obsolete matches in a list of raw source lines."""
    if not lines:
        return 0
    views = Views("\n".join(lines), fmt)
    return sum(1 for _ in views.matches(forms, 1, len(lines)))


# --- Regions and the change -----------------------------------------------------------------

def regions(lines):
    """Return regions as dicts with kind, start, end (1-based, inclusive) and label."""
    headings = [i + 1 for i, line in enumerate(lines) if HEADING.match(line)]
    result = []
    for n, start in enumerate(headings):
        end = headings[n + 1] - 1 if n + 1 < len(headings) else len(lines)
        label = formats.plain_text(lines[start - 1]).strip().lstrip("#").strip()
        result.append({"kind": "section", "start": start, "end": end, "label": label})
    for i, line in enumerate(lines):
        if not ALGO_START.search(line):
            continue
        depth, end = 0, len(lines)
        for j in range(i, len(lines)):
            depth += len(DIV_OPEN.findall(lines[j])) - len(DIV_CLOSE.findall(lines[j]))
            if depth <= 0:
                end = j + 1
                break
        head = "\n".join(lines[i:min(end, i + 6)])
        dfn = DFN.search(head)
        name = formats.plain_text(dfn.group(1)).strip() if dfn else f"at line {i + 1}"
        section = next((r["label"] for r in reversed(result)
                        if r["kind"] == "section" and r["start"] <= i + 1 <= r["end"]), "")
        label = f"algorithm {name}" + (f" in {section}" if section else "")
        result.append({"kind": "algorithm", "start": i + 1, "end": end, "label": label})
    return result


def parse_hunks(diff):
    """Return (added head line numbers, [(head position, non-blank lines removed)]) from a -U0
    diff."""
    added, removals, position = set(), [], None
    for line in diff.splitlines():
        m = HUNK.match(line)
        if m:
            new_start = int(m.group(3))
            new_count = int(m.group(4)) if m.group(4) is not None else 1
            added.update(range(new_start, new_start + new_count))
            # With no added lines, git gives the line before the removal; count it as there.
            position = new_start if new_count else max(new_start, 1)
        elif position is not None and line.startswith("-") and line[1:].strip():
            removals.append((position, 1))
    return added, removals


def text_lines(lines):
    """Return the 1-based numbers of lines with spec text: not blank, not only an HTML comment."""
    result, in_comment = set(), False
    for n, line in enumerate(lines, 1):
        rest, text = line, False
        while rest:
            if in_comment:
                end = rest.find("-->")
                if end < 0:
                    break
                rest, in_comment = rest[end + 3:], False
            else:
                start = rest.find("<!--")
                if rest[:start if start >= 0 else len(rest)].strip():
                    text = True
                if start < 0:
                    break
                rest, in_comment = rest[start + 4:], True
        if text:
            result.add(n)
    return result


def measure(region, lines, added, removals):
    """Return (non-blank lines added, removed, region size at base, share edited)."""
    span = range(region["start"], region["end"] + 1)
    size = sum(1 for n in span if lines[n - 1].strip())
    plus = sum(1 for n in span if n in added and lines[n - 1].strip())
    minus = sum(count for pos, count in removals if region["start"] <= pos <= region["end"])
    base_size = size - plus + minus
    return plus, minus, base_size, (plus + minus) / (size + minus) if size + minus else 0


# --- Open PRs -------------------------------------------------------------------------------

def infer_repo(cwd, network=True):
    remotes = git(cwd, "remote", "-v", check=False).split("\n")
    by_name = {}
    for line in remotes:
        parts = line.split()
        if len(parts) >= 2:
            m = GITHUB_REMOTE.search(parts[1])
            if m:
                by_name.setdefault(parts[0], f"{m.group(1)}/{m.group(2)}")
    for name in ("upstream", "origin", *by_name):
        if name in by_name and not network:
            return by_name[name]
        if name in by_name:
            result = subprocess.run(
                ["gh", "api", f"repos/{by_name[name]}", "--jq", ".parent.full_name // .full_name"],
                capture_output=True, text=True)
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
            return by_name[name]
    return None


def cache_dir(repo):
    root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    path = root / "spec-review" / "open-prs" / repo
    path.mkdir(parents=True, exist_ok=True)
    return path


def fetch_open_prs(repo):
    """Return [(number, title, diff or None)] for the repo's open PRs, using the disk cache."""
    result = subprocess.run(["gh", "pr", "list", "-R", repo, "--state", "open", "--limit", "1000",
                             "--json", "number,title,headRefOid"], capture_output=True, text=True)
    if result.returncode != 0:
        base_compare.fail(f"gh pr list -R {repo}: {result.stderr.strip()} (use --offline to skip)")
    prs = json.loads(result.stdout)
    directory = cache_dir(repo)
    wanted = {f"{p['number']}-{p['headRefOid']}.diff" for p in prs}
    for stale in directory.glob("*.diff"):
        if stale.name not in wanted:
            stale.unlink()

    def diff(pr):
        path = directory / f"{pr['number']}-{pr['headRefOid']}.diff"
        if not path.exists():
            out = subprocess.run(["gh", "pr", "diff", str(pr["number"]), "-R", repo],
                                 capture_output=True, text=True, encoding="utf-8",
                                 errors="replace")
            if out.returncode != 0:
                return pr, None
            path.write_text(out.stdout, encoding="utf-8")
        return pr, path.read_text(encoding="utf-8", errors="replace")

    with ThreadPoolExecutor(max_workers=8) as pool:
        return [(p["number"], p["title"], p["headRefOid"], d) for p, d in pool.map(diff, prs)]


def file_hunks(diff, repo_path):
    """Yield (removed, context, added) line lists per hunk of DIFF for REPO_PATH."""
    in_file, hunk = False, None
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            in_file = line.endswith(f" b/{repo_path}")
            if hunk:
                yield hunk
                hunk = None
            continue
        if not in_file:
            continue
        if line.startswith("@@"):
            if hunk:
                yield hunk
            hunk = ([], [], [])
        elif hunk is not None:
            if line.startswith("-") and not line.startswith("---"):
                hunk[0].append(line[1:])
            elif line.startswith("+") and not line.startswith("+++"):
                hunk[2].append(line[1:])
            elif line.startswith(" "):
                hunk[1].append(line[1:])
    if hunk:
        yield hunk


def find_region(lines, spec):
    """Return the region for --region: a heading id (with subsections) or START-END."""
    m = re.fullmatch(r"(\d+)-(\d+)", spec)
    if m:
        start, end = int(m.group(1)), min(int(m.group(2)), len(lines))
        return {"kind": "lines", "start": start, "end": end, "label": f"lines {start}-{end}"}
    ident = re.compile(r"""\bid=["']?%s(?=["'\s>])|\{#%s\}""" % (re.escape(spec), re.escape(spec)))
    for i, line in enumerate(lines):
        if HEADING.match(line) and (ident.search(line) or (
                not re.search(r"\bid=|\{#", line) and slug(line) == spec)):
            level = heading_level(line)
            end = next((j for j in range(i + 1, len(lines))
                        if HEADING.match(lines[j]) and heading_level(lines[j]) <= level),
                       len(lines))
            label = formats.plain_text(line).strip().lstrip("#").strip()
            label = re.sub(r"\s*\{#[^}]*\}$", "", label)
            return {"kind": "section", "start": i + 1, "end": end, "label": label}
    base_compare.fail(f"no heading with id {spec!r}")


def slug(heading):
    """The id Wattsi and Bikeshed generate for a heading without one."""
    text = formats.plain_text(heading).strip().lstrip("#").strip().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def heading_level(line):
    m = re.match(r"\s*(?:<h([2-6])|(#{2,6})\s)", line)
    return int(m.group(1)) if m.group(1) else len(m.group(2))


def local_branches(cwd, repo_path, head_ref, pr=None, pr_head=None):
    """Yield (branch, all commits Editorial:, diff) for local branches with changes to the file
    not in HEAD_REF, leaving out the PR's own branches."""
    current = git(cwd, "rev-parse", head_ref).strip()
    own = re.compile(r"(?:^|[/-])(?:pr-?)?%d(?:$|/)" % pr) if pr else None
    refs = git(cwd, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads")
    for line in refs.splitlines():
        name, sha = line.rsplit(" ", 1)
        if sha in (current, pr_head) or (own and own.search(name)):
            continue
        if pr_head and subprocess.run(["git", "-C", str(cwd), "merge-base", "--is-ancestor",
                                       pr_head, sha], capture_output=True).returncode == 0:
            continue  # builds on the PR under review
        merge_base = git(cwd, "merge-base", sha, current, check=False).strip()
        if not merge_base or merge_base == sha:
            continue
        diff = git(cwd, "diff", "--no-color", "--no-ext-diff", merge_base, sha, "--",
                   ":(top)" + repo_path, check=False)
        if diff:
            subjects = git(cwd, "log", "--format=%s", f"{merge_base}..{sha}").splitlines()
            yield name, bool(subjects) and all(t.startswith(EDITORIAL) for t in subjects), diff


def scan(sources, lines, regions_of_interest, forms, fmt):
    """Return {region id: ({name: title} blocking, {name: title} touching)}.

    SOURCES are (name, title, editorial, hunks). A source modernizes a region when it's
    editorial and, with a data file, removes more Legacy forms there than it adds."""
    counts = {}
    for line in lines:
        if len(line.strip()) >= 12:
            counts[line.strip()] = counts.get(line.strip(), 0) + 1
    where = {line.strip(): n for n, line in enumerate(lines, 1) if counts.get(line.strip()) == 1}
    present = {line.strip() for line in lines}
    found = {}
    for name, title, editorial, hunks in sources:
        added = [s.strip() for h in hunks for s in h[2] if len(s.strip()) >= 12]
        removed_all = [s.strip() for h in hunks for s in h[0] if len(s.strip()) >= 12]
        if added and sum(s in present for s in added) >= 0.9 * len(added) or (
                not added and removed_all and not any(s in present for s in removed_all)):
            continue  # already in the head (e.g. squash-merged and edited since)
        for removed, context, new in hunks:
            at = [where[s.strip()] for s in removed + context if s.strip() in where]
            # Two lines, so one stale line that happens to be unique now doesn't count.
            hit = [r for r in regions_of_interest
                   if sum(1 for n in at if r["start"] <= n <= r["end"]) >= 2]
            if not hit:
                continue
            modernizes = editorial and (not forms or count_forms(forms, removed, fmt) >
                                        count_forms(forms, new, fmt))
            for r in hit:
                blocking, touching = found.setdefault(id(r), ({}, {}))
                touching[name] = title
                if modernizes:
                    blocking[name] = title
    return found


# --- Main -----------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path, help="spec source file, tracked by git")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--base", metavar="REV",
                      help="the change's base (a PR's base commit, a commit's parent)")
    mode.add_argument("--region", metavar="ID|START-END",
                      help="a heading id, explicit or generated from its text (subsections "
                           "included), or a line range of FILE as a whole (not a split file)")
    parser.add_argument("--head", metavar="REV", help="the head (default: working tree)")
    parser.add_argument("--legacy", type=Path, help="Legacy forms data file (default: the "
                        "profile's, from the repo's GitHub remote)")
    parser.add_argument("--repo", help="OWNER/REPO for open PRs (default: from the remotes)")
    parser.add_argument("--pr", type=int, help="the PR under review, left out of open PRs")
    parser.add_argument("--offline", action="store_true", help="skip open PRs")
    parser.add_argument("--no-branches", action="store_true", help="skip local branches")
    parser.add_argument("--threshold", type=float, default=0.5,
                        help="share of a region the change must edit (default 0.5)")
    parser.add_argument("--short", type=int, default=30,
                        help="algorithms with up to this many lines of spec text (not blank or "
                             "only a comment) are candidates when edited at all (default 30; 0 "
                             "turns this off)")
    parser.add_argument("--min-lines", type=int, default=8,
                        help="ignore regions smaller than this at base (default 8)")
    args = parser.parse_args(argv)

    path = args.file
    cwd = path.resolve().parent
    if args.head:
        head_text = git(cwd, "show", f"{args.head}:./{path.name}")
    else:
        head_text = path.read_text(encoding="utf-8", errors="replace")
    fmt = formats.detect(path, head_text)
    lines = head_text.split("\n")

    repo = args.repo or infer_repo(cwd, network=not args.offline)
    legacy = args.legacy
    if legacy is None and repo:
        candidate = SKILL_DIR / "profiles" / f"{repo}.legacy.json"
        legacy = candidate if candidate.exists() else None
    forms = load_forms(legacy, fmt) if legacy else []
    views = Views(head_text, fmt) if forms else None

    if args.base:
        if args.head:
            commit = git(cwd, "merge-base", args.base, args.head).strip()
            diff = git(cwd, "diff", "-U0", "--no-color", "--no-ext-diff", commit, args.head,
                       "--", path.name)
        else:
            commit = base_compare.resolve_base(args.base, path)
            base_compare.base_content(commit, path)  # checks that the file is tracked
            diff = git(cwd, "diff", "-U0", "--no-color", "--no-ext-diff", commit, "--",
                       path.name)
        added, removals = parse_hunks(diff)
        if not added and not removals:
            print(f"No changes to {path.name} since {commit[:12]}.")
            return 0
        touched, candidates = [], []
        spec_text = text_lines(lines)
        for region in regions(lines):
            plus, minus, base_size, share = measure(region, lines, added, removals)
            if not plus and not minus:
                continue
            region.update(plus=plus, minus=minus, share=share, forms=[])
            touched.append(region)
            short = region["kind"] == "algorithm" and sum(
                1 for n in range(region["start"], region["end"] + 1) if n in spec_text) <= args.short
            if not short and (share < args.threshold or base_size < args.min_lines):
                continue
            if forms:
                region["forms"] = list(views.matches(forms, region["start"], region["end"], added))
                if not region["forms"]:
                    continue
            candidates.append(region)
        sections = [r for r in candidates if r["kind"] == "section"]
        candidates = [r for r in candidates if r["kind"] == "section" or not any(
            s["start"] <= r["start"] and r["end"] <= s["end"] for s in sections)]
        in_added = []
        if forms:
            ordered = sorted(added)
            ranges, start = [], None
            for i, n in enumerate(ordered):
                if start is None:
                    start = n
                if i + 1 == len(ordered) or ordered[i + 1] != n + 1:
                    ranges.append((start, n))
                    start = None
            sections = [r for r in touched if r["kind"] == "section"]
            for a, b in ranges:
                for hit in views.matches(forms, a, b):
                    form, line_no, snippet = hit
                    if form.get("name"):
                        # A name already used in unchanged lines nearby is carried over.
                        r = next((r for r in sections if r["start"] <= line_no <= r["end"]), None)
                        unchanged = " ".join(views.markup[n - 1] for n in
                                             range(r["start"], r["end"] + 1)
                                             if n not in added) if r else ""
                        if snippet in re.sub(r"\s+", " ", unchanged):
                            continue
                    in_added.append(hit)
        what = f"changes since {commit[:12]}"
    else:
        region = find_region(lines, args.region)
        region["forms"] = list(views.matches(forms, region["start"], region["end"])) if forms \
            else []
        touched = candidates = [region]
        in_added = []
        what = f"region {region['label']} (lines {region['start']}-{region['end']})"

    found, unreadable, pr_head = {}, 0, None
    sources = []
    repo_path = git(cwd, "rev-parse", "--show-prefix").strip() + path.name
    if not args.offline and repo:
        head_sha = git(cwd, "rev-parse", args.head or "HEAD").strip()
        for number, title, sha, pr_diff in fetch_open_prs(repo):
            if number == args.pr:
                pr_head = sha
            if number == args.pr or sha == head_sha:
                continue
            if pr_diff is None:
                unreadable += 1
                continue
            sources.append((f"#{number}", title, title.startswith(EDITORIAL),
                            list(file_hunks(pr_diff, repo_path))))
    if not args.no_branches:
        for name, editorial, branch_diff in local_branches(cwd, repo_path, args.head or "HEAD",
                                                           args.pr, pr_head):
            sources.append((f"branch {name}", None, editorial,
                            list(file_hunks(branch_diff, repo_path))))
    if sources:
        found = scan(sources, lines, touched, forms, fmt)

    def describe(items, limit=8):
        named = [f"{n} {safe(t)}" if t else n for n, t in sorted(items.items())]
        return "; ".join(named[:limit]) + (f"; and {len(named) - limit} more"
                                           if len(named) > limit else "")

    source = (legacy.relative_to(SKILL_DIR) if legacy and legacy.is_relative_to(SKILL_DIR)
              else legacy or "no data file, check by hand")
    prs = repo if repo and not args.offline else "not checked"
    print(f"{path.name} ({fmt}), {what}. Legacy forms: {source}. Open PRs: {prs}"
          + (f" ({unreadable} unreadable)" if unreadable else "")
          + (". Local branches: not checked" if args.no_branches else "") + ".")
    status = 0
    blocked = [r for r in touched if found.get(id(r), ({},))[0]]
    if blocked:
        status = 1
        print("\nBlocked: these modernize text here already; wait for them, don't redo it:")
        for r in blocked:
            print(f"- {r['label']} (lines {r['start']}-{r['end']}): {describe(found[id(r)][0])}")
    if candidates:
        heading = ("Candidates (at least {:.0%} edited, or a short algorithm edited, with Legacy "
                   "forms in unchanged lines):".format(args.threshold) if args.base
                   else "Legacy and Obsolete forms:")
        status = 1
        print("\n" + heading)
        for r in candidates:
            extent = (f", {r['share']:.0%} edited, +{r['plus']} -{r['minus']}" if args.base
                      else "")
            print(f"- {r['label']} (lines {r['start']}-{r['end']}{extent})")
            groups = {}
            for form, line_no, snippet in r["forms"]:
                groups.setdefault((form["rule"], form["tier"]), []).append((line_no, snippet))
            if not groups and forms:
                print("  none found")
            for (rule, tier), hits in sorted(groups.items(), key=lambda g: -len(g[1])):
                examples = ", ".join(f"line {n}: {safe(s, 60)}" for n, s in hits[:2])
                print(f"  {rule} {tier} x{len(hits)}, e.g. {examples}")
            blocking, touching = found.get(id(r), ({}, {}))
            touching = {n: t for n, t in touching.items() if n not in blocking}
            if touching:
                print(f"  Conflicts: {describe(touching)}")
    if in_added:
        status = 1
        print("\nLegacy forms in added lines (for the editorial pass; rewritten text uses the "
              "Modern form, a step added to a Legacy algorithm may match it):")
        grouped = {}
        for form, line_no, snippet in sorted(in_added, key=lambda h: h[1]):
            grouped.setdefault((form["rule"], form["tier"], snippet), []).append(line_no)
        for (rule, tier, snippet), at in list(grouped.items())[:15]:
            where = ", ".join(map(str, at[:5])) + (f" and {len(at) - 5} more" if len(at) > 5
                                                    else "")
            print(f"  {rule} {tier} {safe(snippet, 60)}: line{'s' if len(at) > 1 else ''} {where}")
        if len(grouped) > 15:
            print(f"  and {len(grouped) - 15} more forms")
    if not status:
        print(f"\nNothing to report: {len(touched)} regions edited, none a candidate, nothing "
              "modernizing them.")
    return status


if __name__ == "__main__":
    sys.exit(main())
