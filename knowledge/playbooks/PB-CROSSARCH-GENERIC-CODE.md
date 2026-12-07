# PB-CROSSARCH-GENERIC-CODE

## Use

Use when shared kernel code may encode assumptions that differ across architecture families.

## Inspect

- integer width and overflow assumptions
- endianness-sensitive accesses
- alignment-sensitive helpers
- generic code used by multiple architectures

## Evidence That Matters

- target tree patterns on at least one non-primary architecture
- proof that helper behavior is architecture-neutral

## Minimum Evidence Bar

- identify why the touched code is generic rather than single-arch local
- state at least one non-primary architecture concern or confirm why none apply
- state whether validation remains single-arch or broader

## Common Misreads

- generic path does not mean generic safety
- x86 validation does not prove non-x86 safety
- "same C code" does not remove alignment or endian risk

## Decision Rule

Generic-code changes validated only on one primary platform should be treated as partially validated, not broadly safe.

## Escalation Wording

Use language like:

- "Validation is still concentrated on one architecture, so shared-code risk is not closed."
- "This is not a platform-local change; the cross-architecture blind spot needs to be stated explicitly."

## Escalate When

- only one architecture is considered for shared code changes
- manual adaptation introduces arch-specific shortcuts into generic paths
