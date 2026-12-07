# PB-CONCURRENCY-RCU

## Use

Use when RCU, lockless readers, grace periods, callback teardown, or dereference helpers are involved.

## Inspect

- reader and updater pairing
- grace period assumptions
- dereference and assignment primitives
- teardown paths that wait for readers

## Evidence That Matters

- equivalent reader protection in the target tree
- equivalent grace-period boundaries
- lifetime guarantees for pointed-to objects

## Minimum Evidence Bar

- identify reader side and updater side explicitly
- identify what provides grace-period safety in the target tree
- state whether object lifetime guarantees are equivalent

## Common Misreads

- similar helper names do not prove identical RCU semantics
- no crash in smoke tests does not prove reader safety
- successful build does not prove grace-period correctness

## Decision Rule

If the target tree cannot express the same reader or updater guarantee clearly, stop calling the change a safe adaptation.

## Escalation Wording

Use language like:

- "Current evidence only shows that the code can be applied, not that reader/updater semantics are equivalent."
- "The RCU protection boundary is unproven in the target tree and should block silent continuation."

## Escalate When

- target primitives differ materially
- a manual backport changes where readers or updaters synchronize
