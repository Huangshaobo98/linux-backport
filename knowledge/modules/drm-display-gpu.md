# DRM / Display / GPU Module Profile

## Use

Use when the backport touches `drivers/gpu/drm/`, `include/drm/`, KMS state, atomic modeset helpers, GEM or dma-buf interactions, bridge or panel sequencing, display hotplug, or userspace-visible display contracts.

## High-Signal Invariants

- atomic state transitions must stay internally consistent across check, commit, enable, disable, and cleanup
- GEM, dma-buf, and fence lifetime rules are ownership contracts, not only memory-management details
- bridge, panel, PHY, clk, and regulator sequencing often encode ordering prerequisites outside the obvious display fix
- connector, plane, crtc, and userspace event behavior are external contracts as well as internal callbacks

## Frequent Backport Traps

- helper names exist in both trees but atomic-check or commit semantics changed materially
- a display fix depends on earlier state duplication, plane-state, or fence-order prep rather than the final patch alone
- bridge or panel timing changes are treated as local quirks even though they reorder shared power-on or power-off sequencing
- validation covers one happy-path modeset but misses hotplug, suspend/resume, or unplug teardown
- userspace ABI drift is missed because the code compiles and one compositor still starts

## API Epoch Markers

- legacy modeset versus atomic modeset transitions
- GEM and dma-buf attachment, mapping, and fence-contract evolution
- bridge, panel, and component framework sequencing changes
- connector property, event, and userspace ABI updates

## Minimum Validation

- targeted modeset coverage for the affected connector, plane, or commit path
- hotplug or unplug coverage when connector or bridge sequencing changed
- suspend and resume coverage if power, panel, or runtime sequencing changed
- at least one userspace-observable validation step for the affected event, property, or display contract
