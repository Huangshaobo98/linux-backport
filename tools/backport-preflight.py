#!/usr/bin/env python3
"""Collect repository facts needed before resuming or executing a backport.

This tool deliberately does not decide whether a branch is safe to continue.
It reports Git-observable state for the resume-audit and gate evaluator.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def git(repo: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=repo, text=True, capture_output=True
    )
    if check and proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout.strip()


def ref_fact(repo: Path, name: str | None) -> dict[str, object]:
    if not name:
        return {"name": None, "exists": False}
    sha = git(repo, "rev-parse", "--verify", f"{name}^{{commit}}", check=False)
    return {"name": name, "exists": bool(sha), "sha": sha or None}


def operation_facts(git_dir: Path) -> dict[str, bool]:
    return {
        "rebase_merge": (git_dir / "rebase-merge").exists(),
        "rebase_apply": (git_dir / "rebase-apply").exists(),
        "cherry_pick": (git_dir / "CHERRY_PICK_HEAD").exists(),
        "merge": (git_dir / "MERGE_HEAD").exists(),
        "am": (git_dir / "AM_HEAD").exists(),
        "revert": (git_dir / "REVERT_HEAD").exists(),
        "bisect": (git_dir / "BISECT_LOG").exists(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Git repository (default: cwd)")
    parser.add_argument("--baseline")
    parser.add_argument("--work")
    parser.add_argument("--upstream")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    repo = Path(args.repo)

    try:
        root = Path(git(repo, "rev-parse", "--show-toplevel"))
        git_dir = Path(git(root, "rev-parse", "--git-dir"))
        if not git_dir.is_absolute():
            git_dir = root / git_dir
        status = git(root, "status", "--porcelain")
        entries = status.splitlines() if status else []
        untracked = sorted(
            line[3:] for line in entries if line.startswith("?? ")
        )
        branch = git(root, "symbolic-ref", "--short", "HEAD", check=False) or None
        head_sha = git(root, "rev-parse", "HEAD")
        index_dirty = subprocess.run(
            ["git", "diff", "--cached", "--quiet"], cwd=root
        ).returncode != 0
        worktree_dirty = subprocess.run(
            ["git", "diff", "--quiet"], cwd=root
        ).returncode != 0
        payload: dict[str, object] = {
            "tool": "backport-preflight",
            "repo": args.repo,
            "root": str(root),
            "head": {"branch": branch, "sha": head_sha},
            "working_tree": {
                "dirty": bool(entries),
                "index_dirty": index_dirty,
                "worktree_dirty": worktree_dirty,
                "untracked": untracked,
                "status_entries": entries,
            },
            "git_operation": operation_facts(git_dir),
            "refs": {
                "baseline": ref_fact(root, args.baseline),
                "work": ref_fact(root, args.work),
                "upstream": ref_fact(root, args.upstream),
            },
            "facts_only": True,
        }
    except (OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    output = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
