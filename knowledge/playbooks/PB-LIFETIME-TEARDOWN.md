# PB-LIFETIME-TEARDOWN

## Use

Use when ownership, refcounts, unregister paths, object teardown, or hot-unplug behavior are touched.

## Inspect

- creation to destruction lifecycle
- error-path cleanup symmetry
- late teardown and concurrent teardown paths
- release callbacks and reference drops

## Evidence That Matters

- one-to-one ownership mapping between upstream and target tree
- release timing equivalence
- consistent cleanup on failure and module unload

## Minimum Evidence Bar

- who owns the object at each critical transition
- where teardown begins and where final release happens
- what cleanup path runs on error versus normal teardown

## Common Misreads

- "free path exists" does not prove ownership is correct
- "unload worked once" does not prove teardown ordering is safe
- "callbacks look similar" does not prove release timing equivalence

## Decision Rule

When ownership or teardown order differs, prefer prerequisite tracking or re-implementation over silent hand edits.

## Escalation Wording

Use language like:

- "The difference is not just a different release point; it is a different ownership model."
- "If manual edits continue here, the main risk is teardown semantics, not text conflict."

## Escalate When

- ownership changes are being inferred rather than shown
- local target code has different teardown helpers or callbacks
