# PB-BACKPORT-CONFLICT-MECHANICS

## Use

Use when a backport conflict needs real prerequisite and semantic analysis instead of blind conflict editing.

## Core Principle

The first job in conflict resolution is to understand the original patch and the history around the conflicting code. A "resolved" hunk is not a resolved backport unless the semantic delta still matches upstream intent.

Classify the failure before editing: name whether this is a localization, boundary, dependency-chain, or context-drift problem (see `PB-FAILURE-MODE-TAXONOMY.md`), and set the evidence bar by structural complexity (text drift vs structural adaptation vs semantic reconstruction). Editing without the class is how backports drift. For the mechanical symptom → justification → resolution taxonomy (including markerless DU/UD file-level handling, dep-already-in-target checks, and rename integrity), see `PB-CONFLICT-RESOLUTION-TAXONOMY.md`.

## Recommended Mechanics

- inspect file history between the current branch and the parent of the upstream patch:
  - `git log HEAD..<commit>^ -- <path>`
- narrow the history to the conflicted function when the file is noisy:
  - `git log -L:'\<function\>':<path> HEAD..<commit>^`
- narrow the history to the exact line range a hunk needs (range form of -L):
  - `git log -L <start>,<end>:<path> <merge-base>..<upstream-parent>`
- use `git log -G'<regex>' HEAD..<commit>^ -- <path>` to locate when a helper, field, or invariant changed
- use `git log -S'<token>' -- <path>` to find which commit introduced or removed a literal token
- use `git blame <commit>^ -- <path>` or `git blame -L:'\<function\>' <commit>^ -- <path>` to find likely prerequisite commits
- locate a renamed or moved file that the patch expects at an old path:
  - `git diff --diff-filter=R --name-status --follow <target-ref> <upstream-parent> -- <path>`
  - if the rename is not found, fall back to locating a symbol from the hunk's
    function header in the target tree, then to file-name similarity
- when a symbol exists only under a similar name, compare candidates with a
  fuzzy (edit-distance) match and verify the semantic mapping before adopting
  one; a similar name is a hypothesis, not a landing zone
- after an apply failure, compare the patch context against the target source
  line by line and feed the exact differing lines back into the next attempt
  instead of re-guessing the whole hunk
- prefer `merge.conflictStyle=diff3` or `zdiff3` when available so the common ancestor is visible
- after resolving the conflict, compare the upstream patch and the backported patch side by side:
  - `git diff -W <upstream commit>^-`
  - `git diff -W HEAD^-`

- prefer `git cherry-pick` over `git am` when upstream code has moved: git
  knows the precise history and tracks moved code, reducing silent
  mis-application; prefer `git am` when preserving the exact upstream
  message matters more (`--function-context` review applies to both)
  - if available, compare them with `colordiff` or an equivalent side-by-side diff tool

## What To Inspect

- whether the conflict points to a missing helper or prep patch
- whether labels, cleanup paths, or unwind targets changed meaningfully
- whether the target tree moved synchronization, ownership, or API boundaries
- whether your resolution preserved the same before/after behavior as upstream

## Location Mechanics

When a conflict is a location problem (failure class F1/F2 in
`PB-FAILURE-MODE-TAXONOMY.md`), use git-native location before hand-editing:

- trace the history of the exact line range the hunk needs:
  `git log -L <start>,<end>:<path> <merge-base>..<upstream-parent>`
- find where a symbol, helper, or invariant changed: `git log -G'<regex>' -- <path>`
  or `git log -S'<token>' -- <path>`
- locate a renamed or moved file: `git diff --diff-filter=R --name-status --follow <target> <upstream> -- <path>`
- if a symbol is missing but a similar one exists, compare candidate symbols
  with a fuzzy (edit-distance) match and verify the semantic mapping before
  adopting it - a similar name is a hypothesis, not a landing zone
- after a failed apply, compare the patch context against the target source
  line by line and feed the exact differing lines back into the re-attempt,
  instead of re-guessing the whole hunk

These mechanics re-locate the semantic landing zone; they do not by themselves
prove the fix still holds (INV-1).

## Evidence That Matters

- the commit(s) that introduced the conflicting context
- a concrete explanation of why a given prerequisite is required or skippable
- a patch-to-patch comparison showing the backport still carries the intended semantic delta

## Minimum Evidence Bar

- name the commit(s) that established the conflicting context
- state whether the conflict is mechanical (text drift) or semantic (behavior, API, ordering change)
- provide a side-by-side comparison showing the backport preserves the upstream semantic delta
- if a prerequisite is claimed skippable, state what is lost and why it is safe

## Common Misreads

- "the conflict area is small" does not mean the semantic risk is small
- "the code now compiles" does not prove the conflict was resolved correctly
- "the goto label is different" may mean unwind semantics changed, not merely spelling
- "the helper name exists" does not prove the helper still means the same thing

## Decision Rule

If the conflict cannot be explained by surrounding history and the original semantic delta cannot be restated clearly, stop calling the result a valid adaptation.

## Escalation Wording

Use language like:

- "The conflict resolution depends on guessed semantic equivalence rather than proven upstream alignment."
- "Repeated conflicts in this area suggest missing ordered prerequisites that must be identified first."
- "The side-by-side comparison shows drift beyond mechanical target-tree differences."

## Escalate When

- conflict resolution depends on guessed semantic equivalence
- repeated conflicts suggest missing ordered prerequisites
- side-by-side patch comparison shows more than target-tree mechanical differences
