---
name: handoff-writer
description: Use when Linux backport work needs structured patch-level or stage-level handoff, status capture, escalation notes, or resumable audit history
---

# Handoff Writer

## Overview

This stage records enough context for another engineer or agent to continue without rediscovering the same lineage, chain, conflict, or validation reasoning.

The checkpoint/handoff split is defined in `../../docs/checkpoint-format.md`: machine-readable checkpoints are written after every state change; prose handoffs are reserved for phase completion, session interruption, escalation, and user-visible decisions. Every handoff must be preceded by a checkpoint.

## Tone Requirements

- prefer durable traceability over vague summary
- separate confirmed and unconfirmed items
- make the next step one concrete action

## Required Handoff Types

- machine-readable checkpoint for every state change and pause
- patch-level handoff for a single patch's decision when human review is needed
- stage-level handoff at phase completion
- user escalation note when a stop condition is hit

Every handoff must let another engineer continue without reopening the entire reasoning chain. INV-6 (provenance must be explicit) applies to every handoff that names source or attribution.

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/process_handoff.yaml`
- `../../knowledge/playbooks/PB-HANDOFF-WRITING.md`

### Templates

- `../../knowledge/templates/patch_handoff_template.md`
- `../../knowledge/templates/stage_handoff_template.md`
- `../../knowledge/templates/upgrade_to_user_template.md`
- `../../knowledge/templates/minimal_chain_template.md`
- `../../knowledge/templates/long_chain_tracking_template.md`

## Writing Rules

- separate confirmed facts from open questions
- separate completed actions from pending actions
- state whether a patch was clean-picked, adapted, or re-implemented
- state baseline branch and active replay branch for interrupted or multi-patch work
- state landed-patch mapping when resuming a series
- name local prerequisite repairs and local compatibility points explicitly
- state commit-message attribution style when source tier or local repair status matters
- state what has not been validated yet
- state the next action as one concrete step, not a vague suggestion

## Template Selection

- use `patch_handoff_template.md` when the note is about one patch, one conflict decision, or one merge-method result
- use `stage_handoff_template.md` when summarizing the state of a phase, a multi-patch effort, or interrupted work across more than one patch
- use `upgrade_to_user_template.md` when a stop condition, scope change, contract change, or security/stable handling issue requires user confirmation
- use `minimal_chain_template.md` when the handoff artifact is primarily a chain-analysis result rather than execution status
- use `long_chain_tracking_template.md` for periodic chain notes after the user chose upstream minimum complete chain pursuit

If more than one template seems plausible, choose the one that best matches the next consumer's immediate decision.

## Operating Sequence

1. Choose the right template.
2. Fill it with concrete identifiers and status.
3. Remove ambiguity about source, branch baseline, chain role, risk, and validation.
4. End with the single next step.

## Output

Choose the template that matches the current need and make sure the result distinguishes:

- confirmed versus unconfirmed
- completed versus pending
- accepted risk versus unvalidated boundary
- local adaptation versus upstream-faithful transplant

Preferred output headings:

- Current Objective
- Current Phase
- Confirmed Information
- Unconfirmed Information
- Current Risks And Open Issues
- Recommended Next Step
