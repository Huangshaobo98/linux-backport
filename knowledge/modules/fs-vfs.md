# FS/VFS Module Profile

## Use

Use when the backport touches `fs/`, inode or dentry lifecycle, superblock state, writeback, journaling, freeze/thaw, rename or unlink paths, or mount lifecycle.

## High-Signal Invariants

- inode and dentry lifetime rules must stay paired across lookup, unlink, teardown, and unmount
- writeback, journal, and freeze sequencing often carry semantic ordering prerequisites
- mount, unmount, and error-path cleanup symmetry matters as much as the happy path
- user-visible errno and fsync or sync semantics are contract issues, not local cleanup

## Frequent Backport Traps

- same VFS helper name but different locking or refcount expectations
- a local filesystem-specific workaround collides with the upstream generic fix
- teardown or remount paths are left on the old ordering while the main path changes
- journal or writeback prep patches are skipped because the final fix looks self-contained

## API Epoch Markers

- inode and dentry helper contract changes
- freeze or thaw lifecycle adjustments
- writeback and folio-related filesystem transitions
- idmapped mount and mount API evolution

## Minimum Validation

- targeted operation coverage for the affected syscall or filesystem action
- error-path coverage for partial initialization or rollback
- unmount, remount, or freeze/thaw coverage when lifecycle changed
- validation on the specific filesystem type if the generic VFS change interacts with filesystem-private behavior
