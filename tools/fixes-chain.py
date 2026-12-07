#!/usr/bin/env python3
"""Deterministic follow-up-fix and dependency discovery from commit tags.

Two modes:

1. missing-fixups: scan an upstream commit range for commits whose message
   references a commit that already EXISTS in the target tree while the
   fixing commit itself does not. Two reference signals are used, strongest
   first:

   - ``Fixes: <sha>`` tags (the canonical signal)
   - bare hash mentions in the body: fixers who never wrote a tag but only
     cite the bug-introducing commit's short/full hash in prose. These are
     weaker candidates (signal=hash-mention) and never conclusions.

   The results are mechanical candidates for follow-up fix rounds - present
   them to the user for selection (requirement-clarification F6); never apply
   without confirmation.

2. deps: for one upstream commit, collect its transitive prerequisite
   closure from ``Stable-dep-of:`` and ``Fixes:`` relationships declared
   in upstream messages (the same signal stable tooling uses).

Both modes are facts-only: tag presence is a strong hint, not semantic
proof (INV-1). Candidates still need chain-inference review.

Evidence lands canonically in `<repo>/.backport/fixes-scan-NNNN.json`
when --repo is given.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

FIXES_RE = re.compile(r"^Fixes:[ \t]+([0-9a-f]{7,40})", re.MULTILINE)
DEP_RE = re.compile(r"^Stable-dep-of:[ \t]+([0-9a-f]{7,40})", re.MULTILINE)
# Bare hash mentions in prose (short hashes upstream are conventionally >= 12
# chars; shorter hex strings are too collision-prone to be evidence).
HASH_MENTION_RE = re.compile(r"\b([0-9a-f]{12,40})\b")

# v2: missing-fixups candidates carry a `signal` field and hash-mention rows
# use `mentions` instead of `fixes` (shape change from the v1 tag-only rows).
SCHEMA_VERSION = 2


def die(msg: str, code: int = 2) -> None:
    print(f"fixes-chain: {msg}", file=sys.stderr)
    raise SystemExit(code)


def git(root: Path | None, *argv: str) -> str:
    cmd = ["git"] + (["-C", str(root)] if root else []) + list(argv)
    proc = subprocess.run(cmd, text=True, capture_output=True)
    if proc.returncode:
        die(f"git {' '.join(argv[:3])}… failed: {(proc.stderr or '').strip()[:200]}")
    return proc.stdout


def next_evidence_path(repo: Path) -> Path:
    d = repo / ".backport"
    d.mkdir(exist_ok=True)
    existing = [p.name for p in d.glob("fixes-scan-*.json")]
    nums = [int(n[len("fixes-scan-"):-5]) for n in existing if n[len("fixes-scan-"):-5].isdigit()]
    return d / f"fixes-scan-{max(nums, default=0) + 1:04d}.json"


def parse_range(upstream: Path, rng: str) -> list[dict[str, object]]:
    # trailing %x00 makes every record end with NUL before git's newline,
    # giving an unambiguous "\x00\n" record separator
    out = git(upstream, "log", "--no-merges", "--reverse",
              "--format=%H%x00%an%x00%ae%x00%s%x00%b%x00", rng)
    commits = []
    for block in out.split("\x00\n"):
        parts = block.split("\x00")
        if len(parts) != 5 or not parts[0]:
            continue
        sha, an, ae, subj, body = parts
        fixes = FIXES_RE.findall(body)
        tagged = set(fixes) | set(DEP_RE.findall(body))
        # prose mentions of short/full hashes not already captured by a tag
        mentions = [h for h in HASH_MENTION_RE.findall(body) if h not in tagged]
        commits.append({
            "sha": sha, "author": f"{an} <{ae}>", "subject": subj,
            "fixes": fixes,
            "stable_dep_of": DEP_RE.findall(body),
            "mentions": mentions,
        })
    return commits


def commit_exists(repo: Path, sha: str) -> bool:
    return subprocess.run(
        ["git", "-C", str(repo), "cat-file", "-e", f"{sha}^{{commit}}"],
        capture_output=True,
    ).returncode == 0


def subject_in_tree(target: Path, upstream: Path, sha: str) -> str | None:
    """Return the target commit carrying this upstream subject, searched in
    the CURRENT branch ancestry only (remote-tracking refs often mirror
    upstream and would false-positive), else None."""
    subj = git(upstream, "log", "--format=%s", "-1", sha).strip()
    probe = git(
        target, "log", "HEAD", "--format=%H", "--fixed-strings", "--grep", subj,
    ).strip()
    return probe.splitlines()[0] if probe else None


def mode_missing_fixups(args: argparse.Namespace) -> dict[str, object]:
    upstream = Path(args.upstream).resolve()
    target = Path(args.check_tree).resolve() if args.check_tree else None
    commits = parse_range(upstream, args.range)
    candidates = []
    for c in commits:
        if args.paths and not file_touches(upstream, c["sha"], args.paths):
            continue
        found = False
        for fixed_sha in c["fixes"]:
            short = fixed_sha[:12]
            if not commit_exists(upstream, short):
                continue  # Fixes points outside this repo/history
            if target and not commit_exists(target, short):
                continue  # bug we cannot have: fixed code not present here
            already = None
            if target:
                already = subject_in_tree(target, upstream, c["sha"])
                if already:
                    found = True
                    break  # fix already carried
            candidates.append({
                "sha": c["sha"], "subject": c["subject"], "author": c["author"],
                "signal": "fixes-tag",
                "fixes": short,
                "already_in_target": already,
            })
            found = True
            break
        if found:
            continue
        # weaker signal: the body cites a commit's short/full hash in prose
        # without any Fixes:/Stable-dep-of: tag. Same existence filters apply;
        # the mention itself is never proof of a fix relationship.
        for mentioned in c["mentions"]:
            short = mentioned[:12]
            if not commit_exists(upstream, short):
                continue  # mention points outside this repo/history
            if target and not commit_exists(target, short):
                continue  # mentioned commit not present in the target tree
            already = None
            if target:
                already = subject_in_tree(target, upstream, c["sha"])
                if already:
                    break  # fix already carried
            candidates.append({
                "sha": c["sha"], "subject": c["subject"], "author": c["author"],
                "signal": "hash-mention",
                "mentions": short,
                "already_in_target": already,
            })
            break
    payload = {
        "tool": "fixes-chain",
        "schema_version": SCHEMA_VERSION,
        "mode": "missing-fixups",
        "source_repo": str(upstream),
        "range": args.range,
        "facts_only": True,
        "candidates": candidates,
        "note": ("mechanical candidates only; signal=hash-mention entries are "
                 "prose citations without a Fixes: tag and need extra review "
                 "before applying (F6: user selects)"),
    }
    return payload


def file_touches(upstream: Path, sha: str, paths: list[str]) -> bool:
    out = git(upstream, "show", "--name-only", "--format=", sha)
    touched = set(out.split())
    return any(t.startswith(tuple(p.rstrip("/") + "/" for p in paths)) or t in paths for t in touched)


def mode_deps(args: argparse.Namespace) -> dict[str, object]:
    upstream = Path(args.upstream).resolve()
    seen: list[str] = []
    frontier = [args.commit]
    depth = 0
    while frontier and depth < args.max_depth:
        nxt: list[str] = []
        for sha in frontier:
            full = git(upstream, "rev-parse", "--verify", "--quiet", sha + "^{commit}").strip()
            if not full or full in seen:
                continue
            seen.append(full)
            body = git(upstream, "log", "--format=%B", "-1", full)
            # explicit declarations first
            for dep in DEP_RE.findall(body):
                if dep not in seen:
                    nxt.append(dep)
            # Fixes: targets must exist before this commit anyway, but a fix
            # for a commit we carry implies we may want the fix itself too
            for fx in FIXES_RE.findall(body):
                fxr = git(upstream, "rev-parse", "--verify", "--quiet", fx[:12] + "^{commit}").strip()
                if fxr and fxr not in seen:
                    nxt.append(fxr)
        frontier = nxt
        depth += 1
    order = []
    for sha in seen:
        subj = git(upstream, "log", "--format=%s", "-1", sha).strip()
        order.append({"sha": sha, "subject": subj})
    return {
        "tool": "fixes-chain",
        # tool-wide contract version; bump applies to both modes so consumers
        # can read one version regardless of mode
        "schema_version": SCHEMA_VERSION,
        "mode": "deps",
        "source_repo": str(upstream),
        "commit": args.commit,
        "max_depth": args.max_depth,
        "facts_only": True,
        "closure_newest_first": order,
        "note": "tag-derived hints; verify semantic necessity per INV-1",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)

    mf = sub.add_parser("missing-fixups", help="find upstream fixes whose fixed commit exists in the target tree (Fixes: tags, plus bare hash mentions as weaker candidates)")
    mf.add_argument("--upstream", required=True, help="upstream kernel repo path")
    mf.add_argument("--range", required=True, help="upstream commit range, e.g. v6.7..v6.12")
    mf.add_argument("--check-tree", help="target tree; filters to bugs present there and dedupes carried fixes")
    mf.add_argument("--paths", nargs="*", help="restrict candidates to commits touching these paths")

    dp = sub.add_parser("deps", help="transitive Stable-dep-of/Fixes closure for one upstream commit")
    dp.add_argument("--upstream", required=True)
    dp.add_argument("--commit", required=True)
    dp.add_argument("--max-depth", type=int, default=10)

    common = parser.parse_args(argv)
    args = common

    if not hasattr(args, "upstream"):
        parser.error("missing mode")
    up = Path(args.upstream).resolve()
    if not (up / ".git").exists():
        die(f"--upstream is not a git repository: {up}")

    payload = mode_missing_fixups(args) if args.mode == "missing-fixups" else mode_deps(args)

    output = None
    if getattr(args, "check_tree", None):
        repo = Path(args.check_tree).resolve()
        dest = next_evidence_path(repo)
        payload["evidence_file"] = str(dest)
        dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        output = json.dumps({"tool": "fixes-chain", "mode": args.mode,
                             "candidates": len(payload.get("candidates", [])),
                             "evidence_file": str(dest)})
    elif args.mode == "deps":
        output = json.dumps(payload, indent=2, ensure_ascii=False)
    else:
        output = json.dumps(payload, indent=2, ensure_ascii=False)

    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
