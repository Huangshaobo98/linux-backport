# PB-CHAIN-MINIMAL-SET

## Use

Use to compress a patch series into the smallest safe set for the target fix or feature subset.

For interrupted feature-series work, pair this with `PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md`.

## Inspect

- the final fix or capability-enabling patch
- helper introduction patches
- shared framework or config/trap/state-machine infrastructure that the target patch expects
- state-machine or lifecycle prep patches
- cleanup-only patches and follow-up fixes

## Non-Negotiable Questions

- what breaks if only the final patch is applied
- does a missing framework already have later consumers in the same series
- is the current execution anchor the real long-lived host path or a superseded side branch
- which prep patches are semantic, not cosmetic
- which follow-up fixes prove the first candidate chain is incomplete

## Evidence That Matters

- direct API or symbol dependencies
- shared framework consumers before and after the current target patch
- changed invariants, ordering assumptions, or helper semantics
- error-path or teardown behavior introduced before the target patch

## Minimum Evidence Bar

- each required patch has one concrete dependency reason
- each likely-required patch has one explicit uncertainty
- each skippable patch has one explicit omission rationale
- the final target patch is identified unambiguously
- any framework-first recommendation names both the backward prerequisite and the forward consumer evidence
- any anchor choice that discards a side branch states why that branch is superseded or dead-end for later consumers

## Common Misreads

- "compiles without this patch" does not prove semantics are safe
- "looks like cleanup" does not prove it is skippable
- "follow-up fix is later" does not prove it is optional
- "only the current patch needs this framework" is not safe until later consumers are checked
- "this base file exists now" does not prove the substrate underneath it exists
- "I can bridge this locally now and backfill the chain later" is not safe
- "I will keep several upstream steps dirty and commit later" is not acceptable unless the current semantic unit still cannot be split honestly

## Minimal Output Contract

- state the final target patch
- list each required patch with one dependency reason
- list each likely-required patch with one unproven point
- list each skippable patch with one omission reason
- if local prerequisite repair is needed, name it explicitly as local

## Escalation Wording

Use language like:

- "The current minimum chain still has a critical semantic gap, so merge should not begin yet."
- "If only the final patch is carried, the risk is not build failure but missing semantic prerequisites."
- "The chain has clearly expanded beyond the original expectation and needs user confirmation first."

## Allow Pre-Merge Gate Only When

- the final target patch is clear
- the required and likely-required layers are usable
- remaining uncertainty is explicit
- interrupted work already has a branch-audit baseline if relevant

## Decision Rule

If the final target patch is ambiguous, or the required versus likely-required layers cannot be separated cleanly, stop and restate the minimum chain. An uncertain chain is not a minimum chain.

## Escalate When

- the minimum chain is still speculative
- semantic prerequisites exist without direct build failures
- the required chain expands outside the user’s expected scope
