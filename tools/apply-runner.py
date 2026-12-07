#!/usr/bin/env python3
"""Execute one explicit patch application and persist its factual result.

The result file is workflow evidence.  By default it is written into the
repository's canonical evidence directory `<repo>/.backport/` as an
auto-numbered `apply-NNNN.json`, so evidence survives with the worktree
instead of being scattered into temporary directories.

A failed apply is evidence of a conflict, not a verdict: classify it with a
MERGE_BLOCKED conflict record before any hand editing (see
tools/merge-state-guard.py).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

NEXT_STEPS_FAILED = [
    "classify this failure before editing: create ONE MERGE_BLOCKED conflict record whose 'apply_result' field points at this result file",
    "guard the manual edit: python3 tools/merge-state-guard.py --repo <repo> --mode before-edit --conflict-record <record.json>",
    "conflict record schema: {'state': 'MERGE_BLOCKED', 'apply_result': '<this file>', 'conflicts': [{'path', 'class', 'decision', 'evidence': [..]}]}",
]


def git_root(repo: str) -> Path:
    proc = subprocess.run(
        ["git", "-C", repo, "rev-parse", "--show-toplevel"],
        text=True,
        capture_output=True,
    )
    if proc.returncode:
        raise RuntimeError(f"--repo {repo!r} is not a git worktree: {proc.stderr.strip()}")
    return Path(proc.stdout.strip())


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


def next_evidence_path(root: Path) -> Path:
    evidence_dir = root / ".backport"
    evidence_dir.mkdir(exist_ok=True)
    ensure_backport_excluded(root)
    existing = [p.name for p in evidence_dir.glob("apply-*.json")]
    numbers = []
    for name in existing:
        stem = name[len("apply-"):-len(".json")]
        if stem.isdigit():
            numbers.append(int(stem))
    index = max(numbers, default=0) + 1
    return evidence_dir / f"apply-{index:04d}.json"


def run_checkpatch_gate(root: Path, patch_path: Path, args) -> dict[str, object]:
    """Run checkpatch on the applied result AND on the original upstream
    patch. Findings already present upstream are inherited (allowed - they
    are not ours); only locally-introduced findings fail the gate.
    Attribution-marker lines longer than 75 columns are whitelisted."""
    severity = "WARN|CHECK|ERROR" if args.checkpatch_warn_is_error else "CHECK|ERROR"

    def findings(patch_text: str) -> list[str]:
        proc = subprocess.run(
            ["perl", str(Path(args.checkpatch).resolve()),
             "--no-signoff", "--no-tree", "-"],
            input=patch_text, text=True, capture_output=True,
        )
        found = []
        for line in (proc.stdout or "").splitlines():
            m = re.match(r"^\s*(" + severity + r"):\s*(.*)$", line)
            if not m:
                continue
            text = m.group(2)
            # attribution markers legitimately exceed 75 columns
            if re.search(r"cherry picked from commit [0-9a-f]{7,40}|Upstream commit [0-9a-f]{7,40}", text):
                continue
            found.append(f"{m.group(1)}:{text.strip()[:160]}")
        return found

    applied_diff = git_diff_for_checkpatch(root, args.method)
    inherited_patch = patch_path.read_text(encoding="utf-8", errors="replace")

    upstream_findings = findings(inherited_patch)
    applied_findings = findings(applied_diff)
    new_findings = [f for f in applied_findings if f not in set(upstream_findings)]

    return {
        "tool": "checkpatch-gate",
        "facts_only": True,
        "script": str(Path(args.checkpatch).resolve()),
        "passed": not new_findings,
        "new_findings": new_findings,
        "inherited_findings": upstream_findings,
        "note": "only locally-introduced findings fail the gate; "
                "inherited upstream findings are allowed (kept verbatim in this record)",
    }


def git_diff_for_checkpatch(root: Path, method: str) -> str:
    if method == "git-am":
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                              text=True, capture_output=True)
        if head.returncode:
            return ""
        return subprocess.run(
            ["git", "-C", str(root), "show", "--format=", head.stdout.strip()],
            text=True, capture_output=True).stdout
    return subprocess.run(
        ["git", "-C", str(root), "diff"], text=True, capture_output=True).stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "methods:\n"
            "  git-apply  apply to the working tree only; no commit is created\n"
            "             (--3way adds conflict markers for manual resolution)\n"
            "  git-am     apply AND commit; the '[PATCH n/m]' subject prefix is\n"
            "             stripped and the upstream author is preserved - this is\n"
            "             the correct method for replaying format-patch series\n"
            "\n"
            "example:\n"
            "  python3 tools/apply-runner.py --repo . --method git-am --patch 0001-foo.patch\n"
            "writes <repo>/.backport/apply-0001.json (auto-numbered; override with --result).\n"
            "on failure the payload carries next_steps: classify via a MERGE_BLOCKED conflict\n"
            "record bound to this result, then run merge-state-guard --mode before-edit."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--repo", default=".")
    parser.add_argument("--method", choices=("git-apply", "git-am"), default="git-am")
    parser.add_argument("--patch", required=True)
    parser.add_argument(
        "--3way",
        dest="three_way",
        action="store_true",
        help="pass --3way to 'git apply' (git-apply method only); leaves conflict markers for manual resolution",
    )
    parser.add_argument(
        "--result",
        help="result path (default: <repo>/.backport/apply-NNNN.json, auto-numbered)",
    )
    parser.add_argument(
        "--checkpatch",
        help="path to scripts/checkpatch.pl; after a successful apply it runs on "
             "the applied commit (git-am) or working tree diff (git-apply) and the "
             "verdict is folded into 'passed'",
    )
    parser.add_argument(
        "--checkpatch-warn-is-error",
        action="store_true",
        help="treat checkpatch WARNING lines as failures too (default: only CHECK/ERROR)",
    )
    parser.add_argument(
        "--i-have-plan-approval",
        action="store_true",
        help="explicitly bypass the pre-execution plan gate; the bypass is "
             "recorded in the evidence file",
    )
    args = parser.parse_args(argv)

    try:
        root = git_root(args.repo)
    except RuntimeError as exc:
        print(json.dumps({"tool": "apply-runner", "outcome": "ERROR", "error": str(exc)}))
        return 2

    plan_path = root / ".backport" / "plan.md"
    brief_path = root / ".backport" / "task-brief.md"
    approval_marker = re.compile(r"(?m)^plan approved by user, .+$")
    approved_plan = plan_path.is_file() and brief_path.is_file() and approval_marker.search(
        brief_path.read_text(encoding="utf-8", errors="replace")
    )
    if args.i_have_plan_approval:
        print(json.dumps({
            "tool": "apply-runner",
            "outcome": "ERROR",
            "error": "plan approval bypass is no longer supported; provide .backport/plan.md",
            "facts_only": True,
        }))
        return 2
    if not approved_plan:
        print(json.dumps({
            "tool": "apply-runner",
            "outcome": "ERROR",
            "error": (
                "pre-execution plan gate: no user-approved .backport/plan.md - "
                "complete requirement-clarification Phase B (present the plan, "
                "get approval) before touching the tree"
            ),
            "next_steps": [
                "run the clarification stage and present .backport/plan.md",
                "after explicit user approval re-run this command",
                "record the approval marker in task-brief.md before retrying",
            ],
            "facts_only": True,
        }))
        return 2

    if args.three_way and args.method != "git-apply":
        print(json.dumps({"tool": "apply-runner", "outcome": "ERROR", "error": "--3way only applies to --method git-apply"}))
        return 2

    command = ["git", "apply", args.patch] if args.method == "git-apply" else ["git", "am", args.patch]
    if args.three_way:
        command.insert(2, "--3way")
    started = time.monotonic()
    proc = subprocess.run(command, cwd=root, text=True, capture_output=True)
    payload = {
        "tool": "apply-runner",
        "repo": str(root),
        "plan_gate": "bypassed" if args.i_have_plan_approval else "approved-plan-present",
        "method": args.method,
        "patch": str(Path(args.patch).resolve()),
        "command": command,
        "returncode": proc.returncode,
        "passed": proc.returncode == 0,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "duration_seconds": round(time.monotonic() - started, 3),
        "facts_only": True,
    }
    if not payload["passed"]:
        payload["next_steps"] = NEXT_STEPS_FAILED

    if args.checkpatch and payload["passed"]:
        cp = run_checkpatch_gate(root, Path(args.patch).resolve(), args)
        payload["checkpatch"] = cp
        if not cp["passed"]:
            payload["passed"] = False
            payload["returncode"] = payload["returncode"] or 1
            payload["predicate_failure"] = (
                "checkpatch: locally-introduced findings present "
                f"(new={cp['new_findings']}, inherited={cp['inherited_findings']}); "
                "fix the local adaptation or rerun with justification recorded"
            )
    result_path = Path(args.result).resolve() if args.result else next_evidence_path(root)
    payload["result_file"] = str(result_path)
    if result_path.parent != (root / ".backport").resolve():
        payload["evidence_warning"] = (
            "evidence file is outside <repo>/.backport/; prefer the canonical evidence "
            "directory so evidence survives with the worktree"
        )
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
