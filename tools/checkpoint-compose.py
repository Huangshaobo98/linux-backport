#!/usr/bin/env python3
"""Compose a recovered checkpoint from current evidence and git state.

This tool does not replace stage decisions; it only rebuilds the
machine-readable checkpoint fields needed for resume/audit. It reads:

- the latest checkpoint (if present)
- ``.backport/ledger.json`` (or runs ``tools/state-ledger.py`` when
  the snapshot is missing)
- ``.backport/task-brief.md`` / ``.backport/plan.md`` presence
- git branch / HEAD / dirty facts

It then produces a checkpoint with the current base fields plus the
enhanced recovery fields defined in ``docs/checkpoint-format.md``:

- ``meta``
- ``dimensions``
- ``execution``

The result is derived, never authoritative (INV-3): a later tool output
wins over this snapshot.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout.strip()


def load_json(path: Path) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def evidence_files_for_record(record: dict) -> list[str]:
    if isinstance(record.get("apply_result"), str):
        return [record["apply_result"]]
    return []


def ensure_ledger_snapshot(root: Path, base: str | None, ledger_path: Path) -> dict | None:
    args = [sys.executable, str(TOOLS / "state-ledger.py"), "--repo", str(root)]
    if base:
        args += ["--base", base]
    args += ["--write"]
    proc = subprocess.run(args, text=True, capture_output=True)
    if proc.returncode:
        return None
    return load_json(ledger_path)


def passing_validation(path: Path, root: Path, head: str) -> bool:
    data = load_json(path)
    if not isinstance(data, dict):
        return False
    checks = data.get("checks")
    return (
        data.get("tool") == "validation-runner"
        and isinstance(data.get("schema_version"), int)
        and data.get("passed") is True
        and data.get("repo") == str(root)
        and data.get("head") == head
        and isinstance(checks, list)
        and bool(checks)
        and all(
            isinstance(check, dict)
            and check.get("passed") is True
            and check.get("returncode") == 0
            for check in checks
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--checkpoint", help="existing checkpoint to refresh and enhance")
    parser.add_argument("--task-id", default=None)
    parser.add_argument("--current-unit", default=None, help="override current unit label")
    parser.add_argument("--output", help="write composed checkpoint to path instead of stdout")
    args = parser.parse_args(argv)

    try:
        root = Path(git(Path(args.repo), "rev-parse", "--show-toplevel")).resolve()
        branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
        head = git(root, "rev-parse", "HEAD")
        dirty = bool(git(root, "status", "--porcelain", "-uno"))
    except Exception as exc:
        print(json.dumps({"tool": "checkpoint-compose", "outcome": "ERROR", "error": str(exc)}))
        return 2

    backport = root / ".backport"
    existing = {}
    if args.checkpoint:
        loaded = load_json(Path(args.checkpoint).resolve())
        if isinstance(loaded, dict):
            existing = loaded

    task_brief = backport / "task-brief.md"
    plan = backport / "plan.md"
    ledger_path = backport / "ledger.json"
    ledger = ensure_ledger_snapshot(root, existing.get("baseline") if isinstance(existing, dict) else None, ledger_path)

    baseline = existing.get("baseline") or (existing.get("execution") or {}).get("baseline")
    current_unit = args.current_unit or (existing.get("execution") or {}).get("current_unit")

    evidence_paths = {
        "branch_audit": sorted(str(p.relative_to(root)) for p in backport.glob("branch-audit-*.json")),
        "chain": sorted(str(p.relative_to(root)) for p in backport.glob("chain-*.json")),
        "framework": sorted(str(p.relative_to(root)) for p in backport.glob("probe-*.json")),
        "validation": sorted(str(p.relative_to(root)) for p in backport.glob("validation-*.json")),
    }
    latest_dimensions = existing.get("dimensions") if isinstance(existing.get("dimensions"), dict) else {}
    def evidence_for(name: str, patterns: list[str]) -> list[str]:
        prior = latest_dimensions.get(name) if isinstance(latest_dimensions.get(name), dict) else {}
        files = prior.get("evidence_files")
        if isinstance(files, list) and files and all(isinstance(item, str) and (root / item).resolve().is_file() for item in files):
            return files
        return sorted({item for pattern in patterns for item in evidence_paths.get(name, [])})

    dimension_evidence = {
        "branch_audit": evidence_for("branch_audit", ["branch_audit"]),
        "chain": evidence_for("chain", ["chain"]),
        "framework": evidence_for("framework", ["framework"]),
    }
    approved = task_brief.exists() and plan.exists() and bool(
        re.search(r"(?m)^plan approved by user, .+$", task_brief.read_text(encoding="utf-8", errors="replace"))
    )
    previous_dimensions = existing.get("dimensions") if isinstance(existing.get("dimensions"), dict) else {}
    def prior_state(name: str, allowed: set[str], fallback: str) -> str:
        value = previous_dimensions.get(name) if isinstance(previous_dimensions.get(name), dict) else {}
        state = value.get("state")
        files = value.get("evidence_files")
        if state not in allowed or not isinstance(files, list) or not files:
            return fallback
        resolved = []
        for item in files:
            if not isinstance(item, str):
                return fallback
            path = (root / item).resolve()
            if not path.is_relative_to(root.resolve()) or not path.is_file():
                return fallback
            resolved.append(path)
        return state

    dimensions = {
        "requirements": {
            "state": "REQUIREMENTS_CLARIFIED" if approved else "REQUIREMENTS_UNRESOLVED",
            "evidence_files": sorted([str(Path(".backport") / p.name) for p in [task_brief, plan] if p.exists()]),
            "pending": [] if approved else ["record user-approved plan marker in task-brief.md and ensure plan.md exists"],
            "next_action": "reconfirm approved scope before execution" if approved else "requirement-clarification: resolve and approve the execution plan",
        },
        "source": {
            "state": prior_state("source", {"SOURCE_UNCERTAIN", "SOURCE_CONFIRMED"}, "SOURCE_UNCERTAIN"),
            "evidence_files": previous_dimensions.get("source", {}).get("evidence_files", []) if prior_state("source", {"SOURCE_UNCERTAIN", "SOURCE_CONFIRMED"}, "SOURCE_UNCERTAIN") == "SOURCE_CONFIRMED" else [],
            "pending": [] if prior_state("source", {"SOURCE_UNCERTAIN", "SOURCE_CONFIRMED"}, "SOURCE_UNCERTAIN") == "SOURCE_CONFIRMED" else ["run upstream-discovery and record confirmed lineage"],
            "next_action": "upstream-discovery: rank and confirm source lineage",
        },
        "branch_audit": {
            "state": prior_state("branch_audit", {"BRANCH_UNTRUSTED", "BRANCH_AUDITED"}, "BRANCH_UNTRUSTED"),
            "evidence_files": dimension_evidence["branch_audit"],
            "pending": [] if prior_state("branch_audit", {"BRANCH_UNTRUSTED", "BRANCH_AUDITED"}, "BRANCH_UNTRUSTED") == "BRANCH_AUDITED" else ["run resume-audit to audit the current branch"],
            "next_action": "resume-audit: confirm branch audit conclusion",
        },
        "chain": {
            "state": prior_state("chain", {"CHAIN_UNCERTAIN", "CHAIN_CONFIRMED"}, "CHAIN_UNCERTAIN"),
            "evidence_files": dimension_evidence["chain"],
            "pending": [] if prior_state("chain", {"CHAIN_UNCERTAIN", "CHAIN_CONFIRMED"}, "CHAIN_UNCERTAIN") == "CHAIN_CONFIRMED" else ["run patch-chain-inference to classify the chain"],
            "next_action": "patch-chain-inference: confirm chain layers and dependencies",
        },
        "framework": {
            "state": prior_state("framework", {"FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED"}, "FRAMEWORK_UNCERTAIN"),
            "evidence_files": dimension_evidence["framework"],
            "pending": [] if prior_state("framework", {"FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED"}, "FRAMEWORK_UNCERTAIN") == "FRAMEWORK_CLOSED" else ["run aggregate-conflict-probe to check framework closure"],
            "next_action": "aggregate-conflict-probe: confirm framework closure",
        },
        "execution_readiness": {
            "state": prior_state("execution_readiness", {"EXECUTION_NOT_READY", "EXECUTION_READY"}, "EXECUTION_NOT_READY"),
            "evidence_files": previous_dimensions.get("execution_readiness", {}).get("evidence_files", []) if prior_state("execution_readiness", {"EXECUTION_NOT_READY", "EXECUTION_READY"}, "EXECUTION_NOT_READY") == "EXECUTION_READY" else [],
            "pending": [] if prior_state("execution_readiness", {"EXECUTION_NOT_READY", "EXECUTION_READY"}, "EXECUTION_NOT_READY") == "EXECUTION_READY" else ["run pre-merge-gate and record its outcome"],
            "next_action": "pre-merge-gate: evaluate execution readiness",
        },
        "merge": {
            "state": "MERGE_BLOCKED" if isinstance(ledger, dict) and any(
                unit.get("unpaired_failed_attempts") for unit in ledger.get("units", [])
            ) else "MERGE_READY",
            "evidence_files": [],
            "pending": [],
            "next_action": "apply-runner: begin the next planned semantic unit",
        },
        "validation": {
            "state": "VALIDATED" if any(passing_validation(root / path, root, head) for path in evidence_paths["validation"]) else "VALIDATION_PENDING",
            "evidence_files": evidence_paths["validation"],
            "pending": [] if any(passing_validation(root / path, root, head) for path in evidence_paths["validation"]) else ["run validation-runner and record passing checks"],
            "next_action": "post-merge-validation: confirm validation boundaries" if not evidence_paths["validation"] else "post-merge-validation: review validation result and residual boundaries",
        },
    }

    if isinstance(ledger, dict):
        unpaired = []
        for unit in ledger.get("units", []):
            unpaired.extend(unit.get("unpaired_failed_attempts", []))
        merge = dimensions["merge"]
        merge["evidence_files"] = [f".backport/{f.split('/')[-1]}" for f in unpaired[:8]] if unpaired else merge["evidence_files"]
        merge["pending"] = ["resolve unpaired failed attempts before final delivery"] if unpaired else []
        merge["state"] = "MERGE_BLOCKED" if unpaired else merge["state"]

    current_branch = branch
    current_head = head
    if isinstance(ledger, dict) and isinstance(ledger.get("git"), dict):
        current_branch = ledger["git"].get("branch") or current_branch
        current_head = ledger["git"].get("head") or current_head

    existing_state = existing.get("state")
    state = existing_state if isinstance(existing_state, str) else "EXECUTION_NOT_READY"
    for name in ("requirements", "branch_audit", "source", "chain", "framework", "execution_readiness"):
        if dimensions[name]["pending"]:
            state = dimensions[name]["state"]
            break
    else:
        if dimensions["merge"]["state"] == "MERGE_BLOCKED":
            state = "MERGE_BLOCKED"
        elif dimensions["validation"]["state"] == "VALIDATED":
            state = "VALIDATED"
        elif dimensions["validation"]["state"] == "VALIDATION_PENDING":
            state = "VALIDATION_PENDING"
        else:
            state = dimensions["merge"]["state"]
    execution: dict[str, object] = {
        "repo": ".",
        "branch": current_branch,
        "head": current_head,
        "ledger_file": str(Path(".backport/ledger.json")),
        "tracked_clean": not dirty,
    }
    if baseline:
        execution["baseline"] = baseline
    if current_unit:
        execution["current_unit"] = current_unit

    priority = ("requirements", "branch_audit", "source", "chain", "framework", "execution_readiness", "merge", "validation")
    active = next((dimensions[name] for name in priority if dimensions[name]["pending"]), dimensions["validation"])
    checkpoint = {
        "state": state,
        "evidence": existing.get("evidence") if isinstance(existing.get("evidence"), list) else [],
        "pending": active["pending"],
        "next_action": active["next_action"],
        "escalation": existing.get("escalation"),
        "meta": {
            "schema_version": 2,
            "task_id": args.task_id or (existing.get("meta") or {}).get("task_id"),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source": "checkpoint-compose",
        },
        "dimensions": dimensions,
        "execution": execution,
    }

    payload = json.dumps(checkpoint, indent=2, ensure_ascii=False)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
