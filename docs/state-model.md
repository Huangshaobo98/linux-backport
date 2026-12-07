# Linux Kernel Backport State Model

## Purpose

This document is the authoritative definition of the package's state machine. It answers, at every moment:

> What state is the agent in? Why? What evidence is missing? What is the next action and why must it be that action?

The state model replaces phase labels as the primary decision driver. Phase skills are now *state-gap resolvers*: each skill exists to close one state gap and is not allowed to re-define the whole workflow.

## Automation-First Default

The default advance class is **AUTO**: when the gate evidence for a transition exists, the agent proceeds and records the decision in a checkpoint. The user is consulted only when a true quality decision from `docs/policy/escalation.md` applies (delivered behavior/scope change, external contract change, re-implementation, residual-risk acceptance, or an unresolved strategy fork with no defensible default). Absence of an explicit user instruction is not a blocker.

## Evidence Rules

These rules are global. `docs/policy/invariants.md` is the authoritative source; the state model applies them to transitions.

- **E1 — Mechanical facts are not semantic proof.** Patch apply success, compile success, conflict presence, and cherry-pick failure are mechanical facts. They may move execution sub-states; they never by themselves confirm or refute a semantic conclusion.
- **E2 — Evidence must be repository-observed.** A claim is evidence only when it can be traced to a branch, diff, commit, symbol, or tool output in the current tree. Conversation narrative is not evidence.
- **E3 — Missing evidence is a blocker.** A state transition that requires evidence the agent does not have must not be papered over with confidence. The agent must either collect the evidence, or escalate.
- **E4 — Every state records a checkpoint.** Any pause longer than one action must leave a machine-readable checkpoint (`docs/checkpoint-format.md`) before prose handoff.

## State Dimensions

States are organized in eight dimensions. A backport task is never "in a phase"; it holds one state per dimension. An orchestrator route is the union of the currently-open state gaps.

| Dimension | States | Resolving skill |
| --- | --- | --- |
| Requirements | REQUIREMENTS_UNRESOLVED → REQUIREMENTS_CLARIFIED | `requirement-clarification` |
| Source | SOURCE_UNCERTAIN → SOURCE_CONFIRMED | `upstream-discovery` |
| Branch audit | BRANCH_UNTRUSTED → BRANCH_AUDITED | `resume-audit` |
| Chain | CHAIN_UNCERTAIN → CHAIN_CONFIRMED | `patch-chain-inference` |
| Framework closure | FRAMEWORK_UNCERTAIN → FRAMEWORK_CLOSED | `aggregate-conflict-probe` |
| Execution readiness | EXECUTION_NOT_READY → EXECUTION_READY | `pre-merge-gate` |
| Merge | MERGE_BLOCKED → MERGE_READY | `merge-conflict-triage` |
| Validation | LANDED → VALIDATION_PENDING → VALIDATED | `post-merge-validation` |

Requirements-dimension evidence is `<repo>/.backport/task-brief.md` (resolved pre-flight items, or questions asked plus user answers) plus the user-approved Execution Plan at `<repo>/.backport/plan.md`. They do not use checkpoint state values.

`analysis mode` = any state before EXECUTION_READY.
`execution mode` = EXECUTION_READY, MERGE_*, LANDED, VALIDATION_*.
Mode is derived from state; it is never an independent decision.

## State Definitions

Each state lists: entry conditions, required evidence, forbidden actions, allowed actions, exit conditions, and whether advance is automatic or needs a user decision.

### REQUIREMENTS_UNRESOLVED
- Entry: task received; pre-flight checklist not yet resolved.
- Required evidence: none yet; read-only reconnaissance only.
- Forbidden: any modification to the delivery tree; branch creation; applying patches.
- Allowed: read-only recon; writing `.backport/task-brief.md`; asking the user.
- Exit conditions: every pre-flight item resolved via prompt/recon/default, questions answered where owed; advance is USER-driven when questions were asked, AUTO for a no-questions brief.

### REQUIREMENTS_CLARIFIED
- Entry: task-brief written with every pre-flight item resolved (user answers recorded where questions were owed).
- Required evidence: `.backport/task-brief.md` and user-approved `.backport/plan.md`.
- Forbidden: treating silence after a candidate list as a selection; reopening scope without user input.
- Allowed: proceed to analysis stages; re-enter REQUIREMENTS_UNRESOLVED when the user changes scope or new material contradicts the brief.
- Exit conditions: dimension is terminal for this task; scope change re-opens it.

### SOURCE_UNCERTAIN

- Entry: task target has no confirmed upstream lineage, or multiple candidate trees imply different root causes.
- Required evidence to leave: ranked source order with per-source rationale; smallest missing history enumerated; lineage judged sufficient by `upstream-discovery`.
- Forbidden: commit-message attribution preparation, cherry-pick/`git am`, skip decisions, treating any candidate source as confirmed.
- Allowed: source ranking, history and symbol research, escalation about missing repository history.
- Exit conditions (→ SOURCE_CONFIRMED): a single credible source tier with explicit reason; missing history is listed and does not block the chain question.
- Advance: AUTO when evidence is complete; ESCALATE when candidate sources conflict or history is too shallow.

### SOURCE_CONFIRMED

- Entry: exit of SOURCE_UNCERTAIN.
- Required evidence: confirmed source tier + the reason it was chosen.
- Forbidden: silently promoting a new candidate source without re-running discovery.
- Allowed: chain inference, provenance-styled notes.
- Exit conditions: never exits on its own; re-enters SOURCE_UNCERTAIN when new evidence contradicts the chosen lineage.

### BRANCH_UNTRUSTED

- Entry: work is inherited, interrupted, partially landed, or prior claims exist without branch evidence.
- Required evidence to leave: baseline branch, audited branch, landed-patch mapping, unresolved-patch classification, safe-to-continue decision.
- Forbidden: trusting prior conversation claims, continuing replay, `git am --skip`-style decisions, using a half-done branch as an implementation base without audit.
- Allowed: branch inspection, diff mapping, commit-message reading, equivalence checks for folded/reordered work.
- Exit conditions (→ BRANCH_AUDITED): audit output is explicit and the branch is classified as safe continuation base, reference only, or restart recommended.
- Advance: AUTO for the audit itself; restart vs repair is an evidence-backed agent decision recorded in the checkpoint. ESCALATE when claimed progress and repository state materially diverge.

### BRANCH_AUDITED

- Entry: exit of BRANCH_UNTRUSTED.
- Forbidden: silently discarding the audit conclusion later in the workflow.
- Allowed: any downstream analysis or execution that respects the audit's classification.

### CHAIN_UNCERTAIN

- Entry: prerequisites, dependency layering, or series order are not classified.
- Required evidence to leave: every meaningful patch placed in one of the four chain layers; dependency dimensions tested; ordering constraints recorded; what breaks if only the final patch lands is stated.
- Forbidden: bulk-importing the series, skipping unclassified patches, declaring "just carry the final fix", hiding compatibility/cleanup patches, treating build dependency as the only dependency.
- Allowed: layer classification, forward/backward scan, module profile lookup, long-chain estimation.
- Exit conditions (→ CHAIN_CONFIRMED): four-layer classification complete; unresolved dependencies named; no unproven assumption left silent.
- Advance: AUTO when the chain is stable and small; USER when a long-chain fork (local minimum adaptation vs upstream-chain pursuit) appears and no user choice exists; ESCALATE when the chain is mostly guesswork.

### CHAIN_CONFIRMED

- Entry: exit of CHAIN_UNCERTAIN.
- Required evidence: the chain decision plus its rationale recorded.
- Forbidden: silently changing the strategy later (e.g. falling back to local adaptation after the user chose upstream pursuit).
- Exit conditions: re-enters CHAIN_UNCERTAIN when forward scan or probe reveals unclassified shared dependencies.

### FRAMEWORK_UNCERTAIN

- Entry: feature-series replay where later patches may consume missing shared framework, or repeated late-series conflicts in recurring framework families.
- Required evidence to leave: probe result with framework buckets, earliest/later consuming patches, suspected shared frameworks, distorted-landing check, recommendation on what can replay now vs must close first.
- Forbidden: patch-by-patch replay of later units, answering framework closure with immediate local compat, treating probe-only edits as implementation progress, landing a giant folded patch.
- Allowed: aggregate probe execution (tool-assisted, see `tools/backport-probe.py`), bucket classification, forward analysis, module profile loading.
- Exit conditions (→ FRAMEWORK_CLOSED): every significant bucket is either closed by a named prerequisite chain or proven text-only drift; no unexamined shared framework remains in the series.
- Advance: AUTO when all buckets resolve mechanically; USER when framework debt is materially larger than expected and a strategy choice is required; ESCALATE when the probe spans multiple subsystem families with no bounded target.

### FRAMEWORK_CLOSED

- Entry: exit of FRAMEWORK_UNCERTAIN.
- Forbidden: continuing to discover shared prerequisites one late patch at a time.
- Allowed: replay of units whose buckets are closed, in the planned order.

### EXECUTION_NOT_READY

- Entry: any task before the pre-merge gate passes.
- Required evidence to leave: every applicable gate question answered with evidence; scope confirmed by the user; validation burden defined; attribution style settled.
- Forbidden: landing commits, cherry-picks, or manual transplants; starting implementation "to see what happens".
- Allowed: gate evaluation, blocker listing, evidence collection, escalation.
- Exit conditions (→ EXECUTION_READY): gate outcome is `proceed` or `proceed with extra limits and validation duties`.
- Advance: AUTO when all gates pass on evidence; USER when the only blockers are scope, strategy, or surface changes.

### EXECUTION_READY

- Entry: gate passed.
- Forbidden: expanding scope beyond the gate decision, skipping planned validation duties.
- Allowed: landing the planned chain/commits one semantic unit at a time.

### MERGE_BLOCKED

- Entry: a conflict, apply failure, or adaptation choice exists in the current semantic unit.
- Required evidence to leave: every conflict classified by meaning; a method decision per conflict (clean pick / adapted pick / prerequisite tracking / re-implementation / escalation); fake-ancestor or hunk failures reclassified against current-tree semantics instead of treated as skippable.
- Forbidden: `git am --skip`-style decisions without `Proven Skippable` reasoning, collapsing all conflicts into "manual adaptation", claiming "conflict is gone, so it is done".
- Allowed: conflict classification, landing-zone search, per-unit adaptation, checkpoint records.
- Exit conditions (→ MERGE_READY): all conflicts of the current unit classified and resolved decisions recorded.
- Advance: AUTO per-unit; USER when re-implementation, public-surface change, or scope expansion becomes the only path.

### MERGE_READY

- Entry: unit is conflict-free and classified.
- Allowed: landing the unit as a patch-aligned commit, then moving to the next unit or validation.
- Forbidden: landing with unclassified leftovers, writing inverted history (compat now, cleanup later).

### LANDED

- Entry: a unit or chain is committed.
- Required evidence to leave: commit list with provenance labels; which validation dimensions apply.
- Forbidden: claiming "fixed" from landing alone.
- Allowed: moving to validation.

### VALIDATION_PENDING

- Entry: anything landed that still needs validation.
- Required evidence to leave: minimum validation run; rollback signals defined; uncovered risk boundaries stated.
- Forbidden: claiming success on compile/smoke/short non-reproduction only; collapsing validation layers.
- Allowed: running minimum/enhanced/high-risk validation, defining rollback triggers.
- Exit conditions (→ VALIDATED): minimum validation passes and remaining boundaries are explicit accepted-risk; or validation fails → re-enter MERGE_BLOCKED.
- Advance: AUTO when validation evidence is complete; USER when the user must accept residual risk or change acceptance criteria; ESCALATE when risk boundaries cannot be closed or tested.

### VALIDATED

- Entry: exit of VALIDATION_PENDING.
- Required evidence includes a passing `tools/validation-runner.py` result and a passing `tools/handoff-state-validate.py` check against the final checkpoint and repository state.
- Allowed: delivery, handoff, cleanup.
- Forbidden: reopening scope without a new task.

## Transition Table

| From | To | Gate evidence | Advance |
| --- | --- | --- | --- |
| REQUIREMENTS_UNRESOLVED | REQUIREMENTS_CLARIFIED | task-brief: all pre-flight items resolved (questions asked and answered where owed) | USER when questions were owed / AUTO for no-questions brief |
| SOURCE_UNCERTAIN | SOURCE_CONFIRMED | ranked lineage + rationale + missing-history list | AUTO / ESCALATE |
| SOURCE_CONFIRMED | SOURCE_UNCERTAIN | contradicting lineage evidence | ESCALATE |
| BRANCH_UNTRUSTED | BRANCH_AUDITED | audit output: baseline, mapping, classification, safe-to-continue | AUTO (evidence-backed recommendation) / ESCALATE |
| CHAIN_UNCERTAIN | CHAIN_CONFIRMED | four-layer classification + ordering + break-if-final-only | AUTO / USER |
| CHAIN_CONFIRMED | CHAIN_UNCERTAIN | forward scan or probe reveals unclassified shared dependencies | AUTO |
| FRAMEWORK_UNCERTAIN | FRAMEWORK_CLOSED | probe buckets + named prerequisite chains + drift proof | AUTO / USER / ESCALATE |
| EXECUTION_NOT_READY | EXECUTION_READY | gate outcome proceed / proceed-with-limits | AUTO / USER |
| EXECUTION_READY | MERGE_BLOCKED | apply failure or conflict evidence | AUTO |
| EXECUTION_READY | MERGE_READY | clean apply and unit classification | AUTO |
| MERGE_BLOCKED | MERGE_READY | per-conflict classification + method decision | AUTO / USER |
| MERGE_READY | LANDED | unit committed with provenance | AUTO |
| LANDED | VALIDATION_PENDING | commit landed, validation plan set | AUTO |
| LANDED | MERGE_BLOCKED | confirmed post-landing revert or fix-forward decision | AUTO / USER |
| VALIDATION_PENDING | VALIDATED | minimum validation + accepted-risk record | AUTO / USER (residual-risk acceptance) / ESCALATE |
| VALIDATION_PENDING | MERGE_BLOCKED | validation failure evidence | AUTO (revert/fix-forward recommendation; USER only on acceptance change) |

## Orchestrator Contract

The orchestrator's only job is:

1. detect the current state per dimension from evidence,
2. report the missing evidence for the open gaps,
3. route to the single skill that closes the most critical gap,
4. enforce transitions (no state jump without gate evidence),
5. escalate per `docs/policy/escalation.md`.

When no USER or ESCALATE trigger applies, the orchestrator lets the active stage proceed automatically and records the state transition in a checkpoint.

The orchestrator does not re-state chain, conflict, compat-history, or subsystem rules. Those live in the state-gap skills, `docs/policy/invariants.md`, and knowledge assets.

## Routing Priority

When multiple dimensions are open simultaneously, the orchestrator routes by dependency order. Dimensions earlier in this list block dimensions later in the list:

1. **Requirements** — must be resolved before any other dimension can be trusted.
2. **Branch audit** — if work is inherited or interrupted, branch evidence blocks everything downstream.
3. **Source** — chain and execution decisions depend on confirmed lineage.
4. **Chain** — execution readiness requires chain classification.
5. **Framework** — feature-series execution requires framework closure.
6. **Execution readiness** — merge work requires all analysis dimensions closed.
7. **Merge** — per-unit execution during implementation.
8. **Validation** — post-landing confirmation.

When two dimensions are both open, route to the one that appears earlier in this list. For example, if both SOURCE_UNCERTAIN and CHAIN_UNCERTAIN are open, route to upstream-discovery first (source blocks chain).

## Checkpoint vs Handoff

- **Checkpoint**: machine-readable record `{state, evidence, pending, next_action}` written after every action that changes state or pauses work. See `docs/checkpoint-format.md` and `knowledge/templates/checkpoint_template.md`.
- **Handoff**: prose written only at phase completion, session interruption, escalation, or user-visible decision. See `knowledge/templates/stage_handoff_template.md`.

Every handoff must be preceded by a checkpoint so a later agent can resume from evidence rather than prose.

## Worked Example

Task: backport a 36-patch feature series to a vendor 5.10 tree.

1. Orchestrator detects: BRANCH_UNTRUSTED (inherited branch), SOURCE_UNCERTAIN (vendor claim), FRAMEWORK_UNCERTAIN (36-patch series, late framework consumers unknown).
2. Route: `resume-audit` first (missing branch evidence blocks everything).
3. BRANCH_AUDITED → `upstream-discovery` → SOURCE_CONFIRMED → `patch-chain-inference` → CHAIN_UNCERTAIN until four-layer classification exists.
4. CHAIN_CONFIRMED with forward-scan evidence that later patches consume a missing shared framework → FRAMEWORK_UNCERTAIN → run `tools/backport-probe.py`, bucket results → FRAMEWORK_CLOSED.
5. `pre-merge-gate` → EXECUTION_READY (or USER decision if a long-chain fork appeared).
6. Replay units; each conflict → MERGE_BLOCKED → classify → MERGE_READY → land → LANDED.
7. `post-merge-validation` → VALIDATION_PENDING → VALIDATED.
8. Final checkpoint + handoff.
