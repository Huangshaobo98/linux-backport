# PB-BACKPORT-SEMANTIC-REVIEW

## Use

Use after a non-trivial adaptation, especially when an API, cleanup form, callback, return path, lock, structure field, or Kconfig condition differs between source and target trees.

## Review checklist

Compare the original source patch with the target-tree result and record each applicable item:

- return values and user-visible error codes are unchanged unless the change is intentional
- every `goto` and cleanup label preserves the same resources and ordering
- changed API arguments retain their meaning and order
- every referenced structure field exists and carries the required invariant
- condition direction and negation are unchanged
- boundary operators and size calculations are unchanged
- allocation flags match the execution context
- no duplicate function or structure definition was introduced
- every newly added return path is safe with respect to locks and resource ownership
- configuration-gated code is actually compiled in at least one relevant target shape

## Evidence bar

- source commit and target commit or diff
- affected functions and paths
- one concrete explanation for every adaptation
- the relevant target-tree declaration or history lookup
- validation commands and their actual result
- unresolved items are marked LOW or FAIL, not silently treated as passed

## Lock review

A lock-count comparison is only a prompt for review. Equal counts do not prove safety: an early return inserted into an already locked function can still leak a lock. Review each new `return` and `goto` in the affected control-flow paths.

## API availability

Do not infer support from the version number alone. Search the target tree first, then compare the declaration and behavior:

```bash
git grep -n 'guard\|scoped_guard\|__free\|sysfs_emit\|dev_err_probe' -- include/linux '*.c' '*.h'
```

A matching name is not proof of a matching contract. If the framework behavior differs, treat it as a semantic chain issue. For an epoch lookup table of common helpers (v6.10-v7.2 window, with introduction commits) and the guard-expansion recipe, see `PB-HELPER-EPOCH-TABLE.md`.

## Outcome levels

- HIGH: applicable checks passed and the semantic delta is explained
- MEDIUM: non-fatal warnings are explained and semantic checks pass
- LOW: adaptation is large or automated coverage is insufficient; perform line-by-line review before continuing
- FAIL: behavior is unproven, compilation fails, or a required cleanup path is wrong

Only HIGH and MEDIUM should advance automatically. LOW requires another review; FAIL stops the series.
