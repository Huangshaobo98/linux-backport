#!/usr/bin/env python3
"""upstream-diff-hint: targeted upstream-vs-target comparison for one file.

When a patch conflicts because the target file predates (or diverged from)
the upstream version, hand-reading both files repeatedly wastes tokens. This
tool diffs the same path between the mainline checkout and the target tree,
restricted to the symbols a patch touches, and summarizes mechanically:

  - upstream-only definitions (structs, macros, functions present upstream
    but missing in target)
  - target-only definitions
  - line ranges of first divergence

Optional aid - run it once for a conflicting patch's file instead of reading
both files 10+ times. It reports facts; semantic interpretation stays with
the agent (merge-conflict-triage).

Output JSON shape:
  {
    "tool": "upstream-diff-hint",
    "path": "arch/arm64/kernel/signal.c",
    "upstream_ref": "mainline",
    "target_ref": "HEAD",
    "upstream_only_symbols": ["fpmr_context", ...],
    "target_only_symbols": [...],
    "diverge_line_target": 486,
    "summary": "..."
  }
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

DEFINITION_RE = re.compile(
    r"^(?:static\s+|asmlinkage\s+|const\s+)*"
    r"(?:int|void|long|bool|size_t|ssize_t|u\d+|s\d+|unsigned\s+long|char)\s+"
    r"([a-zA-Z_][a-zA-Z0-9_]*)\s*\("
)
STRUCT_RE = re.compile(r"^struct\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\{")
MACRO_RE = re.compile(r"^#define\s+([A-Z][A-Z0-9_]{2,})")


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def repo_root(path: str) -> Path:
    return Path(git(Path(path), "rev-parse", "--show-toplevel").strip())


def read_file_at(root: Path, ref: str, path: str) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(root), "show", f"{ref}:{path}"],
        text=True, capture_output=True,
    )
    return proc.stdout if proc.returncode == 0 else None


def extract_definitions(text: str) -> dict[str, int]:
    """Map definition name -> first line number."""
    out: dict[str, int] = {}
    for lineno, line in enumerate(text.splitlines(), start=1):
        m = MACRO_RE.match(line) or STRUCT_RE.match(line) or DEFINITION_RE.match(line)
        if m and m.group(1) not in out:
            out[m.group(1)] = lineno
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "example:\n"
            "  python3 tools/upstream-diff-hint.py --repo . \\\n"
            "      --mainline-root /path/to/upstream \\\n"
            "      --path arch/arm64/kernel/signal.c\n"
            "compares <mainline-ref>:PATH against <target-ref>:PATH in the --repo tree,\n"
            "listing definitions unique to each side and the first divergence line.\n"
            "facts only: decide adaptation semantics yourself."
        ),
    )
    parser.add_argument("--repo", default=".", help="target repository")
    parser.add_argument("--mainline-root", required=True,
                        help="checkout of the upstream/mainline tree")
    parser.add_argument("--mainline-ref", default="HEAD",
                        help="ref inside mainline tree (default HEAD)")
    parser.add_argument("--target-ref", default="HEAD",
                        help="ref inside --repo (default HEAD)")
    parser.add_argument("--path", required=True,
                        help="file path relative to both trees")
    args = parser.parse_args(argv)

    try:
        root = repo_root(args.repo)
        ml_root = repo_root(args.mainline_root)
        mainline_text = (
            read_file_at(ml_root, args.mainline_ref, args.path)
            if args.mainline_ref != "WORKTREE"
            else (ml_root / args.path).read_text(encoding="utf-8")
        )
        target_text = (
            read_file_at(root, args.target_ref, args.path)
            if args.target_ref != "WORKTREE"
            else (root / args.path).read_text(encoding="utf-8")
        )
    except (RuntimeError, OSError) as exc:
        print(json.dumps({"tool": "upstream-diff-hint", "outcome": "ERROR",
                          "error": str(exc)}))
        return 2

    if mainline_text is None:
        print(json.dumps({"tool": "upstream-diff-hint", "outcome": "ERROR",
                          "error": f"{args.path} not found in mainline {args.mainline_ref}"}))
        return 2
    if target_text is None:
        print(json.dumps({"tool": "upstream-diff-hint", "outcome": "ERROR",
                          "error": f"{args.path} not found in target {args.target_ref}"}))
        return 2

    ml_defs = extract_definitions(mainline_text)
    tgt_defs = extract_definitions(target_text)

    upstream_only = sorted(set(ml_defs) - set(tgt_defs))
    target_only = sorted(set(tgt_defs) - set(ml_defs))

    # first divergence via sequence matcher on lines
    sm = SequenceMatcher(None, mainline_text.splitlines(), target_text.splitlines(), autojunk=False)
    diverge_line = None
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            diverge_line = {"target": j1 + 1, "mainline": i1 + 1}
            break

    payload = {
        "tool": "upstream-diff-hint",
        "path": args.path,
        "mainline_ref": f"{args.mainline_root}@{args.mainline_ref}",
        "target_ref": args.target_ref,
        "upstream_only_definitions": [
            {"name": n, "mainline_line": ml_defs[n]} for n in upstream_only
        ],
        "target_only_definitions": [
            {"name": n, "target_line": tgt_defs[n]} for n in target_only
        ],
        "first_divergence": diverge_line,
        "hint": (
            "definitions listed as upstream-only are candidates for what the "
            "conflicting patch expects but your tree lacks. Verify each against "
            "the patch diff before adapting; do not blindly port them all."
        ),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
