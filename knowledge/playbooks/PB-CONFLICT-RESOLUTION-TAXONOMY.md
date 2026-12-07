# PB-CONFLICT-RESOLUTION-TAXONOMY

## Use

Use when a conflict hunk needs a deterministic disposition before any editing: classify the structural symptom, positively detect the root-cause justification, then apply the mapped mechanical resolution. Escalate only when detection fails.

## Core principle: detect, never guess

A resolution may be applied only when its root cause is **positively detected** and the result **self-verifies** (a rename must actually fire and leave no old token behind). There is no else-default: if no cause is proven, the justification is `unknown` and the hunk escalates to semantic review. A confident-but-wrong silent resolution is worse than escalating.

Symptoms describe only the structural shape of the failure (how the source commit's `-` lines match the target). Justifications are the detected cause. Resolutions are mechanical operations.

## Symptom → justification → resolution

| symptom (structural shape) | justification (detected cause) | resolution (mechanical op) |
|---|---|---|
| `context-mismatch` (source `-` lines present verbatim, context drifted; also the pure-addition case) | `missing-prereq` | `defer-to-dep` |
| `context-mismatch` | `list-entry-added` | `entry-merge-target-style` |
| `context-mismatch` | `context-drift` | `apply-source` |
| `changed-line-renamed` (`-` lines differ by one consistent token) | `missing-prereq` | `defer-to-dep` |
| `changed-line-renamed` | `naming-migration` | `entry-merge-source-style` |
| `changed-line-renamed` | `symbol-renamed` | `apply-source-rename` |
| `changed-line-mismatch` (`-` lines differ in a non-rename way) | `missing-prereq` | `defer-to-dep` |
| `changed-line-absent` (`-` lines not present in target at all) | `missing-prereq` | `defer-to-dep` |
| `changed-line-absent` | `code-absent` | `drop-source` |
| `undefined-symbol` (source `+` lines reference an identifier absent from target) | `missing-prereq` | `defer-to-dep` |
| *(any)* | `unknown` | escalate - no mechanical resolution |

Resolution operations:

- `drop-source` - reject the source change, keep the target block verbatim
- `apply-source` - replay the commit's own `-`/`+` edits onto the target block, ignoring context drift
- `apply-source-rename` - substitute the source's OLD→NEW token within the target block
- `entry-merge-target-style` - append source-unique list entries, keep target naming
- `entry-merge-source-style` - rewrite the entry list to source naming, converting target-only entries too
- `defer-to-dep` - not an edit: record the prerequisite commit and return need-rebase (F6 user selection)

## Undefined-symbol discipline

A missing symbol from a backported commit is a missing prerequisite, not something to paper over. Never add an `#ifdef` or any build-fix scaffold so the commit compiles - a commit may only carry its own change. Return need-rebase with the identified prerequisite commit(s) instead.

## Markerless DU/UD conflicts (file level)

A modify/delete conflict (git status `DU`/`UD`/`DD`) has no `<<<<<<<` markers and flows through the same taxonomy as a `target-file-absent` symptom. The rule: **a commit that modifies a file can never have created it** - the file's absence in the target means either a missing prerequisite or genuinely absent code.

Find the creator positively:

```bash
git log --diff-filter=A --format='%H' -1 <commit> -- <path>
```

The creator counts as a prerequisite only if it exists, is a real ancestor of (earlier than) the commit being applied, and is not already present in the target. Otherwise the file is legitimately absent and the change drops.

## dep-already-in-target trap

Distribution backports re-SHA commits, so hash lookup lies. Match a detected dependency against the target history **by subject**:

```bash
git -C <source> log -1 --format=%s <dep_sha>
git -C <target> log --format=%s HEAD | grep -qxF '<subject>'
```

If the dependency is already in the target it is not missing - deferring to it dead-ends in a loop (the framework skips an applied dep, then retries the conflict unresolved). The conflict must then be an in-place form/rename/merge resolution, not a prerequisite.

## Rename integrity

- A rename resolution must **replace, not append**: the old token may not survive anywhere in the resolved block.
- **False-rename trap:** an inverse rename mapping can collide with an unrelated target line, silently dropping the source entry (e.g. two similar device names). After a merge that yields "no net-new entries", verify every source line is literally present in the target; if one survived only via a false match, reject and escalate.

## Minimum record

Every hunk disposition names: symptom, detected justification with its positive evidence (dep commit sha or rename pattern), resolution applied or escalation reason. A resolution without a justification is a guess.

## Common misreads

- "the conflict applied cleanly after edits" does not prove the justification was the one detected
- "the dep commit's hash is not in the target" does not prove the dep is missing (re-SHA)
- "the symbol is missing, so guard it with #ifdef" is never a resolution
- "rename merged without leftovers" does not hold if the inverse mapping matched a different line

## Escalate When

- no justification is positively detected (symptom does not classify, or the probe is ambiguous)
- a rename resolution cannot self-verify, or a false-rename is suspected
- a detected dependency is already in the target by subject and the conflict still cannot resolve in place
- build failures require changes beyond the commit's own semantic delta
