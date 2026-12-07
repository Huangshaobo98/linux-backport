# PB-DMA-IOMMU-COHERENCY

## Use

Use when DMA mapping, cache synchronization, IOMMU interactions, or coherent versus non-coherent behavior are involved.

## Inspect

- coherent and streaming DMA assumptions
- explicit sync points
- IOMMU mapping or unmapping lifecycle
- platform helpers that differ across kernels

## Evidence That Matters

- equivalence of DMA API contracts in the target tree
- correct sync ordering for non-coherent platforms

## Minimum Evidence Bar

- state whether the path assumes coherent or non-coherent DMA
- state which sync or map or unmap semantics are required
- identify whether the target tree offers equivalent primitives

## Common Misreads

- "DMA helper exists" does not prove same cache or sync semantics
- "works on coherent machine" does not cover non-coherent targets
- "IOMMU present" does not prove mapping lifecycle equivalence

## Decision Rule

If the target tree encodes DMA semantics differently, require explicit mapping rather than assuming helper names mean the same thing.

## Escalation Wording

Use language like:

- "Current evidence only shows similar helper names, not equivalent DMA semantics."
- "If validation only covers coherent platforms, the risk boundary must remain open."

## Escalate When

- the backport is validated only on coherent systems
- DMA helper differences are patched around without proving semantics
