---
name: merge-conflict-triage
description: Use when Linux backport work needs a merge method decision, conflict classification, or a call between manual adaptation, prerequisite chasing, and re-implementation
---

# Merge Conflict Triage

## Overview

This stage resolves the `MERGE_BLOCKED → MERGE_READY` state gap (`../../docs/state-model.md`) for each semantic unit. It chooses the backport method and classifies conflicts by what they mean, not just what lines overlap. Governing invariants: INV-1 (mechanical facts are not semantic proof) and INV-2 (apply failure is not skippable).

## Tone Requirements

- classify conflicts before recommending a resolution
- do not assume a manual edit is automatically safe
- compile success does not mean the conflict was resolved correctly

## Automation First (state-machine switch point)

Before any AI-driven classification, attempt the mechanical path with
`tools/auto-apply.py`. It implements three-tier degradation and is the
*automation participant* under this state machine - it never makes semantic
decisions, it only reports facts and (on conflict) prepares a structured
`resolution_request` for the agent to answer. It requires a clean tracked
tree on entry and restores a clean tree whenever it does not return
`applied`; every non-`applied` stop is a pause that must also leave an E4
checkpoint referencing the evidence file.

Run it per semantic unit as the *first* apply attempt:

    python3 tools/auto-apply.py --repo <repo> --patch <unit.patch> --unit <label> \
        [--upstream <upstream-repo> --build-cmd "<cmd>" --max-deps 5]

The `--unit` label is optional but recommended: it names the semantic unit
in the evidence so `tools/state-ledger.py` can correlate attempts to units.

Branch on its exit status / `status` field in the written evidence file:

- `applied` (exit 0, tier 1): the unit applied cleanly - no conflict exists,
  so the unit never enters MERGE_BLOCKED. Record the apply evidence and
  advance to MERGE_READY; a `git apply --3way` success leaves the change
  staged (commit it), a `git am --3way` success has already committed. If
  `build` evidence is present it passed. No conflict record is owed.
- `applied` (exit 0, tier 2, `method: cached-resolution`): a prior
  resolution for this exact patch content was replayed because the target
  files still match the state the resolution was made against. The original
  classification record from that resolution still applies; record the
  replay evidence and advance to MERGE_READY.
- `needs_ai` (exit 10, tier 2): apply failed. Read
  `analysis.resolution_request` - each conflicting hunk with ranked
  `anchor_candidates`. Order of operations, all inside MERGE_BLOCKED:
  1. classify the conflict (this skill's Strategy Space / Conflict Classes);
  2. create the ONE MERGE_BLOCKED conflict record whose `apply_result`
     points at the auto-apply evidence file (schema per
     `tools/merge-state-guard.py`) - this must precede any edit;
  3. write the decision JSON (one item per requested hunk) and apply it:

         python3 tools/auto-apply.py --repo <repo> --patch <unit.patch> \
             --unit <label> --resolve-request <decision.json> \
             [--build-cmd "<cmd>" --upstream <repo>]

     Decision schema per hunk:
     `{"file","anchor_line","anchor_pattern","anchor_context_type"
     ("before_context"|"after_context"|"current_line"),"add_lines","mergeable":true}`.
     The tool verifies the anchor pattern before editing and applies all
     hunks atomically; you own the semantic verdict. Check
     `decision_coverage` in the resolve evidence before trusting the
     result - `undecided_files` must be intentional (e.g. proven-skippable)
     or the resolution landed partial content. A successful resolution
     is cached, so a later re-attempt of the same unit (e.g. after its
     dependencies land) replays without re-classification.
- `needs_ai` (exit 10, `reason: build failed *`): the patch applied and
  compiled failure evidence is attached; the tree was restored clean.
  Treat as a semantic conflict suspicion, not a clean landing: classify it
  under the Structural-Complexity tiering, record it as this attempt's
  conflict record (bound to this evidence file), then decide adaptation,
  prerequisite chasing, or escalation. If you hand-adapt, re-apply the unit
  first (`git am` / `git apply`), gate the edit with
  `merge-state-guard --mode before-edit --conflict-record <record>`, and
  edit from there.
- `needs_deps` (exit 10, tier 3): a build failed with undefined symbols and
  the tool found candidate dependency commits via `git log -S`. The tree was
  restored clean. This attempt also owes its conflict record (class
  `missing ordering or prerequisite conflict`, decision
  `prerequisite-tracking`, bound to this evidence file). Fold the
  candidates into the chain decision - the Chain dimension reopens
  (CHAIN_UNCERTAIN) exactly as the state model's forward-scan transition
  prescribes - then land the dependencies first and re-attempt this unit.
  Empty `found_dependencies` means the search found nothing: classify as
  the build-failed branch above (no upstream dependency candidates exist).
  Do not treat the symbol search as proof of necessity (INV-1); the agent
  still validates each dependency.
- `failed` (exit 11): the resolution was rejected (anchor mismatch,
  out-of-range line, not-mergeable); this evidence file is also a failed
  attempt and owes its record. Re-enter classification; if no defensible
  adaptation exists, escalate or re-implement.
- exit 2 (no evidence file): a precondition failed - most commonly a dirty
  tracked tree. If a previous manual apply attempt is still in progress
  (conflict markers, `.git/rebase-apply`, `*.rej`), that attempt is itself an
  apply failure: classify it and record it, abort/restore the tree, and let
  the auto-apply re-attempt generate the bound evidence file. Land or stash
  real uncommitted work before re-running.

At every phase gate (`handoff-state-validate`), supply each auto-apply
evidence file via `--apply-result` in attempt order: the gate discovers
`.backport/auto-apply-*.json` itself and flags omissions, and it enforces
that every non-`applied` evidence file is paired with exactly one conflict
record bound to it.

The automation path is an *accelerator*, not a bypass: clean mechanical
success is a fact (E1) that the unit is conflict-free, but an agent-mediated
resolution (tier 2) always requires the classification record before
MERGE_READY. `needs_ai` results are where this skill's judgment runs.

## Strategy Space

- clean cherry-pick
- cherry-pick with adaptation
- `git am`
- manual transplant
- add compat or helper support first
- add preparatory patches first
- re-implement equivalent behavior instead of direct transplant

Prefer exact upstream semantic-unit replay over open-ended local editing; if a method would blend several units in one worktree, stop and restage.

## Conflict Classes

- pure context conflict
- rename or file movement conflict
- source-file removed or logic folded into another target-tree location
- missing helper or API conflict
- struct field or state-bit conflict
- lock, lifetime, or state-machine semantic conflict
- missing ordering or prerequisite conflict
- local private patch interference
- public ABI or UAPI conflict

Classify each conflict by meaning before proposing a resolution. Do not collapse all conflicts into "manual adaptation". Set the evidence bar by structural complexity, never by patch size: text drift needs a side-by-side diff, structural adaptation needs an executable check of the changed behavior, and semantic reconstruction needs re-implementation scrutiny and a user decision (see `../../knowledge/playbooks/PB-FAILURE-MODE-TAXONOMY.md`).

## Location Mechanics

When a conflict is a location problem (failure class F1/F2 in
`PB-FAILURE-MODE-TAXONOMY`), use git-native location before hand-editing.
The concrete commands (line-range history, `git log -G`/`-S`, rename
tracking, fuzzy symbol mapping, context feedback) live in
`../../knowledge/playbooks/PB-BACKPORT-CONFLICT-MECHANICS.md`
("Location Mechanics"). These mechanics re-locate the semantic landing zone;
they do not by themselves prove the fix still holds (INV-1).

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/chain_dependency.yaml`
- `../../knowledge/rules/process_handoff.yaml`

### Dynamic Knowledge

- `../../knowledge/rules/concurrency.yaml`
- `../../knowledge/rules/lifetime.yaml`
- `../../knowledge/rules/public_surface.yaml`
- `../../knowledge/rules/cross_arch.yaml`
- `../../knowledge/rules/config_build.yaml`
- `../../knowledge/rules/contract_semantics.yaml`
- `../../knowledge/rules/instrumentation_side_effects.yaml`
- `../../knowledge/rules/security_backport.yaml`
- `../../knowledge/playbooks/PB-CONCURRENCY-RCU.md`
- `../../knowledge/playbooks/PB-CONCURRENCY-BARRIERS.md`
- `../../knowledge/playbooks/PB-LIFETIME-TEARDOWN.md`
- `../../knowledge/playbooks/PB-CROSSARCH-GENERIC-CODE.md`
- `../../knowledge/playbooks/PB-DMA-IOMMU-COHERENCY.md`
- `../../knowledge/playbooks/PB-UAPI-ABI.md`
- `../../knowledge/playbooks/PB-CONFIG-MATRIX.md`
- `../../knowledge/playbooks/PB-ERROR-CODE-AND-CONTRACT-SEMANTICS.md`
- `../../knowledge/playbooks/PB-INSTRUMENTATION-SIDE-EFFECTS.md`
- `../../knowledge/playbooks/PB-BACKPORT-CONFLICT-MECHANICS.md`
- `../../knowledge/playbooks/PB-BACKPORT-CONFLICT-PATTERNS.md`
- `../../knowledge/playbooks/PB-BACKPORT-SEMANTIC-REVIEW.md`
- `../../knowledge/playbooks/PB-FAILURE-MODE-TAXONOMY.md`
- `../../knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`
- `../../knowledge/playbooks/PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md` when conflict handling starts to distort final replay order or provenance

### Templates

- `../../knowledge/templates/patch_handoff_template.md`
- `../../knowledge/templates/upgrade_to_user_template.md`

Load playbooks linked by matched rules and the matching module profile when subsystem invariants affect conflict classification or adaptation safety

## Resolution Policy

Prefer this resolution order:

1. clean pick if the target tree already matches semantics
2. adapted pick if the semantic mapping is still clear
3. prerequisite tracking if the conflict signals missing setup
4. equivalent re-implementation if direct transplant is no longer the right tool
5. user escalation if scope or contract changes are unavoidable

Default preference inside this stage:

- if the needed adaptation belongs to one source patch, keep it inside that same patch-aligned local commit
- do not defer a known patch-local adaptation into a trailing "fix backport fallout" commit unless a later proof step shows the earlier commit could not yet be shaped honestly
- if you think a new local patch is needed, first ask whether it is actually:
  - a missing upstream prerequisite
  - a target-tree local prerequisite repair
  - or simply adaptation that should be folded back into the current semantic unit

When choosing between local compat code and more upstream chain, ask these questions explicitly:

- is the missing piece a narrow helper that can be carried as a small prerequisite patch
- would the local compat code survive only until a later patch lands, making the history inverted
- does the local helper subtly pull in newer semantics that the target tree does not yet model
- is the current local adaptation really one upstream semantic unit, or is it already spanning several patches

## Operating Sequence

1. Choose the tentative backport method.
2. Classify every conflict.
3. Determine whether each conflict is textual, API-level, semantic, order-related, or public-surface-related.
4. Decide whether the current method is still valid.
5. Recommend manual adaptation, prerequisite chasing, re-implementation, or escalation per conflict.
6. Require a machine-readable checkpoint (`../../knowledge/templates/checkpoint_template.md`) after each patch-level decision; write a prose handoff only at phase boundaries or escalation (see `../../docs/checkpoint-format.md`).
7. When all conflicts of the unit are classified, state the merge state transition: `MERGE_READY` for this unit, or `MERGE_BLOCKED` with the remaining blocker (INV-2 applies to any skip decision).
8. Escalate when re-implementation, public-surface change, or scope expansion is the only path (see `../../docs/policy/escalation.md`).

Per-unit classification and adaptation are automatic: once every conflict is classified and a defensible method exists, the unit advances without asking. Stop only on the USER/ESCALATE triggers listed in step 8.

If `git am` or three-way application fails because it cannot build a fake ancestor, classify that as merge-mechanism failure first. Do not treat it as evidence that the patch is skippable (INV-2). Re-run the classification against current-tree semantics:

Before inspecting or editing a failed unit, run:

```bash
python3 ../../tools/merge-state-guard.py --repo . --mode after-apply \
  --apply-result .backport/apply-0001.json
```

The command must report the reject/unmerged facts. Write ONE `MERGE_BLOCKED`
conflict record per failed apply attempt (not one per file) with
`"apply_result"` pointing to that exact failed apply result and one
classification per affected path inside `conflicts`:

```json
{
  "state": "MERGE_BLOCKED",
  "apply_result": ".backport/apply-0001.json",
  "conflicts": [
    {
      "path": "drivers/cpufreq/foo.c",
      "class": "context-drift",
      "decision": "adapted-pick",
      "evidence": ["apply failed at this file", "target API differs at line N"]
    },
    {
      "path": "drivers/cpufreq/virtual-cpufreq.c",
      "class": "missing-file",
      "decision": "proven-skippable",
      "evidence": ["file does not exist in the target tree"]
    }
  ]
}
```

Then gate manual editing with:

```bash
python3 ../../tools/merge-state-guard.py --repo . --mode before-edit \
  --conflict-record .backport/conflict-0001.json
```

If the record is missing or malformed, the BLOCK payload carries a fill-in
`conflict_record_template` and `next_steps` - use them instead of reading tool
sources.

Never delete `*.rej` files to make the guard pass. Preserve them until their
classification and disposition are recorded.

1. inspect the patch intent and touched symbols
2. inspect the target tree for the semantic landing zone
3. decide whether the patch maps cleanly, needs adaptation, or has become a different local implementation task

If manual edits begin to accumulate while searching for a landing zone, stop and re-scope:

1. identify the smallest upstream semantic unit that can be landed honestly
2. commit that unit or reject it
3. only then continue to the next unit

Do not normalize "hand-edit five related files now, sort out commit boundaries later" for backport work.

## Hard Stops

Stop and escalate when:

- semantic equivalence cannot be shown
- the conflict implies a broader required chain than planned
- local private patches make the upstream mapping ambiguous
- the only remaining path is re-implementation or public-surface change
- the justification sounds like "conflict is gone, so the backport is done"

Escalation scoping rules:

- an escalation freezes ONLY the layer it blocks; independently executable
  layers (different patch groups, selftests vs core, other subsystems) must be
  completed, or explicitly deferred with a reason, before the stop
- the escalation handoff states per-layer status: blocked / landed / deferred
- before stopping, run `tools/handoff-state-validate.py --phase partial`
  (`PROCEED` required) so every failed apply stays paired with its
  `MERGE_BLOCKED` conflict record - an unguarded stop hides unclassified
  failures

## Output

Always produce:

- recommended merge strategy
- conflict class per issue
- which conflicts are safe to adapt manually
- which conflicts require prerequisite tracking
- which conflicts point to re-implementation
- which conditions require user escalation
- merge state for the current unit: `MERGE_READY` or `MERGE_BLOCKED`

Preferred output headings:

- Recommended Merge Or Backport Strategy
- Conflict Class Per Issue
- Conflicts Safe For Manual Adaptation
- Conflicts Requiring Prerequisite Tracking
- Conflicts Requiring Re-Implementation Or User Escalation
