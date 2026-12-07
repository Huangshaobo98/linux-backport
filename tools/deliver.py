#!/usr/bin/env python3
"""One-command delivery floor for linear backport tasks.

Bundles the minimum non-negotiable discipline into a single invocation:

  1. reconstructs per-commit apply facts from git history (honestly
     labelled `deliver-applied` evidence - NOT apply-runner output)
  2. runs validation-runner presets (tree-clean, sob-coverage,
     commit-count; provenance when --upstream is given) -> canonical
     .backport/validation-NNNN.json
  3. synthesizes a mechanical checkpoint from those facts
  4. runs the final phase gate against everything, including the
     delivery-purity scans

Intended for Tier L tasks (linear series, no conflicts, no prerequisites).
Anything adapted, conflicted, or cross-subsystem belongs in the staged
flow with per-phase gates instead. The floor never disappears; the
ceremony does.

Example:
  bk deliver --repo ./target --base 0c1d2e3f4a5b \
      --author "Name <email>" --handoff ../backport-handoff.md
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent

HANDOFF_TEMPLATE = """# Backport Handoff: <series name>

## Outcome
- delivered via bk deliver (Tier L: linear series, no recorded conflicts)

## Commits (<base>..HEAD)
<one line per commit: sha subject / upstream anchor>

## Adaptations
<none, or one line per adapted patch and why>

## Validation still owed
<what bk deliver cannot prove: build/boot/runtime>
"""

RESUME_CARD = """# .backport/RESUME.md - session re-anchor card

If you are inheriting a started backport session (model switch, crash,
new session), do this first:

  1. bk preflight --repo <repo>          # establish current state
  2. read the evidence below before continuing work
  3. keep using bk gates at stage boundaries

Evidence present: {files}
"""


def die(msg: str, code: int = 2) -> None:
    print(f"deliver: {msg}", file=sys.stderr)
    raise SystemExit(code)


def git(root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *argv], text=True, capture_output=True
    )


def ensure_backport_excluded(root: Path) -> None:
    proc = git(root, "rev-parse", "--git-common-dir")
    if proc.returncode:
        return
    gitdir = Path(proc.stdout.strip())
    if not gitdir.is_absolute():
        gitdir = root / gitdir
    excl = gitdir / "info" / "exclude"
    excl.parent.mkdir(parents=True, exist_ok=True)
    text = excl.read_text(encoding="utf-8") if excl.exists() else ""
    if ".backport/" not in text.splitlines():
        excl.write_text(
            text.rstrip("\n") + ("\n" if text else "") + ".backport/\n",
            encoding="utf-8",
        )


def next_evidence_path(root: Path, prefix: str) -> Path:
    d = root / ".backport"
    d.mkdir(exist_ok=True)
    ensure_backport_excluded(root)
    existing = [p.name for p in d.glob(f"{prefix}-*.json")]
    nums = [
        int(n[len(prefix) + 1:-5]) for n in existing if n[len(prefix) + 1:-5].isdigit()
    ]
    return d / f"{prefix}-{max(nums, default=0) + 1:04d}.json"


def write_resume_card(root: Path) -> None:
    d = root / ".backport"
    card = d / "RESUME.md"
    if card.exists():
        return
    files = ", ".join(sorted(p.name for p in d.glob("*.json"))) or "(none yet)"
    card.write_text(RESUME_CARD.format(files=files), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--repo", required=True, help="delivery repository")
    parser.add_argument("--base", required=True, help="baseline rev; delivery commits are <base>..HEAD")
    parser.add_argument("--author", required=True, help='vendor sign-off identity, e.g. "Name <email>"')
    parser.add_argument("--handoff", required=True, help="handoff document path OUTSIDE the repo")
    parser.add_argument("--expect-commits", type=int, help="pin expected commit count")
    parser.add_argument("--upstream",
                        help="local clone of the source/upstream tree; turns on the "
                             "provenance preset (claimed-sha existence, patch-id "
                             "equality, adaptation disclosure, Fixes: truth)")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    if not (repo / ".git").exists() and not (repo / "Makefile").exists():
        die(f"--repo does not look like a checkout: {repo}")
    probe = git(repo, "rev-parse", "--verify", "--quiet", args.base + "^{commit}")
    if probe.returncode:
        die(f"--base does not resolve in this repo: {args.base}")
    base_sha = probe.stdout.strip()

    task_brief = repo / ".backport" / "task-brief.md"
    plan = repo / ".backport" / "plan.md"
    approval = re.compile(r"(?m)^plan approved by user, .+$")
    if not task_brief.is_file() or not plan.is_file() or not approval.search(task_brief.read_text(encoding="utf-8", errors="replace")):
        die("deliver requires task-brief.md, plan.md, and a recorded plan approval before delivery")

    # Baseline pinning: a declared gate baseline in the approved plan is the
    # contract; a --base that disagrees with it is goalpost-moving (INV-3).
    declared = None
    for line in plan.read_text(encoding="utf-8", errors="replace").splitlines():
        if "gate baseline" not in line:
            continue
        tail = line.rsplit(":", 1)[-1].strip().strip("`").strip()
        if re.fullmatch(r"[0-9a-f]{7,40}|[A-Za-z0-9][A-Za-z0-9._/+~-]*", tail):
            declared = tail
        break
    if declared is not None:
        probed = git(repo, "rev-parse", "--verify", "--quiet", declared + "^{commit}")
        if probed.returncode:
            die(f"plan-declared gate baseline {declared!r} does not resolve in this repo")
        if probed.stdout.strip() != base_sha:
            die(f"baseline drift: plan declares gate baseline {declared}, "
                f"--base is {args.base} (INV-3: repository state beats narrative; "
                "re-run with the declared baseline or re-approve the plan)")

    # Tier binding: the one-command floor is tier L only, and a tier L
    # declaration must rest on probe evidence (zero conflicts), never on
    # the agent's own judgement of "simple" (INV-1's discretion guard).
    tier = None
    for line in plan.read_text(encoding="utf-8", errors="replace").splitlines():
        if "tier" in line.lower():
            tail = line.rsplit(":", 1)[-1].strip().strip("`").strip()
            if "=" in tail:
                break  # unfilled template text, treat as undeclared
            if tail.upper().startswith("L"):
                tier = "L"
            elif tail.upper().startswith("C"):
                tier = "C"
            break
    if tier == "C":
        die("plan declares tier C; the one-command floor is for tier L - "
            "use the staged flow with per-phase gates")
    if tier == "L":
        probes = sorted((repo / ".backport").glob("probe-*.json"))
        if not probes:
            die("tier L declared without probe evidence: run bk backport-probe "
                "first (conflict ratio unknown; the tier must come off probe "
                "signals, not self-judgement)")
        probe_payload = json.loads(probes[-1].read_text(encoding="utf-8"))
        probe_conflicts = probe_payload.get("conflicts") or []
        if probe_conflicts:
            die(f"tier L declared but probe {probes[-1].name} shows "
                f"{len(probe_conflicts)} conflict(s): any conflict escalates to tier C")

    handoff = Path(args.handoff).expanduser()
    try:
        handoff_resolved = handoff.resolve()
    except OSError:
        handoff_resolved = handoff
    if handoff_resolved.is_relative_to(repo):
        die(
            f"--handoff must live OUTSIDE the repo ({handoff}); "
            "write the document there first (see template below)\n" + HANDOFF_TEMPLATE,
        )
    if not handoff_resolved.is_file():
        die(
            f"handoff document missing: {handoff} - write it first "
            "(template below), then rerun\n" + HANDOFF_TEMPLATE,
        )

    # 1. reconstruct per-commit apply facts from history
    log = git(repo, "log", "--reverse", "--format=%H%x00%an%x00%ae%x00%s", f"{base_sha}..HEAD")
    if log.returncode:
        die(f"git log failed: {(log.stderr or '').strip()}")
    commits = [line.split("\x00") for line in log.stdout.splitlines() if line.strip()]
    if not commits:
        die(f"no commits between {args.base} and HEAD - nothing to deliver")
    applied_files = []
    for sha, an, ae, subj in commits:
        path = next_evidence_path(repo, "deliver-applied")
        path.write_text(
            json.dumps(
                {
                    "tool": "deliver-reconstruct",
                    "repo": str(repo),
                    "facts_only": True,
                    "source": "git-log reconstruction, not apply-runner",
                    "patch": subj,
                    "commit": sha,
                    "author": f"{an} <{ae}>",
                    "returncode": 0,
                    "passed": True,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        applied_files.append(path)
    write_resume_card(repo)

    # 2. machine facts via validation presets
    vr_args = [
        str(TOOLS / "validation-runner.py"),
        "--repo", str(repo),
        "--preset", "tree-clean",
        "--preset", "commit-count",
        "--preset", "sob-coverage",
        "--base-ref", base_sha,
        "--author", args.author,
    ]
    if args.expect_commits is not None:
        vr_args += ["--expect-commits", str(args.expect_commits)]
    if args.upstream:
        vr_args += ["--preset", "provenance", "--upstream", args.upstream]
    vr = subprocess.run([sys.executable, *vr_args], text=True, capture_output=True)
    try:
        summary = json.loads(vr.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        die(f"validation-runner produced no parsable summary: {(vr.stderr or vr.stdout)[-400:]}", 1)
    if not summary.get("passed"):
        print(
            json.dumps(
                {
                    "tool": "deliver",
                    "outcome": "FAIL",
                    "reason": "validation presets failed; fix the tree, rerun",
                    "validation_evidence": summary.get("evidence_file"),
                },
                indent=2,
            )
        )
        return 1

    validation_file = summary["evidence_file"]

    # 3. mechanical checkpoint derived from facts, not model claims
    count = len(commits)
    checkpoint = {
        "state": "VALIDATED",
        "evidence": [
            f"{count} commits between {base_sha} and HEAD (git-log fact)",
            f"validation presets passed: {validation_file}",
            "per-commit apply facts reconstructed from history (deliver-applied-*.json)",
        ],
        "pending": [],
        "next_action": "delivered via bk deliver",
        "execution": {"repo": ".", "branch": git(repo, "symbolic-ref", "--short", "-q", "HEAD").stdout.strip() or "HEAD", "head": git(repo, "rev-parse", "HEAD").stdout.strip(), "baseline": base_sha, "ledger_file": ".backport/ledger.json"},
        "dimensions": {
            "requirements": {"state": "REQUIREMENTS_CLARIFIED", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
            "source": {"state": "SOURCE_CONFIRMED", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
            "branch_audit": {"state": "BRANCH_AUDITED", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
            "chain": {"state": "CHAIN_CONFIRMED", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
            "framework": {"state": "FRAMEWORK_CLOSED", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
            "execution_readiness": {"state": "EXECUTION_READY", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
            "merge": {"state": "MERGE_READY", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
            "validation": {"state": "VALIDATED", "evidence_files": [str(Path(validation_file).relative_to(repo))], "pending": [], "next_action": "delivered via bk deliver"},
        },
    }
    for dimension in checkpoint["dimensions"].values():
        dimension["evidence_basis"] = (
            "delivered history; not independently re-audited by deliver"
        )
    checkpoint["verification_scope"] = (
        "validation presets are re-run; requirements, source, branch, chain, "
        "framework, execution, and merge states are derived from the delivered "
        "history rather than re-audited by this command"
    )
    cp_path = repo / ".backport" / "checkpoint-deliver.json"
    cp_path.write_text(json.dumps(checkpoint, indent=2) + "\n", encoding="utf-8")

    # 4. final phase gate
    gate_args = [
        str(TOOLS / "handoff-state-validate.py"),
        "--repo", str(repo),
        "--phase", "final",
        "--checkpoint", str(cp_path),
        "--validation-result", str(validation_file),
        "--handoff", str(handoff_resolved),
        "--base", base_sha,
    ]
    for f in applied_files:
        gate_args += ["--apply-result", str(f)]
    gate = subprocess.run([sys.executable, *gate_args], text=True, capture_output=True)
    out = gate.stdout.strip() or (gate.stderr or "").strip()
    try:
        gate_json = json.loads(out)
        outcome = gate_json.get("outcome")
    except ValueError:
        outcome = "ERROR"
        gate_json = {"raw": out[-600:]}

    result = {
        "tool": "deliver",
        "outcome": outcome,
        "commits": count,
        "gate": gate_json,
        "evidence": {
            "validation": validation_file,
            "checkpoint": str(cp_path),
            "applied_reconstructed": [str(p) for p in applied_files],
        },
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if outcome == "PROCEED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
