# MM Module Profile

## Use

Use when the backport touches `mm/`, page or folio helpers, GUP or pinning, reclaim, memcg, rmap, fault handling, or TLB-related ordering.

## High-Signal Invariants

- page or folio ownership and reference accounting must stay explicit
- GUP versus pinning semantics affect DMA and long-term pins
- reclaim, writeback, and fault paths often rely on prep patches outside the obvious fix
- TLB invalidation, notifier, and lock ordering are usually semantic dependencies, not cleanup

## Frequent Backport Traps

- folio-era helpers look like renames but carry batching or lifetime assumptions
- `pin_user_pages*()` and `get_user_pages*()` are not interchangeable by name alone
- rmap or reclaim behavior changes may depend on earlier state-machine prep
- a "small" page-cache fix may assume larger folio or writeback groundwork already exists
- debug or refcount hardening patches can change how latent bugs surface without fixing root cause

## API Epoch Markers

- folio conversions
- GUP versus pinning split
- memcg charging and reclaim hook changes
- mmu_notifier and invalidate sequencing changes

## Minimum Validation

- targeted fault or reclaim path coverage
- teardown or unmap behavior if pinning or notifier paths changed
- at least one config shape that exercises the relevant MM path
- stress or regression coverage for the page or folio lifetime boundary touched by the patch
