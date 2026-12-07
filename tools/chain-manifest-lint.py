#!/usr/bin/env python3
"""Check the structural completeness of a backport chain manifest.

The linter does not infer dependencies or decide whether a patch is skippable;
it verifies that those decisions are explicitly recorded.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LAYERS = {
    "Required Chain", "Likely Required Chain", "Candidate Chain",
    "Proven Skippable Chain",
}


def validate(data: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict) or not isinstance(data.get("patches"), list):
        return ["patches must be an array"]
    patches = data["patches"]
    if not patches:
        return ["patches must not be empty"]
    ids: set[str] = set()
    orders: set[int] = set()
    order_by_id: dict[str, int] = {}
    listed_orders: list[int] = []
    for index, patch in enumerate(patches):
        prefix = f"patch[{index}]"
        if not isinstance(patch, dict):
            errors.append(f"{prefix} must be an object")
            continue
        ident = patch.get("id")
        if not isinstance(ident, str) or not ident:
            errors.append(f"{prefix}.id must be non-empty")
        elif ident in ids:
            errors.append(f"duplicate patch id: {ident}")
        else:
            ids.add(ident)
        order = patch.get("order")
        if not isinstance(order, int) or order < 1:
            errors.append(f"{prefix}.order must be a positive integer")
        elif order in orders:
            errors.append(f"duplicate patch order: {order}")
        else:
            orders.add(order)
            listed_orders.append(order)
            if isinstance(ident, str):
                order_by_id[ident] = order
        if patch.get("layer") not in LAYERS:
            errors.append(f"{prefix}.layer must be one of the four chain layers")
        if patch.get("status") not in {"carry", "skip"}:
            errors.append(f"{prefix}.status must be carry or skip")
        provenance = patch.get("provenance")
        if not isinstance(provenance, dict) or not provenance.get("source_tier"):
            errors.append(f"{prefix}.provenance.source_tier is required")
        dependencies = patch.get("depends_on", [])
        if not isinstance(dependencies, list) or any(not isinstance(d, str) for d in dependencies):
            errors.append(f"{prefix}.depends_on must be an array of patch ids")
        if patch.get("status") == "skip":
            if patch.get("layer") != "Proven Skippable Chain":
                errors.append(f"{prefix} skip must be in Proven Skippable Chain")
            if patch.get("skip_classification") != "Proven Skippable":
                errors.append(f"{prefix} skip requires Proven Skippable classification")
            if not isinstance(patch.get("rationale"), str) or not patch.get("rationale"):
                errors.append(f"{prefix} skip requires a rationale")
    for index, patch in enumerate(patches):
        if not isinstance(patch, dict):
            continue
        ident = patch.get("id")
        order = order_by_id.get(ident) if isinstance(ident, str) else None
        for dep in patch.get("depends_on", []) if isinstance(patch.get("depends_on", []), list) else []:
            if dep not in ids:
                errors.append(f"patch[{index}] depends on unknown patch: {dep}")
            elif order is not None and order_by_id[dep] >= order:
                errors.append(f"dependency must precede patch {ident}: {dep}")
    if orders and sorted(orders) != list(range(1, len(orders) + 1)):
        errors.append("patch order must be contiguous starting at 1")
    if listed_orders != sorted(listed_orders):
        errors.append("patches must be listed in ascending order")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"invalid manifest JSON: {exc}", file=sys.stderr)
        return 2
    errors = validate(data)
    result = {"tool": "chain-manifest-lint", "valid": not errors, "errors": errors, "facts_only": True}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
