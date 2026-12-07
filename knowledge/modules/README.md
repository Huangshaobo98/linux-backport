# Module Knowledge Profiles

These profiles complement the generic rules and playbooks. Load the matching module profile when the touched paths, symbols, or APIs place the backport inside a specific subsystem family.

## Routing Guide

- `mm/`, folio, page cache, GUP, reclaim, rmap, memcg, TLB invalidation -> `mm.md`
- `fs/`, dcache, inode, superblock, writeback, journal, freeze, mount lifecycle -> `fs-vfs.md`
- `net/`, `drivers/net/`, `include/net/`, `sk_buff`, NAPI, rtnl, XDP, ethtool, ndo ops -> `net-core-netdev.md`
- `drivers/base/`, probe/remove, `devm_*`, runtime PM, device links, component framework -> `driver-core.md`
- `arch/`, DMA mapping, IOMMU, cache coherency, alignment, endian, dma masks -> `arch-dma-iommu.md`
- `block/`, `drivers/scsi/`, `drivers/nvme/`, request queue, bio, blk-mq, timeout or reset handling -> `block-scsi-nvme.md`
- `kernel/sched/`, `kernel/locking/`, `kernel/rcu/`, workqueues, timers, completions, softirq, irq-safe teardown, wakeup ordering -> `sched-workqueue-timer-irq.md`
- `kernel/bpf/`, `include/linux/bpf.h`, `include/trace/`, `kernel/trace/`, perf events, verifier or helper contracts -> `bpf-tracing-perf.md`
- `security/`, creds, LSM hooks, keyrings, ptrace checks, capability or security blob lifecycle -> `security-cred-lsm.md`
- `drivers/gpu/drm/`, `include/drm/`, KMS, GEM, dma-buf, atomic modeset, bridge or panel sequencing -> `drm-display-gpu.md`
- `drivers/base/power/`, reset controller, suspend/resume, runtime PM, genpd, clk or regulator sequencing -> `power-pm-runtime-reset.md`
- `drivers/virtio/`, `drivers/vhost/`, `virt/kvm/`, vring, ioeventfd, irqfd, balloon, virtqueue lifecycle -> `virtio-vhost-kvm.md`
- `arch/arm64/kvm/`, `arch/arm64/tools/sysreg`, `drivers/perf/arm_*`, ARM64 KVM trap routing, sysreg descriptors, ID register exposure, VHE/NV/FGT state, PMU or SPE virtualization -> `arm64-kvm-sysreg-perf.md`

## Routing Notes

- `drivers/of/`, `drivers/acpi/`, `drivers/firmware/`, `include/dt-bindings/`, fwnode, `device_property_*`, in-tree DTS files -> `of-acpi-firmware.md`
- `drivers/pci/`, `include/linux/pci.h`, MSI/MSI-X, IRQ vectors, host bridge, AER or PM state handling -> `pci.md`
- `include/linux/` is intentionally not routed by path alone, because it spans multiple subsystem families; route from the touched symbols, helper names, structs, and contracts instead.
- if the path points to shared infrastructure such as locking, RCU, completion, or timer helpers, prefer the profile that matches the semantics under review rather than the nearest directory name.

## How To Use

1. Load the core phase rules and playbooks first.
2. Load the matching module profile.
3. If a close precedent exists, load a matching entry from `../cases/README.md`.
4. Re-check whether the generic rule set missed subsystem-specific invariants, API epochs, or validation burden.

These profiles are starting points, not exhaustive maintainer documentation. When a backport lands on a boundary between modules, load more than one profile.
