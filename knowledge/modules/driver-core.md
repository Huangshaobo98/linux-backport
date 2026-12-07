# Driver Core Module Profile

## Use

Use when the backport touches `drivers/base/`, probe or remove flow, `devm_*`, runtime PM, device links, firmware load, component binding, hotplug, or suspend and resume orchestration.

## High-Signal Invariants

- probe and remove must stay symmetric across success, deferral, and failure
- `devm_*` helpers encode ownership and cleanup timing, not just convenience
- runtime PM references and state transitions are semantic dependencies
- device links, component binding, and hotplug reorderings often require prep patches

## Frequent Backport Traps

- replacing non-`devm_*` cleanup with `devm_*` semantics without matching lifetime model
- runtime PM helper names exist in both trees but autosuspend or usage-count semantics differ
- firmware load or async probe changes alter failure timing or ordering
- remove or shutdown paths lag behind probe changes
- suspend or resume regressions are missed because only probe was tested

## API Epoch Markers

- `devm_*` adoption and cleanup semantics
- runtime PM helper and autosuspend behavior changes
- device link and component framework evolution
- async probe and deferred probe handling changes

## Minimum Validation

- probe success and probe-failure rollback
- remove, shutdown, or hot-unplug coverage when lifecycle changed
- suspend and resume coverage if PM or ordering changed
- at least one validation path with the relevant firmware, component, or dependency not immediately available
