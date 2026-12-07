#!/usr/bin/env python3
"""Validate checkpoint structure and state transitions; this tool does not judge evidence semantics."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

STATES = {
    "REQUIREMENTS_UNRESOLVED", "REQUIREMENTS_CLARIFIED",
    "SOURCE_UNCERTAIN", "SOURCE_CONFIRMED", "BRANCH_UNTRUSTED", "BRANCH_AUDITED",
    "CHAIN_UNCERTAIN", "CHAIN_CONFIRMED", "FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED",
    "EXECUTION_NOT_READY", "EXECUTION_READY", "MERGE_BLOCKED", "MERGE_READY",
    "LANDED", "VALIDATION_PENDING", "VALIDATED",
}

DIMENSION_STATES = STATES | {
    "REQUIREMENTS_UNRESOLVED", "REQUIREMENTS_CLARIFIED",
}
DIMENSION_ALLOWED_STATES = {
    "requirements": {"REQUIREMENTS_UNRESOLVED", "REQUIREMENTS_CLARIFIED"},
    "source": {"SOURCE_UNCERTAIN", "SOURCE_CONFIRMED"},
    "branch_audit": {"BRANCH_UNTRUSTED", "BRANCH_AUDITED"},
    "chain": {"CHAIN_UNCERTAIN", "CHAIN_CONFIRMED"},
    "framework": {"FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED"},
    "execution_readiness": {"EXECUTION_NOT_READY", "EXECUTION_READY"},
    "merge": {"MERGE_BLOCKED", "MERGE_READY"},
    "validation": {"LANDED", "VALIDATION_PENDING", "VALIDATED"},
}
DIMENSIONS = set(DIMENSION_ALLOWED_STATES)

ALLOWED = {
    ("REQUIREMENTS_UNRESOLVED", "REQUIREMENTS_CLARIFIED"),
    ("SOURCE_UNCERTAIN", "SOURCE_CONFIRMED"),
    ("SOURCE_CONFIRMED", "SOURCE_UNCERTAIN"),
    ("BRANCH_UNTRUSTED", "BRANCH_AUDITED"),
    ("CHAIN_UNCERTAIN", "CHAIN_CONFIRMED"),
    ("CHAIN_CONFIRMED", "CHAIN_UNCERTAIN"),
    ("FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED"),
    ("EXECUTION_NOT_READY", "EXECUTION_READY"),
    ("EXECUTION_READY", "MERGE_BLOCKED"),
    ("EXECUTION_READY", "MERGE_READY"),
    ("MERGE_BLOCKED", "MERGE_READY"),
    ("MERGE_READY", "LANDED"),
    ("LANDED", "VALIDATION_PENDING"),
    ("LANDED", "MERGE_BLOCKED"),
    ("VALIDATION_PENDING", "VALIDATED"),
    ("VALIDATION_PENDING", "MERGE_BLOCKED"),
}


def validate_dimension_state(name: str, value: object) -> list[str]:
    if not isinstance(value, dict):
        return [f"dimensions.{name} must be an object"]
    dim_state = value.get("state")
    errors: list[str] = []
    allowed = DIMENSION_ALLOWED_STATES.get(name)
    if allowed is None:
        errors.append(f"dimensions.{name} is not a known dimension")
    elif not isinstance(dim_state, str) or dim_state not in allowed:
        errors.append(f"dimensions.{name}.state is invalid for this dimension")
    if "evidence_files" not in value:
        errors.append(f"dimensions.{name}.evidence_files must be present")
    elif not isinstance(value["evidence_files"], list):
        errors.append(f"dimensions.{name}.evidence_files must be an array")
    elif any(not isinstance(item, str) or not item for item in value["evidence_files"]):
        errors.append(f"dimensions.{name}.evidence_files items must be non-empty strings")
    if "pending" not in value:
        errors.append(f"dimensions.{name}.pending must be present")
    elif not isinstance(value["pending"], list):
        errors.append(f"dimensions.{name}.pending must be an array")
    if "next_action" in value and (not isinstance(value["next_action"], str) or not value["next_action"]):
        errors.append(f"dimensions.{name}.next_action must be a non-empty string")
    return errors


def validate_meta(value: object) -> list[str]:
    if not isinstance(value, dict):
        return ["meta must be an object"]
    errors: list[str] = []
    if not isinstance(value.get("schema_version"), int):
        errors.append("meta.schema_version must be an integer")
    if "created_at" in value and not isinstance(value["created_at"], str):
        errors.append("meta.created_at must be a string")
    if "source" in value and not isinstance(value["source"], str):
        errors.append("meta.source must be a string")
    return errors


def validate_execution(value: object) -> list[str]:
    if not isinstance(value, dict):
        return ["execution must be an object"]
    errors: list[str] = []
    for key in ("repo", "branch", "head", "ledger_file"):
        if key not in value:
            errors.append(f"execution.{key} must be present")
        elif not isinstance(value[key], str):
            errors.append(f"execution.{key} must be a string")
    for key in ("baseline", "current_unit"):
        if key in value and not isinstance(value[key], str):
            errors.append(f"execution.{key} must be a string")
    return errors


def validate(data: object, previous: str | None) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["checkpoint must be a JSON object"]
    state = data.get("state")
    states = state if isinstance(state, list) else [state]
    if not states or any(not isinstance(s, str) or s not in STATES for s in states):
        errors.append("state must contain known state name(s)")
    if previous and isinstance(state, list):
        errors.append("cannot validate a multi-dimension state array with scalar --previous-state")
    if isinstance(state, list):
        if not state:
            errors.append("state array must not be empty")
        if len(set(state)) != len(state):
            errors.append("state array must not contain duplicates")
        if "dimensions" not in data or not isinstance(data.get("dimensions"), dict):
            errors.append("state array requires dimensions for state ownership")
        else:
            owners = []
            for current in state:
                matches = [name for name, allowed in DIMENSION_ALLOWED_STATES.items() if current in allowed]
                if len(matches) != 1:
                    errors.append(f"state array member has ambiguous ownership: {current}")
                else:
                    owners.append(matches[0])
                    if matches[0] not in data["dimensions"]:
                        errors.append(f"state array member has no dimension entry: {current}")
            if len(set(owners)) != len(owners):
                errors.append("state array must contain at most one state per dimension")
    if not isinstance(data.get("evidence"), list):
        errors.append("evidence must be an array")
    elif any(not isinstance(item, str) or not item for item in data["evidence"]):
        errors.append("evidence items must be non-empty strings")
    if not isinstance(data.get("pending"), list):
        errors.append("pending must be an array")
    elif any(not isinstance(item, str) or not item for item in data["pending"]):
        errors.append("pending items must be non-empty strings")
    if not isinstance(data.get("next_action"), str) or not data.get("next_action"):
        errors.append("next_action must be a non-empty string")
    if "escalation" not in data:
        errors.append("escalation field is required")
    if previous and isinstance(state, str) and previous != state and (previous, state) not in ALLOWED:
        errors.append(f"illegal state transition: {previous} -> {state}")

    if "meta" in data:
        errors.extend(validate_meta(data["meta"]))
    if "dimensions" in data:
        dims = data["dimensions"]
        if not isinstance(dims, dict):
            errors.append("dimensions must be an object")
        else:
            unknown = sorted(set(dims) - DIMENSIONS)
            errors.extend(f"dimensions.{name} is not a known dimension" for name in unknown)
            for name, value in dims.items():
                if name in DIMENSIONS:
                    errors.extend(validate_dimension_state(name, value))
    if "execution" in data:
        errors.extend(validate_execution(data["execution"]))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint")
    parser.add_argument("--previous-state")
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.checkpoint).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"invalid checkpoint JSON: {exc}", file=sys.stderr)
        return 2
    errors = validate(data, args.previous_state)
    result = {"tool": "checkpoint-validate", "valid": not errors, "errors": errors, "facts_only": True}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
