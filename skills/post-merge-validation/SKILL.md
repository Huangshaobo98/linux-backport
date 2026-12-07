---
name: post-merge-validation
description: Use after Linux backport patches land to define minimum validation, enhanced validation, rollback criteria, and remaining risk boundaries
---

# Post-Merge Validation

## Overview

This stage resolves the `LANDED / VALIDATION_PENDING → VALIDATED` state gap (`../../docs/state-model.md`). It prevents "merged successfully" from being treated as "problem solved". It organizes minimum validation, deeper validation, rollback signals, and observation guidance. Governing invariants: INV-1 (mechanical facts are not semantic proof) and INV-8 (short non-reproduction is not a fix).

## Tone Requirements

- state what has been validated before stating any conclusion
- then state what risk boundaries remain uncovered
- do not present short non-reproduction as complete resolution

## Validation Layers

- minimum necessary validation
- recommended enhanced validation
- high-risk supplemental validation

Do not collapse these layers into one generic smoke test list.

## Executable Oracle Ladder

Static equivalence (compile pass, side-by-side diff match) is not executable
validity. Independent benchmarks confirm that exact static matching
systematically under-credits harder target-side adaptations and misses
integration failures that only running the code exposes (Porting Benchmark,
ASE 2026). When a landed unit needs proof, climb an executable oracle ladder
and record which rung was reached:

1. apply (patch lands on the target tree)
2. compile the touched configuration (with a real timeout; a missing build
   harness is an uncovered boundary, not a pass)
3. targeted test cases exercising the changed behavior (with a real timeout)
4. PoC / reproducer check: the bug no longer reproduces on the patched tree.
   Run kernel reproducers only inside an isolated VM or disposable container
   you control: a PoC can panic, corrupt storage, or hang the host.

A missing oracle asset (no test, no PoC, no build harness) must be reported
as an uncovered risk boundary, never silently treated as a pass. Do not
replicate the "no harness, so it passed" pattern that production pipelines
have been criticized for.

When validation fails, treat the failure output (compile errors, test logs,
PoC trace) as feedback and re-enter `MERGE_BLOCKED` with a fix-forward pass
carrying that output — feedback-based retries measurably improve repair
success. The default remains: re-enter `MERGE_BLOCKED` with a revert or
fix-forward recommendation from the evidence (see escalation policy #15).

Structural adaptations (rename, move, split, folded logic, signature change)
require executable validation of the changed behavior specifically; static
side-by-side comparison alone is not enough for them.

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/process_handoff.yaml`

### Dynamic Knowledge

- `../../knowledge/rules/concurrency.yaml`
- `../../knowledge/rules/lifetime.yaml`
- `../../knowledge/rules/public_surface.yaml`
- `../../knowledge/rules/cross_arch.yaml`
- `../../knowledge/rules/config_build.yaml`
- `../../knowledge/rules/runtime_perf.yaml`
- `../../knowledge/rules/contract_semantics.yaml`
- `../../knowledge/rules/instrumentation_side_effects.yaml`
- `../../knowledge/rules/toolchain_compat.yaml`
- `../../knowledge/rules/security_backport.yaml`
- `../../knowledge/rules/stable_submission.yaml`
- `../../knowledge/playbooks/PB-CONCURRENCY-RCU.md`
- `../../knowledge/playbooks/PB-CONCURRENCY-BARRIERS.md`
- `../../knowledge/playbooks/PB-LIFETIME-TEARDOWN.md`
- `../../knowledge/playbooks/PB-DMA-IOMMU-COHERENCY.md`
- `../../knowledge/playbooks/PB-CONFIG-MATRIX.md`
- `../../knowledge/playbooks/PB-PERF-TAIL-LATENCY.md`
- `../../knowledge/playbooks/PB-ERROR-CODE-AND-CONTRACT-SEMANTICS.md`
- `../../knowledge/playbooks/PB-INSTRUMENTATION-SIDE-EFFECTS.md`
- `../../knowledge/playbooks/PB-TOOLCHAIN-COMPAT.md`
- `../../knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`
- `../../knowledge/playbooks/PB-BACKPORT-COMPILE-BASELINE.md`
- `../../knowledge/playbooks/PB-BACKPORT-SEMANTIC-REVIEW.md`

### Templates

- `../../knowledge/templates/patch_handoff_template.md`
- `../../knowledge/templates/stage_handoff_template.md`

Load any playbooks linked by dynamically matched rules, load the matching module profile from `../../knowledge/modules/README.md` when validation burden depends on a specific subsystem family

## Validation Dimensions

Consider all relevant dimensions, not just compile success:

- build validation
- targeted functional validation
- nearby regression validation
- concurrency or lifetime validation
- config-matrix validation
- multi-arch or platform validation
- suspend, resume, hotplug, load, unload, or async teardown validation
- tail-latency or fairness validation for runtime-sensitive changes

## Operating Sequence

1. State what was merged and how.
2. List the risk-triggered validation dimensions.
3. Split checks into minimum, enhanced, and high-risk supplemental sets.
4. State what has been run versus what remains open.
5. Define rollback signals.
6. Define rollout or observation guidance.
7. State the validation transition: `VALIDATED` only when minimum validation passes and remaining boundaries are explicit accepted-risk; failed validation re-enters `MERGE_BLOCKED` per `../../docs/state-model.md`.
8. Save the `tools/validation-runner.py` result and run `tools/handoff-state-validate.py` before writing the final handoff, passing every apply result and one `MERGE_BLOCKED` conflict record for each failed apply. A dirty tree, reject artifact, unmerged path, failed command, missing artifact, omitted apply evidence, or unclassified failed apply blocks `VALIDATED`.

Validation failure is handled automatically by default: the stage re-enters `MERGE_BLOCKED` and recommends revert or fix-forward from the evidence. Stop for the user only when residual risk must be accepted or acceptance criteria changed (escalation policy #15).

## Hard Stops

Do not claim success based only on:

- compile success
- smoke success
- short non-reproduction
- average metrics without tail behavior
- a single config or platform if the patch touches shared code
- short non-reproduction without root-cause closure reasoning

## Output

Always produce:

- minimum validation checklist
- recommended enhanced validation checklist
- current validation conclusion
- uncovered risk boundaries
- rollback triggers
- rollout or observation guidance
- validation state: `VALIDATED` or `VALIDATION_PENDING`
- handoff summary input

Preferred output headings:

- Minimum Required Validation
- Recommended Enhanced Validation
- Current Validation Conclusion
- Remaining Uncovered Risk Boundaries
- Rollback Triggers
