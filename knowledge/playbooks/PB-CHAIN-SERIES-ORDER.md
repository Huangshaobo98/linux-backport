# PB-CHAIN-SERIES-ORDER

## Use

Use when patch order might carry semantics or when conflicts suggest a missing prerequisite rather than a bad context match.

For feature replay, order is assumed meaningful until disproven, not the other way around.

## Inspect

- series cover letter or commit ordering
- helper introduction versus consumer patches
- patches that prepare data layout before behavioral changes
- follow-up fixes that reveal hidden assumptions
- whether the visible patch order sits on top of an older substrate chain not included in the obvious series slice

## Evidence That Matters

- order-sensitive data structure changes
- patches that establish locking, lifetime, trap-routing, or state assumptions before use
- patches that split broad framework work into intentionally ordered slices

## Minimum Evidence Bar

- at least one concrete reason why order matters
- a clear distinction between textual adjacency and semantic order
- an explicit note on which patches cannot be reordered

## Hard Misreads To Reject

- adjacent commits are not automatically dependencies, but neither are they reorderable by default
- a prep patch is not automatically skippable
- a later consumer in a different file does not prove an earlier side branch is the right anchor
- "this later patch applies more easily" is not a valid reason to violate semantic order

## Decision Rules

- if a patch looks cosmetic but establishes assumptions later patches rely on, treat it as semantic prep
- if a later patch would remove earlier compat or bridge code, the earlier patch shape is probably wrong
- if several later patches consume the same missing framework, prefer framework-first replay over repeated patch-local adaptation

## Escalation Wording

Use language like:

- "The ordering issue here is not cosmetic commit sequencing; it is a semantic prerequisite issue."
- "This conflict looks more like a missing ordered prerequisite than a simple context offset."

## False Positives

- contiguous history does not mean every patch is required
- purely textual prep should not be promoted without semantic reason

## Escalate When

- manual adaptation would bypass a meaningful order dependency
- the same conflict repeats across adjacent patches
- the apparent execution anchor is a superseded branch while later consumers rely on a different host path
- preserving current order would leave an inverted "add compat now, remove compat later" history
