# Virtio / Vhost / KVM Module Profile

## Use

Use when the backport touches `drivers/virtio/`, `drivers/vhost/`, `virt/kvm/`, virtqueue lifecycle, vring layout, ioeventfd or irqfd, balloon or memory-notifier handling, or guest-host synchronization contracts.

## High-Signal Invariants

- virtqueue, vring, and notifier ownership must stay explicit across init, kick, reset, teardown, and migration-like reconfiguration
- guest-visible feature bits, queue layout, and notification behavior are public contracts, not local implementation details
- host-side ordering between ioeventfd, irqfd, kicks, and completion paths is a semantic boundary
- memory-notifier, balloon, and mmu or GPA tracking changes often depend on prep patches outside the obvious virtio fix

## Frequent Backport Traps

- a queue or notification fix assumes earlier vring-layout or feature-negotiation preparation
- helper names match while eventfd, irqfd, or notifier guarantees differ across kernel eras
- validation covers one guest boot but misses reset, hot-unplug, live reconfiguration, or teardown
- guest or userspace tooling compatibility breaks because feature-bit or queue semantics drifted silently
- host and guest halves are changed asymmetrically because the backport was treated as a local driver fix

## API Epoch Markers

- virtqueue and vring layout or helper changes
- feature-bit negotiation and transport-contract evolution
- ioeventfd, irqfd, and kick or interrupt sequencing changes
- memory-notifier, balloon, and KVM MMU interaction updates

## Minimum Validation

- targeted guest bring-up or device attach coverage for the affected virtqueue or transport path
- reset, teardown, or reconfiguration coverage when queue lifecycle changed
- explicit guest-visible contract check for feature bits, queue behavior, or userspace tooling assumptions
- at least one validation step that exercises the host-guest notification path rather than only compile success or one guest boot
