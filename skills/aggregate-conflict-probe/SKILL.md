---
name: aggregate-conflict-probe
description: Use when a Linux feature-series backport may hide shared framework prerequisites and you need an analysis-only aggregate patch probe before replaying more patches
---

# Aggregate Conflict Probe

## Overview

This stage resolves the `FRAMEWORK_UNCERTAIN → FRAMEWORK_CLOSED` state gap (`../../docs/state-model.md`). It exists for feature-series replay where patch-by-patch execution is too myopic. Its job is to use a combined diff or equivalent dry-run replay to expose the full conflict surface early, group failures by shared framework, and stop implementation from drifting into late-discovered prerequisite debt.

Prefer the deterministic probe tool `../../tools/backport-probe.py` for the mechanical parts: it replays the series in a clean worktree, records per-patch apply status, conflicting files, and symbols, and emits structured JSON. The agent interprets that evidence and decides semantics; the tool does not classify meaning on its own.

## Tone Requirements

- treat the probe as analysis evidence, not as implementation progress
- bucket conflicts by framework or semantic closure, not by raw hunk count
- separate "text drift" from "missing prerequisite framework" explicitly
- report the result in user-facing language first, especially where conflicts concentrate and which prerequisite chains should be analyzed next
- when the user is working in another language, localize the headings but keep the same structure

## When To Use

Use this stage when any of the following are true:

- a feature series has already produced late-stage conflicts that pulled in earlier framework debt
- the final target patch touches framework families that recur across many later patches
- the branch already contains some direct replay work, but later patches may be consuming missing shared framework scaffolding in trap routing, translation, memory, config, or lifecycle paths
- a patch-by-patch replay would likely keep discovering prerequisites too late

Do not use this stage as permission to land a giant folded patch. The probe is analysis-only.

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/chain_dependency.yaml`
- `../../knowledge/rules/process_handoff.yaml`
- `../../knowledge/playbooks/PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md`
- `../../knowledge/playbooks/PB-BACKPORT-CONFLICT-MECHANICS.md`
- `../../knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`

### Dynamic Knowledge

- `../../knowledge/rules/concurrency.yaml`
- `../../knowledge/rules/lifetime.yaml`
- `../../knowledge/rules/public_surface.yaml`
- `../../knowledge/rules/config_build.yaml`
- `../../knowledge/rules/feature_strategy.yaml`
- `../../knowledge/rules/long_chain_decision.yaml`
- `../../knowledge/rules/contract_semantics.yaml`

### Templates

- `../../knowledge/templates/aggregate_conflict_probe_template.md`
- `../../knowledge/templates/stage_handoff_template.md`

Load the matching module profile from `../../knowledge/modules/README.md` when the touched paths point to one subsystem family.

## Operating Sequence

1. Restate the intended final feature or end-of-series behavior.
2. Name the clean probe baseline branch or commit and the real implementation branch separately.
3. Build one analysis-only aggregate replay unit from the relevant source series or semantic slice. Use `../../tools/backport-probe.py` when the series can be replayed deterministically in a clean worktree.
4. Run the probe in a way that does not pollute delivery history.
5. Record failures by framework bucket, not just by patch number.
6. For each bucket, identify:
   - earliest consuming patch
   - later consuming patches
   - suspected prerequisite framework or shared helper family
   - whether the current implementation branch already contains distorted late work from that bucket
7. Distinguish:
   - plain context drift
   - API epoch mismatch
   - missing framework introduction
   - local target-tree debt
   - public-surface or config-sensitive risk
8. Feed the resulting framework buckets back into patch-chain inference before any more replay.
9. State the closure transition: `FRAMEWORK_CLOSED` only when every significant bucket is either closed by a named prerequisite chain or proven text-only drift; otherwise stay `FRAMEWORK_UNCERTAIN`. Materially larger-than-expected framework debt requires a USER strategy decision per `../../docs/policy/escalation.md`.
10. Summarize the result for the user in plain language:
   - where conflicts mainly concentrated
   - which buckets are just landing-zone drift
   - which buckets imply real missing prerequisite chains
   - which analysis direction should happen next

Unless the long-chain USER trigger fires, the probe completes automatically: buckets are closed by evidence and the workflow continues into chain inference without asking.

## Hard Rules

- do not treat the aggregate probe as a merge candidate
- do not keep probe-only dirty state on the implementation branch
- do not answer a framework-closure problem with immediate local compat unless long-chain decision logic has already justified that exception
- do not continue replaying later semantic units once the probe shows a missing shared framework

## Hard Stops

Stop and escalate when:

- the combined conflict surface spans multiple subsystem families and no bounded target remains
- the probe shows that already-landed local work contains distorted or out-of-order late-series semantics
- the probe can only proceed by making implementation edits that would pollute the delivery branch
- the shared framework debt is materially larger than expected and strategy choice is now required

## Output

Always produce:

- probe baseline branch or commit
- implementation branch under evaluation
- probe scope
- user-facing conflict hotspot summary
- aggregated conflict buckets
- suspected prerequisite frameworks
- recommended forward-analysis chains
- earliest consuming patch per bucket
- already-landed work that looks distorted or premature
- what can safely remain in replay scope now
- what must be deferred until framework closure is proven
- framework state: `FRAMEWORK_CLOSED` or `FRAMEWORK_UNCERTAIN`
- recommended next step

Preferred output headings:

- Probe Baseline
- Implementation Branch Under Review
- Probe Scope
- Conflict Hotspots
- Aggregated Conflict Buckets
- Suspected Shared Frameworks
- Recommended Forward Analysis
- Distorted Or Premature Landings
- Safe To Replay Now
- Must Close Before Replay
- Recommended Next Step
