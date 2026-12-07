#!/usr/bin/env python3
"""CI-side final gate: re-derive every machine-verifiable delivery claim.

This tool exists to run OUTSIDE the agent's control - in a CI runner, a
teammate's shell, a merge-request pipeline. It never reads agent-written
evidence files; it rebuilds every claim from repository state alone:

  - tree-clean                the checkout is clean
  - commit-count              <base>..HEAD is the expected size (optional)
  - sob-coverage              every commit carries the required sign-off
                              (optional, needs --author)
  - provenance                every commit's attribution is honest against
                              the upstream clone: claimed shas exist there,
                              verbatim replays match by stable patch-id and
                              keep the upstream author, diverging content
                              discloses its adaptation, Fixes: tags are
                              real and titled correctly, units are neither
                              squashed nor double-claimed

Agent-side tools can be skipped or their outputs forged by a lazy model;
this gate cannot, because it runs where the model has no hands.

Usage:
  bk ci-final-gate --repo ./target --base <baseline> \\
      --upstream ./upstream --author "Name <email>" [--expect-commits N]

Exit code: 0 = gate passes; 1 = blocking findings; 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ci-final-gate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="delivery repository checkout")
    ap.add_argument("--base", required=True, help="baseline rev; delivery commits are <base>..HEAD")
    ap.add_argument("--upstream", help="local clone of the source/upstream tree; enables provenance")
    ap.add_argument("--author", help='sign-off identity, e.g. "Name <email>"; enables sob-coverage')
    ap.add_argument("--expect-commits", type=int, help="pin the expected commit count")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    if subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
                       text=True, capture_output=True).returncode != 0:
        print(json.dumps({"tool": "ci-final-gate", "outcome": "ERROR",
                          "error": f"--repo is not a git checkout: {repo}"}))
        return 2

    vr_args = [
        sys.executable, str(TOOLS / "validation-runner.py"),
        "--repo", str(repo),
        "--base-ref", args.base,
        "--preset", "tree-clean",
    ]
    if args.expect_commits is not None:
        vr_args += ["--preset", "commit-count", "--expect-commits", str(args.expect_commits)]
    else:
        vr_args += ["--preset", "commit-count"]
    if args.author:
        vr_args += ["--preset", "sob-coverage", "--author", args.author]
    if args.upstream:
        vr_args += ["--preset", "provenance", "--upstream", args.upstream]

    vr = subprocess.run(vr_args, text=True, capture_output=True)
    summary: dict = {}
    try:
        summary = json.loads(vr.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(json.dumps({"tool": "ci-final-gate", "outcome": "ERROR",
                          "error": "validation-runner produced no parsable summary",
                          "runner_stderr": (vr.stderr or "")[-400:]}))
        return 2

    checks = summary.get("checks") or []
    failed = [c for c in checks if not c.get("passed")]
    payload = {
        "tool": "ci-final-gate",
        "repo": str(repo),
        "base": args.base,
        "presets": [c.get("name") for c in checks],
        "passed": summary.get("passed") is True and vr.returncode == 0,
        "failed_checks": [
            {
                "name": c.get("name"),
                "predicate_failure": c.get("predicate_failure"),
                "provenance_violations": (c.get("provenance") or {}).get("violations"),
            }
            for c in failed
        ],
        "validation_evidence": summary.get("evidence_file"),
        "outcome": "PROCEED" if summary.get("passed") is True and vr.returncode == 0 else "BLOCK",
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
