# PB-FRAMEWORK-API-DRIFT

## Use

Use when a backport assumes framework helpers, struct layouts, or callback contracts from a newer driver core, IRQ, PCI, PM, block, or net framework epoch than the target kernel provides.

## Inspect

- which kernel introduced each framework helper, struct field, or callback the patch uses (epoch lookup table: `PB-HELPER-EPOCH-TABLE.md`; it narrows the search, the target tree decides)
- helper signatures and semantics at the target version, not just availability
- probe / remove / shutdown style drift across driver core epochs
- PM callbacks, runtime PM, power domain (genpd) sequencing differences
- IRQ domain, MSI/MSI-X, and PCI framework epoch differences (for example `pci_alloc_irq_vectors`)
- block layer epoch differences (for example blk-mq versus legacy request path)

## Evidence That Matters

- an epoch matrix: for each assumed helper or struct, the kernel that introduced it and the target kernel
- proof that name-compatible helpers have equivalent behavior at the target version
- list of epoch-bridge prerequisites carried as real chain members
- probe or runtime evidence that the backport works against the target framework epoch, not just compiles

## Minimum Evidence Bar

- name the API epoch each dependency assumes
- name the target kernel's epoch for each framework involved
- state whether each dependency is proven equivalent, unknown, or bridged by a prerequisite

## Common Misreads

- "it compiled, so the helper exists" - existence proves nothing about ordering, error handling, or side effects
- "the helper is there, so semantics match" - framework APIs frequently keep the name and change the contract
- "a local shim is simpler" - shims hide epoch gaps and poison the audit trail; a real prerequisite is cleaner (INV-5)
- "the patch is a driver change, so the framework is not in scope" - probe/PM/IRQ paths are the usual place epoch drift hides

## Decision Rule

Framework API availability is a chain dimension, not a build dimension. A helper that exists but behaves differently is a semantic dependency to prove or bridge, exactly like a missing helper.

## Escalation Wording

Use language like:

- "The backport assumes the post-epoch behavior of X, but the target kernel predates the semantic change; this is a chain gap, not a compile issue."
- "The local shim replicates upstream behavior, but the framework's teardown ordering at the target epoch differs, so the equivalence claim is unproven."

## Escalate When

- a framework epoch gap is bridged with local scaffolding instead of a real prerequisite
- name-compatible helpers are assumed semantically equivalent without proof
- probe, PM, or IRQ behavior would change under the target epoch and is not validated
