# PB-BACKPORT-CONFLICT-PATTERNS

## Use

Use when an apply or cherry-pick conflict needs classification before editing.

## API and helper drift

Check the target declaration and its history. A renamed function, changed signature, wrapper, or moved helper is often adaptable; a new structure, field, ownership rule, or required callback contract may be a prerequisite.

```bash
git grep -n 'function_or_field' -- '*.c' '*.h'
git log -S'function_or_field' --all -- '*.c' '*.h'
```

## Context drift

If the common ancestor and target code preserve the same behavior, apply only the upstream semantic change and retain target-tree surrounding code. Use diff3 or zdiff3 conflict style and inspect the function, not only the hunk.

## Cleanup and ownership drift

For `guard`, `scoped_guard`, `__free`, or explicit lock changes, enumerate every return and goto path. A balanced count is not sufficient; each path must release the same resources in the same order. When the target tree lacks the guard primitives, follow the mechanical expansion recipe in `PB-HELPER-EPOCH-TABLE.md` (count return paths, add the unlock per path, single `goto out_unlock` exit beyond three paths).

## Structure and Kconfig drift

For missing fields or helpers, determine whether the item carries the fix's core behavior or only an optimization. For Kconfig, distinguish three cases: symbol absent, symbol present but disabled, and symbol enabled but not built by the selected target. Each case requires different chain or validation handling.

## Strategy order

1. preserve the target API and adapt the call site
2. place the same semantic change in the target function or landing zone
3. carry a prerequisite only when the missing behavior is essential
4. re-implement only with an explicit decision and a higher validation burden

## Minimum record

Every non-trivial conflict record should name the source patch, target path, conflict class, target-tree difference, chosen method, semantic result, and validation still owed. A textual resolution without that explanation is not complete.
