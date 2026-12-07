#!/usr/bin/env python3
"""Evaluate mechanical evidence completeness for a state transition.

This tool never evaluates the meaning of evidence strings. It only checks
boolean fields supplied by the active stage and reports the required human
decision when policy explicitly marks one.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED: dict[tuple[str, str], list[tuple[str, str]]] = {
    ("REQUIREMENTS_UNRESOLVED", "REQUIREMENTS_CLARIFIED"): [
        ("requirements", "brief_recorded"),
        ("requirements", "plan_present"),
        ("requirements", "approval_recorded"),
    ],
    ("SOURCE_UNCERTAIN", "SOURCE_CONFIRMED"): [("source", "confirmed")],
    ("SOURCE_CONFIRMED", "SOURCE_UNCERTAIN"): [("source", "contradiction_recorded")],
    ("BRANCH_UNTRUSTED", "BRANCH_AUDITED"): [("branch_audit", "audited")],
    ("CHAIN_UNCERTAIN", "CHAIN_CONFIRMED"): [
        ("chain", "all_classified"), ("chain", "dependencies_named")
    ],
    ("CHAIN_CONFIRMED", "CHAIN_UNCERTAIN"): [("chain", "contradiction_recorded")],
    ("FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED"): [
        ("framework", "probe_complete"), ("framework", "buckets_closed")
    ],
    ("EXECUTION_NOT_READY", "EXECUTION_READY"): [
        ("source", "confirmed"), ("branch_audit", "audited"),
        ("chain", "all_classified"), ("chain", "dependencies_named"),
        ("scope", "approved"), ("validation", "burden_defined"),
        ("provenance", "attribution_settled"),
    ],
    ("EXECUTION_READY", "MERGE_BLOCKED"): [("merge", "blocked")],
    ("EXECUTION_READY", "MERGE_READY"): [("merge", "all_conflicts_classified")],
    ("MERGE_BLOCKED", "MERGE_READY"): [("merge", "all_conflicts_classified")],
    ("MERGE_READY", "LANDED"): [("merge", "committed")],
    ("LANDED", "MERGE_BLOCKED"): [("merge", "reverted_or_fix_forward_required")],
    ("LANDED", "VALIDATION_PENDING"): [("validation", "plan_defined")],
    ("VALIDATION_PENDING", "VALIDATED"): [
        ("validation", "minimum_passed"), ("validation", "boundaries_stated")
    ],
    ("VALIDATION_PENDING", "MERGE_BLOCKED"): [("validation", "failure_recorded")],
}

USER_FLAGS = {
    ("CHAIN_UNCERTAIN", "CHAIN_CONFIRMED"): ("strategy", "choice_required"),
    ("VALIDATION_PENDING", "VALIDATED"): ("residual_risk", "requires_acceptance"),
}

ESCALATE_FLAGS = {
    ("SOURCE_UNCERTAIN", "SOURCE_CONFIRMED"): ("escalation", "required"),
    ("FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED"): ("escalation", "required"),
}


def field(data: object, section: str, name: str) -> object:
    if not isinstance(data, dict):
        return None
    part = data.get(section)
    return part.get(name) if isinstance(part, dict) else None


def evaluate(data: object, previous: str, target: str) -> tuple[str, list[str]]:
    key = (previous, target)
    required = REQUIRED.get(key)
    if required is None:
        return "BLOCK", [f"unsupported or invalid transition: {previous} -> {target}"]
    missing = [f"{section}.{name}" for section, name in required if field(data, section, name) is not True]
    if target == "EXECUTION_READY" and field(data, "framework", "required") is True:
        for name in ("probe_complete", "buckets_closed"):
            if field(data, "framework", name) is not True:
                missing.append(f"framework.{name}")
    if missing:
        return "BLOCK", sorted(set(missing))
    user_flag = USER_FLAGS.get(key)
    if user_flag and field(data, *user_flag) is True:
        return "USER", []
    escalate_flag = ESCALATE_FLAGS.get(key)
    if escalate_flag and field(data, *escalate_flag) is True:
        return "ESCALATE", []
    return "PROCEED", []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    parser.add_argument("--from", dest="previous", required=True)
    parser.add_argument("--to", dest="target", required=True)
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"invalid evidence JSON: {exc}", file=sys.stderr)
        return 2
    outcome, missing = evaluate(data, args.previous, args.target)
    result = {
        "tool": "gate-evaluate", "from": args.previous, "to": args.target,
        "outcome": outcome, "missing": missing, "facts_only": True,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return {"PROCEED": 0, "BLOCK": 1, "USER": 3, "ESCALATE": 4}.get(outcome, 2)


if __name__ == "__main__":
    raise SystemExit(main())
