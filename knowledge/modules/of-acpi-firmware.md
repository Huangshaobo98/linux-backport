# OF / ACPI / Firmware Module Profile

## Use

Use when the backport touches `drivers/of/`, `drivers/acpi/`, `drivers/firmware/`, `include/dt-bindings/`, fwnode helpers, in-tree DTS files, or any firmware-facing path whose parsing surface is older in the target kernel.

## High-Signal Invariants

- the DT binding is a contract with an epoch: the target parser must consume every property the patch adds or reads
- `of_*` and `device_property_*` (fwnode) helpers are different eras; a name-compatible helper may have different behavior
- ACPI probing requires matching table entries (`acpi_device_id`, `_HID`/`_CID`), otherwise the firmware path silently never matches
- in-tree DTS files and dt-bindings headers must travel with the driver change when the binding is new
- provider syntax (phandle, interrupt, GPIO, clock) changes across binding eras and silently changes device wiring

## Frequent Backport Traps

- the target parser silently ignores a property the backport depends on
- fwnode-era helpers are assumed available at an older target version
- a "small" binding tweak implies DTS updates or a dt-bindings header prerequisite
- ACPI support is claimed while `acpi_device_id` matching is absent or stale
- firmware frameworks (SCMI, EFI, mailbox, OP-TEE) bring their own epoch requirements

## API Epoch Markers

- unified device property API (fwnode) superseding `of_*` accessors
- GPIO / interrupt descriptor APIs replacing legacy provider lookups
- DT overlay support and removal semantics
- SCMI and firmware framework introduction points

## Minimum Validation

- boot or probe with the target-era device tree, exercising every consumed property
- property-read path exercised for each binding property the patch adds
- ACPI boot or probe exercised when ACPI support is in scope
- in-tree DTS compile when dt-bindings headers changed
