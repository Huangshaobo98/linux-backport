# Power / PM / Runtime PM / Reset Module Profile

## Use

Use when the backport touches runtime PM, suspend or resume, reset controllers, genpd, wakeup-source handling, power domains, clk or regulator enable sequencing, or device power-state transitions that cross subsystem boundaries.

## High-Signal Invariants

- runtime PM reference counts, suspend states, and wakeup enablement must stay paired across success, failure, and teardown
- reset, clock, regulator, and power-domain ordering are semantic dependencies, not convenience helpers
- system suspend and runtime suspend often share helpers while preserving different guarantees and rollback paths
- one subsystem's power-state transition can be another subsystem's lifetime or probe contract

## Frequent Backport Traps

- helper names match but the target tree's runtime PM or genpd semantics are weaker or differently ordered
- a reset or suspend fix assumes earlier prep around clk, regulator, or usage-count pairing
- validation proves resume works once but misses failed suspend, reset rollback, or wakeup re-enable paths
- a device-local change silently depends on shared PM core behavior that is newer than the target tree
- backporting only the final fix leaves remove or shutdown paths on the old ordering

## API Epoch Markers

- runtime PM helper and autosuspend semantics
- system sleep versus runtime sleep contract changes
- reset-controller, genpd, clk, and regulator sequencing updates
- wakeup-source and IRQ wake handling evolution

## Minimum Validation

- targeted runtime suspend and resume coverage for the affected path
- system suspend and resume coverage when shared helpers or ordering changed
- failed-probe, failed-suspend, or reset-rollback coverage when ownership or sequencing changed
- explicit reasoning about wakeup enablement and power-domain state if validation cannot exercise every relevant sleep state
