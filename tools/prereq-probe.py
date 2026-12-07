#!/usr/bin/env python3
"""prereq-probe: list symbols a patch uses but the target tree does not define.

Scans a patch's added lines for C identifiers that look like macro/function
references, then checks which of them have no definition anywhere in the
target tree. The output is a mechanical candidate list - it does NOT prove a
symbol is a missing prerequisite (some identifiers are new names this very
patch defines, or local variables). Interpret with merge-conflict-triage.

Optional aid for the "missing prerequisite" conflict class: run it when an
apply fails or before adapting, instead of hand-grepping each symbol.

Output JSON shape:
  {
    "tool": "prereq-probe",
    "patch": "0012-....patch",
    "undefined_symbols": ["CPACR_ELx_E0POE", ...],
    "checked": 87,
    "result_file": ".backport/prereq-0001.json"
  }
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# identifiers referenced in added code (calls, macro uses)
IDENT_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]{2,}\b")

# C keywords / common non-symbol tokens to ignore
IGNORE = {
    "if", "else", "for", "while", "return", "switch", "case", "break",
    "continue", "goto", "sizeof", "static", "inline", "const", "struct",
    "union", "enum", "void", "int", "long", "short", "char", "unsigned",
    "signed", "bool", "true", "false", "NULL", "defined", "ifdef", "ifndef",
    "endif", "include", "define", "pragma", "the", "this", "that", "with",
    "from", "into", "and", "not", "are", "can", "new", "old", "add", "use",
}

# heuristics: all-caps-with-underscores look like macros; snake_case like funcs
MACRO_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def repo_root(path: str) -> Path:
    return Path(git(Path(path), "rev-parse", "--show-toplevel").strip())


def next_result_path(root: Path) -> Path:
    evidence = root / ".backport"
    evidence.mkdir(exist_ok=True)
    numbers = [
        int(p.name[len("prereq-"):-len(".json")])
        for p in evidence.glob("prereq-*.json")
        if p.name[len("prereq-"):-len(".json")].isdigit()
    ]
    return evidence / f"prereq-{max(numbers, default=0) + 1:04d}.json"


def extract_added_identifiers(patch_text: str) -> set[str]:
    """Identifiers appearing on '+' lines (added code), excluding the patch's
    own definitions ('+ #define X' defines X rather than uses it)."""
    uses: set[str] = set()
    defs: set[str] = set()
    for line in patch_text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        body = line[1:]
        m = re.match(r"\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)", body)
        if m:
            defs.add(m.group(1))
        for ident in IDENT_RE.findall(body):
            if ident not in IGNORE and not ident.islower():
                uses.add(ident)
    return uses - defs


def symbol_defined(root: Path, symbol: str) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(root), "grep", "-q", "--fixed-strings", "--word-regexp",
         "-I", symbol, "--"] + ["arch/", "include/", "drivers/", "mm/", "kernel/"],
        text=True, capture_output=True, timeout=60,
    )
    return proc.returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "example:\n"
            "  python3 tools/prereq-probe.py --repo . --patch patches/0012-enable-poe.patch\n"
            "writes <repo>/.backport/prereq-NNNN.json (auto-numbered) and prints the payload.\n"
            "candidates are mechanical only: verify each against the patch context before\n"
            "treating it as a missing prerequisite (INV-6 classification still applies)."
        ),
    )
    parser.add_argument("--repo", default=".")
    parser.add_argument("--patch", required=True)
    parser.add_argument("--result", help="override result path")
    args = parser.parse_args(argv)

    try:
        root = repo_root(args.repo)
    except RuntimeError as exc:
        print(json.dumps({"tool": "prereq-probe", "outcome": "ERROR", "error": str(exc)}))
        return 2

    try:
        patch_text = Path(args.patch).read_text(encoding="utf-8")
    except OSError as exc:
        print(json.dumps({"tool": "prereq-probe", "outcome": "ERROR", "error": f"cannot read {args.patch}: {exc}"}))
        return 2

    uses = extract_added_identifiers(patch_text)
    undefined: list[str] = []
    for symbol in sorted(uses):
        if not symbol_defined(root, symbol):
            undefined.append(symbol)

    result_path = Path(args.result).resolve() if args.result else next_result_path(root)
    payload = {
        "tool": "prereq-probe",
        "patch": str(Path(args.patch).resolve()),
        "undefined_symbols": undefined,
        "checked": len(uses),
        "hint": (
            "each symbol has no definition in the target tree. For system-register "
            "fields check arch/arm64/tools/sysreg first (generated headers); for "
            "helpers check whether an earlier upstream commit defines them "
            "(missing-prerequisite class, INV-6). Names defined later in the same "
            "series are expected here if earlier patches are not applied yet."
        ),
        "result_file": str(result_path),
    }
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
