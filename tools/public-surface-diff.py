#!/usr/bin/env python3
"""Detect mechanically visible public-surface changes between Git refs."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or "git command failed")
    return proc.stdout


def path_signals(path: str, diff: str) -> list[str]:
    signals: list[str] = []
    if path.startswith("include/uapi/"):
        signals.append("uapi-path")
    if path.startswith("include/linux/"):
        signals.append("public-header")
    if path.startswith("fs/proc/") or path.startswith("kernel/trace/"):
        signals.append("user-visible-path")
    if path.startswith("fs/sysfs/"):
        signals.append("sysfs-path")
    checks = [
        ("exported-symbol", r"EXPORT_SYMBOL(?:_GPL)?\s*\("),
        ("ioctl", r"\bioctl\b|_IO(?:C|R|W|WR)\s*\("),
        ("netlink", r"\bnetlink\b"),
        ("tracepoint", r"TRACE_EVENT|TRACEPOINT"),
        ("sysfs", r"sysfs|DEVICE_ATTR"),
        ("procfs", r"proc_create|procfs"),
    ]
    for name, pattern in checks:
        if re.search(pattern, diff, re.IGNORECASE):
            signals.append(name)
    return sorted(set(signals))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    repo = Path(args.repo)
    try:
        rows = git(repo, "diff", "--name-status", args.base, args.head).splitlines()
        changes: list[dict[str, object]] = []
        for row in rows:
            if not row:
                continue
            fields = row.split("\t")
            status = fields[0]
            path = fields[-1]
            diff = git(repo, "diff", args.base, args.head, "--", path)
            changes.append({"status": status, "path": path, "signals": path_signals(path, diff)})
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    payload = {"tool": "public-surface-diff", "base": args.base, "head": args.head, "has_public_surface": any(c["signals"] for c in changes), "changes": changes, "facts_only": True}
    output = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
