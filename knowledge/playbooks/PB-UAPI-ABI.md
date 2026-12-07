# PB-UAPI-ABI

## Use

Use when a patch touches user-visible interfaces or exported kernel contracts.

## Inspect

- header layout and field stability
- ioctl, netlink, sysfs, procfs, debugfs, and tracepoint outputs
- exported symbols and likely consumers

## Evidence That Matters

- whether old userspace or downstream modules expect the prior contract
- whether the change can be subsetted to preserve compatibility

## Minimum Evidence Bar

- identify the exact public contract being changed
- identify likely consumers or observable behavior
- state whether compatibility is preserved, intentionally broken, or still unknown

## Common Misreads

- "small header change" can still be ABI-relevant
- "debugfs only" is not automatically safe to ignore
- "out-of-tree consumers unknown" is not evidence that none exist

## KABI CRC Check (distribution trees with KABI management)

After a batch of backports, compare `Module.symvers` before and after the batch: shared symbols whose CRC changed are candidates for an altered contract (struct layout, function prototype, enum). The mechanical loop:

1. diff the two `Module.symvers` files on the symbol set they share;
2. if changed-CRC symbols exceed ~1% of shared symbols, judge the tree KABI-incompatible (a `.ko` built against the old tree will be rejected by `modprobe`);
3. cluster the changed symbols by name prefix (leading underscore segments) to locate the semantic group the drift belongs to (for example all `iommu_*` symbols) before reading the actual type changes.

Applicability note: this check only means something on trees that carry KABI management with shipped `Module.symvers` (distribution practice). Mainline has no such management, and CRC stability is not a goal there - absence of a verdict on a mainline tree is expected, not a pass.

## Decision Rule

If public contract preservation is unclear, the default action is escalation, not optimistic continuation.

## Escalation Wording

Use language like:

- "This backport has already reached a public-contract boundary and should not continue silently."
- "Compatibility impact is still unclear, so user confirmation should be the default next step."

## Escalate When

- a public contract must change to land the backport
- compatibility expectations cannot be clearly stated
