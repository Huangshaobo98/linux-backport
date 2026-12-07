# PB-TOOLCHAIN-COMPAT

## Use

Use when a backport may depend on compiler builtins, attributes, macro semantics, inline behavior, or code-generation details that vary across old toolchains.

## Inspect

- compiler-version assumptions embedded in macros or helpers
- builtin and attribute support level
- warnings or codegen differences that may change behavior
- whether supported build environments include older gcc, clang, or binutils

## Evidence That Matters

- explicit statement of supported toolchain baseline
- proof that required builtins or attributes exist with equivalent behavior
- proof that one modern build is not the only validation evidence

## Minimum Evidence Bar

- name the toolchain assumption
- name the oldest supported toolchain that matters
- state whether compatibility is proven, unknown, or intentionally unsupported

## Common Misreads

- "compiled on my current gcc" is not toolchain coverage
- a warning-free modern build does not prove old-codegen safety
- same builtin name does not guarantee same backend behavior

## Decision Rule

If correctness depends on compiler or assembler behavior, treat toolchain age as a correctness dimension, not only a build dimension.

## Escalation Wording

Use language like:

- "Current evidence only shows that modern toolchains compile it, not that behavior is consistent across the supported toolchain range."
- "The risk here is not only build failure; an older toolchain may also generate meaningfully different code."

## Escalate When

- supported toolchain range is materially older than current validation
- correctness appears to rely on toolchain-specific behavior
