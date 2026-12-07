# PB-CONCURRENCY-BARRIERS

## Use

Use when the patch changes atomics, barriers, wakeups, completions, or other ordering-sensitive paths.

## Inspect

- producer and consumer ordering assumptions
- implicit barriers hidden inside helper APIs
- architecture-sensitive ordering expectations
- interactions with interrupts or workqueues

## Evidence That Matters

- explicit proof that the target helper implies the same ordering
- proof that removed barriers are redundant in the target tree

## Minimum Evidence Bar

- name the exact ordering guarantee upstream relied on
- name the exact primitive in the target tree claimed to replace it
- explain why the replacement is sufficient

## Common Misreads

- "helper is similar" is not evidence
- "tests passed" is not a memory-order proof
- "this platform is fine" does not cover cross-arch ordering behavior

## Decision Rule

Assumed barrier equivalence is not enough. Require a concrete mapping from upstream semantics to target semantics.

## Escalation Wording

Use language like:

- "Barrier equivalence is still only a guess and is not enough to justify an adapted backport."
- "Continuing now would amount to betting on the target helper's implicit semantics."

## Escalate When

- the backport relies on assumed helper semantics not proven in the target kernel
- only compile success supports the adaptation
