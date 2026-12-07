#!/usr/bin/env python3
"""Check that a handoff matches validation output and Git state.

Phase gates:

  post-apply   after applying all patches in a batch/series: every failed
    apply must have a MERGE_BLOCKED conflict record bound to it; clean tree
    enforced. No validation result required.

  pre-merge    before committing adapted work (stage boundary): conflict
    records for all failures must exist and be valid. No validation result
    required. With --base, every commit in <base>..HEAD must also pass
    bk precommit-check --commit (conflict markers, lock balance, helper
    epoch, duplicate definitions, commit-message attribution).

  final        delivery gate: checkpoint state must be VALIDATED, a passing
    validation result is required, and all pairing/clean-tree checks pass.

  partial      mid-work stop (escalation, user decision, session handoff):
    same as post-apply but checkpoint must carry a non-VALIDATED state.

Evidence model:
  - every apply attempt must be supplied via --apply-result (in attempt order);
    accepted result files are apply-runner's apply-*.json and auto-apply's
    auto-apply-*.json (the latter carries passed/returncode alongside status)
  - every FAILED apply needs exactly one MERGE_BLOCKED conflict record bound to
    it via the record's 'apply_result' field, in failed-apply order
  - a successful apply must not be paired with a conflict record
  - the working tree must be clean; untracked .backport/ files are exempt

This tool reports facts and mechanical preconditions; it does not decide
whether the validation proves semantic correctness.
"""

from __future__ import annotations

import argparse
import json
import re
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

EXAMPLE = """examples:
  # after applying all patches (phase gate):
  python3 tools/handoff-state-validate.py --repo . --phase post-apply \\
      --checkpoint .backport/checkpoint.json \\
      --apply-result .backport/apply-0001.json --apply-result .backport/apply-0002.json \\
      --conflict-record .backport/conflict-0001.json

  # before committing adapted work (phase gate):
  python3 tools/handoff-state-validate.py --repo . --phase pre-merge \\
      --checkpoint .backport/checkpoint.json \\
      --apply-result .backport/apply-0001.json \\
      --conflict-record .backport/conflict-0001.json

  # final delivery (requires validation result + handoff doc OUTSIDE the repo):
  python3 tools/handoff-state-validate.py --repo . --phase final \\
      --checkpoint .backport/checkpoint.json \\
      --validation-result .backport/validation.json \\
      --apply-result .backport/apply-0001.json \\
      --conflict-record .backport/conflict-0001.json \\
      --handoff ../backport-handoff.md

  # mid-work stop (escalation / user decision / session handoff):
  python3 tools/handoff-state-validate.py --repo . --phase partial \\
      --checkpoint .backport/checkpoint.json \\
      --apply-result .backport/apply-0001.json \\
      --conflict-record .backport/conflict-0001.json

(one --conflict-record for each FAILED --apply-result, in the same order;
successful applies must not be paired with conflict records).

Delivery-tree cleanliness: the scan flags patch/mbox/rej/orig/diff files,
built selftest binaries, and stray evidence JSONs anywhere OUTSIDE
.backport/. final/partial phases BLOCK on findings; post-apply/pre-merge
warn. The human-readable handoff document is delivery residue too: it must
live outside the repository (e.g. next to the worktree), never inside it."""


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def load(path: str) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def workflow_artifact(path: str) -> bool:
    """Untracked evidence/checkpoint files are workflow state, not delivery."""
    return path.startswith(".backport/") or path.startswith(".backport-")


HANDOFF_TEMPLATE = """# Backport Handoff: <series name>
(write this file OUTSIDE the delivery repo, e.g. beside the worktree)

## Outcome
- phase gate: PROCEED (final) | PARTIAL stop at <state>
- target repo/branch/baseline:

## Commits (<base>..HEAD)
| # | subject | how (clean / adapted / local-repair / skipped+why) |

## Adapted patches - rationale per patch
-

## Validation actually run (commands + results)
-

## Residual risks / not validated
-
"""

# Workflow-residue path patterns. The delivery repo must only ever contain
# kernel code; anything matching these must never be staged or committed.
RESIDUE_EXACT_NAMES = {
    "checkpoint.json",
    "validation.json",
    "symbol-cache.json",
    "backport-handoff.md",
    "chain.json",
}
RESIDUE_GLOBS = (
    "apply-*",
    "conflict-*",
    "prereq-*",
    "probe-*",
)
RESIDUE_SUFFIXES = (".patch", ".mbox", ".rej", ".orig", ".diff")


def is_residue_path(rel: str) -> bool:
    """True when a repo-relative path is backport-workflow auxiliary content."""
    p = rel.lstrip("./")
    if p.startswith(".backport/") or p.startswith(".backport-"):
        return True
    base = p.rsplit("/", 1)[-1]
    if base in RESIDUE_EXACT_NAMES:
        return True
    if base.endswith(RESIDUE_SUFFIXES):
        return True
    for g in RESIDUE_GLOBS:
        if base.startswith(g[:-1]) and base.endswith(".json"):
            return True
    # agent helper scripts that leaked to the tree root
    if "/" not in p and (
        p.endswith(".sh")
        and any(k in base.lower() for k in ("apply", "am_", "commit", "backport"))
    ):
        return True
    return False


def scan_paths(paths: list[str]) -> list[str]:
    return sorted({p for p in paths if is_residue_path(p)})


def staged_files(root: Path) -> list[str]:
    out = git(root, "diff", "--cached", "--name-only")
    return [line for line in out.splitlines() if line.strip()]


def committed_files(root: Path, base: str) -> list[str]:
    out = git(root, "log", "--name-only", "--format=", f"{base}..HEAD")
    return sorted({line for line in out.splitlines() if line.strip()})


def conflict_record_errors(data: object, index: int, root: Path) -> list[str]:
    """Return structural errors for one MERGE_BLOCKED record."""
    errors: list[str] = []
    if not isinstance(data, dict) or data.get("state") != "MERGE_BLOCKED":
        errors.append(f"conflict_record[{index}].state")
    conflicts = data.get("conflicts") if isinstance(data, dict) else None
    if not isinstance(conflicts, list) or not conflicts:
        errors.append(f"conflict_record[{index}].conflicts")
        return errors
    for conflict_index, conflict in enumerate(conflicts):
        if not isinstance(conflict, dict):
            errors.append(f"conflict_record[{index}].conflicts[{conflict_index}]")
            continue
        for field in ("path", "class", "decision", "evidence"):
            value = conflict.get(field)
            if not value or (field == "evidence" and (
                    not isinstance(value, list)
                     or any(not isinstance(item, str) or not item for item in value)
             )):
                errors.append(
                    f"conflict_record[{index}].conflicts[{conflict_index}].{field}"
                )
        # INV-2: a skip decision is only valid with mechanical proof.
        # The record must cite at least one existing evidence file; JSON
        # evidence under .backport/ must be tool-written, not hand-forged.
        decision = str(conflict.get("decision", "")).lower()
        if "skip" in decision:
            proof = conflict.get("skip_proof")
            if (not isinstance(proof, list) or not proof
                    or not all(isinstance(p, str) and p.strip() for p in proof)):
                errors.append(
                    f"conflict_record[{index}].conflicts[{conflict_index}].skip_proof"
                )
            else:
                for p in proof:
                    pp = Path(p.strip())
                    resolved = pp if pp.is_absolute() else root / pp
                    if not resolved.is_file():
                        errors.append(
                            f"conflict_record[{index}].conflicts[{conflict_index}].skip_proof"
                            f" (missing file: {p.strip()})"
                        )
                    elif resolved.suffix == ".json" and ".backport" in resolved.parts:
                        try:
                            payload = json.loads(resolved.read_text(encoding="utf-8"))
                        except (OSError, json.JSONDecodeError):
                            payload = None
                        if not isinstance(payload, dict) or not payload.get("tool"):
                            errors.append(
                                f"conflict_record[{index}].conflicts[{conflict_index}].skip_proof"
                                f" (not tool-written: {p.strip()})"
                            )
    return errors


def precommit_gate(root: Path, base: str) -> list[str]:
    """Run bk precommit-check --commit for every commit in <base>..HEAD.

    Adapted content must survive the mechanical content checks at the
    merge boundary; blocking findings are returned for the gate output.
    """
    findings: list[str] = []
    tool = Path(__file__).resolve().parent / "precommit-check.py"
    out = git(root, "rev-list", "--reverse", f"{base}..HEAD")
    for sha in out.split():
        proc = subprocess.run(
            [sys.executable, str(tool), "--commit", sha],
            cwd=root, text=True, capture_output=True,
        )
        if proc.returncode == 0:
            continue
        detail = f"exit {proc.returncode}"
        try:
            payload = json.loads(proc.stdout)
            fails = payload.get("fail") or []
            if fails:
                detail = ", ".join(fails)
        except json.JSONDecodeError:
            pass
        findings.append(f"{sha[:12]}: {detail}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=EXAMPLE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--repo", default=".")
    parser.add_argument(
        "--phase",
        choices=("post-apply", "pre-merge", "final", "partial"),
        default="final",
        help=(
            "post-apply/pre-merge: phase gates after applying / before "
            "committing adapted work (no validation required); final: delivery "
            "gate (VALIDATED checkpoint + passing validation required); "
            "partial: mid-work stop gate (escalation or session handoff; no "
            "validation required, pairing still enforced)"
        ),
    )
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument(
        "--validation-result",
        help="validation-runner result (required in final phase, ignored-optional otherwise)",
    )
    parser.add_argument(
        "--apply-result",
        action="append",
        default=[],
        help="apply-runner or auto-apply result file(s), in attempt order; "
             "every failed one needs exactly one MERGE_BLOCKED conflict record",
    )
    parser.add_argument(
        "--conflict-record",
        action="append",
        default=[],
        help="one MERGE_BLOCKED record for each failed apply, in failed-apply order",
    )
    parser.add_argument(
        "--handoff",
        help=(
            "human-readable handoff document; REQUIRED in final phase and must "
            "live OUTSIDE the repository - the delivery tree only ever contains "
            "kernel code, never workflow auxiliary content"
        ),
    )
    parser.add_argument(
        "--base",
        help="baseline commit the backport sits on; enables the committed-content scan over <base>..HEAD (strongly recommended at every phase)",
    )
    parser.add_argument(
        "--fixes-scan",
        help="fixes-chain result (fixes-scan-NNNN.json); REQUIRED in final phase when "
             "the handoff claims there are no follow-up fixes for the delivered units",
    )
    args = parser.parse_args(argv)
    if args.phase == "final" and not args.validation_result:
        parser.error("--validation-result is required in --phase final (use post-apply/pre-merge/partial for mid-work gates)")
    if args.phase == "final" and not args.handoff:
        parser.error("--handoff is required in --phase final (the delivery repo must not contain auxiliary content; write the handoff beside the worktree)")
    if args.phase == "final" and not args.base:
        parser.error("--base is required in --phase final so committed-content purity can be checked")
    missing: list[str] = []
    warnings: list[str] = []
    try:
        root = Path(git(Path(args.repo), "rev-parse", "--show-toplevel").strip())
        checkpoint = load(args.checkpoint)
        validation = load(args.validation_result) if args.validation_result else None
        status = git(root, "status", "--porcelain")
    except (OSError, json.JSONDecodeError, RuntimeError) as exc:
        print(json.dumps({"tool": "handoff-state-validate", "outcome": "ERROR", "error": str(exc)}))
        return 2

    for label, path in (
        ("checkpoint", args.checkpoint),
        *[("validation_result", args.validation_result) if args.validation_result else ("validation_result", "")],
        *[("conflict_record", path) for path in args.conflict_record],
    ):
        if not path:
            continue
        if not Path(path).resolve().is_relative_to(root.resolve()):
            warnings.append(
                f"{label} lives outside the repository ({path}); prefer <repo>/.backport/ so evidence survives with the worktree"
            )

    # ── auxiliary-content scan: the delivery repo only ever holds kernel code ──
    staged_workflow_files: list[str] = []
    committed_workflow_files: list[str] = []
    try:
        staged_workflow_files = scan_paths(staged_files(root))
        if args.base:
            committed_workflow_files = scan_paths(committed_files(root, args.base))
        else:
            warnings.append(
                "--base not supplied; committed-content scan skipped (staged scan still enforced)"
            )
    except RuntimeError as exc:
        print(json.dumps({"tool": "handoff-state-validate", "outcome": "ERROR",
                          "error": f"auxiliary-content scan failed: {exc}"}))
        return 2
    if staged_workflow_files:
        missing.append("staged_workflow_files")
    if committed_workflow_files:
        missing.append("committed_workflow_files")

    # ── handoff document (final phase): must exist, must be outside the repo ──
    handoff_note = None
    if args.handoff:
        hp = Path(args.handoff).resolve()
        inside_repo = hp.is_relative_to(root.resolve())
        if inside_repo:
            missing.append("handoff_outside_repo")
        elif not hp.is_file() or hp.stat().st_size < 200:
            missing.append("handoff_document")
        handoff_note = str(hp)
    elif args.phase == "final":
        missing.append("handoff_document")  # defensive; parser.error already guards

    # ── follow-up claim binding (final phase): a "no follow-up fixes" claim
    # must rest on a machine-written fixes-chain result, never on narrative ──
    if args.phase == "final" and args.handoff:
        handoff_text = ""
        try:
            handoff_text = Path(args.handoff).read_text(encoding="utf-8", errors="replace")
        except OSError:
            handoff_text = ""
        if re.search(r"(?i)no\s+(?:known\s+|outstanding\s+)?follow[\s-]?up", handoff_text):
            scan = None
            if args.fixes_scan:
                try:
                    scan = load(args.fixes_scan)
                except (OSError, json.JSONDecodeError):
                    scan = None
            if not isinstance(scan, dict) or scan.get("tool") != "fixes-chain":
                missing.append("fixes_scan_evidence")
                warnings.append(
                    "handoff claims no follow-up fixes without a tool-written "
                    "fixes-chain result; run: bk fixes-chain missing-fixups ..."
                )
            else:
                candidates = scan.get("candidates")
                if not isinstance(candidates, list):
                    missing.append("fixes_scan_evidence")
                elif candidates:
                    missing.append("fixes_scan_candidates_outstanding")
                    warnings.append(
                        f"fixes-chain reports {len(candidates)} unlanded follow-up "
                        "candidate(s); land or explicitly defer them before "
                        "claiming no follow-ups"
                    )

    canonical_state_values = {
        "REQUIREMENTS_UNRESOLVED", "REQUIREMENTS_CLARIFIED",
        "SOURCE_UNCERTAIN", "SOURCE_CONFIRMED", "BRANCH_UNTRUSTED",
        "BRANCH_AUDITED", "CHAIN_UNCERTAIN", "CHAIN_CONFIRMED",
        "FRAMEWORK_UNCERTAIN", "FRAMEWORK_CLOSED", "EXECUTION_NOT_READY",
        "EXECUTION_READY", "MERGE_BLOCKED", "MERGE_READY", "LANDED",
        "VALIDATION_PENDING", "VALIDATED",
    }
    checkpoint_state = checkpoint.get("state") if isinstance(checkpoint, dict) else None
    checkpoint_states: list[object] = []
    if isinstance(checkpoint, list):
        checkpoint_states = [
            entry.get("state") if isinstance(entry, dict) else None
            for entry in checkpoint
        ]
        if checkpoint:
            last_entry = checkpoint[-1] if isinstance(checkpoint[-1], dict) else {}
            checkpoint_state = last_entry.get("state", "UNKNOWN")
    # canonical-shape lint (audit-first: warn, never block)
    if isinstance(checkpoint, dict):
        # mirrors tools/checkpoint-validate.py STATES
        if not isinstance(checkpoint_state, str):
            warnings.append(
                "checkpoint 'state' is not a plain state string; canonical shape "
                "is {'state': '<STATE>', 'evidence': [...], 'pending': [...], "
                "'next_action': '...'} - check with: bk checkpoint-validate"
            )
        elif checkpoint_state not in canonical_state_values and checkpoint_state not in ("UNKNOWN",):
            warnings.append(f"checkpoint 'state' value '{checkpoint_state}' is not a known state name")
        if "evidence" in checkpoint and not isinstance(checkpoint.get("evidence"), list):
            warnings.append("checkpoint 'evidence' should be an array (canonical schema)")
        if "pending" in checkpoint and not isinstance(checkpoint.get("pending"), list):
            warnings.append("checkpoint 'pending' should be an array (canonical schema)")
        if "next_action" in checkpoint and not isinstance(checkpoint.get("next_action"), str):
            warnings.append("checkpoint 'next_action' should be a string (canonical schema)")
    if args.phase == "final":
        if not isinstance(checkpoint, dict):
            missing.append("checkpoint.object")
        if checkpoint_state != "VALIDATED":
            missing.append("checkpoint.state_VALIDATED")
        dimensions = checkpoint.get("dimensions") if isinstance(checkpoint, dict) else None
        validation_dimension = dimensions.get("validation") if isinstance(dimensions, dict) else None
        if not isinstance(validation_dimension, dict) or validation_dimension.get("state") != "VALIDATED":
            missing.append("checkpoint.validation_dimension_VALIDATED")
        required_dimensions = {
            "requirements", "source", "branch_audit", "chain", "framework",
            "execution_readiness", "merge", "validation",
        }
        if not isinstance(dimensions, dict) or set(dimensions) != required_dimensions:
            missing.append("checkpoint.dimensions_complete")
        execution = checkpoint.get("execution") if isinstance(checkpoint, dict) else None
        if not isinstance(execution, dict) or execution.get("repo") not in (None, ".", str(root)):
            missing.append("checkpoint.execution.repo")
        if isinstance(execution, dict):
            for key in ("repo", "branch", "head", "ledger_file"):
                if not isinstance(execution.get(key), str) or not execution.get(key):
                    missing.append(f"checkpoint.execution.{key}")
            current_head = git(root, "rev-parse", "HEAD").strip()
            if execution.get("head") and execution.get("head") != current_head:
                missing.append("checkpoint.execution.head")
            current_branch = git(root, "symbolic-ref", "--short", "-q", "HEAD").strip() or "HEAD"
            if execution.get("branch") and execution.get("branch") != current_branch:
                missing.append("checkpoint.execution.branch")
        final_states = {
            "requirements": "REQUIREMENTS_CLARIFIED", "source": "SOURCE_CONFIRMED",
            "branch_audit": "BRANCH_AUDITED", "chain": "CHAIN_CONFIRMED",
            "framework": "FRAMEWORK_CLOSED", "execution_readiness": "EXECUTION_READY",
            "merge": "MERGE_READY", "validation": "VALIDATED",
        }
        if isinstance(dimensions, dict):
            for name, expected_state in final_states.items():
                dimension = dimensions.get(name)
                if not isinstance(dimension, dict) or dimension.get("state") != expected_state:
                    missing.append(f"checkpoint.dimension_state.{name}")
                elif not isinstance(dimension.get("evidence_files"), list) or not dimension["evidence_files"]:
                    missing.append(f"checkpoint.dimension_evidence.{name}")
                else:
                    for evidence_file in dimension["evidence_files"]:
                        evidence_path = Path(evidence_file)
                        if not isinstance(evidence_file, str) or not evidence_file:
                            missing.append(f"checkpoint.dimension_evidence.{name}")
                            break
                        resolved_evidence = (root / evidence_path).resolve() if not evidence_path.is_absolute() else evidence_path.resolve()
                        if (not resolved_evidence.is_relative_to(root.resolve())
                                or not resolved_evidence.is_file()):
                            missing.append(f"checkpoint.dimension_evidence.{name}")
                            break
                if isinstance(dimension, dict) and dimension.get("pending"):
                    missing.append(f"checkpoint.dimension_pending.{name}")
        if not isinstance(validation, dict) or validation.get("passed") is not True:
            missing.append("validation.passed")
        else:
            # provenance note (never a block): machine-generated runner
            # evidence vs agent self-attested results are both accepted;
            # the difference is surfaced so reviewers can weigh it.
            if validation.get("tool") != "validation-runner" or not isinstance(validation.get("schema_version"), int):
                missing.append("validation.provenance")
            if not isinstance(validation.get("repo"), str) or Path(validation["repo"]).resolve() != root.resolve():
                missing.append("validation.repo")
            if not isinstance(validation.get("base"), str) or not Path(validation["base"]).resolve().is_relative_to(root.resolve()):
                missing.append("validation.base")
            current_head = git(root, "rev-parse", "HEAD").strip()
            if not isinstance(validation.get("head"), str) or validation["head"] != current_head:
                missing.append("validation.head")
        checks = validation.get("checks") if isinstance(validation, dict) else None
        if not isinstance(checks, list) or not checks:
            missing.append("validation.checks")
        else:
            for index, check in enumerate(checks):
                if (not isinstance(check, dict)
                        or not isinstance(check.get("name"), str)
                        or not isinstance(check.get("command"), list)
                        or not check.get("command")
                        or any(not isinstance(item, str) for item in check["command"])
                        or check.get("passed") is not True
                        or check.get("returncode") != 0):
                    missing.append(f"validation.checks[{index}]")
                artifacts = check.get("artifacts") if isinstance(check, dict) else None
                if not isinstance(artifacts, list):
                    missing.append(f"validation.checks[{index}].artifacts")
                else:
                    for artifact in artifacts:
                        if not isinstance(artifact, dict) or artifact.get("exists") is not True:
                            missing.append(f"validation.checks[{index}].artifacts")
                            break
    elif args.phase == "partial":
        # partial stop: checkpoint must honestly carry a non-VALIDATED state
        # supports both dict checkpoints and list-state checkpoints (JSON arrays)
        if not checkpoint_state:
            missing.append("checkpoint.state")
        elif not isinstance(checkpoint_state, (str, list)):
            missing.append("checkpoint.state_type")
        elif isinstance(checkpoint_state, str) and checkpoint_state not in canonical_state_values:
            missing.append("checkpoint.state_known")
        elif (
            checkpoint_state == "VALIDATED"
            or "VALIDATED" in checkpoint_states
        ):
            missing.append("partial_checkpoint_not_validated")
        if validation is not None:
            warnings.append(
                "--phase partial ignores --validation-result; resume and validate before final delivery"
            )
    else:
        # post-apply or pre-merge: phase gates, no validation required
        if validation is not None:
            warnings.append(
                f"--phase {args.phase} ignores --validation-result; it is not needed at this stage"
            )
        if args.phase == "pre-merge":
            if not args.base:
                warnings.append(
                    "--base not supplied; precommit content checks skipped at pre-merge"
                )
            else:
                precommit_failures = precommit_gate(root, args.base)
                if precommit_failures:
                    missing.append("precommit_content_check")
                    warnings.append(
                        "precommit-check blocking failures: " + "; ".join(precommit_failures)
                    )
    dirty = [line[3:] for line in status.splitlines() if not workflow_artifact(line[3:])]
    if dirty:
        missing.append("working_tree_clean")
    apply_results: list[dict | None] = []
    if not args.apply_result:
        if args.phase == "final":
            missing.append("apply_results")
        else:
            warnings.append("no apply results supplied; nothing has been applied yet?")
    # Discovery covers both apply-runner (apply-*.json) and auto-apply
    # (auto-apply-*.json) evidence; anything discovered but not supplied
    # is flagged so a stop cannot silently drop failed attempts.
    discovered_apply = sorted(
        [
            *(root / ".backport").glob("apply-*.json"),
            *(root / ".backport").glob("auto-apply-*.json"),
        ]
    )
    supplied_apply = {str(Path(path).resolve()) for path in args.apply_result}
    if len(supplied_apply) != len(args.apply_result):
        missing.append("duplicate_apply_results")
    if discovered_apply:
        missing_files = [
            str(path.relative_to(root))
            for path in discovered_apply
            if str(path.resolve()) not in supplied_apply
        ]
        if missing_files:
            missing.append("apply_results_incomplete")
            warnings.append(
                "discovered apply evidence not supplied: " + ", ".join(missing_files)
            )
    for path in args.apply_result:
        evidence_path = Path(path)
        resolved_path = evidence_path.resolve()
        if (not resolved_path.is_relative_to(root.resolve())
                or evidence_path.is_symlink()
                or not str(resolved_path).startswith(str((root / ".backport").resolve()) + "/")):
            missing.append("apply_result.path")
        try:
            apply_result = load(path)
        except (OSError, json.JSONDecodeError):
            apply_result = None
        apply_results.append(apply_result if isinstance(apply_result, dict) else None)
        if not isinstance(apply_result, dict):
            missing.append("apply_result")
        elif apply_result.get("tool") not in ("apply-runner", "auto-apply", "deliver-reconstruct"):
            missing.append("apply_result.tool")
        elif apply_result.get("tool") != "deliver-reconstruct" and apply_result.get("repo") != str(root):
            missing.append("apply_result.repo")
        elif apply_result.get("tool") == "deliver-reconstruct" and (
            apply_result.get("repo") != str(root)
            or not isinstance(apply_result.get("commit"), str)
            or not isinstance(apply_result.get("patch"), str)
        ):
            missing.append("apply_result.reconstruction")
        elif not isinstance(apply_result.get("returncode"), int):
            missing.append("apply_result.returncode")
        elif (apply_result.get("passed") is True) != (apply_result.get("returncode") == 0):
            missing.append("apply_result.consistency")

    failed_apply_indexes = [
        index
        for index, apply_result in enumerate(apply_results)
        if isinstance(apply_result, dict)
        and apply_result.get("passed") is False
        and apply_result.get("returncode") != 0
    ]
    if len(args.conflict_record) != len(failed_apply_indexes):
        missing.append("conflict_record_count")
    if len(args.conflict_record) < len(failed_apply_indexes):
        for index in range(len(args.conflict_record), len(failed_apply_indexes)):
            missing.append(f"conflict_record[{index}]")
    if len(args.conflict_record) > len(failed_apply_indexes):
        missing.append("conflict_record_unpaired")
    for index, path in enumerate(args.conflict_record):
        try:
            conflict_record = load(path)
        except (OSError, json.JSONDecodeError):
            conflict_record = None
        missing.extend(conflict_record_errors(conflict_record, index, root))
        expected_index = failed_apply_indexes[index] if index < len(failed_apply_indexes) else None
        expected = args.apply_result[expected_index] if expected_index is not None else None
        bound = conflict_record.get("apply_result") if isinstance(conflict_record, dict) else None
        if not isinstance(bound, str) or expected is None:
            missing.append(f"conflict_record[{index}].apply_result")
        elif not Path(bound).resolve().is_relative_to((root / ".backport").resolve()):
            missing.append(f"conflict_record[{index}].apply_result")
        elif str(Path(bound).resolve()) != str(Path(expected).resolve()):
            missing.append(f"conflict_record[{index}].apply_result")
    if any(".rej" in line for line in status.splitlines()):
        missing.append("reject_artifacts")
    if any(
        "U" in line[:2] or line[:2] in ("DD", "AA")
        for line in status.splitlines()
        if len(line) >= 2
    ):
        missing.append("unmerged_paths")
    missing = sorted(set(missing))
    payload = {
        "tool": "handoff-state-validate",
        "phase": args.phase,
        "repo": str(root),
        "checkpoint_state": checkpoint_state,
        "handoff_file": handoff_note,
        "staged_workflow_files": staged_workflow_files,
        "committed_workflow_files": committed_workflow_files,
        "outcome": ("PROCEED" if not missing else "BLOCK"),
        "missing": missing,
        "warnings": sorted(set(warnings)),
        "status_entries": [line for line in status.splitlines() if not workflow_artifact(line[3:])] if status else [],
        "exempt_workflow_artifacts": [
            line[3:] for line in status.splitlines() if workflow_artifact(line[3:])
        ],
        "facts_only": True,
    }
    if any(m.startswith("conflict_record") for m in missing):
        payload["conflict_record_template"] = CONFLICT_RECORD_TEMPLATE
    if any(m.startswith("handoff") for m in missing):
        payload["handoff_template"] = HANDOFF_TEMPLATE
        payload["next_steps"] = [
            "write the handoff document OUTSIDE the delivery repo (e.g. ../backport-handoff.md next to the worktree) using handoff_template",
            "the delivery repo must only ever contain kernel code - never commit .backport/, patch files, evidence JSONs, or helper scripts",
            "re-run with --handoff <path> (and --base <baseline> so the committed-content scan covers <base>..HEAD)",
        ]
    if staged_workflow_files or committed_workflow_files:
        payload["next_steps"] = [
            "remove the auxiliary content from git: git restore --staged <files> and/or rewrite/drop the offending commits (git rebase --drop / reset)",
            f"keep workflow evidence under .backport/ (untracked) and documents outside the repo; offending files: "
            + ", ".join((staged_workflow_files + committed_workflow_files)[:8]),
            "re-run this gate afterwards",
        ]
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
