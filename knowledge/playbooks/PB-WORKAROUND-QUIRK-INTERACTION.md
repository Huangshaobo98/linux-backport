# PB-WORKAROUND-QUIRK-INTERACTION

## Use

Use when local downstream hacks, quirks, or workarounds may interact with the upstream patch set.

## Inspect

- existing quirks and exception tables
- downstream bug guards and vendor-specific hacks
- whether the incoming patch supersedes or conflicts with them

## Evidence That Matters

- clear before and after behavior for the affected path
- proof that the local workaround is still needed or must be removed

## Minimum Evidence Bar

- identify the existing workaround or quirk explicitly
- explain what symptom it was masking
- explain how the incoming patch overlaps or conflicts with it

## Common Misreads

- "old quirk stayed there for years" does not mean it is still safe
- "upstream fix landed" does not prove local quirk should remain
- "same symptom disappeared" does not prove interaction is benign

## Decision Rule

When a local quirk and the incoming patch both try to solve the same symptom, treat the interaction as a semantic conflict until proven otherwise.

## Escalation Wording

Use language like:

- "The current risk lies less in the patch itself than in how it interacts with downstream workarounds."
- "If quirk handling is not resolved first, the merge may only transform the symptom rather than fix it."

## Escalate When

- workaround interaction can invert the fix
- the backport result depends on hidden local policy not documented elsewhere
