---
name: using-linux-kernel-backport
description: Use when starting Linux kernel backport, patch-series movement, interrupted backport recovery, cherry-pick/git-am conflict triage, or audit of a branch carrying a kernel backport; establishes mandatory routing through the linux-kernel-backport orchestrator before substantive backport work
---

# Using Linux Kernel Backport

## Overview

This is the package entry guard for `linux-kernel-backport`. Its job is not to perform the backport. Its job is to stop an agent from freelancing before the workflow is loaded.

## Non-Negotiable Rule

If the task involves Linux kernel backporting, patch-series movement, cherry-pick or `git am` conflict triage, resumed backport work, or patch-audit work, you must enter the package before taking any substantive action.

This guard does not apply to maintaining or reviewing this skill package itself
(for example editing its prompts, rules, tests, PDFs, or documentation). Those
are ordinary repository-maintenance tasks unless the user is also asking for
an actual kernel backport decision.

Sequence every substantive action through the workflow: load the stages
first, route by state, then act. Repository evidence, not any prior
summary, establishes what has landed.

## Mandatory Entry Flow

Before analysis or execution, load in this order:

1. `../linux-kernel-backport/SKILL.md`
2. `../../docs/mandatory-gate-checklist.md`
3. `../../skills/orchestrator/SKILL.md`

The first active stage for any new task is `requirement-clarification` (read-only recon + pre-flight checklist, `.backport/task-brief.md`) - no tree modification until it resolves.

Then let the orchestrator detect the current state per `../../docs/state-model.md` and choose the active stage.

## Required Routing Rules

- inherited, interrupted, or partially landed work -> `resume-audit`
- unclear source lineage -> `upstream-discovery`
- unclear patch prerequisites or feature-series scope -> `patch-chain-inference`
- unclear framework closure across a feature series -> `aggregate-conflict-probe`
- unclear execution readiness -> `pre-merge-gate`
- active conflict or adaptation decision -> `merge-conflict-triage`
- landed work needing validation boundaries -> `post-merge-validation`
- interrupted phase or stop condition -> `handoff-writer`

## Hard Boundaries

Every failed apply becomes a conflict record. Applicability is proven by
landing a patch, completion by branch evidence, and confidence starts at
zero in each new session. Nothing above is waived before the workflow
authorizes it.
- collapsing multiple patches into one local change without explicit equivalence reasoning

These prohibitions are the enforcement of the global invariants in `../../docs/policy/invariants.md` (INV-1, INV-2, INV-3, INV-5). Read that file; it is the single authoritative rule source.

## Red Flag Thoughts

If you think any of these, stop and route through the package:

- "I'll just inspect the tree quickly first."
- "This is probably just one or two patches."
- "The file layout is different, so that patch probably doesn't matter."
- "The previous attempt already got most of it."
- "I'll try applying the next patch and see."

## Output Behavior

When this skill triggers:

1. say that you are using `linux-kernel-backport` to route the task conservatively
2. enter through the orchestrator
3. do not take substantive repository action until the active stage allows it
