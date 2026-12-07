# PB-FIRMWARE-DEVICE-TREE-INTERFACE

## Use

Use when a backport touches device-tree bindings, DT or ACPI parsing, fwnode helpers, in-tree DTS files, or firmware-facing code whose parsing or matching surface is older in the target kernel.

## Inspect

- every node property the patch adds or reads, versus what the target parser supports
- `of_*` versus `device_property_*` (fwnode) helper availability and semantics at the target version
- dt-bindings headers and binding schema changes (renamed properties, provider syntax, phandle conventions)
- ACPI device-id tables (`acpi_device_id`, `_HID`/`_CID`) and table matching logic when ACPI is in scope
- in-tree DTS files or dt-bindings headers that must travel with the driver change

## Evidence That Matters

- statement of the target kernel's DT parser and helper era
- proof that every consumed property is understood by the target parser (not silently ignored)
- proof that fwnode-era helpers exist with equivalent behavior at the target version
- proof that ACPI probing has matching table entries, or an explicit statement that ACPI is out of scope
- list of DTS / dt-bindings prerequisites carried as part of the minimum chain

## Minimum Evidence Bar

- name the DT binding era of the target kernel
- name every helper family used and its availability at the target version
- state whether the DT path, the ACPI path, or both were exercised in validation

## Common Misreads

- "the property is in the binding, so the parser must read it" - the target parser may predate the property
- "the helper exists at the target version" - existence is not semantics; fwnode-era helpers often change ordering or error behavior
- "the driver probes on my DT, so it is fine" - probe success on a modern binding does not prove the target's binding era
- "ACPI support is added" - without matching `acpi_device_id` entries the firmware path silently never matches

## Decision Rule

Treat the DT binding and firmware interface as a contract with an epoch. If the target kernel predates the epoch, the binding/DTS/firmware change is part of the minimum chain, not an optional extra.

## Escalation Wording

Use language like:

- "The target kernel's DT parser predates property X, so the backport either carries the parser prerequisite or the property is silently ignored."
- "The fwnode helper used here was introduced in a later kernel; existence and behavior must be proven at the target version."
- "The ACPI path is claimed but there is no matching table entry, so ACPI probing would silently fail."

## Escalate When

- the backport depends on a binding or property the target parser cannot consume
- fwnode or of_* helper availability is unknown at the target version
- ACPI is in scope but table matching is missing or stale
- validation covered only one firmware path while others exist
