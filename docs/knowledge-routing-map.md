# Knowledge Routing Map

**Orchestrator internal reference.** This map tells the orchestrator which knowledge to load for each stage skill. The authoritative routing model is `docs/state-model.md`; the authoritative invariants are `docs/policy/invariants.md`. This map is a convenience for the orchestrator, not a primary document.

Automation-first applies here too: the stops named below are only the true USER/ESCALATE points; everything else proceeds automatically with a checkpoint.

## Routing And Knowledge Table

| Stage skill | State gap it closes | Default knowledge | Key templates |
| --- | --- | --- | --- |
| Requirement Clarification | REQUIREMENTS_UNRESOLVED → REQUIREMENTS_CLARIFIED | `rules/process_handoff.yaml` (escalation wording for questions) | `templates/execution_plan_template.md`, `templates/upgrade_to_user_template.md`, `templates/stage_handoff_template.md` |
| Orchestrator | state detection / routing | `rules/process_handoff.yaml`, `playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md` (+ `PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md` for replay) | `templates/upgrade_to_user_template.md`, `templates/stage_handoff_template.md`, `templates/checkpoint_template.md`, `templates/delivery_report_template.md` |
| Upstream Discovery | SOURCE_UNCERTAIN → SOURCE_CONFIRMED | `rules/source_lineage.yaml` (+ `tools/backport-absorbed.py` for absorbed-patch evidence) | `templates/stage_handoff_template.md` |
| Resume Audit | BRANCH_UNTRUSTED → BRANCH_AUDITED | `rules/process_handoff.yaml`, `rules/chain_dependency.yaml` (+ `tools/backport-branch-audit.py`, `tools/backport-absorbed.py`) | `templates/resume_audit_template.md`, `templates/stage_handoff_template.md` |
| Patch Chain Inference | CHAIN_UNCERTAIN → CHAIN_CONFIRMED | `rules/chain_dependency.yaml` | `templates/minimal_chain_template.md`, `templates/aggregate_conflict_probe_template.md`, `templates/stage_handoff_template.md` |
| Aggregate Conflict Probe | FRAMEWORK_UNCERTAIN → FRAMEWORK_CLOSED | `rules/chain_dependency.yaml`, `rules/process_handoff.yaml` | `templates/aggregate_conflict_probe_template.md`, `templates/stage_handoff_template.md` |
| Pre-Merge Gate | EXECUTION_NOT_READY → EXECUTION_READY | `rules/chain_dependency.yaml`, `rules/process_handoff.yaml`, `playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md` | `templates/upgrade_to_user_template.md`, `templates/stage_handoff_template.md` |
| Merge Conflict Triage | MERGE_BLOCKED → MERGE_READY | `rules/chain_dependency.yaml`, `rules/process_handoff.yaml`, `playbooks/PB-FAILURE-MODE-TAXONOMY.md` | `templates/patch_handoff_template.md`, `templates/upgrade_to_user_template.md`, `templates/checkpoint_template.md` |
| Post-Merge Validation | LANDED → VALIDATION_PENDING → VALIDATED | `rules/process_handoff.yaml` (+ executable oracle ladder: compile/test/PoC) | `templates/stage_handoff_template.md`, `templates/patch_handoff_template.md` |
| Handoff Writer | checkpoint / handoff record | `rules/process_handoff.yaml`, `playbooks/PB-HANDOFF-WRITING.md` | `templates/patch_handoff_template.md`, `templates/stage_handoff_template.md`, `templates/upgrade_to_user_template.md`, `templates/minimal_chain_template.md`, `templates/checkpoint_template.md` |

## Dynamic Knowledge Rules (apply on trigger, all stages)

- before the first build or after a compile-affecting change: use `bk baseline-diff` and load `playbooks/PB-BACKPORT-COMPILE-BASELINE.md`
- after a non-trivial adaptation or before committing: use `bk precommit-check` and load `playbooks/PB-BACKPORT-SEMANTIC-REVIEW.md`
- subsystem family touched: load matching profile from `modules/README.md`
- topic lookup instead of hand-grepping the package: `tools/kb-find.py --paths <paths> --keywords <terms>`
- concurrency/lifetime/public-surface/config/security risk appears: load the matching rule + its linked playbook
- DT/ACPI/firmware or fwnode code touched: `rules/firmware_device_tree_interface.yaml` + `playbooks/PB-FIRMWARE-DEVICE-TREE-INTERFACE.md`
- framework helper or struct assumed from a newer epoch: `rules/framework_api_drift.yaml` + `playbooks/PB-FRAMEWORK-API-DRIFT.md`
- risk framing rises too fast: `playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`
- interrupted work or feature replay: `playbooks/PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md`
- strategy fork local-vs-upstream chain: `rules/long_chain_decision.yaml` + `playbooks/PB-LONG-CHAIN-DECISION.md`, stop for user choice
- attribution wording matters: `playbooks/PB-COMMIT-MESSAGE-ATTRIBUTION.md`
- a backport is misbehaving and the cause is not yet named: `rules/failure_mode.yaml` + `playbooks/PB-FAILURE-MODE-TAXONOMY.md`, classify F1–F4 before acting
- the question is "is this fix already in the target tree": `tools/backport-absorbed.py` for a fast-screen candidate tier (marker / patch-id / overlap), then confirm landing with real diff evidence (INV-3, INV-1)

## Stage-Specific Prompting Notes

### Resume Audit

- separate repository-confirmed state from prior conversation claims
- map landed commits or diffs back to intended source patches before trusting progress
- use this stage before patch-chain inference when resumed work is inherited, partial, or suspect

### Patch Chain Inference

- classify every meaningful patch and state what breaks if only the final patch lands
- restate the chain in user-facing language: which framework layer first, which patch ranges to defer
- if two credible strategy paths exist (local adaptation vs upstream-chain pursuit), stop for user choice via `rules/long_chain_decision.yaml`

### Aggregate Conflict Probe

- treat the probe as analysis-only and keep it off delivery history; prefer `bk backport-probe` for the mechanical replay
- bucket failures by shared framework; restate the result starting with conflict hotspots, then recommended forward-analysis chains (Chinese when the user works in Chinese)
- if the probe reveals already-landed late work, send the result back into chain inference instead of continuing execution

### Pre-Merge Gate

- list satisfied conditions, blocking conditions, and one explicit gate outcome
- if someone equates compile success with readiness, consult `playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`
- if a long-chain strategy fork exists, stop for explicit user choice and use `templates/upgrade_to_user_template.md`

### Merge Conflict Triage

- classify each conflict first, then choose adaptation, prerequisite tracking, re-implementation, or escalation
- use `playbooks/PB-BACKPORT-CONFLICT-MECHANICS.md` when resolving or reviewing semantic conflicts
- write a checkpoint after each patch-level decision; a prose handoff only at stage boundaries or escalation

### Post-Merge Validation

- split validation into minimum, enhanced, and high-risk supplemental layers
- if the evidence is only short non-reproduction or average metrics, consult `playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`

### Handoff Writer

- separate confirmed facts, open questions, completed work, and the next concrete step
- every handoff is preceded by a checkpoint per `docs/checkpoint-format.md`

## Global Policy Files

State machine, invariants, and escalation are authoritative in `docs/state-model.md`, `docs/policy/invariants.md`, and `docs/policy/escalation.md`. They are Tier 0 files, loaded at entry.
