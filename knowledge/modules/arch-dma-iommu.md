# Arch / DMA / IOMMU Module Profile

## Use

Use when the backport touches `arch/`, DMA mapping, IOMMU lifecycle, cache coherency, barriers, alignment-sensitive helpers, endian-sensitive code, or dma-mask and address-width handling.

## High-Signal Invariants

- coherent versus non-coherent assumptions must stay explicit
- map, sync, unmap, and invalidate ordering are semantic contracts
- alignment, endian, and width assumptions often stay latent on the primary development platform
- arch helpers with the same name may still differ in guarantees across kernel eras

## Frequent Backport Traps

- validating only on a coherent platform and generalizing from it
- using helper-name similarity as proof of equivalent DMA semantics
- missing dma-mask or address-width prep changes
- introducing an arch-local shortcut into code that is generic in upstream
- assuming compiler or asm behavior hides alignment or barrier problems on all targets

## API Epoch Markers

- DMA map or sync helper contract changes
- IOMMU attach or detach lifecycle changes
- cache-maintenance helper evolution
- dma-mask and address-width handling updates

## Minimum Validation

- explicit coherent versus non-coherent reasoning
- teardown and unmap coverage when lifecycle changed
- at least one check for alignment, width, or endian sensitivity when the code is generic
- explicit note if validation is single-arch only and why that is acceptable or still open
