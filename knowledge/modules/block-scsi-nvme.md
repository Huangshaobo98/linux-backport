# Block / SCSI / NVMe Module Profile

## Use

Use when the backport touches `block/`, `drivers/scsi/`, `drivers/nvme/`, request queueing, bio lifecycle, blk-mq tags, timeout or reset paths, or storage teardown and recovery logic.

## High-Signal Invariants

- request, bio, and tag ownership must stay explicit across dispatch, completion, timeout, and teardown
- blk-mq ordering and freeze or quiesce semantics are often prerequisites rather than local cleanup
- timeout, reset, and error-recovery paths must stay symmetric with the happy path
- queue limits, feature flags, and admin versus I/O queue assumptions are external contracts as well as internal state

## Frequent Backport Traps

- a small timeout fix assumes earlier queue-state or tag-handling prep
- request completion or requeue semantics changed even though helper names stayed similar
- teardown or freeze ordering differs between the target tree and upstream blk-mq model
- driver-local reset flow no longer matches generic storage-core assumptions
- validation covers normal I/O but misses reset, abort, suspend, or namespace removal paths

## API Epoch Markers

- blk-mq lifecycle and tag-management changes
- bio iteration and completion helper evolution
- timeout-handler and reset-recovery sequencing changes
- NVMe queueing, namespace, and admin-path contract changes

## Minimum Validation

- targeted I/O path validation for the affected read, write, flush, or completion path
- timeout or reset coverage when the patch touches recovery logic
- teardown or hot-remove coverage when queue lifecycle changed
- at least one validation path that exercises the storage stack outside the clean steady state
