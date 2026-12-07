#!/usr/bin/env python3
"""symbol-lookup: cached symbol lookup for backport work.

Searches the target tree for a symbol definition (macro, function, struct,
enum) and caches every result in <repo>/.backport/symbol-cache.json so a
repeated lookup costs one JSON read instead of another grep sweep.

Optional audit aid - agents may also grep directly. This tool exists to cut
the redundant-search pattern commonly seen in long sessions (the same symbol
grepped 10+ times because nothing remembered the earlier result).

Output JSON shape:
  {
    "tool": "symbol-lookup",
    "symbol": "CPACR_ELx_E0POE",
    "cached": false,
    "found": true,
    "hits": [{"file": "arch/arm64/include/asm/sysreg.h", "line": 42, "text": "..."}],
    "hint": "..." | null,
    "result_file": ".backport/symbol-cache.json"
  }

Hints are mechanical only:
  - not found under arch/ or include/ -> "may need a local define or an
    upstream prerequisite commit (INV-6); do not hand-define sysreg fields
    that are generated from arch/arm64/tools/sysreg"
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SYMBOL_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")

SEARCH_ROOTS = ("arch/", "include/", "drivers/", "mm/", "kernel/", "tools/")


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def repo_root(path: str) -> Path:
    return Path(git(Path(path), "rev-parse", "--show-toplevel").strip())


def cache_path(root: Path) -> Path:
    return root / ".backport" / "symbol-cache.json"


def load_cache(root: Path) -> dict:
    try:
        data = json.loads(cache_path(root).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_cache(root: Path, cache: dict) -> None:
    cache_path(root).parent.mkdir(parents=True, exist_ok=True)
    cache_path(root).write_text(
        json.dumps(cache, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def search_symbol(root: Path, symbol: str, limit: int) -> list[dict]:
    """Grep tracked files for the symbol as a whole word; return top hits."""
    hits: list[dict] = []
    try:
        proc = subprocess.run(
            [
                "git", "-C", str(root), "grep", "-n", "--fixed-strings",
                "--word-regexp", "-I", symbol, "--"] + list(SEARCH_ROOTS),
            text=True, capture_output=True, timeout=60,
        )
    except subprocess.TimeoutExpired:
        return []
    for line in proc.stdout.splitlines():
        if ":" not in line:
            continue
        rel, lineno, text = line.split(":", 2)
        hits.append({"file": rel, "line": int(lineno), "text": text.strip()[:200]})
        if len(hits) >= limit:
            break
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python3 tools/symbol-lookup.py --repo . --symbol CPACR_ELx_E0POE\n"
            "  python3 tools/symbol-lookup.py --repo . --symbol POR_EL0 --limit 5\n"
            "  python3 tools/symbol-lookup.py --repo . --symbol FOO --refresh   # ignore cache\n"
            "every result is cached in <repo>/.backport/symbol-cache.json; repeat\n"
            "lookups answer from the cache (\"cached\": true) instead of re-grepping.\n"
            "optional aid: plain grep works too - use this to avoid repeated searches."
        ),
    )
    parser.add_argument("--repo", default=".")
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--limit", type=int, default=10, help="max hits recorded")
    parser.add_argument("--refresh", action="store_true", help="ignore and overwrite any cached entry")
    args = parser.parse_args(argv)

    try:
        root = repo_root(args.repo)
    except RuntimeError as exc:
        print(json.dumps({"tool": "symbol-lookup", "outcome": "ERROR", "error": str(exc)}))
        return 2

    if not SYMBOL_RE.fullmatch(args.symbol):
        print(json.dumps({
            "tool": "symbol-lookup", "outcome": "ERROR",
            "error": f"--symbol must be a C identifier, got {args.symbol!r}",
        }))
        return 2

    cache = load_cache(root)
    key = args.symbol
    if not args.refresh and key in cache:
        payload = {
            "tool": "symbol-lookup",
            "symbol": key,
            "cached": True,
            **cache[key],
            "result_file": str(cache_path(root).relative_to(root)),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    hits = search_symbol(root, key, args.limit)
    hint = None
    if not hits:
        hint = (
            "no definition found in tracked sources; it may need a local define "
            "(INV-6: label it as local prerequisite repair) or an upstream "
            "prerequisite commit. If it looks like a system register field "
            "(e.g. *_EL1, *_ELx), check arch/arm64/tools/sysreg - such fields are "
            "auto-generated; hand-defining them in headers conflicts with the generator."
        )
    entry = {"found": bool(hits), "hits": hits, "hint": hint}
    cache[key] = entry
    save_cache(root, cache)

    payload = {
        "tool": "symbol-lookup",
        "symbol": key,
        "cached": False,
        "found": bool(hits),
        "hits": hits,
        "hint": hint,
        "result_file": str(cache_path(root).relative_to(root)),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
