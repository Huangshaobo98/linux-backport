# PB-FAILURE-MODE-TAXONOMY

## Use

Use when a backport is not going smoothly and the agent must say *what kind of
problem it is* before deciding what to do about it. Also use when a conflict,
a skip decision, a compile failure, or a validation failure needs to be
classified by meaning rather than by symptom.

## Core Principle

Independent research lines keep converging on the same small set of failure
classes for patch migration: localization, boundary, dependency chain, and
context drift. The exact words differ per paper but the vocabulary overlaps:

- MigGPT (arXiv:2504.09474, NeurIPS 2025) names four LLM failures: namespace
  interference, fragment boundary misalignment, associated fragment missing,
  migration point ambiguity.
- Porting Benchmark (arXiv:2608.17671, ASE 2026) names four root causes:
  missing target-API awareness, cross-version semantic mismatch, non-local
  dependency propagation failure, and patch construction/localization failure.

Classifying the failure first tells you which stage closes it and which
invariant is at risk. Acting on the symptom without the class is how backports
drift.

## The Four Failure Classes

### F1 — Localization failure

- Definition: the patch's intended landing zone cannot be found or is found
  in the wrong place in the target tree.
- Signals: a similar-named symbol misleads the search; the change is placed
  next to a same-named but different function; "I cannot find where this
  belongs"; a symbol exists in the target tree but means something else.
- Resolving stage: `upstream-discovery` (lineage) then `merge-conflict-triage`
  (semantic landing zone). If the landing zone cannot be located, that is
  evidence for re-implementation or escalation, not for skipping (INV-2).
- Invariant at risk: INV-2 (apply failure is not skippable — re-locate first).

### F2 — Boundary failure

- Definition: the patch's edges are wrong — hunks are cut at the wrong place,
  context is misaligned, or the old version split/reused the code so a single
  upstream hunk does not map to one contiguous target location.
- Signals: context mismatch, hunks apply out of order, a hunk that looks
  complete but whose surrounding lines belong to a different logical block,
  "patch 2/3" style series pieces landing alone.
- Resolving stage: `merge-conflict-triage` (classify, then adapt the unit) and
  `patch-chain-inference` when the split implies a missing series member.
- Invariant at risk: INV-2; also INV-5 when boundary repair tempts a
  compat-now/cleanup-later history shape.

### F3 — Dependency-chain failure

- Definition: the fix depends on something the target tree does not have —
  a helper, a struct field, a framework, or a prerequisite patch — and the
  missing piece is not local to the patched file.
- Signals: repeated conflicts in the same area across multiple patches; a
  helper or struct that must be imported; "compiles on a newer tree, missing
  symbols here"; non-local propagation (the dependency lives in another file
  or subsystem).
- Resolving stage: `patch-chain-inference` (layer classification, INV-7) then
  `aggregate-conflict-probe` when later patches of a series consume shared
  framework.
- Invariant at risk: INV-7 (dependency closure over patch order).

### F4 — Context drift / semantic mismatch

- Definition: the code is present, applies, and compiles, but the target
  tree's semantics differ — same-named API with different behavior, changed
  lifetime or ordering model, older error-path contract.
- Signals: compiles cleanly but behavior is wrong in review or validation;
  same API name exists but the epoch differs (see
  `PB-FRAMEWORK-API-DRIFT`); a helper that exists but does not do what the
  upstream call site expects.
- Resolving stage: `pre-merge-gate` (semantic proof before landing) and
  `post-merge-validation` (executable check). Compile success must never close
  this class (INV-1).
- Invariant at risk: INV-1 (mechanical facts are not semantic proof) and
  INV-8 (short non-reproduction is not a fix).

## Structural-Complexity Risk Tiering

The same evidence base quantifies a risk ladder by structural complexity,
independent of patch size or language:

- FixMorph (ISSTA 2021) classifies backports as Type-I (identical), Type-II
  (context/text drift), Type-III/IV (structural adaptation), Type-V (semantic
  reconstruction) and reports 87% (Type-II, 235 cases) dropping to 43%
  (Type-V, 75 cases).
- Porting Benchmark (ASE 2026), under one aligned protocol, shows the best
  commit-level success rate falling from 85.2% (Type-I) to 24.0% (Type-IV).

Use this tier to set the evidence bar, not to predict the outcome:

- Text drift (context differs, logic identical): mechanical adaptation is
  defensible; side-by-side diff comparison is the minimum evidence.
- Structural adaptation (rename, move, split, folded logic, signature change,
  inlined helper): treat as high risk. Static equivalence is not enough; add
  an executable validation check that exercises the changed behavior.
- Semantic reconstruction (behavior must be rebuilt for the target epoch):
  this is the Type-V/24% zone. Re-implementation scrutiny and a user decision
  are expected, not exceptional.

## Common Misreads

- "It looks like a context mismatch, so I only need to fix the lines" —
  context mismatch may be F2 boundary or F3 dependency or F4 drift; classify
  before editing.
- "The symbol exists in the target tree, so the patch maps there" —
  a same-named symbol may be F1 (wrong landing zone) or F4 (different
  semantics).
- "It compiled, so the class is not F4" — compile success is the classic
  F4 disguise.
- "The hunk applies now, so the failure is resolved" — apply success closes
  the mechanical symptom, not the class that caused it.

## Decision Rule

If the current problem cannot be assigned to one of F1–F4 with the resolving
stage and invariant named, stop and re-classify before acting. A problem with
no class is a problem the agent does not understand yet.

## Escalation Wording

Use language like:

- "This is a dependency-chain failure (F3): the fix needs a framework the
  target tree does not carry, and the prerequisite is non-local."
- "This is context drift (F4): the same-named API exists but belongs to a
  different semantic epoch; compile success does not close it."
- "The landing zone cannot be located (F1); skipping would violate INV-2, and
  re-implementation or upstream lineage work is needed."

## Escalate When

- the failure class implies a materially larger chain (F3 → INV-7)
- the only resolution is re-implementation or a public-surface change (F4)
- the landing zone genuinely cannot be located and no lineage resolves it (F1)
