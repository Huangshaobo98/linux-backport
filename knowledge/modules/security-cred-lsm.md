# Security / Cred / LSM Module Profile

## Use

Use when the backport touches `security/`, credential lifecycle, capability checks, LSM hooks, keyrings, ptrace permission checks, security blobs, or user-visible authorization behavior.

## High-Signal Invariants

- cred lifetime, replacement, and reference rules must stay paired across prepare, commit, abort, and teardown
- LSM hook ordering and hook coverage are semantic contracts, not only call sites
- authorization changes often combine internal lifetime risk with user-visible errno or policy drift
- security blob allocation, initialization, and free timing must match the target tree's lifecycle model

## Frequent Backport Traps

- same hook prototype exists in the target tree but ordering or calling conditions changed
- a security fix closes one authorization path while leaving alternate entry points on the old behavior
- cred or keyring lifetime assumptions differ between target tree and upstream
- validation proves the denied path changed but not that the allowed path still works
- urgency around a security issue encourages carrying broader cleanup or policy reshaping than necessary

## API Epoch Markers

- cred prepare and commit lifecycle changes
- LSM hook additions, splits, or reordering
- keyring and ptrace authorization contract changes
- security blob allocation and teardown changes

## Minimum Validation

- targeted authorization-path validation for both allow and deny cases
- explicit cred or blob lifetime reasoning when object ownership changed
- validation of alternate entry points when the fix affects permission checks
- at least one check for user-visible errno or audit or trace behavior when security outcomes changed
