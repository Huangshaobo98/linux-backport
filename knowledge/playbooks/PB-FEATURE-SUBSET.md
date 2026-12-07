# PB-FEATURE-SUBSET

## Use

Use when the task is a feature backport or capability enablement rather than a narrow bugfix.

## Inspect

- mandatory capability-enabling patches
- optional or quality-of-life patches
- safe defaults and disable paths
- whether a smaller feature subset still satisfies the ask

## Evidence That Matters

- a clearly bounded feature definition
- explicit reasoning for omitted pieces
- a rollback or kill-switch strategy for risky enablement

## Minimum Evidence Bar

- define the requested feature boundary in one sentence
- list mandatory pieces separately from optional pieces
- state what users do not get in the proposed subset

## Common Misreads

- "most of the feature works" is not a bounded subset definition
- "optional patch" still may carry critical safety semantics
- "default off" does not eliminate rollout risk by itself

## Decision Rule

If the subset cannot be explained in terms of user-visible behavior and omitted risks, it is not a real subset plan yet.

## Escalation Wording

Use language like:

- "The feature subset is not defined yet; the feature boundary is still drifting."
- "If work continues, the omitted capabilities must be named explicitly first."

## Escalate When

- the required feature scope grows beyond the original ask
- subset behavior cannot be explained cleanly
