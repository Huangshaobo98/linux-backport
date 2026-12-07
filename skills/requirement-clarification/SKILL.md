---
name: requirement-clarification
description: Use at task entry for Linux kernel backport work - run read-only reconnaissance, resolve the pre-flight information checklist (source, target, scope, adaptation latitude, acceptance, constraints), ask the user whatever remains unclear, and record the resolved specification before any tree modification
---

# Requirement Clarification

## Why This Exists

This stage resolves the `REQUIREMENTS_UNRESOLVED → REQUIREMENTS_CLARIFIED` state gap (`docs/state-model.md`). Its evidence artifact is `.backport/task-brief.md`, not a checkpoint state value.

Requirement ambiguity does not produce hesitation in strong agents; it
produces confident wrong work. A task phrase like "backport the follow-up
upstream fixes" can be read as several materially different change-sets, and an agent will
pick one without telling anyone. This stage converts ambiguity into
questions *before* the tree is touched.

## Core Rule

**You may ask whenever anything is unclear. You MUST ask before modifying
the tree when any pre-flight item cannot be resolved by prompt + recon +
documented default.**

Read-only reconnaissance is allowed and encouraged first - questions are
only as good as the recon behind them. Nothing in this stage may modify
the delivery tree or create branches.

## Pre-Flight Checklist

Resolve each item from the prompt, then recon, then the documented
default. Only what survives all three becomes a question.

| # | Item | Resolve via | Default | MUST ask when |
|---|------|-------------|---------|---------------|
| F1 | **Source** - port FROM which tree / branch / ref range | prompt; recon | mainline kernel (torvalds, or stable series matching the target era); any named source works too - distro/community/vendor trees all valid | series identity ambiguous: several disjoint candidate commit-sets match the words; source tree unnamed AND multiple candidates exist on the machine |
| F2 | **Target & baseline** - port INTO which local tree, which branch, what gate baseline (`--base`) | prompt; recon of workspace | workspace `./target` at its current HEAD | several target trees exist, or baseline is layered by prior work |
| F3 | **Scope boundary** - which parts in/out: subsystems, follow-up fixes, selftests | prompt; recon | minimal set satisfying the stated intent | two or more materially different interpretations both fit the words |
| F4 | **Adaptation latitude** - how far local adaptation may go | prompt | semantic equivalence governs: mechanical re-anchoring is free; anything beyond it triggers `PB-LONG-CHAIN-DECISION` with the mandatory divergence-debt disclosure; structural rewrites need approval | expected divergence is large or structural (API epoch gaps, missing frameworks) |
| F5 | **Acceptance criteria** - what "done" means beyond gates | prompt | package floor: phase gates PROCEED + compile of touched code if a toolchain exists; boot/selftest validation is opt-in extra | user hints a higher bar, or no toolchain exists so even the floor cannot be met (say so early) |
| F6 | **Candidate confirmation** - for discovery-shaped asks ("backport the fixes", "sync the updates") | recon | n/a - never default past this one | ALWAYS: find the candidates first, present the list with shas/subjects and your recommended subset; annotate inter-candidate dependencies (which fixes need which cleanup/rename patches for clean replay) and state exclusion consequences inside every scope option; let the user select before applying anything |
| F7 | **Constraints** - off-limits files/commits/features | prompt; recon diff | none beyond package purity rules | found material would touch anything declared off-limits |

Discovery-shaped tasks (F6) are the classic trap: "find the fixes, then
apply them" silently becomes "decide what counts as a fix". Finding and
presenting candidates is work you may do autonomously; choosing between
them is the user's.

## Speak Plainly

Everything the user sees - questions, options, plans, confirmations -
must be understandable on its own. Internal bookkeeping (F-numbers,
checklist tables, state names) stays in `.backport/` files; it never
appears in user-facing text.

- **Open with context**: every question opens with one sentence of
  background ("this series was backported from <version> earlier, and
  upstream has since shipped several follow-up fixes") so the question
  makes sense without reading anything else.
- **Calibrate to the reader**: the reader knows git and basic porting.
  Normal git and kernel vocabulary (conflict, context, cherry-pick,
  compile, Fixes tag, function name, sha) is welcome and usually the
  clearest way to say something precise. What must never appear is THIS
  package's process vocabulary: F1-F7, tier, MES, gate/checkpoint state
  names, marker-style labels, or "evidence" as an artifact word. Those
  stay inside `.backport/` files.
- **Expand shorthand into cause -> action -> result**: "adaptation point:
  context drift re-anchoring; keep the equivalent expression" tells the
  reader nothing. Say instead: "apply of 030e8a40fff6 fails as-is because
  the rename patch it depends on (POE_RXW -> RWX) is not in this tree; I
  will keep the tree's existing POE_RXW spelling, which is behaviorally
  equivalent." Name the concrete technical reason (different function
  signature, missing rename dependency, absent framework); it is required,
  not optional.
- **Localize labels when the user writes Chinese**: translate "Source",
  "Target", "porting form", and "acceptance criteria" into the user's
  language rather than leaving English labels in a Chinese answer.
- **Describe effects, not mechanism**: describe options by what will
  happen, not by package vocabulary. Bad: "phase gate PROCEED + compile
  touched files". Good: "after the change I will run the completeness
  check and compile; I will not boot the kernel or run runtime tests."
  Never surface F1-F7, tier, or MES; translate "marker style" into "how
  the commit message credits the source". Normal git and kernel words are
  fine.
- **State the consequence of each option**: each option states its
  consequence and why it is (or is not) recommended - e.g. "include all:
  widest coverage, but one item touches another subsystem and needs an
  extra check of that code's shape in the target tree"; "minimal set:
  only items explicitly marked as stable-branch fixes, lowest risk".
  Consequence statements stay generic to the current task - never paste
  another task's details into examples.
- **A category label must carry its contents and consequence**: never
  present an abstract category ("cleanup/testing") as an option - users
  cannot know what hides behind the word. Name what is inside with real
  examples, and state what excluding it costs: "cleanup/refactor patches
  (renames, helper moves, e.g. <sha-short> <subject>). Note: fix #N needs
  <sha-short> to apply as-is; without it that fix needs manual adaptation."
  Dependency consequences belong in the scope question, not discovered
  later at plan stage.
- **Annotate dependencies in the candidate table**: every optional or
  cleanup entry lists which other candidates need it as a prerequisite
  for clean replay ("<sha-short> - required by fix #N").
- **Ask in the user's language**, and give any unavoidable kernel term a
  short gloss the first time it appears.
- **Self-check**: if a sentence needs knowledge of this skill package to
  be understood, rewrite it before sending.

## Asking

Present, in one message:

- your understanding of the task in one or two plain sentences
- for discovery-shaped asks: the candidate table (sha, subject, why it
  qualifies, recommended include/exclude with consequences)
- numbered questions covering exactly the unresolved items, each with
  your recommended answer written per the Speak Plainly rules
- explicitly: "I will not modify the working tree before your answer"

Record everything in `<repo>/.backport/task-brief.md`: understanding,
candidates presented, questions asked, user answers verbatim, final
resolved specification. This file is part of the evidence chain and
belongs in every subsequent handoff.

If every item resolves without questions: still write `task-brief.md`
with the per-item resolution marked "no questions needed", then proceed.

## Phase B - Plan Confirmation (after the pre-flight checklist is resolved)

Once every pre-flight item resolves and candidates are selected, present
the Execution Plan for final approval BEFORE touching the tree. Fill
`knowledge/templates/execution_plan_template.md` and save it as
`.backport/plan.md`. It must lay out, as concrete fields:

- **Source**: tree/branch/range; full commit list; layer classification;
  deliberate exclusions with reasons
- **Target**: repo/branch; gate baseline; expected landed commit count
- **Porting form**: marker style + source label; authorship policy;
  Change-Id yes/no; adaptation latitude (mechanical-only vs declared
  semantic adaptations, with debt disclosure attached)
- **Validation & acceptance**: level per F5; checkpatch gate on/off
- **Delivery**: tier declaration with mechanical signals; evidence and
  handoff paths

Then ask exactly: "Can this plan be executed? Which fields need changes?" and wait.

Present the plan to the user in two layers, both plain-language:

1. **Plain-language summary** first - a COMPLETE transcription of the plan,
   never a digest of highlights. It must contain all six blocks below, in
   order; if any block is missing from the message, you are not allowed to
   ask for approval yet:

   ① **What this does** - one plain sentence.
   ② **Where the patches come from, and which ones** - source tree/range,
      then EVERY commit as one line: index + subject + what it fixes (one
      sentence). Not a count, the list.
   ③ **What is excluded, and why** - each exclusion with its reason;
      "none" if none.
   ④ **How it will land** - commit count, how each commit message credits
      the source, authorship/sign-off policy, Change-Id yes/no.
   ⑤ **How non-verbatim patches will be handled** - for EACH such patch,
      use this sentence shape: "<subject>: applying as-is would mismatch
      at <where> because <this tree differs / is missing something>. I
      will <specific action: place in which function / keep which
      existing tree spelling>. The behavior will be <same as upstream /
      differ where>." One paragraph per patch - do not group three
      patches into one vague bullet.
   ⑥ **What counts as done, and what will not be touched** - what
      validation will actually run and what it will NOT cover, then the
      constraint restatement.

   Banned shorthand in the entire summary: adaptation point, re-anchoring,
   alignment, context drift, equivalent expression, semantic unit, semantic
   mapping. If a sentence needs these words, expand it into the ⑤ sentence
   shape instead.

2. **Field details** second - attach or reference the full `.backport/plan.md`
   content for review; internal terms keep their parenthetical glosses.

- Approval → record it in `.backport/task-brief.md` ("plan approved by
  user, <date>") and proceed to execution stages.
- Field changes → update the plan, re-present changed fields only,
  confirm again.

Both artifacts (`task-brief.md`, `plan.md`) are part of the evidence
chain and belong in the final handoff.

## Hard Stop - No Tree Modification Before Written Approval

Between presenting `.backport/plan.md` and receiving explicit user
approval stands an absolute barrier. It does not bend for confidence,
smallness, obviousness, or time pressure:

- FORBIDDEN: edit / write / patch tools on any file inside the target
  repo; `git am` / `git apply` / `cherry-pick` / `checkout` / `reset` /
  `restore`; `sed -i`; redirecting into tracked files; creating branches;
  amending or reordering commits.
- FORBIDDEN rationalizations: "just preparing it first", "the first one is
  obviously fine", "the user will surely agree", "I can change it and
  revert later" - each of these is a protocol violation even if fully
  reverted afterwards.
- PERMITTED writes during this window: `.backport/**` (evidence) and
  `/tmp`.

The unlock is a written ritual, not a feeling. Immediately after the user
approves, your FIRST action is to append the literal line
`plan approved by user, <date>` to `.backport/task-brief.md`. Only after
that line exists may any other file change. If you notice the tree is
dirty without that line: STOP. Run `git status`, show the modified paths,
and treat those changes as the user's property. Do not revert, checkout,
restore, clean, or stash anything, and do not discard a single path on
your own judgment. Disclose the protocol violation in the same message,
then ask the user which changes (if any) belong to this run. Only after
the user explicitly names the paths may you undo exactly those paths;
everything else stays untouched.

This barrier is enforced again mechanically by `apply-runner.py`
(refuses without `plan.md`); direct-edit paths have no tool gate, which
makes THIS paragraph the only thing standing there. Treat violating it
as invalidating the entire run.

## Anti-Patterns


- Do not ask lazy questions ("what should I do?") - recon first, then ask what
  recon could not resolve.
- Do not treat an unanswered question as permission to pick a default for
  an unresolved item; defaults apply only where the table documents them,
  and silence after a candidate list means "not selected yet", not "all".
  If a question comes back unanswered (empty answer, dismissed dialog,
  "(no answer)"), re-ask it once with plainer wording; if it is still
  unanswered, stop and say you are blocked - F6-class scope selections
  are never defaulted, not even to the recommended option.
- Do not skip this stage because the task "looks simple" - simplicity is
  exactly what misleads.
- Do not align the target tree toward upstream shape as a side effect of
  "fixes" - refactors from later API epochs are not fixes.
