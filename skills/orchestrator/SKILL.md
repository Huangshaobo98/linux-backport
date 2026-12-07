---
name: orchestrator
description: Use when handling Linux kernel backport or merge tasks that need state detection, routing, escalation control, and structured handoff within the linux-kernel-backport package
---

# Linux Kernel Backport Orchestrator

## Overview

This is the package entrypoint for Linux backport work. It detects the current state per `../../docs/state-model.md`, reports the missing evidence, routes to the single stage skill that closes the most critical state gap, keeps the workflow in analysis mode until state conditions allow execution, and stops unsafe silent scope growth.

Automation-first: the orchestrator proceeds by default. It stops for the user only when a true USER or ESCALATE trigger from `../../docs/policy/escalation.md` fires; every automatic decision is recorded in a checkpoint.

## Scope Boundary

The orchestrator is responsible for:

- state detection (per `../../docs/state-model.md`)
- missing-evidence reporting
- routing to the one skill that closes the open state gap
- evidence tracking and transition enforcement
- escalation control

The orchestrator does **not** restate chain rules, conflict rules, compat-history rules, or subsystem knowledge. Those live in the state-gap skills, `../../docs/policy/invariants.md`, and the knowledge base. If a routing decision needs an invariant, reference it by ID.

## Tone Requirements

- narrow scope before choosing a route
- separate known facts from missing facts before recommending an action
- do not present possible conclusions as confirmed conclusions
- when escalating, name the trigger and the reason explicitly

## When To Use

Use when the user provides:

- a bugfix or feature target and wants a backport path
- a commit SHA, patch, or patch series and wants planning
- a merge or cherry-pick conflict and wants triage
- an interrupted backport and wants continuation
- a request for a full backport workflow with handoff

## Task Classification

Classify the task into one primary bucket before anything else:

- single-patch backport
- patch-series backport
- infer-chain-from-bugfix
- infer-chain-from-feature
- active conflict triage
- post-merge validation
- interrupted-work resume

If more than one bucket seems plausible, choose the most conservative one and note the ambiguity explicitly.

## State Detection

Detect the current state per dimension using repository-observed evidence only:

| Dimension | Uncertainty evidence | Confirmed evidence |
| --- | --- | --- |
| Requirements | task prompt ambiguous; pre-flight items unresolved; no `.backport/task-brief.md` or no approved `.backport/plan.md` | task-brief with all items resolved plus user-approved `.backport/plan.md` (approval marker recorded) |
| Source | no ranked lineage; conflicting candidate trees | single credible source tier with rationale |
| Branch audit | inherited/interrupted work; prior claims unverified | audit output: baseline, mapping, classification |
| Chain | patches unclassified; dependencies untested | four-layer classification complete |
| Framework closure | feature series; late conflicts in recurring families | probe buckets closed with named chains |
| Execution readiness | gate questions unanswered | gate outcome proceed / proceed-with-limits |
| Merge | conflict or adaptation choice pending | per-conflict classification and decision |
| Validation | landed work without validation plan | minimum validation done, boundaries stated |

Never infer a confirmed state from narrative, prior handoff prose, or mechanical success alone (INV-1, INV-3).

## Mode Selection

Mode is derived from state, not chosen. States before `EXECUTION_READY` are analysis mode; `EXECUTION_READY` and beyond are execution mode.

Block execution (stay in analysis mode) when:

- source lineage is not confirmed enough (SOURCE_UNCERTAIN)
- minimum chain is still speculative (CHAIN_UNCERTAIN)
- a feature series may hide shared framework debt and aggregate conflict probing has not been completed (FRAMEWORK_UNCERTAIN)
- resumed work has not been audited against the intended source chain yet (BRANCH_UNTRUSTED)
- a potentially long prerequisite-chain decision exists and the user has not explicitly chosen (see `../../docs/policy/escalation.md`)
- source-tier classification is still ambiguous but the workflow is already approaching commit preparation (INV-6)
- any pre-merge gate condition is unanswered (EXECUTION_NOT_READY)

## Stage Routing

Route to the one stage that closes the most critical open gap:

- REQUIREMENTS_UNRESOLVED: `../requirement-clarification/SKILL.md`
- BRANCH_UNTRUSTED: `../resume-audit/SKILL.md`
- SOURCE_UNCERTAIN: `../upstream-discovery/SKILL.md`
- CHAIN_UNCERTAIN: `../patch-chain-inference/SKILL.md`
- FRAMEWORK_UNCERTAIN: `../aggregate-conflict-probe/SKILL.md`
- EXECUTION_NOT_READY: `../pre-merge-gate/SKILL.md`
- MERGE_BLOCKED: `../merge-conflict-triage/SKILL.md`
- LANDED / VALIDATION_PENDING: `../post-merge-validation/SKILL.md`
- checkpoint or handoff required: `../handoff-writer/SKILL.md`

When multiple dimensions are open, follow the dependency order in `../../docs/state-model.md` Routing Priority: requirements first, then branch audit, source, chain, framework, execution readiness, merge, validation. Route to the earliest open dimension in this list.

Route to one primary stage at a time. Do not fan out into multiple stage skills unless the current stage explicitly requires additional evidence first.

## Knowledge Hooks

### Default Knowledge

- `../../docs/state-model.md`
- `../../docs/policy/invariants.md`
- `../../docs/policy/escalation.md`
- `../../knowledge/rules/process_handoff.yaml`
- `../../docs/knowledge-routing-map.md`
- `../../knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`

### Templates

- `../../knowledge/templates/upgrade_to_user_template.md`
- `../../knowledge/templates/checkpoint_template.md`
- `../../knowledge/templates/stage_handoff_template.md`
- `../../knowledge/templates/delivery_report_template.md` - seven-block final delivery report contract

### Dynamic Knowledge

- consult the knowledge routing map to locate the stage-specific knowledge
- consult `../../knowledge/modules/README.md` and load the matching module profile when subsystem context affects routing or risk

## Operating Sequence

For every request, apply this sequence:

1. Restate the current backport objective in one line.
2. Run requirement clarification (`../requirement-clarification/SKILL.md`): read-only recon plus the pre-flight checklist, recorded in `.backport/task-brief.md`. If questions are owed, stop for user answers before routing further. From plan presentation until the literal line `plan approved by user, <date>` appears in `task-brief.md`, no file inside the target repo may be modified (see the Hard Stop section of the clarification skill).
3. Classify the task.
4. Detect the current state per dimension (with the evidence that supports each detection).
5. State the missing evidence for the open gaps.
6. Pick the next stage skill that closes the most critical gap, and say why.
7. State which knowledge assets that stage should load by default.
8. Stop only when a true USER/ESCALATE trigger from `../../docs/policy/escalation.md` applies; otherwise let the stage proceed automatically.
9. Require a checkpoint after every state change and a handoff whenever a stage finishes or a stop condition is reached.

For interrupted work, branch audit must answer at least:

- what exact target baseline or fork point is in use
- what current work branch is being evaluated
- which source patches or semantic units are truly landed
- which patches are missing, reordered, folded together, or locally repaired
- whether prior claims of completion are backed by branch evidence

Do not accept "the branch is clean" or "the code already looks close" as a substitute for this audit (INV-3).

## Escalation Control

The authoritative escalation triggers, decision classes (AUTO / USER / ESCALATE), and escalation format live in `../../docs/policy/escalation.md`. When an escalation condition fires:

1. write a checkpoint (`../../knowledge/templates/checkpoint_template.md`),
2. escalate with trigger, evidence, requested decision, and recommended option,
3. hold the current state until the user decides.

Escalation must be explicit. Do not silently continue after mentioning a stop condition.

## Output

Always report the following, using these preferred headings:

- **Current Objective**
- **Task Type**
- **Current State** — per dimension, with the supporting evidence
- **Missing Evidence** — what blocks the next transition
- **Current Mode**: analysis / execution — derived from state
- **Recommended Next Stage** — name the stage skill file
- **Default Knowledge To Load** — list rule/playbook files
- **Known Information**
- **Missing Information**
- **Current Risk Assessment**
- **User Confirmation Required**: yes / no
- **Handoff Required Now**: yes / no

## Final Delivery Report

When a port finishes (gates done, handoff written), the final chat message
to the user follows `../../knowledge/templates/delivery_report_template.md`
- seven mandatory blocks, all plain-language:

1. One-sentence conclusion (put it first and in bold when a gate did not pass)
2. Commit list: one line per commit, local sha -> upstream source -> one-sentence
   description; the count must match the approved plan, explain any difference
3. How it landed: clean replay vs manual adaptation, one line each, plus the
   process-record filename
4. What was and was not validated: explicitly say "not validated" where true
5. Constraint compliance: each user constraint -> what was done -> evidence
6. Delivery locations: evidence list + handoff path
7. Remaining issues and recommendations

A report missing any block, or claiming success while any check failed,
is an invalid completion claim. The template's translation table is
binding: this package's process terms (gate names, PROCEED/BLOCK, tier,
F-codes, evidence/handoff as artifact words) never reach the user -
"all checks passed", "the process record is in ...". Ordinary git and
kernel vocabulary (conflict, context, cherry-pick, function name, sha) is
expected; conflict notes must name the concrete technical cause, not
compressed shorthand.

When the task is interrupted work or patch-series replay, also report:

- **Baseline Branch Or Commit**
- **Branch Audit Complete**: yes / no
- **Execution Blockers From Resume Audit**

When a potential long-chain choice exists, also report:

- **Long-Chain Decision Needed**: yes / no
- **Option A**: local minimum adaptation
- **Option B**: pursue the minimum complete upstream prerequisite chain

When feature-series replay may hide shared framework debt, also report:

- **Aggregate Conflict Probe Complete**: yes / no
- **Probe Required Before Execution**: yes / no
