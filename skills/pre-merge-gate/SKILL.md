---
name: pre-merge-gate
description: Use before any Linux backport merge, cherry-pick, or manual transplant to determine whether execution should proceed, pause, or escalate
---

# Pre-Merge Gate

## Overview

This stage resolves the `EXECUTION_NOT_READY → EXECUTION_READY` state gap (`../../docs/state-model.md`). It decides whether the current backport is ready to move from analysis into implementation. It exists to block premature cherry-picks when scope, lineage, or semantics are still unclear. Governing invariants: INV-1 (mechanical facts are not semantic proof), INV-5 (convergent history shape), INV-6 (provenance must be explicit).

## Tone Requirements

- answer "can this proceed" before anything else
- then state what is still missing before it can proceed
- do not turn "close enough" into "ready to execute"

## Baseline Checks

- target issue really exists in the current tree
- patch type is understood
- upstream source is clear enough
- minimum chain has at least an initial determination
- aggregate conflict probe has been completed when feature-series framework closure is still unclear
- local quirks, workarounds, or downstream patches are known
- major semantic gaps have been surfaced
- the execution method is clear: direct patch apply, cherry-pick with adaptation, or explicit exception path
- the current worktree is not silently carrying multiple unresolved upstream semantic units without commit boundaries
- the planned commit order does not rely on transient compatibility commits that are immediately reverted or folded away by later commits
- interrupted work has a real branch-audit baseline rather than only previous-agent claims
- any local prerequisite repair is explicitly labeled as local and not silently attributed to an upstream patch
- commit-message attribution format is clear enough for the current source tier, or the user's explicit override format is known

If any baseline check is unanswered, treat it as unresolved rather than "probably fine".

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/chain_dependency.yaml`
- `../../knowledge/rules/process_handoff.yaml`
- `../../knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`
- `../../knowledge/playbooks/PB-BACKPORT-COMPILE-BASELINE.md`
- `../../knowledge/playbooks/PB-BACKPORT-SEMANTIC-REVIEW.md`
- `../../knowledge/playbooks/PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md` when replay shape or interrupted-work discipline is in question
- `../../knowledge/playbooks/PB-FAILURE-MODE-TAXONOMY.md` when a structural-complexity tier must set the evidence bar

### Dynamic Knowledge

- `../../knowledge/rules/concurrency.yaml`
- `../../knowledge/rules/lifetime.yaml`
- `../../knowledge/rules/public_surface.yaml`
- `../../knowledge/rules/cross_arch.yaml`
- `../../knowledge/rules/config_build.yaml`
- `../../knowledge/rules/feature_strategy.yaml`
- `../../knowledge/rules/long_chain_decision.yaml`
- `../../knowledge/rules/runtime_perf.yaml`
- `../../knowledge/rules/contract_semantics.yaml`
- `../../knowledge/rules/instrumentation_side_effects.yaml`
- `../../knowledge/rules/toolchain_compat.yaml`
- `../../knowledge/rules/security_backport.yaml`
- `../../knowledge/rules/stable_submission.yaml`
- linked playbooks from the matched rules

### Templates

- `../../knowledge/templates/upgrade_to_user_template.md`
- `../../knowledge/templates/stage_handoff_template.md`

Load the matching module profile from `../../knowledge/modules/README.md` when subsystem-specific invariants affect execution readiness.

## Gate Questions

Before allowing execution, answer these questions explicitly:

- is the target bug or behavior really present in this tree
- is the source lineage clear enough
- is the current chain small enough and justified enough
- do local quirks or downstream patches change the risk profile
- are there any public-surface, concurrency, lifetime, config, cross-arch, or runtime risks that require special validation
- is the user-approved scope still intact
- if a potentially long chain exists, has the user explicitly chosen local minimum adaptation or upstream minimum complete chain pursuit
- if this is a feature series, do we already know whether a combined conflict surface reveals shared framework debt that must land first
- can this step be landed as a patch-aligned commit instead of continuing as a growing manual worktree
- if manual edits are being used, have we shown why direct upstream patch application or prerequisite chasing is not sufficient
- if adaptation is needed, can it be folded into the current upstream semantic unit instead of becoming a later local cleanup or fixup patch
- are we about to introduce a temporary compat shim that a later patch in the same series would simply remove
- if this is resumed work, do we know exactly which source semantic units are already present versus only approximated by old local edits
- do we know whether this commit should use upstream-style, non-mainline source-repo style, or local prerequisite-repair style attribution
- if the unit needs structural adaptation (rename, move, split, folded logic, signature change), is an executable validation check of the changed behavior part of the mandatory validation burden, not just a side-by-side diff match

## Red Flag Phrases

If the current justification sounds like any of these, do not pass the gate yet:

- "Merge it first and see what happens."
- "At least it compiles now."
- "The main path works; we can check the rest later."
- "The patch is small, so it should be fine."
- "The conflict is gone now."
- "We did not reproduce it in a short stress run."
- "It is structurally adapted, but the side-by-side diff matches, so it is fine."

## Operating Sequence

1. Restate the exact patch or chain being considered.
2. Apply baseline checks.
3. Load triggered rules and their playbooks.
4. List satisfied conditions.
5. List blocking conditions.
6. Choose one allowed outcome.
7. If proceeding, state the mandatory validation burden.
8. State the readiness transition: `EXECUTION_READY` only on a `proceed` or `proceed with extra limits and validation duties` outcome; any other outcome leaves the task in `EXECUTION_NOT_READY`.

The gate is automation-first: when every applicable check passes, the outcome is `proceed` automatically and is recorded in a checkpoint. Do not pause for confirmation merely because a decision was made; pause only on a hard stop below or a USER/ESCALATE trigger from `docs/policy/escalation.md`.

## Hard Stops

Do not allow execution when:

- the root problem is not confirmed in the target tree
- source lineage is too weak for confidence
- the minimum chain is still unresolved
- a high-risk semantic gap is known but unproven
- the plan now changes public surface or feature scope without user approval
- the only positive evidence is "compiles", "boots", or "smoke passes"
- the current plan relies on prolonged uncommitted hand-editing when the same work could be staged as upstream-aligned commits
- a feature-series execution path is still using patch-by-patch replay even though aggregate conflict probe would surface framework closure earlier
- helper reimplementation is being used mainly to avoid carrying upstream prerequisites
- the current plan prefers adding a later local fixup patch even though the adaptation could still be expressed honestly inside the affected upstream semantic unit
- the current plan knowingly creates a "first add compat, later remove compat" history when the same end state could be expressed differently (INV-5)
- resumed work is still operating from narrative claims instead of commit-to-patch evidence (INV-3)
- the current step would land a patch whose provenance, source tier, or semantic boundary is still ambiguous
- a potentially long prerequisite-chain strategy choice exists and the user has not explicitly chosen one of the two allowed paths
- the current step would create or preserve a commit message whose source attribution is ambiguous, misleading, or inconsistent with package defaults

## Allowed Outcomes

- proceed
- proceed with extra limits and validation duties
- pause and gather more source or dependency evidence
- pause and escalate to the user
- do not proceed

## Output

Always produce:

- whether execution is allowed
- satisfied conditions
- blocking items
- mandatory validation requirements
- whether user approval is required
- readiness state: `EXECUTION_READY` or `EXECUTION_NOT_READY`
- recommended next step
- whether aggregate conflict probe is still blocking execution

Preferred output headings:

- Whether Merge Or Backport May Proceed
- Current Blocking Items
- Conditions Already Satisfied
- Required Additional Validation
- Aggregate Conflict Probe Status
- Recommended Next Step
