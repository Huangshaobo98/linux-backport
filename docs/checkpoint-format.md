# Checkpoint Format

## Purpose

A checkpoint is the machine-readable record of the current state, written after every action that changes state or pauses work. It is cheap, structured, and precedes any prose handoff. Handoffs remain for phase completion, session interruption, escalation, and user-visible decisions — not for every patch.

## Shape

Checkpoint records are JSON. The base fields:

```json
{
  "state": "MERGE_BLOCKED",
  "evidence": [
    "conflict classified: missing-helper (INV-1, INV-2)",
    "symbol foo_bar_epoch absent in target tree; present upstream since 6.1"
  ],
  "pending": [
    "confirm whether helper semantics exist under a different target-tree name"
  ],
  "next_action": "merge-conflict-triage: classify remaining conflicts in drivers/net/foo.c",
  "escalation": null
}
```

Field rules:

- `state`: one state name from `docs/state-model.md` per dimension that is open; if several dimensions are open, use an array.
- `evidence`: repository-observed facts only (branch, diff, symbol, tool output). Narrative claims are not evidence.
- `pending`: exactly the missing evidence that blocks the next transition.
- `next_action`: one concrete action that closes the most critical gap.
- `escalation`: the user decision or escalation trigger, or null. When non-null, this checkpoint must be followed by an escalation in `docs/policy/escalation.md` format.

For resumable tasks, checkpoints should also carry an optional recovery-oriented block:

```json
{
  "meta": {
    "schema_version": 2,
    "task_id": "backport-abc-123",
    "created_at": "2026-08-27T14:20:00Z",
    "source": "checkpoint-compose"
  },
  "dimensions": {
    "requirements": {
      "state": "REQUIREMENTS_CLARIFIED",
      "evidence_files": [".backport/task-brief.md", ".backport/plan.md"],
      "pending": [],
      "next_action": "requirement-clarification: reconfirm scope before execution"
    },
    "branch_audit": {
      "state": "BRANCH_AUDITED",
      "evidence_files": [".backport/branch-audit-draft.json"],
      "pending": [],
      "next_action": "resume-audit: continue from audited branch"
    }
  },
  "execution": {
    "repo": ".",
    "branch": "vendor-5.10",
    "head": "0c1d2e3f4a5b",
    "baseline": "6f7a8b9c0d1e",
    "current_unit": "0017",
    "ledger_file": ".backport/ledger.json"
  }
}
```

These fields are optional, but when present they must be fact-only and derived from repository or evidence state:

- `meta`: machine metadata for the checkpoint itself (`schema_version`, `task_id`, `created_at`, `source` tool that produced or refreshed it).
- `dimensions`: the eight state-model dimensions that are currently open or most relevant, each with the dimension state, referenced evidence files, blocking items, and one concrete next action.
- `execution`: current git/evidence anchors needed for resume (`repo`, `branch`, `head`, `ledger_file`, plus optional `baseline` and `current_unit` when they are known).

Rules:

- Do not use `meta`, `dimensions`, or `execution` to carry narrative conclusions.
- Every `evidence_files` entry must reference a file that exists or was intentionally consumed into another recorded evidence artifact.
- `dimensions` is a recovery aid, not a second source of truth: when a derived snapshot disagrees with the latest checkpoint or tool evidence, regenerate the checkpoint from the current evidence.

## When To Write

- every state transition,
- every pause longer than one action,
- every escalation (before the escalation message),
- before any handoff.

For resumed or multi-patch tasks, prefer a checkpoint refreshed from tool output instead of a hand-maintained snapshot. `bk checkpoint-compose` is the recommended mechanical source for the enhanced fields.

## Checkpoint vs Handoff

| | Checkpoint | Handoff |
| --- | --- | --- |
| Cost | low, structured, machine-readable | high, prose |
| When | state change, pause, escalation | phase completion, session interruption, escalation, user-visible decision |
| Purpose | later agents and tools resume from evidence | humans/agents need the reasoning narrative |
| Template | `knowledge/templates/checkpoint_template.md` | `knowledge/templates/stage_handoff_template.md`, `patch_handoff_template.md` |
