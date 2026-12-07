# PB-BACKPORT-PITFALLS-AND-HEURISTICS

## Purpose

This playbook is the package-wide reminder that backport work is not about moving text. It is about proving the fix still holds under older kernel semantics, older APIs, older config shapes, and older platform assumptions.

## Core Principle

Backport is not "move the patch over." Backport is "prove that the fix still holds under older-kernel semantics, older APIs, older concurrency models, older config shapes, and older platform constraints without introducing new problems."

The most dangerous backports are often the ones that:

- compile successfully
- boot successfully
- pass a basic smoke test
- but quietly drift in semantics and later fail under stress, error paths, teardown, special config shapes, or specific platforms

## High-Risk Illusions

Treat these as danger signs rather than comfort:

- patch is small, so risk must be small
- compile passed, so the fix is probably valid
- merge conflict is resolved, so backport must be complete
- upstream did it this way, so old kernels can copy it directly
- only one file changed, so blast radius must be small
- short non-reproduction means root cause is gone
- no issue found means there is no issue

## Root Questions To Re-Ask

Before and after a backport step, keep re-asking:

1. Is this patch fixing root cause, a propagation point, or only the final symptom?
2. Does the same problem really exist in the target kernel, or does it only look similar?
3. Is the missing dependency textual, semantic, or both?
4. Which behavior assumptions does this patch rely on already being true?
5. Does patch ordering itself carry semantics?
6. Does this public or generic code change spill into other architectures or platforms?
7. Is the current conflict textual or semantic?
8. Am I still doing a clean or adapted backport, or am I already re-implementing?
9. Does current validation prove root-cause closure, or only temporary non-reproduction?
10. If this patch is wrong, which error path, config shape, platform edge, or long-run phase is most likely to expose it?

## Typical Pitfall Families

### Source And Lineage

- untrusted lineage anchor
- mistaking downstream rewrite for original fix
- ignoring series context around one commit
- missing heavy downstream patching and local quirks

### Chain And Semantics

- checking only code dependencies and not semantic dependencies
- ignoring behavior preconditions already established in newer kernels
- skipping order-sensitive prep patches
- carrying a whole series to save thinking
- carrying only the final patch to save time
- mixing cleanup and style changes into a bugfix backport
- missing equivalent-but-different bug shape in the old tree
- mistaking a "cleanup" or "improvement" commit for disposable churn when it
  actually fixes a leak, race, use-after-free, or uninitialized-data bug
  (see `PB-SECURITY-CVE-BACKPORT.md` for the pattern list)
- treating a rename or moved file as a dead end: use `git diff --diff-filter=R`
  and symbol lookup to find the semantic landing zone before deciding the
  patch no longer applies

### Concurrency, Ordering, Lifetime

- underestimating lock or unlock changes
- assuming same-named RCU APIs imply same lifetime model
- treating atomic or refcount as complete synchronization
- dismissing barriers or READ_ONCE or WRITE_ONCE changes as cosmetic
- ignoring wait or wake condition changes
- checking happy path and missing async teardown or unload paths
- failing to map full object lifecycle
- modifying one side of paired paths without the other side
- forgetting rollback or unwind behavior

### Public Surface And Shared Code

- underestimating shared headers and generic helper changes
- assuming same API name means same semantics
- ignoring error code contract shifts
- ignoring sysfs, procfs, debugfs, tracepoint, UAPI, or exported-symbol impact
- reviewing protocol changes as if they were local file changes

### Cross-Arch And Platform

- treating x86 or arm64 local truth as universal truth
- ignoring 32-bit or 64-bit width differences
- assuming little-endian
- relying on strong-order architectures to hide weak-order bugs
- assuming DMA or coherency model is universal
- assuming unaligned accesses are harmless
- ignoring BSP, maintainer-tree, or vendor-specific behavior

### Config, Build, Toolchain

- validating only one config shape
- checking only module or only built-in mode
- forgetting stub or fallback implementation paths
- assuming modern toolchain behavior exists on older targets

### Feature Backport

- treating feature work like a narrow bugfix
- refusing subset or degraded modes
- enabling risky features by default without a kill switch
- building compat layers that quietly carry new semantics
- pulling an unrelated feature side-chain just because a newer helper now also toggles its bits; first prove whether that side feature is required for the target backport objective
- treating `git am --3way` fake-ancestor failure as proof that a patch is not applicable
- treating file absence or path drift as proof that the underlying semantic hook does not exist
- keeping a trial branch's exploratory compat history as the final merge history after the minimum acceptable end-state is already known
- treating a large feature series like ordinary development and allowing temporary "make it fit now, clean it up later" history to remain in the final replay
- assuming that because one patch can be hand-adapted today, the missing framework behind later patches can be ignored until it breaks again

### Workaround Interaction

- stacking formal fixes on top of existing workarounds without inspection
- missing partially backported local fixes already in the target tree
- mistaking "missing numbered patch/commit" for "missing semantic prerequisite" in a tree that already carries partial local backport or later-series absorption

### Runtime And Performance

- looking only at averages, not tail behavior
- trusting short tests and missing mode shift
- dismissing timeout, retry, or backoff changes as simple tuning
- assuming order-only changes are low risk
- assuming debug or trace changes are behavior-free

### Validation And Review

- compile passed does not mean semantics match
- conflict solved does not mean backport solved
- short non-reproduction does not mean root cause gone
- happy path coverage is the weakest possible evidence
- manual conflict resolution always increases validation burden
- high-risk patches need observability and rollback planning
- bisect friendliness matters; unrelated cleanup pollutes future diagnosis
- static equivalence is not executable validity: on structurally adapted
  backports (rename, move, split, folded logic), add a check that actually
  runs the changed behavior rather than relying on side-by-side diff match
- a missing test or PoC harness is an uncovered boundary to state, not a pass
  to record silently

### Execution Discipline

- prefer upstream patch application or cherry-pick over manual re-editing whenever the target tree can reasonably absorb the upstream semantic unit
- do not accumulate a large uncommitted worktree while "preparing" multiple upstream steps; once one upstream semantic unit is adapted enough to stand on its own, land it as its own commit
- do not mix multiple upstream commits into one local delta unless the merge method decision was explicit and the dependency impact was recorded first
- treat prolonged dirty-tree execution as a risk signal: it weakens auditability, makes rollback coarse, and invites accidental local-only behavior
- if `git apply --cached --3way` stops being a clean extraction tool and starts producing index conflicts in heavily entangled files, stop batch application there; switch to exact staged-hunk extraction or rebuild the next linear chain in a clean reconstruction branch
- if a helper seems missing, first ask whether the helper should come from an upstream prerequisite patch before inventing a local substitute
- when replaying a newer helper into an older API epoch, strip unrelated feature hooks that are not part of the approved objective before deciding to import a larger prerequisite chain
- a local bridge or hand-written compatibility shim is the exception path, not the default path; if used, it must be temporary, narrowly scoped, and justified against the upstream chain
- once a trial branch has proven the smallest acceptable compat scope, replay that final shape on a clean branch in the intended commit order instead of preserving the exploratory compat-then-cleanup history
- before replaying a "missing" series slice on top of a long-lived backport branch, first audit whether later work has already absorbed the slice's semantics; if yes, treat the slice as evidence checklist rather than execution queue
- for interrupted feature-series work, do not resume from the previous agent's confidence statement; resume from branch audit, landed-patch mapping, and explicit unresolved-patch classification
- if the target tree needs local prerequisite repair because of target-side debt, land that repair as an honest local prerequisite commit instead of smuggling it into an upstream-attributed patch
- if a backport commit message cannot honestly claim a single source patch, that is usually a sign the semantic unit or prerequisite split still needs work

## Commit-Chain Preference

Prefer this order of execution:

1. `git am` or `cherry-pick` the upstream patch directly
2. if textual application fails, adapt that same upstream semantic unit and commit it immediately with preserved lineage
3. only if the target tree is truly on an older API epoch, do the minimum necessary adaptation inside that one semantic unit

Do not use "I will clean it up and commit later" as the default mode for backport work. That pattern is acceptable only for brief conflict staging and should end as soon as the current upstream semantic unit is stable.

## Review Discipline

Do not review old branches through mainline instinct alone. Review against target-tree reality.

When `git am` fails because it cannot build a fake ancestor, treat that as a workflow signal, not a chain decision. It means the automatic merge mechanism lost its context, not that the patch is safe to skip.

When an upstream patch touches a file that does not exist in the target tree, do not jump from "missing file" to "missing need". First locate the semantic landing zone in the target tree:

1. search for the affected symbols, register encodings, helper names, or state bits
2. determine whether the logic moved, split, or folded into another file
3. only then decide whether the patch is already equivalent, needs adaptation, or truly lacks a dependency

Do not promise absolute safety. Instead state:

- what was covered
- what was not covered
- which risks were reduced
- which risks remain open

## One-Line Summary

The most dangerous backport is not the one that obviously does not fit. It is the one that appears to fit, builds, and runs, while semantics have already drifted underneath it.
