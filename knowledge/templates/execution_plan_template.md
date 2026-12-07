# Execution Plan: <series name / one-line objective>

<!-- Fill every field from recon + clarification results before presenting.
     The user approves THIS document, so it must be complete enough that
     approving it means approving the whole port. -->

## Plain-Language Summary (all six blocks required)

1. **What this does**: <one sentence describing the port>

2. **Where the patches come from, and which ones**: <source tree/branch/range>;
   list every commit:
   1. <subject> - what it fixes (one sentence)
   2. ... (one line per commit; never just a count)

3. **What is excluded, and why**: <each exclusion with its reason; write
   "none" if nothing is excluded>

4. **How it will land**: <expected commit count + how commit messages credit
   the source + authorship policy + Change-Id yes/no>

5. **How non-verbatim patches will be handled** (one paragraph per patch):
   <subject>: applying as-is would mismatch at <where> because <the tree
   differs / is missing something>. I will <specific action: place in which
   function / keep which existing tree spelling>. The behavior will be
   <same as upstream / differ where>.
   (Write "all patches apply as-is" if none.)

6. **What counts as done, and what will not be touched**: <acceptance actions
   and effects, including what is not validated>; <constraint restatement,
   or "no special constraints">

<!-- Summary rules: complete sentences that describe effects; never use
     shorthand such as adaptation point, re-anchoring, context drift,
     equivalent expression, or semantic unit; function/register/sha names
     belong in the detail sections below, with internal terms glossed. -->

## Source

- **tree / branch**: <source repository path> @ <branch or range>
- **commits**: <N> total
  - <sha-short> <subject>
  - ... (full list; attach a file when long)
- **layer classification**: prerequisite x<n>, core x<n>, features x<n>,
  fixes x<n>, selftests x<n>
- **deliberately excluded**: <list + one-line reason each, or "none">

## Target

- **repo / branch**: <path> @ <branch name>
- **gate baseline (`--base`)** (the commit used to bound "this change" at
  acceptance time): <sha>
- **expected landed commits**: <N> = series <n> + prerequisites <n> - skipped <n>

## Porting Form

- **provenance marker style**:
  cherry-picked = "(cherry picked from commit ...)" line |
  upstream-bracket = "[ Upstream commit <sha> ]" block |
  vendor-cherry = distribution-style marker | none = local fix, no marker
  <- pick one
- **source label** (cherry-picked style): upstream | openEuler-22.03.lts | ...
- **authorship**: upstream authors preserved; vendor sign-off
  <Name <email>>; Backported-by line: yes/no
- **Change-Id**: yes/no
- **adaptation latitude**: mechanical re-anchoring only (code location
  changed, semantics unchanged) | semantic changes, listed below
  - <what changes vs upstream semantics and why>
- **divergence-debt disclosure**: attached / not applicable

## Validation & Acceptance

- **what "done" means**: completeness check + compile | plus targeted tests |
  plus real boot | plus selftests
  <- the acceptance level for this task
- **checkpatch per-patch gate**: on / off

## Delivery

- **tier**: L = linear lightweight flow, one-command delivery | C = full
  staged flow with per-stage gates
  (signals: <n> conflicts / <n> prerequisites to build / <n> subsystems crossed)
- **evidence**: `<repo>/.backport/` - **handoff path**: <outside-repo path>

---

**Awaiting user confirmation: proceed as planned, or name the fields to
change. No tree modification before approval.**
