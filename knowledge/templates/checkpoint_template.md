# Checkpoint Template

A checkpoint is the machine-readable state record defined in `docs/checkpoint-format.md`. It is not a replacement for handoff prose; every handoff must be preceded by a checkpoint.

## Minimal Format

```json
{
  "state": "<state name(s) from docs/state-model.md>",
  "evidence": ["<repository-observed fact>", "..."],
  "pending": ["<missing evidence blocking the next transition>", "..."],
  "next_action": "<one concrete action>",
  "escalation": null
}
```

## Resumed / Multi-Patch Format

When work is resumed or involves multiple patches, add the enhanced fields described in `docs/checkpoint-format.md`:

```json
{
  "meta": {
    "schema_version": 2,
    "task_id": "<task identifier>",
    "created_at": "<ISO timestamp>",
    "source": "<tool or stage that produced the checkpoint>"
  },
  "state": "MERGE_BLOCKED",
  "evidence": ["apply failed for drivers/net/foo.c"],
  "pending": ["classify remaining conflicts for the current unit"],
  "next_action": "merge-conflict-triage: classify conflicts in drivers/net/foo.c",
  "escalation": null,
  "dimensions": {
    "branch_audit": {
      "state": "BRANCH_AUDITED",
      "evidence_files": [".backport/branch-audit-draft.json"],
      "pending": [],
      "next_action": "resume-audit: continue from audited branch"
    },
    "merge": {
      "state": "MERGE_BLOCKED",
      "evidence_files": [".backport/auto-apply-0007.json", ".backport/conflict-0003.json"],
      "pending": ["classify the current conflict"],
      "next_action": "merge-conflict-triage: classify and resolve the current unit"
    }
  },
  "execution": {
    "repo": ".",
    "branch": "<current branch>",
    "head": "<head sha>",
    "ledger_file": ".backport/ledger.json",
    "baseline": "<baseline sha when known>",
    "current_unit": "<unit label or patch name when known>"
  }
}
```

## Guardrails

- evidence entries must be repository-observed (branch, diff, symbol, tool output), never narrative
- `pending` must list exactly the evidence that blocks the next transition
- `next_action` must be one concrete action, not a vague suggestion
- set `escalation` to the user decision or escalation trigger when one is pending; otherwise keep it `null`
- when `escalation` is non-null, follow with `upgrade_to_user_template.md` per `docs/policy/escalation.md`
- use `meta`, `dimensions`, and `execution` only for facts already captured in tool output or repository state
- when the latest tool evidence and the checkpoint disagree, prefer regenerating the checkpoint from the tool evidence

## Short Example

```json
{
  "state": "FRAMEWORK_UNCERTAIN",
  "evidence": [
    "probe: 9 of 36 patches conflict; 7 conflicts share framework family arch/arm64/kvm",
    "probe: earliest consuming patch is 17/36; symbols kvm_spe_*, __hyp_fgt_* missing in target tree"
  ],
  "pending": [
    "whether the missing framework closure exists in the target tree under a different API epoch"
  ],
  "next_action": "aggregate-conflict-probe: feed buckets into patch-chain-inference for framework-first chain",
  "escalation": null
}
```
