# PB-FEATURE-SERIES-REPLAY-DISCIPLINE

## Purpose

This playbook captures the extra discipline needed for large feature-series backports, especially when the work is resumed after failed or distorted earlier attempts.

Feature replay is not ordinary development. The goal is not merely to reach a working end state. The goal is to reach a working end state with auditable provenance, stable semantic boundaries, and a history that converges instead of oscillating through temporary scaffolding.

## When To Load

Load this playbook when any of the following are true:

- the source is a patch series rather than one isolated fix
- the series is feature-enabling or framework-building
- the work is being resumed after an earlier attempt
- the current branch already contains partial, reordered, or unattributed progress
- the agent is considering local compat code, bridge helpers, or cleanup-later tactics

## Core Rules

### 1. Resume from branch audit, not from prior confidence

Before continuing an interrupted series, explicitly audit:

- target baseline branch or fork point
- current work branch
- source series range
- landed source patches or semantic units
- missing source patches
- reordered source patches
- locally repaired patches
- folded or blended source semantics

Do not accept any of the following as proof of good state:

- branch is clean
- code already looks close
- previous agent said the first half is done
- build passed once

### 2. Preserve patch order unless a real prerequisite must move earlier

Default to upstream series order.

Allowed deviation:

- insert a real prerequisite chain before the first patch that consumes it

Not allowed:

- pulling a later patch forward only because it applies more easily
- leaving an inverted history where early local compat code is removed later by the very framework that should have been carried first

### 3. Keep commit history convergent

A backport replay should converge toward the final shape.

Avoid this pattern:

1. add local compat or bridge code
2. make later patches depend on that compat
3. delete or bypass that compat a few commits later

Prefer one of these instead:

1. rewrite the earlier patch so it lands directly in the final acceptable target-tree shape
2. carry the small real prerequisite chain
3. if target-tree debt requires a local repair, land one honest local prerequisite commit before the affected source patch

### 4. Land one semantic unit at a time

Do not keep a growing dirty worktree that spans many unresolved upstream patches.

Once one upstream semantic unit has a truthful local shape:

- commit it
- preserve its provenance
- move to the next semantic unit

If that is not possible, it is usually a sign that:

- the prerequisite split is still wrong
- the landing zone is still unclear
- the work has become re-implementation rather than backport

Corollary:

- if an adaptation only exists to make one source patch fit the target epoch, fold it into that patch-aligned local commit
- do not normalize a pattern where patch A lands in distorted form and patch B or C later "repairs" A unless the later patch is itself the real upstream prerequisite or an honest local prerequisite repair

### 5. Treat local prerequisite repairs honestly

Sometimes the target tree has debt that upstream did not have:

- missing sysreg definitions
- distorted downstream glue
- mismatched helper families
- stale NV or FGT infrastructure

When that happens:

- do not pretend the repair is part of an upstream source patch if it is not
- land it as a local prerequisite repair commit
- explain why the target tree needed it
- then continue replaying the upstream semantic units

### 6. Scan backward and forward for framework dependencies

For feature series, checking only the current blocked patch is often too narrow.

Always ask:

- what missing framework does this patch assume already exists
- do later patches in the same series consume the same framework
- if so, should that framework be carried first as its own chain

This avoids repeatedly hand-adapting isolated patches that all depend on one missing architectural layer.

## Delivery Preference

Prefer this delivery order:

1. exact upstream patch replay
2. exact upstream commit replay
3. small patch-local adaptation inside the same semantic unit
4. small honest local prerequisite repair commit
5. narrow local compatibility code only when the upstream dependency chain becomes disproportionate

## Red Flags

Stop and re-check if any of these appear:

- "we can clean up the compat later"
- "this one patch is all we need for now"
- "the rest of the framework can wait until the next patch fails"
- "the old branch already did most of it"
- "we can just keep editing and split the commits later"
- "this local repair is small, so it can ride inside the upstream patch"

## One-Line Summary

Feature-series backport history should converge in source order with honest provenance. If the current plan depends on temporary scaffolding, fuzzy attribution, or narrative claims about old progress, stop and rebuild the chain shape first.
