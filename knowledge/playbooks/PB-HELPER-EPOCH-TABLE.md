# PB-HELPER-EPOCH-TABLE

## Use

Use when a patch carries a helper, macro, or syntax from a newer kernel epoch (the v6.10-v7.2 window and its neighbors) and the target tree is older. Read the epoch from this table, then verify against the target tree.

## Ground rules

- **A version number is a prior, never an answer.** Distributions routinely backport helpers to older baselines, so "target is older than vX" proves nothing. Always close with a target-tree check:

  ```bash
  git grep -n '<helper>' -- include/ '*.c' '*.h'
  ```

- **The cost of being wrong is asymmetric.** Saying "unsupported" when the helper exists costs one extra lookup. Saying "supported" when the contract differs costs a silent misbackport: a missed unlock is a deadlock the compiler will never flag. When unsure, run the extra check.
- **Never copy a newer `include/linux/cleanup.h` wholesale into an older tree.** v7.0 rewrote it for Clang context analysis (3931d4b98039, v7.0); the macro expansion is incompatible with older epochs. Adapt call sites instead.
- **Entries confirmed only in an -rc tag stay out of the main tables** (see the rc-only list below); do not cite them as available.
- Items in the "confirmed unchanged" list need only one grep to confirm presence; they gained no new variants or semantics inside the window.

## Baseline: available at v6.9 and earlier

| item | since | evidence | backport note |
|---|---|---|---|
| `guard()` / `scoped_guard()` / `__free` / `DEFINE_FREE` | v6.5 | 54da6a092431 (cleanup.h introduced) | the manual `goto out` style is the only pre-v6.5 equivalent |
| `CLASS(fd, f)` (`DEFINE_CLASS(fd)` in file.h) | v6.5 | 54da6a092431 (same commit) | `fd_file()`/`fd_empty()` accessors came later - see C4 below |
| `no_free_ptr()` / `return_ptr()` | v6.5 | 54da6a092431 | `retain_ptr` variants below are the new wrappers |
| `dev_err_probe()` | v5.9 | a787e5400a1c | see the dev_err_probe trap below |
| `sysfs_emit()` / `sysfs_emit_at()` | v5.10 | 2efc459d06f1 | replaces `snprintf`+`PAGE_SIZE` returns |
| `kfree_sensitive()` | v5.9 | 453431a54934 (renamed from `kzfree()`) | on pre-v5.9 trees the same function is `kzfree()` |
| `str_on_off()` and base `str_*` variants | v5.18 | ea4692c75e1c | inverted/extra variants are newer - see group 4 |
| `string_choices.h` split | v6.5 | fca76071bab2 | moving code between trees may only need an include fix |
| two-argument `strscpy(dst, src)` | v6.9 | e6584c3964f2 | pre-v6.9 needs the explicit size argument |
| `DEFINE_FLEX()` | v6.7 | 26dd68d293fd | on-stack flex array; `__DEFINE_FLEX` is v7.0-era (see group 4) |
| `for_each_child_of_node_scoped()` | v6.9 | 34af4554fb0c | pre-v6.9: plain `for_each_child_of_node` + `of_node_put()` unwind |
| `kmemdup_array()` | v6.9 | 7092e9b3bed1 | **v6.10 swapped the arguments** - see the trap below |

## Epoch v6.10 to v7.2

Groups are ordered by backport hit rate; within a group, highest-frequency items come first. Every entry names its introducing commit; the tag was confirmed as the first non-rc release containing it.

### 1. sysfs/device attribute const wave (extreme)

| change | since (evidence) | adaptation |
|---|---|---|
| `bin_attribute` read/write attr argument `const`; `attribute_group::bin_attrs` `const` | v6.16 (97d06802d10a, 9bec944506fa) | strip `const` when moving back |
| transitional `read_new`/`write_new`/`bin_attrs_new` removed | v6.18 (1d6249c1ce82, 44d454fcffa8) | code from v6.16-v6.17 using `_new` fails on **both** ends: rewrite to the const form or the old non-const form depending on target |
| `__SYSFS_FUNCTION_ALTERNATIVE()`, transparent-const `ATTRIBUTE_GROUPS()`, const `is_visible`, macro simplification | v6.19 (02ac5335a551, 964c93b1eef3, f85d90dd8d0e, 7dd9fdb4939b, 71464949b1f5) | expand macros by hand on older trees |
| `device_add_groups()` const group array, class groups constant | v7.1 (fe2511adb1fc, ece5283706af, 10f874dc92b3) | drop `const` |
| low-level device attribute macros reworked; `DEVICE_ATTR_*` gains `show_const`/`store_const`; `DEVICE_ATTR_PREALLOC` removed | v7.2 (56e733f78c22, 13443fbf6241, 434506b86a6c, cdd4c98d5a0e) | reverse-ported callbacks keep the non-const `struct device_attribute *` |
| new helpers: `DEVICE_ATTR_{RO,RW,WO}_NAMED()` | v7.1 (1b891f4c8528) | `DEVICE_ATTR()` + `_named` expansion inline |
| new helper: `device_show_string()` | v6.10 (3cc50d07be10) | inline a plain show wrapper |

### 2. cleanup.h / guard evolution (high)

| item | since (evidence) | adaptation |
|---|---|---|
| `cond_guard()` / `scoped_cond_guard(name, _fail, ...)` | v6.13 (36c2cf88808d) | second argument is the lock-failure branch; expand to trylock + manual unwind |
| `if_not_guard()` | exists only in the v6.13-rc window (36c2cf88808d introduced, b4d83c8323b0 removed) | never present in any release: absent from v6.9-v6.12, removed before v6.13 final. A patch using it was written against a v6.13-rc intermediate baseline - an anomalous source tree; rewrite as `scoped_cond_guard` or manual trylock |
| `ACQUIRE(name, var)(args)` / `ACQUIRE_ERR(name, &var)` | v6.17 (857d18f23ab1) | preferred conditional-lock form on new trees; expand to trylock + error check |
| `scoped_class(name, var, args...)` / `CLASS_INIT()` | v6.17 (5c21c5f22d07); early bug fixed v6.19 (4e97bae1b412) | for-loop wrapper; expand to explicit loop + cleanup |
| `retain_ptr(p)` | v6.15 (08549ff3e53b) | `no_free_ptr(p)` or manual NULL-ing on older trees |
| `retain_and_null_ptr(p)` | v6.16 (092d00ead733) | like `no_free_ptr` but the variable is left NULL; keep subsequent uses straight |
| `no_free_ptr()` widened to `__iomem` pointers | v6.14 (366fef794bd2) | type relaxation only; expect sparse complaints on older trees |
| guard constructors `__nonnull`, unconditional guard drops NULL check | v7.2 (22302af28d3f, a13ab9dd6eb2) | a `guard(NULL)` is a silent unchecked call on v7.2+; keep explicit checks when moving back |
| `mutex_trylock_nested()`, `mutex_lock_killable_nest_lock()` | v6.16 (c5b6ababd21a, fb49f07ba1d9) | hand-write with lockdep annotations |
| `guard(mutex_kill)`, conditional `guard(device)` variants | v7.1 (50214dc43820, bb729bf1d6fd) | expand to `mutex_lock_killable` / trylock loops |
| implementation-only rewrites: `__auto_type` renamed `auto` (b3b8767c2901, v6.19); scoped_guard label-based rewrite (fcc22ac5baf0, v6.13) | - | no action; see Uncertain below for the bare `auto` note |

### 3. Existing APIs with reversed signatures or semantics (high)

| change | since (evidence) | adaptation |
|---|---|---|
| `pm_runtime_put()` returns void; `__free(pm_runtime_put)` DEFINE_FREE removed | v7.0 (3afd8df02433); removal v6.18 (d5e58ce1fb0f) | `if (pm_runtime_put(dev))` fails only on v7.0+; `__free(pm_runtime_put)` from <=v6.17 fails on v6.18+ - convert to a scoped PM guard (see group 4) |
| `gpiod_set_value()` and friends: void setters return int | v6.15 (8ce258f62f90) | `if (gpiod_set_value(...))` breaks on <=v6.14 ("void value not ignored"); drop the check or ignore the return |
| `struct fd` single-word rework; `fd_file()` / `fd_empty()` required | v6.12 (1da91ea87aef, 88a2f6468d01, de12c3391bce) | `f.file` / `!f.file` breaks on v6.12+; newer patches break on older trees - restore member access |
| fd family additions: `CLASS(fd_raw)` v6.10 (a0fde7ed05ff), `take_fd()` v6.11 (c6269149cbf7), `__free(fput)` v6.12 (257b1c2c78c2), `CLASS(fd_pos)` v6.13 (d7a9616ce034), `FD_PREPARE`/`FD_ADD` v6.19 (011703a9acd7) | - | expand to `fdget`/`fdput` pairs |
| `device_find_child()`: `device_match_t`, match callback second arg `const void *`; `device_find_child_by_name()` / `device_find_any_child()` | v6.12 (b45ed06f4673); v6.14 (f1e8bf56320a, 767b74e0d1fc, 51796f5e2960) | strip `const` from the callback; inline `_by_name` as find + strcmp |
| OF const wave; `of_property_read_bool()` WARNs on non-boolean properties | v6.13 (ec8c2329da1a, 9c63fea9acd0); WARN v6.14 (c141ecc3cecd) | const mostly only causes discards-const warnings; the WARN is behavioral - older trees stay silent by design |
| `dev->` field accessors: `dev_dma_coherent()`, `dev_can_match()`, `dev_of_node_reused()`, ... (8-commit series) | v7.2 (3e2c1e213ac2 ... 9ad67f494ba6) | restore direct field access on older trees |
| related device-core: `driver_override` generalized into `struct device` | v7.0 (cb3d1049f4ea; platform side 2b38efc05bf7) | keep per-bus override on older trees |

### 4. New popular helpers (high, within group by frequency)

| item | since (evidence) | older-tree equivalent |
|---|---|---|
| `devm_mutex_init(dev, lock)`; `__must_check` from v6.17 (daec29dcc873) | v6.10 (4cd47222e435) | plain `mutex_init()` (no devm reclaim) |
| `kmalloc_obj()` / `kzalloc_obj()` / `kmalloc_objs()` / `kmalloc_flex()` / `kzalloc_flex()`; `__flex_counter()` | v7.0 (2932ba8d9c99, e4c8b46b924e; 81cee9166a90) | `kzalloc(sizeof(*p) + struct_size(...))` hand assembly |
| new `str_*` variants (`str_true_false`, `str_up_down`, inverted macros, `str_input_output`, `str_assert_deassert`) | v6.12 (6ff4cd1160af, a98ae7f045b2, f5c1ca3a15fd, c2708ba91c3c); v6.18 (53ec9169db13, c8a935a31bc7) | ternaries, or existing base variant with `!v` |
| `BIT_U8..U64` / `GENMASK_U8..U64` | v6.16 (5b572e8a9f3d, 19408200c094) | cast `GENMASK`/`BIT`; `BIT_U64` -> `BIT_ULL` |
| PM runtime auto-cleanup guards `guard(pm_runtime_active[_auto])`, `guard(pm_runtime_noresume)`; `PM_RUNTIME_ACQUIRE*()` | v6.18 (9a0abc39450a, 384b52ce3211); v6.19 (ef8057b07c72) | `pm_runtime_resume_and_get(dev)` + goto put unwind |
| `kvrealloc(p, size, gfp)`; `kvrealloc_node_align()` | v6.12 (590b9d576cae); v6.18 (2cd8231796b5) | `kvfree` + `kvmalloc` re-allocation |
| OF/property scoped iterators and readers: `device_for_each_child_node_scoped()` v6.10 (365130fd47af); `for_each_child_of_node_with_prefix()` v6.13 (1fcc67e3a354); `of_get_available_child_by_name()` v6.15 (8d3bbe4355ad); `fwnode_for_each_child_node_scoped()` v6.18 (448097bbd383); `for_each_compatible_node_scoped()` v7.0 (620097c6c070); `of_machine_read_*`/`of_machine_get_match()` v7.1 (59621105ffca, c86d3b7b847c, 82b6c1b542ea) | - | scoped iterators -> plain loops with `of_node_put()`; `of_machine_*` needs a semantic rewrite |
| `of_property_read_u16_index()` / `_u8_index()` / `_s32_index()` | v6.15 (fd9582998b9a); v6.19 (18223eececd6); v7.2 (37dba38ac8d0) | `of_property_read_u32_index()` + range check |
| regulator: `devm_regulator_get_enable_read_voltage()` v6.10 (b250c20b6429); `(devm_)of_regulator_get[_optional]()` v6.13/v6.15 (5441b6975adc, 36ec3f437227, 0dffacbbf8d0) | - | hand-write get/enable/read steps with devm cleanup |
| PCI devres: `pcim_iomap_range()` v6.11 (ad78e05d6545); `pcim_request_region()` public, `pcim_iomap_regions()` deprecated v6.12 (7ff7509fa523, d140f80f6035); `pci_resource_is_io/mem()`, `pci_suspend_retains_context()` v7.2 (77c5f3def459, ada02d0894fd); `PCI_IRQ_LEGACY` removed v6.10 (0e1fdd222f0a) | - | single-BAR `pcim_iomap_region` -> pci_request_region + pci_iomap; drop `PCI_IRQ_LEGACY` uses |
| GPIO: `gpiod_is_equal()` v6.16 (265daffe788a); `gpiod_is_shared()`, `gpiod_hwgpio()` v6.19 (eb374f764a70, d19f6451c6fe); `devm_fwnode_gpiod_get_optional()` v7.0 (364713741ca1); `fwnode_gpiod_get()`, `gpiod_is_single_ended()` v7.2 (8a46bd2638f1, b5fafa01bdaa) | - | small independent functions; inline by semantics |
| `memtostr()` / `memtostr_pad()` | v6.10 (0efc5990bca5) | `memcpy` into fixed array + explicit NUL |
| `mem_is_zero(buf, len)` | v6.12 (3942bb49728a) | `memchr_inv(buf, 0, len) == NULL` |
| `parse_int_array(buf, count, &array)` | v6.16 (83b9ae77f066) | `argv_split` + kstrtol loop in store handlers |
| `__DEFINE_FLEX()`, `STACK_FLEX_ARRAY_SIZE()`; `range_overflows()` / `range_end_overflows()`; `struct_offset()` | v6.16 (5c78e793f787, 190faecf64c5); v6.18 (5f3cec21f6d5); v6.19 (f6ed9c5d3190) | manual offsetof / range checks |
| `strends()` | v6.19 (197b3f3c70d6) | `!strncmp(s + strlen(s) - n, suffix, n)` with a length guard |
| `list_last_entry_or_null()` | v6.18 (cb86408b1fc2) | `list_empty() ? NULL : list_last_entry(...)` |
| `kvfree_atomic()` (+ its DEFINE_FREE) | v7.1 (dad0d91cc2c3) | `is_vmalloc_addr() ? vfree_atomic() : kfree()` |
| devres additions: `devm_remove_action_nowarn()` v6.14 (f1725160fd28); `devm_kmemdup_array()` v6.15 (a103b833ac38); `devm_is_action_added()` v6.16 (e383bb8f9584); `devm_kmemdup_const()` v6.18 (d364d2ad0787) | - | `devm_kmemdup(src, array_size(n, size), gfp)` and hand-written actions |
| refcount acquire/release variants | v6.15 (7f8ceea0c580) | rare outside VFS/mm; hand-write barriers |

**kmemdup_array argument-swap trap:** v6.9 signature is `(src, element_size, count, gfp)`; v6.10 swapped it to `(src, count, element_size, gfp)` and added `__realloc_size(2,3)` (0ee14725471c, v6.10). Same name, different argument order: a patch written against one side still compiles on the other and silently corrupts the copy. Check the target prototype, not just the symbol.

**dev_err_probe trap:** when replacing `dev_err_probe()` (or rewriting a patch that uses it), preserve both behaviors it bundles: the `-EPROBE_DEFER` message suppression and the deferred-reason record. A plain `dev_err()` substitution spams the log on every probe deferral.

### 5. Header migrations and renames (medium)

| migration | since (evidence) | effect |
|---|---|---|
| devres API split to `<linux/device/devres.h>`, then `devm_*_action*()` moved in | v6.15 (a21cad931276); v6.16 (f5e5631df596); v6.19 (0a75f3d90e7a) | drop the include when moving back; older `device.h` already declares everything |
| `<linux/mod_devicetable.h>` split into `<linux/device-id/*.h>` (~55 files) | v7.2 (ad428f5811bd, ecca1d63c1ea) | rewrite `device-id/*` includes back to `mod_devicetable.h`; old include still works forward |
| `kernel.h` no longer transitively includes `<linux/hex.h>` | v7.0 (24c776355f40; hex.h split 890a3ee3ce41, v6.4) | explicit-include patches fail on <=v6.3 trees; transitive users fail on v7.0+ |
| `PTR_IF()`/`u64_to_user_ptr()` to util_macros.h; READ/WRITE to types.h; `VERIFY_OCTAL_PERMISSIONS()` to sysfs.h; tracing out of kernel.h | pre-v6.16 (029c896c4105, 4ef5211ee681); pre-v7.0 (90ddd39b881d, bec261fec6d4) | transitive-visibility only; fix explicit includes |
| gpio shared symbols split to `<linux/gpio/defs.h>` | v7.1 (fa4a3a95139e) | affects drivers including both consumer.h and defs-era headers |

## Confirmed unchanged inside the window

One grep on the target is enough for these; no variant or semantic change between v6.10 and v7.2. The verification was a `-S` pickaxe scoped to the declaring files (for example `-- include/linux/string.h`, `-- lib/string_helpers.c`, `-- fs/sysfs/ include/linux/sysfs.h include/linux/kernfs.h`, `-- drivers/base/core.c`); a whole-tree pickaxe also hits driver-side call sites and is not the evidence:

- `strscpy` family (two-argument form itself is the v6.9 baseline)
- `dev_err_probe`
- `sysfs_emit`

`kfree_sensitive` is a partial case, not an unchanged one: the function itself did not change, but 1e562deacecc (v6.13) added `DEFINE_FREE(kfree_sensitive, ...)` in slab.h as a byproduct of the rsassa-pkcs1 rework, so a v6.13+ patch's `__free(kfree_sensitive)` fails to compile on v6.10-v6.12 targets - expand it to an explicit `kfree_sensitive` call.

## Present only in v7.3-rc, no release tag yet

Do not treat these as available; listed so an unfamiliar patch can be recognized:

`kfree_rcu_nolock()` (3bc999d944b3), `LIST_HEAD_GUARDED` (a76090336296), `pci_irq_type()` (f146c7bc85a5), `<linux/blk_plug.h>` split (758b86f7bc8a), counted irq disable + `<linux/interrupt_rc.h>` (e901c1510e24, guard rename 1b0866874833).

## Uncertain - verify before relying

- `PROPERTY_ENTRY_REF()` firmware-node reference support: introduction tags confirmed - d7cdbbc93c56 (v6.19), fe221742e388 (v7.2); the behavioral difference between the two was not investigated
- bare `auto` inside v6.19+ cleanup.h macro expansion against very old compilers (not tested)
- `scoped_cond_guard` behavior deltas between the early v6.13 implementation and v6.19+

## guard() expansion recipe

When moving guard/scoped_guard code to a tree without them, expand mechanically:

1. Count the function body's return paths (the exits that would trigger the cleanup):

   ```bash
   awk '/^<fn_name>\(/,/^}/' <file>.c | grep -c 'return'
   ```

2. Add the unlock (or put/free) to every return path inside the guarded scope.
3. More than 3 paths: convert to a single `goto out_unlock` exit and unlock once there. This is the preferred form even with fewer paths when the unwind is non-trivial.
4. Re-run the semantic-review lock checklist (`PB-BACKPORT-SEMANTIC-REVIEW.md`): a balanced unlock count is necessary, not sufficient.

## Evidence bar

- the helper list the patch assumes, each with this table's epoch and the target-tree grep result
- for any name-compatible match: the target prototype (argument order matters - see kmemdup_array)
- for guard expansions: the return-path count and the chosen exit shape
- rc-only or Uncertain items are called out explicitly, never silently used

## Decision rule

The table narrows what to check; the target tree decides. If a helper's presence, signature, or behavior cannot be confirmed on the target, treat it as a prerequisite question (INV-6 candidates), not an adaptation detail.
