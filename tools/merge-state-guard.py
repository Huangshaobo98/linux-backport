#!/usr/bin/env python3
"""Guard manual merge edits with explicit conflict evidence.

This tool reports repository facts and blocks when reject artifacts or
unmerged paths remain.  Before hand editing, a MERGE_BLOCKED conflict record
is required; the tool does not decide whether a proposed adaptation is safe.

The conflict record is a JSON file with this schema (one record per failed
apply attempt, not per file; list every failing file inside 'conflicts')::

    {
      "state": "MERGE_BLOCKED",
      "apply_result": "<path of the failed apply-runner result this record classifies>",
      "conflicts": [
        {
          "path": "drivers/foo.c",
          "class": "context-drift | API-epoch mismatch | structural | ...",
          "decision": "adapted-pick | proven-skippable | escalate",
          "evidence": ["apply 0001 failed", "target API differs at line N"]
        }
      ]
    }
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

CONFLICT_RECORD_TEMPLATE = {
    "state": "MERGE_BLOCKED",
    "apply_result": "<path of the failed apply-runner result this record classifies>",
    "conflicts": [
        {
            "path": "drivers/foo.c",
            "class": "context-drift",
            "decision": "adapted-pick",
            "evidence": ["apply failed at this file", "observed API difference"],
        }
    ],
}

FAILED_APPLY_NEXT_STEPS = [
    "a failed apply must be classified before editing: create ONE MERGE_BLOCKED conflict record whose 'apply_result' field points at the failed apply result",
    "then run: merge-state-guard --mode before-edit --conflict-record <record.json>",
]


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def repo_root(path: Path) -> Path:
    value = git(path, "rev-parse", "--show-toplevel").strip()
    return Path(value)


def reject_artifacts(root: Path) -> list[str]:
    return sorted(
        str(path.relative_to(root))
        for path in root.rglob("*.rej")
        if ".git" not in path.parts
    )


def unmerged_paths(status: str) -> list[str]:
    paths: list[str] = []
    for line in status.splitlines():
        if len(line) >= 3 and ("U" in line[:2] or line[:2] in ("DD", "AA")):
            paths.append(line[3:])
    return sorted(paths)


def active_operations(root: Path) -> list[str]:
    git_dir = Path(git(root, "rev-parse", "--git-dir").strip())
    if not git_dir.is_absolute():
        git_dir = root / git_dir
    markers = {
        "rebase-merge": git_dir / "rebase-merge",
        "rebase-apply": git_dir / "rebase-apply",
        "CHERRY_PICK_HEAD": git_dir / "CHERRY_PICK_HEAD",
        "MERGE_HEAD": git_dir / "MERGE_HEAD",
        "AM_HEAD": git_dir / "AM_HEAD",
        "REVERT_HEAD": git_dir / "REVERT_HEAD",
        "BISECT_LOG": git_dir / "BISECT_LOG",
    }
    return sorted(name for name, marker in markers.items() if marker.exists())


def record_errors(path: Path | None, root: Path) -> list[str]:
    if path is None:
        return ["conflict_record"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ["conflict_record"]
    errors: list[str] = []
    if not isinstance(data, dict) or data.get("state") != "MERGE_BLOCKED":
        errors.append("conflict_record.state")
    bound = data.get("apply_result") if isinstance(data, dict) else None
    if not isinstance(bound, str) or not bound:
        errors.append("conflict_record.apply_result")
    else:
        bound_path = Path(bound).resolve()
        repo_root_path = root.resolve()
        if (not bound_path.is_relative_to(repo_root_path)
                or not bound_path.is_relative_to((root / ".backport").resolve())
                or bound_path.name.startswith("conflict-")
                or bound_path.is_symlink()):
            errors.append("conflict_record.apply_result_outside_repo")
        try:
            apply = json.loads(bound_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            apply = None
        if (not isinstance(apply, dict)
                or apply.get("tool") not in ("apply-runner", "auto-apply")
                or apply.get("repo") != str(root)
                or apply.get("passed") is not False
                or apply.get("returncode", 0) == 0):
            errors.append("conflict_record.apply_result_not_failed")
    conflicts = data.get("conflicts") if isinstance(data, dict) else None
    if not isinstance(conflicts, list) or not conflicts:
        return errors + ["conflict_record.conflicts"]
    for index, conflict in enumerate(conflicts):
        if not isinstance(conflict, dict):
            errors.append(f"conflict_record.conflicts[{index}]")
            continue
        for field in ("path", "class", "decision", "evidence"):
            value = conflict.get(field)
            if not value or (field == "evidence" and (not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value))):
                errors.append(f"conflict_record.conflicts[{index}].{field}")
        if isinstance(conflict.get("path"), str):
            conflict_path = (root / conflict["path"]).resolve()
            if not conflict_path.is_relative_to(root.resolve()):
                errors.append(f"conflict_record.conflicts[{index}].path_outside_repo")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "example:\n"
            "  python3 tools/merge-state-guard.py --repo . --mode after-apply \\\n"
            "      --apply-result .backport/apply-0001.json\n"
            "  # batch/scripted replay - pass every result, one flag per file:\n"
            "  python3 tools/merge-state-guard.py --repo . --mode after-apply \\\n"
            "      --apply-result .backport/apply-0001.json --apply-result .backport/apply-0002.json\n"
            "  python3 tools/merge-state-guard.py --repo . --mode before-edit \\\n"
            "      --conflict-record .backport/conflict-0001.json\n"
            "when a conflict record is missing or invalid, the BLOCK payload carries a\n"
            "fill-in 'conflict_record_template' - no need to read tool sources."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--repo", default=".")
    parser.add_argument("--mode", choices=("before-edit", "after-apply"), required=True)
    parser.add_argument("--conflict-record")
    parser.add_argument(
        "--apply-result",
        action="append",
        help=(
            "apply-runner result file(s); repeatable for batch/scripted replay "
            "(one flag per result)"
        ),
    )
    args = parser.parse_args(argv)
    try:
        root = repo_root(Path(args.repo))
        status = git(root, "status", "--porcelain")
        rejects = reject_artifacts(root)
        unmerged = unmerged_paths(status)
        operations = active_operations(root)
    except (OSError, RuntimeError) as exc:
        print(json.dumps({"tool": "merge-state-guard", "outcome": "ERROR", "error": str(exc)}))
        return 2

    missing: list[str] = []
    if rejects:
        missing.append("reject_artifacts")
    if unmerged:
        missing.append("unmerged_paths")
    if operations:
        missing.append("active_git_operation")
    record_missing = False
    payload_failed: list[str] = []
    if args.mode == "before-edit":
        errors = record_errors(Path(args.conflict_record) if args.conflict_record else None, root)
        missing.extend(errors)
        record_missing = bool(errors)
    elif args.apply_result:
        failed_results: list[str] = []
        for apply_path in args.apply_result:
            try:
                apply_result = json.loads(Path(apply_path).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                apply_result = None
            apply_file = Path(apply_path)
            apply_resolved = apply_file.resolve()
            if (not apply_resolved.is_relative_to(root.resolve())
                    or not apply_resolved.is_relative_to((root / ".backport").resolve())
                    or apply_file.is_symlink()):
                missing.append("apply_result.path")
            try:
                apply_result = json.loads(apply_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                apply_result = None
            if not isinstance(apply_result, dict):
                missing.append("apply_result")
                failed_results.append(apply_path)
                continue
            if apply_result.get("tool") not in ("apply-runner", "auto-apply"):
                missing.append("apply_result.tool")
            if apply_result.get("repo") != str(root):
                missing.append("apply_result.repo")
            if apply_result.get("passed") is not True or apply_result.get("returncode") != 0:
                failed_results.append(apply_path)
        if failed_results:
            missing.append("apply_failure")
            payload_failed = failed_results
        else:
            payload_failed = []
    else:
        missing.append("apply_result")
        payload_failed = []
    missing = sorted(set(missing))
    total_apply = len(args.apply_result or []) if args.mode == "after-apply" else 0
    payload = {
        "tool": "merge-state-guard",
        "mode": args.mode,
        "repo": str(root),
        "outcome": "PROCEED" if not missing else "BLOCK",
        "missing": missing,
        "reject_artifacts": rejects,
        "unmerged_paths": unmerged,
        "active_git_operations": operations,
        "failed_apply_results": payload_failed,
        "total_apply_count": total_apply,
        "failed_apply_count": len(payload_failed),
        "facts_only": True,
    }
    if record_missing:
        payload["conflict_record_template"] = CONFLICT_RECORD_TEMPLATE
        payload["next_steps"] = [
            "fill in the conflict_record_template (one record per failed apply attempt; list every failing file in 'conflicts')",
            "bind it to the failed apply result via its 'apply_result' field",
            "re-run: merge-state-guard --mode before-edit --conflict-record <record.json>",
        ]
    if "apply_failure" in missing:
        payload["next_steps"] = [
            *FAILED_APPLY_NEXT_STEPS,
            "after a scripted/batch replay, pass every result file: "
            "--apply-result .backport/apply-0001.json --apply-result .backport/apply-0002.json ...",
        ]
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
