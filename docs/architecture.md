# Linux Kernel Backport Package Architecture

## Goal

Provide one coherent package for Linux backport work that combines:

- a state/evidence engine
- a routing skill
- stage-specific sub-skills that each close one state gap
- a colocated knowledge base
- reusable checkpoint, handoff and escalation templates

This package is intended to constrain execution, not merely advise it. Entry, state transitions, branch-audit discipline, and checkpoint fields are part of the package contract.

## Layers

### 0. State Model

`docs/state-model.md` is the authoritative state machine: eight state dimensions (requirements, source, branch audit, chain, framework closure, execution readiness, merge, validation) with per-state entry conditions, required evidence, forbidden/ allowed actions, exit conditions, and AUTO / USER / ESCALATE advance classes. Phase skills are state-gap resolvers, not workflow re-definers.

### 0b. Policy

`docs/policy/invariants.md` is the single authoritative source of the package's non-negotiable rules (INV-1 … INV-8). `docs/policy/escalation.md` is the single authoritative source of escalation triggers, decision classes, and escalation format. Other files reference these by ID; they do not restate them.

### 1. Orchestrator

The orchestrator is the package entrypoint. It determines:

- task type
- current state per dimension (state detection)
- missing evidence for the open gaps
- which stage skill to invoke next (routing)
- whether user escalation is required (transition control)

The orchestrator must not replace stage-specific reasoning or domain knowledge. Its job is to route, summarize, track evidence, enforce transitions, and stop unsafe silent progression.

### 2. Stage Skills

Each stage skill closes one state gap:

- `resume-audit` → BRANCH_UNTRUSTED → BRANCH_AUDITED
- `upstream-discovery` → SOURCE_UNCERTAIN → SOURCE_CONFIRMED
- `patch-chain-inference` → CHAIN_UNCERTAIN → CHAIN_CONFIRMED
- `aggregate-conflict-probe` → FRAMEWORK_UNCERTAIN → FRAMEWORK_CLOSED
- `pre-merge-gate` → EXECUTION_NOT_READY → EXECUTION_READY
- `merge-conflict-triage` → MERGE_BLOCKED → MERGE_READY
- `post-merge-validation` → LANDED / VALIDATION_PENDING → VALIDATED
- `handoff-writer` → checkpoint and handoff records

Every stage skill contains:

- the state gap it resolves
- the invariants that govern it (by ID)
- required inputs and required outputs
- stage-specific escalation conditions (global ones live in `docs/policy/escalation.md`)
- knowledge hooks

### 3. Knowledge Base

The knowledge base is packaged under `knowledge/` and split into five parts.

#### Rules

Rules answer:

- what inputs trigger extra scrutiny
- what file paths or keywords should trigger scrutiny
- which risks should raise the severity level
- which phase should receive the escalation
- which phase should consume the rule result
- which playbooks and templates pair with the rule

Recommended rule shape:

- `rule`
- `purpose`
- `default_phases`
- `escalate_to_phase`
- `match_by_paths`
- `match_by_keywords`
- `trigger_inputs`
- `checks`
- `decision_prompts`
- `risk_upgrade_when`
- `linked_playbooks`
- `linked_templates`
- `handoff_fields`

Useful specialized rules in this package also cover:

- semantic contracts and errno or callback drift
- instrumentation and observability side effects
- old-toolchain compatibility risk

#### Playbooks

Playbooks answer:

- what to inspect
- what evidence counts
- common false positives
- what should block execution or force escalation

#### Templates

Templates answer:

- how to present minimal chain findings
- how to write patch and stage handoffs
- how to phrase user escalations

#### Module Profiles

Module profiles answer:

- which subsystem invariants should be re-checked
- which API epoch changes commonly appear in that subsystem
- which validation burden is easy to underestimate there

#### Cases

Cases answer:

- which real backport shapes have already been seen
- which prerequisites, conflict classes, and validation burdens were decisive
- which shortcuts previously turned out to be wrong

## Phase Execution Model

Each stage skill should use this order:

1. Read stage inputs and confirm the current objective.
2. Load default knowledge assets for the stage.
3. Dynamically match additional rules from patch content, file paths, conflict class, patch type, or platform context.
4. Expand the linked playbooks for any triggered high-signal areas.
5. Load the matching module profile when the touched paths or APIs place the work inside a known subsystem family.
6. If a close precedent exists, load a matching case from the case library before assuming the current target tree behaves the same way.
7. Close the state gap: collect the missing evidence, run the allowed actions, respect the forbidden actions (`docs/state-model.md`).
8. Write a checkpoint (`docs/checkpoint-format.md`).
9. Tell the orchestrator the resulting state and evidence.

The stage should say explicitly which rules were loaded by default and which were loaded dynamically.

## Escalation Model

The authoritative escalation triggers live in `docs/policy/escalation.md`. The package must escalate before silent continuation when a USER or ESCALATE class condition fires (e.g. minimum required chain expands materially, adaptation turns into re-implementation, public surface changes, key semantic dependency cannot be proven, repository history is too incomplete, interrupted work lacks an audit baseline). Escalations follow the fixed format: trigger, evidence, requested decision, recommended option, state impact.

## Checkpoint And Handoff Model

Checkpoints are cheap machine-readable records written at every state change; handoffs are prose reserved for phase completion, session interruption, escalation, and user-visible decisions. See `docs/checkpoint-format.md`.

## Tools And Agent Boundary

Deterministic analysis is executed by tools, not memorized by the agent:

- `tools/backport-probe.py` replays a patch series in a clean worktree and emits structured JSON evidence (per-patch status, conflicting files, symbols, buckets-by-path).
- `tools/backport-branch-audit.py` drafts the mechanical resume-audit comparison (landed candidates + patch-id missing candidates).
- `tools/backport-absorbed.py` fast-screens which upstream commits a target tree may have absorbed (marker scan + per-candidate patch-id/overlap signals, tiered output). It is a candidate generator, not a verdict: landing conclusions require diffing the ported content and confirming root-cause closure.

### Mechanical Gate Tools

The package keeps deterministic checks separate by responsibility:

- `backport-preflight.py`: reports Git branch, dirty-tree, in-progress-operation, and ref facts.
- `checkpoint-validate.py`: validates checkpoint fields and legal state transitions.
- `chain-manifest-lint.py`: validates patch layers, ordering, dependencies, provenance, and explicit skip rationale.
- `gate-evaluate.py`: checks whether required boolean evidence fields exist for a requested state transition and returns `PROCEED`, `BLOCK`, `USER`, or `ESCALATE`.
- `validation-runner.py`: runs only commands explicitly listed in a validation matrix and records return codes, output, duration, and artifacts; built-in presets cover tree-clean, commit-count, sob-coverage, and claims-only provenance verification against a local upstream clone.
- `merge-state-guard.py`: enforces mechanical conflict evidence before and after failed application.
- `apply-runner.py`: records the return code and output of each explicit patch application.
- `handoff-state-validate.py`: verifies phase gates (post-apply, pre-merge, final, partial) against checkpoint, validation output, and Git state, including auxiliary-content purity, skip-proof evidence, per-commit precommit content checks at pre-merge, and follow-up-claim binding at final.
- `public-surface-diff.py`: detects changed public-surface signals from a Git diff.
- `rule-match.py`: matches paths and text against rule declarations under `knowledge/rules/`.
- `tools/baseline-diff.py`: records baseline diagnostics and reports new compile errors/warnings; arm64-first default; JSON facts.
- `tools/precommit-check.py`: performs non-semantic pre-commit checks for conflict markers, lock-path review prompts, newer helper syntax, duplicate definitions, and provenance; JSON facts.

### Delivery And Publication Tools

- `deliver.py`: the Tier L one-command floor (validation presets, history-derived apply facts, synthesized checkpoint, final gate); a plan-declared baseline and tier are contracts - drift and unproven Tier L declarations block delivery.
- `ci-final-gate.py`: the same machine re-derivation packaged for CI pipelines, outside the agent's control.
- `publish-marks-scan.py`: facts-only inventory of vendor-convention marks that would need scrubbing before any public exposure of landed history.

Repository release engineering (public snapshot export) lives in
`maintainer/` - outside the skill surface, never dispatched by `bk`, and
removed from every exported snapshot.

These tools only emit facts or structural gate outcomes. Semantic
equivalence, conflict meaning, re-implementation scope, and residual-risk
acceptance remain stage-agent/user decisions.

The agent interprets the evidence, reasons about semantics, names prerequisite chains, and escalates decisions.

The agent never invents tool output; tools never make semantic decisions.

## Design Rationale: Deterministic-First

The "deterministic mechanism first, LLM last" split is not an arbitrary
choice; independent production and academic systems converge on it:

- PortGPT (IEEE S&P 2026) applies each hunk deterministically and only
  invokes the LLM agent when deterministic application fails; its
  `need not ported` escape hatch is the mechanism form of this package's
  `Proven Skippable` rule (INV-2).
- AUTOSEL (stable team production classifier) constrains LLM verdicts with
  retrieved historical precedents and cross-verifies across multiple LLM
  providers, rather than letting a single opinion decide.

This package follows the same shape for the same reason: deterministic tools
produce reproducible, auditable evidence; the agent supplies semantics and
judgment. Preserve this boundary when extending the package — a change that
moves semantic decisions into a tool, or mechanical evidence into narrative,
regresses the package's auditability.

## Optional Extension: Multi-LLM Consensus

The package's default is a single agent over deterministic tools. A stronger
(and costlier) cross-verification mechanism exists — querying more than one
model at a high-stakes decision point and acting on consensus (majority vote,
as AUTOSEL does with multiple providers). This is intentionally not
implemented as a default.

It is an optional escalation available to the agent at runtime, when:

- a decision is high-stakes (a skip, a re-implementation, a structural
  adaptation, a public-surface change) and
- single-opinion confidence is genuinely low, and
- the added cost is acceptable for the task

The agent decides to trigger it; it is never a required gate, because the
package's invariants and evidence gates already bound the single-opinion
failure mode, and consensus cannot substitute for missing repository evidence.

Before sending repository content, patches, or task details to any external
model or provider, tell the user which provider would receive the material
and get explicit approval. Never export code to a third party by default.

## Package Intent

This package is not an automation script. It is a disciplined reasoning and handoff framework for backport work that needs to remain auditable.

Auditable here means:

- branch state can be mapped back to source semantics
- local prerequisite repairs are labeled honestly
- commit order converges toward the final shape
- a later agent can resume from evidence rather than from narrative claims
