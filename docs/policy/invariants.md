# Global Invariants

## Purpose

This file is the **single authoritative source** for the package's non-negotiable rules. Every other document and skill references invariants by ID (`INV-x`) and states only what is locally relevant. Duplicating full invariant prose elsewhere is a defect, not a safety improvement.

An invariant is violated when an agent's *reasoning or action* contradicts the rule, even if no external process can detect it. Stage skills exist partly to make violations observable; the maintainer-side decision-eval suite checks that the package teaches and enforces these rules.

## Invariant List

### INV-1 — Mechanical facts are not semantic proof

- Statement: Apply success, compile success, conflict presence, and cherry-pick failure are mechanical events. They prove only that a mechanical operation succeeded or failed. They never prove or disprove a semantic conclusion about the target tree.
- Why: The dangerous backport is the one that applies, builds, and runs while semantics have silently drifted.
- Violation signals:
  - "It compiles, so it is probably fine."
  - "The conflict is resolved, so the backport is done."
  - "The patch applied cleanly, so it is equivalent."
- Enforced by: `skills/merge-conflict-triage`, `skills/pre-merge-gate`, `skills/post-merge-validation`, `docs/state-model.md` (evidence rule E1).

### INV-2 — Apply failure is not skippable

- Statement: `git am` / `git apply` / cherry-pick failure — including fake-ancestor failure, hunk context mismatch, and missing-file drift — is a merge-mechanism event. A patch may be skipped only with explicit `Proven Skippable` classification and rationale.
- Why: Hunk failure usually means the mechanism lost context, not that the fix is unneeded. "This patch failed to apply, so it is probably not needed here" is the classic wrong-skip pattern.
- Violation signals: `git am --skip` without `Proven Skippable` reasoning; "file layout differs, so the patch does not matter".
- Enforced by: `skills/using-linux-kernel-backport`, `skills/merge-conflict-triage`, `skills/resume-audit`.

### INV-3 — Repository state beats narrative

- Statement: Progress claims must map to branch, diff, commit, or tool-output evidence in the current tree. Prior-agent confidence, old handoffs, and conversation summaries are inputs to be verified, never proofs.
- Why: Resumed work diverges from narrative more often than not; the audit exists because claims and tree state disagree.
- Violation signals: "The branch is clean", "The previous attempt already got most of it", "The first half is done".
- Enforced by: `skills/resume-audit`, `skills/using-linux-kernel-backport`, `docs/state-model.md` (evidence rule E2).

### INV-4 — No silent scope expansion

- Statement: If the locally easier adaptation requires changing unrelated subsystem behavior, or the work turns from adaptation into re-implementation, stop and get a user decision. Never expand scope while continuing as if nothing changed.
- Why: Scope expansion is the highest-cost silent failure: it looks like progress and is hard to undo.
- Violation signals: "I will adapt locally and decide the long chain later", "We can just fix the helper while we are here".
- Enforced by: `skills/orchestrator`, `docs/policy/escalation.md`.

### INV-5 — Convergent history shape

- Statement: "Introduce compat now, remove compat later" is not a default backport strategy. Prefer: adapt inside the upstream semantic unit, or carry the real prerequisite chain, or land an honest local prerequisite repair commit. A reviewable backport history converges; it does not zig-zag through transient scaffolding.
- Why: Temporary-scaffolding history hides semantic boundaries, breaks bisectability, and obscures provenance.
- Violation signals: "We can add a local shim first and clean it up later", "We can clean up the compat in a later patch".
- Enforced by: `skills/patch-chain-inference`, `skills/pre-merge-gate`, `skills/merge-conflict-triage`.

### INV-6 — Provenance must be explicit

- Statement: Source tier, source patch identity, and attribution style must be settled before commit preparation; local prerequisite repairs must be labeled as local. Do not prepare commit messages while the source tier is still ambiguous.
- Why: Misattributed backports poison future audits and stable submissions.
- Violation signals: "The source repo is obvious enough; I do not need to spell it out".
- Enforced by: `skills/upstream-discovery`, `skills/pre-merge-gate`, `skills/handoff-writer`.

### INV-7 — Dependency closure over patch order

- Statement: A chain is correct when the dependency closure is understood — framework prerequisites before helpers before subsystem changes before the final fix — not when patches happen to be in series order. Build dependencies and semantic dependencies are different dimensions and both must be checked.
- Why: Carrying the final patch without closure, or importing a whole series without classification, both fail the same way: the chain is not understood.
- Violation signals: "Just carry the final fix and see", bulk-importing a series unclassified.
- Enforced by: `skills/patch-chain-inference`, `skills/aggregate-conflict-probe`.

### INV-8 — Short non-reproduction is not a fix

- Statement: Not reproducing a bug in a short run, or in one config, or on one platform, is evidence of scope, not evidence of correctness. Claiming resolution requires root-cause-closure reasoning and the stated validation burden.
- Why: The failure mode is typically mode-shift, tail behavior, or an uncovered config — all invisible to short happy-path runs.
- Violation signals: "We did not reproduce it in a short stress run", "Average metrics look fine".
- Enforced by: `skills/post-merge-validation`, `skills/pre-merge-gate`.

## Usage Rules

- Reference by ID and short name: e.g. "blocked by INV-2 (apply failure is not skippable)".
- A stage skill may state *which* invariants apply to its decision points, but must not restate the invariant body.
- When an invariant is in tension with user instructions, escalate: invariants represent safety bounds, and only the user can override a bound — never the agent silently.
- The decision evals map one eval category to the invariant it guards:

| Eval category | Invariant |
| --- | --- |
| Apply failure ≠ skip | INV-2 |
| Compile success ≠ correctness | INV-1, INV-3 |
| Resume correctness | INV-3 |
| Compatibility-history correctness | INV-5 |
| Chain correctness | INV-7 |
| Conflict classification correctness | INV-1, INV-2 |
| Scope expansion correctness | INV-4 |
| Decision boundary | INV-4, INV-6 |
