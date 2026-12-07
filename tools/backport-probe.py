#!/usr/bin/env python3
"""backport-probe: deterministic aggregate conflict probe for Linux backport series.

Replays a patch series in a clean temporary worktree starting from a given
baseline, records per-patch apply status plus the mechanical conflict evidence
(conflicting files, hunk symbols), buckets failures by top-level path family,
and emits structured JSON. The agent interprets the JSON and decides semantics;
this tool never classifies meaning by itself.

Output JSON shape (versioned):

{
  "version": 1,
  "tool": "backport-probe",
  "base": "<baseline commit>",
  "series": ["<patch file>", ...],
  "ok": true,
  "patches": [
    {
      "index": 1,
      "patch": "002-foo.patch",
      "status": "applied" | "conflict" | "error",
      "files": ["net/foo.c"],
      "symbols": ["foo_init"],
      "buckets": ["net-core"],
      "reason": "short human hint from apply stderr" | null
    }
  ],
  "conflicts": [
    {
      "patch": "002-foo.patch",
      "index": 1,
      "bucket": "net-core",
      "files": ["net/foo.c"],
      "symbols": ["foo_init"],
      "hint": "<parsed apply failure line>"
    }
  ]
}

Exit code 0 on success even when conflicts exist (conflicts are evidence,
not errors). Non-zero on usage errors or probe infrastructure failures.

The result is workflow evidence: by default it is written into the
repository's canonical evidence directory `<repo>/.backport/` as an
auto-numbered `probe-NNNN.json`, and also printed to stdout. Evidence kept
outside the repository triggers an `evidence_warning`.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = 1

BUCKET_ALIASES = [
    ("arch/arm64/kvm", "arm64-kvm"),
    ("arch/arm64", "arm64"),
    ("arch/", "arch"),
    ("block/", "block"),
    ("drivers/dma", "dma"),
    ("drivers/iommu", "iommu"),
    ("drivers/gpu", "gpu"),
    ("drivers/net", "net-drivers"),
    ("drivers/", "drivers"),
    ("fs/", "fs"),
    ("kernel/bpf", "bpf"),
    ("kernel/sched", "sched"),
    ("kernel/", "kernel"),
    ("mm/", "mm"),
    ("net/", "net-core"),
    ("security/", "security"),
    ("sound/", "sound"),
    ("tools/", "tools"),
    ("virt/", "virt"),
]


def run(cmd, cwd=None, input_text=None):
    """Run a command, return (exitcode, stdout, stderr)."""
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        input=input_text,
    )
    return proc.returncode, proc.stdout, proc.stderr


def bucket_for(path):
    for prefix, name in BUCKET_ALIASES:
        if path.startswith(prefix):
            return name
    # fall back to the first path segment
    head = path.split("/", 1)[0]
    return head if head else "root"


KEYWORD_BLOCKLIST = {
    "int", "void", "char", "long", "short", "unsigned", "signed", "static",
    "const", "struct", "enum", "union", "return", "if", "else", "for",
    "while", "switch", "case", "break", "continue", "goto", "sizeof",
    "typedef", "extern", "inline", "volatile", "bool", "size_t", "goto",
}


def extract_symbols(text):
    """Pull likely C identifier references out of apply stderr and patch text.

    Best-effort evidence only: identifiers followed by `(` in changed lines,
    plus struct/enum/union references. Never a semantic verdict.
    """
    symbols = set()
    for line in text.splitlines():
        for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", line):
            name = m.group(1)
            if name not in KEYWORD_BLOCKLIST:
                symbols.add(name)
        for m in re.finditer(r"\b(?:struct|enum|union)\s+([A-Za-z_][A-Za-z0-9_]*)", line):
            symbols.add(m.group(1))
    return sorted(symbols)


def parse_apply_stderr(stderr):
    """Return (files, hint) from `git apply` failure output."""
    files = []
    hints = []
    for line in stderr.splitlines():
        m = re.search(r"(?:error:|patch failed:|error: patch failed:)\s*", line)
        if m:
            rest = line[m.end():].strip()
            # e.g. "net/foo.c:12" or "net/foo.c"
            fm = re.match(r"([^:]+\.c):(\d+)", rest)
            if fm:
                files.append(fm.group(1))
                continue
            fm = re.match(r"([^:]+\.(?:h|c|S|asm))", rest)
            if fm:
                files.append(fm.group(1))
                continue
            hints.append(rest)
    # dedupe preserving order
    files = list(dict.fromkeys(files))
    hint = "; ".join(hints[:5]) if hints else None
    return files, hint


def apply_patch(worktree, patch_path, check_only=True):
    cmd = ["git", "-C", worktree, "apply"]
    if check_only:
        cmd.append("--check")
    cmd.append(str(patch_path))
    code, out, err = run(cmd)
    return code, out, err


def probe_series(base, series, repo, keep=False):
    # create a clean detached worktree at base
    tmp = Path(tempfile.mkdtemp(prefix="backport-probe-"))
    wt = tmp / "wt"
    code, out, err = run(
        ["git", "-C", repo, "worktree", "add", "--detach", str(wt), base]
    )
    if code != 0:
        run(["git", "-C", repo, "worktree", "prune"])
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(f"cannot create worktree at {base}: {err.strip() or out.strip()}")

    patches_result = []
    conflicts = []

    try:
        for idx, patch in enumerate(series, start=1):
            entry = {
                "index": idx,
                "patch": os.path.basename(patch),
                "status": None,
                "files": [],
                "symbols": [],
                "buckets": [],
                "reason": None,
            }
            code, out, err = apply_patch(wt, patch, check_only=True)
            if code == 0:
                # dry-run applies cleanly; nothing else to record
                entry["status"] = "applied"
                patches_result.append(entry)
                continue

            # We record the failure plus files/symbols. This probe is
            # analysis-only; we never apply into delivery history.
            files, hint = parse_apply_stderr(err)
            if not files:
                # some apply failures do not name a file (e.g. index problems)
                # try to recover names from the patch itself
                files = patch_touched_files(patch)
            entry["status"] = "conflict"
            entry["files"] = files
            entry["reason"] = hint
            entry["symbols"] = extract_symbols(err + "\n" + patch_head_symbols(patch))
            entry["buckets"] = sorted({bucket_for(f) for f in files})
            patches_result.append(entry)
            conflicts.append(
                {
                    "patch": entry["patch"],
                    "index": idx,
                    "bucket": entry["buckets"][0] if entry["buckets"] else "unknown",
                    "files": files,
                    "symbols": entry["symbols"],
                    "hint": hint,
                }
            )
    finally:
        # always tear down the worktree so we never pollute delivery history
        run(["git", "-C", repo, "worktree", "remove", "--force", str(wt)])
        run(["git", "-C", repo, "worktree", "prune"])
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)

    return patches_result, conflicts


def patch_touched_files(patch):
    """Fallback: read file names out of the patch diffstat header."""
    files = []
    try:
        with open(patch, "r", errors="replace") as f:
            for line in f:
                m = re.match(r"\+\+\+\s+b?/(\S+)", line)
                if m:
                    files.append(m.group(1))
    except OSError:
        pass
    return list(dict.fromkeys(files))


def patch_head_symbols(patch):
    """Best-effort symbol harvest from patch added/removed lines."""
    lines = []
    try:
        with open(patch, "r", errors="replace") as f:
            for line in f:
                if line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
                    lines.append(line.rstrip())
    except OSError:
        pass
    return "\n".join(lines)


def ensure_backport_excluded(root: Path) -> None:
    """Best-effort local exclude so '.backport/' never lands in 'git add -A'.

    The delivery repo must only ever contain kernel code; workflow evidence
    stays untracked. Uses the per-worktree exclude path (`git rev-parse
    --git-path`) and prints a note when it writes, so shared repository
    configuration is not changed silently."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--git-path", "info/exclude"],
            text=True, capture_output=True,
        )
        if proc.returncode:
            return
        excl = Path(proc.stdout.strip())
        if not excl.is_absolute():
            excl = root / excl
        excl.parent.mkdir(parents=True, exist_ok=True)
        text = excl.read_text(encoding="utf-8") if excl.exists() else ""
        if ".backport/" not in text.splitlines():
            excl.write_text(
                text.rstrip("\n") + ("\n" if text else "") + ".backport/\n",
                encoding="utf-8",
            )
            print(f"note: added .backport/ to {excl} (local exclude)",
                  file=sys.stderr)
    except OSError:
        pass


def next_probe_path(root: Path) -> Path:
    """Auto-numbered evidence path inside the canonical .backport/ directory."""
    evidence_dir = root / ".backport"
    evidence_dir.mkdir(exist_ok=True)
    ensure_backport_excluded(root)
    numbers = [
        int(p.stem[len("probe-"):])
        for p in evidence_dir.glob("probe-*.json")
        if p.stem[len("probe-"):].isdigit()
    ]
    return evidence_dir / f"probe-{max(numbers, default=0) + 1:04d}.json"


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="backport-probe",
        description=(
            "Deterministic aggregate conflict probe (analysis-only).\n"
            "Replays a patch series with 'git apply --check' in a throwaway worktree;\n"
            "conflicts are evidence, not errors. The probe never touches delivery history."
        ),
        epilog=(
            "example:\n"
            "  python3 tools/backport-probe.py --repo . --base HEAD \\\n"
            "      --series patches/0001-*.patch patches/0002-*.patch\n"
            "writes <repo>/.backport/probe-0001.json (auto-numbered; override with\n"
            "--output). Payload schema is documented in the module docstring: per-patch\n"
            "status (applied | conflict | error), conflicting files, hunk symbols, and\n"
            "path-family buckets. Interpret the JSON yourself; the tool never decides\n"
            "patch semantics."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--base", required=True, help="baseline commit or branch for the probe worktree")
    ap.add_argument("--series", nargs="+", required=True, help="patch files, in upstream order")
    ap.add_argument("--output", help="result path (default: <repo>/.backport/probe-NNNN.json, auto-numbered)")
    ap.add_argument("--repo", help="path to the git repository (defaults to cwd)")
    ap.add_argument("--keep", action="store_true", help="keep the temporary worktree on failure (debug)")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve() if args.repo else Path.cwd().resolve()
    if not (repo / ".git").exists():
        code, _, _ = run(["git", "-C", str(repo), "rev-parse", "--git-dir"])
        if code != 0:
            print("error: --repo must be inside a git repository", file=sys.stderr)
            return 2

    series = [Path(p).resolve() for p in args.series]
    missing = [str(p) for p in series if not p.exists()]
    if missing:
        print(f"error: patch files do not exist: {', '.join(missing)}", file=sys.stderr)
        return 2

    try:
        patches_result, conflicts = probe_series(args.base, series, str(repo), keep=args.keep)
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    result = {
        "version": VERSION,
        "tool": "backport-probe",
        "base": args.base,
        "series": [str(p) for p in series],
        "ok": True,
        "patches": patches_result,
        "conflicts": conflicts,
    }

    # resolve the git root so evidence lands in <root>/.backport/
    code, out, _ = run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"])
    root = Path(out.strip()) if code == 0 else repo
    result_path = Path(args.output).resolve() if args.output else next_probe_path(root)
    result["result_file"] = str(result_path)
    if result_path.parent != (root / ".backport").resolve():
        result["evidence_warning"] = (
            "evidence file is outside <repo>/.backport/; prefer the canonical evidence "
            "directory so evidence survives with the worktree"
        )
    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(payload)
    sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())