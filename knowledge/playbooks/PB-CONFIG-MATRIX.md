# PB-CONFIG-MATRIX

## Use

Use when the backport depends on Kconfig, Makefile, module, built-in, or symbol-visibility differences.

## Inspect

- minimal config combinations for the fix
- built-in versus module paths
- optional helpers hidden behind config guards
- symbol export and link visibility

## Evidence That Matters

- at least one successful build path per meaningful config shape
- identification of unsupported config combinations

## Minimum Evidence Bar

- list the relevant config shapes
- state which ones were checked and which were not
- state whether module and built-in paths both matter

## Common Misreads

- local defconfig success is not matrix coverage
- module build success does not prove built-in path
- hidden symbol dependency can invalidate an otherwise clean build

## Decision Rule

Validation on one local `.config` is evidence for that shape only. Do not generalize it to the full product matrix.

## Escalation Wording

Use language like:

- "Current validation covers only one config shape and is not enough to close matrix risk."
- "If the target product has module versus built-in differences, current validation is still insufficient."

## Escalate When

- only the developer’s local config is considered
- the fix silently depends on configs absent in the target product
