# PCI Module Profile

## Use

Use when the backport touches `drivers/pci/`, `include/linux/pci.h`, or PCI/PCIe driver code whose framework expectations (MSI/MSI-X, IRQ vectors, host bridge, power management, error handling) come from a newer PCI framework epoch.

## High-Signal Invariants

- PCI framework APIs are epoch-sensitive: `pci_alloc_irq_vectors*()` and MSI-X allocation predate many downstream kernels
- config space, BAR sizing, and resource allocation helpers change behavior across epochs even when names survive
- PM state handling (D3, PME, runtime PM of devices) has different contracts across epochs
- AER/DPC and error handling moved between layers across kernels; a driver-side change may assume the wrong layer
- host bridge registration and `struct pci_host_bridge` layout changes ripple into every driver

## Frequent Backport Traps

- `pci_alloc_irq_vectors` is absent or behaves differently at the target version (legacy `pci_enable_msi*` era)
- MSI domain APIs are assumed without checking the target's MSI framework
- AER or portdrv rework changes where error handling lives
- `devm_pci_alloc_host_bridge` or resource helpers date from a newer epoch than the target
- driver power management assumes runtime-PM era behavior that the target lacks

## API Epoch Markers

- `pci_alloc_irq_vectors*` introduction and the legacy MSI-X API it replaced
- MSI domain framework introduction
- AER handling move from drivers to the port driver
- `devm_of_pci_get_host_bridge_resources` and host bridge resource era
- blk-mq-adjacent PCIe storage changes (if the backport touches `drivers/nvme/`)

## Minimum Validation

- real or emulated (QEMU) probe with the target kernel
- MSI / MSI-X allocation path exercised when IRQ allocation changed
- link up, PM state, and error-injection path coverage when power or AER is touched
