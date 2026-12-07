# PB-ERROR-CODE-AND-CONTRACT-SEMANTICS

## Use

Use when a patch changes return values, errno paths, callbacks, ops tables, or provider-consumer behavior that might still compile while meaning something different.

## Inspect

- return paths before and after the change
- callback or ops semantics across producer and consumer sides
- tests, scripts, or user-space logic that depend on return values
- whether same-named APIs carry different invariants in the target tree

## Evidence That Matters

- a concrete before-and-after semantic contract
- all meaningful consumers of the changed return or callback behavior
- proof that same signature still implies same contract

## Minimum Evidence Bar

- identify the exact return or callback contract under review
- identify at least one concrete consumer or observer
- state whether semantics are preserved, intentionally changed, or unresolved

## Common Misreads

- "just an errno swap" can still be a user-visible contract change
- same callback prototype does not prove same lifecycle or ordering semantics
- compile success across provider and consumer does not prove protocol agreement

## Decision Rule

If return values or callback expectations change meaningfully, review the change as a contract change, not as trivial glue churn.

## Escalation Wording

Use language like:

- "The change here is not only an error code; it is part of the contract seen by consumers."
- "The API name still exists, but provider/consumer semantics are not yet proven equivalent."

## Escalate When

- contract preservation cannot be stated clearly
- multiple consumers may interpret the changed semantics differently
