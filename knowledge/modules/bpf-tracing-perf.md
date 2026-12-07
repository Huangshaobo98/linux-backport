# BPF / Tracing / Perf Module Profile

## Use

Use when the backport touches `kernel/bpf/`, tracing infrastructure, perf events, verifier logic, map or helper contracts, tracepoints, or userspace-observable tracing ABI.

## High-Signal Invariants

- verifier, helper, and map contracts are semantic and user-visible even when signatures still match
- tracepoint field layout and perf event semantics are public contracts, not local debug churn
- BPF helper availability and feature gating vary materially across kernel eras
- tracing and perf changes can affect hot-path timing or recursion behavior

## Frequent Backport Traps

- helper names exist in the target tree but verifier constraints or side conditions differ
- a tracepoint addition or field reorder is treated as debug-only rather than ABI-sensitive
- perf or tracing code compiles but user-space tooling or BPF loaders interpret it differently
- backporting only the final helper user misses earlier verifier or map-invariant prep
- observability changes are validated only for attach success, not for output contract or runtime cost

## API Epoch Markers

- verifier constraint and helper-contract changes
- map type, map flag, and helper availability evolution
- tracepoint field layout and perf event ABI changes
- BPF loader, attach, and link-model transitions

## Minimum Validation

- targeted loader or userspace-tool validation for the affected helper, map, tracepoint, or perf path
- explicit contract check for tracepoint, perf, or BPF-visible outputs
- runtime-cost reasoning when tracing or perf code runs on hot paths
- at least one validation step that exercises the relevant userspace consumer rather than only kernel buildability
