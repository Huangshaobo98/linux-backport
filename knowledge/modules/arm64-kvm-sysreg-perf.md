# ARM64 KVM / Sysreg / Perf Module Profile

## Use

Use when the backport touches any of the following:

- `arch/arm64/kvm/`
- `arch/arm64/include/asm/`
- `arch/arm64/tools/sysreg`
- `drivers/perf/arm_*`
- `include/linux/perf/`
- feature virtualization paths that depend on sysreg descriptors, ID registers, trap routing, VHE/NV/FGT state, PMU or SPE state, or guest-visible capability exposure

## High-Signal Invariants

- sysreg definition patches are often prerequisites for later KVM feature work even when the initial failure only appears in one source file
- trap routing, guest-visible ID register exposure, and feature enable policy are one semantic surface; changing one side without the others often creates false success
- VHE, NV, FGT, HCRX, and PMU or SPE logic frequently share framework state and helper families across multiple patches
- userspace-visible capability exposure, device attributes, writable masks, and guest register access rules are contract boundaries, not local implementation details
- target-tree local debt in sysreg tables or KVM glue can force honest local prerequisite repairs before upstream semantic replay can continue

## Frequent Backport Traps

- treating a failed `sysreg` or `sys_regs.c` hunk as proof that the patch is skippable
- patching only the immediate trap site while ignoring missing framework consumers in later patches
- using target-tree line layout or file presence as a proxy for semantic equivalence
- mixing local target-tree debt repair into an upstream-attributed feature patch
- preserving exploratory compat bridges in final history after the required sysreg or KVM prerequisite shape is understood
- validating only object compilation while trap synthesis, ID register exposure, notifier, memlock, or hugetlb paths remain semantically unproven

## API Epoch Markers

- sysreg macro family shape and field-description helpers
- ID register descriptor tables and writable mask infrastructure
- FGT helper families and per-vCPU trap computation
- VHE, nested-virt, and HCRX trap policy helpers
- PMU or SPE structure layout and guest register plumbing
- KVM capability, device attribute, and userspace exit-reason exposure

## Minimum Validation

- compile the touched KVM and perf objects, not just one source file
- confirm trap-routing and ID-register exposure assumptions against the target tree rather than only against the source patch text
- verify whether later patches in the same series consume the same sysreg or framework helpers
- for local prerequisite repairs, prove which later source patches they unblock
- separate object-build confidence from semantic confidence; build success alone is not enough for feature virtualization paths
