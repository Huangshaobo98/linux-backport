# PB-BACKPORT-COMPILE-BASELINE

## Use

Use before the first build of a backport and after each landed semantic unit when the target tree has pre-existing build failures or the patch is hidden behind Kconfig.

## Required sequence

1. Preserve the target tree's current configuration and record the compiler/toolchain.
2. Run a whole-tree baseline build and save normalized unique `error:` and warning diagnostics.
3. After each unit, build the smallest valid in-tree scope; use `make <dir>/` or `<path>.o`, never `make M=<dir>` for an in-tree directory.
4. After the final unit, run a clean whole-tree build and compare diagnostics with the baseline.
5. If the patch is configuration-gated, record the relevant `CONFIG_` value and build an enabled shape when that shape is part of the target product.

## Evidence bar

- baseline command, configuration, architecture, compiler, and job count
- baseline error and warning files
- per-unit scope and return code
- normalized new-error and new-warning diff
- final clean-build result
- configuration shapes that were checked and those not checked

A non-zero baseline build is not itself a backport failure. A new error relative to the baseline is a failure. A zero-error build with the relevant configuration disabled is not evidence that the changed code compiled.

## Commands

```bash
bk baseline-diff init
bk baseline-diff check drivers/net/ethernet/foo/
bk baseline-diff check
```

`--arch` defaults to `arm64` (this platform is arm64-first); pass `--arch <arch>` for another target. The baseline lives at `<tree>/.backport/baseline/baseline.json` by default (`--base-dir` overrides); it records the tree path and `.config` hash, and `check` flags a baseline recorded in another tree/worktree or under a different configuration.

For a Kconfig-gated path, inspect the target configuration before interpreting a pass:

```bash
grep -E '^CONFIG_<NAME>[= ]' .config
```

## Boot smoke: compile success is not boot success

A clean build proves the code compiles, not that the machine boots with it. When the delivery is expected to boot, run a boot smoke on the target machine and record:

1. the running release actually matches the new kernel: `uname -r` equals the expected release string of the build - otherwise everything below describes the old kernel;
2. boot completes and the root filesystem was mounted by the new kernel;
3. `dmesg --level=err,warn` after boot, compared against the same capture taken before the backport (or before install) - the judgment is "no new errors or warnings", not "dmesg is empty"; pre-existing noise is a baseline, not a pass for new noise.

Treat any new oops, Call Trace, or repeated driver probe failure as a failed boot smoke regardless of userspace behavior. This sequence belongs to the target machine, not the build host; record it as validation evidence with the actual outputs, and a matrix-file check may record the commands when the runner executes on the booted target.

## Compile canary for config-gated code

A passing build with the relevant `CONFIG_` enabled does not prove the changed files were actually part of that build (stale objects, wrong scope, a config that looks enabled but selects nothing). Prove participation with a deliberate canary, then revert it:

1. confirm the target shape is configured (`grep -E '^CONFIG_<NAME>[= ]' .config`);
2. temporarily inject a guaranteed syntax error into one of the changed files (for example `#error backport canary` inside the gated region);
3. rebuild the same scope - it **must fail**; a passing build proves the gated code is not in the compilation set at all;
4. remove the canary, rebuild, and record both results (canary failure and clean rebuild) in the evidence.

Skip the canary only when the object file's participation is already proven, for example by the baseline-diff diagnostics naming the changed file.

## Common misreads

- Treating every old-tree compiler error as introduced by the backport.
- Treating a successful `make M=<in-tree-directory>` as proof that the directory was built.
- Treating one defconfig as coverage for module, built-in, and disabled shapes.
- Treating a clean incremental build as proof that header dependencies are correct.
- Treating a pre-existing error whose line number shifted as a new error - compare the diagnostic text, not the position.

## Decision rule

The baseline diff is mechanical evidence only. It separates pre-existing diagnostics from new ones; it does not establish semantic correctness or runtime behavior.
