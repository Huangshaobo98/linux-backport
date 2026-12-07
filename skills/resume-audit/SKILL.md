---
name: resume-audit
description: Use when Linux backport work is inherited, interrupted, partly landed, or suspect and the current branch state must be audited before further execution
---

# Resume Audit

## Overview

This stage resolves the `BRANCH_UNTRUSTED → BRANCH_AUDITED` state gap (`docs/state-model.md`). It audits the current repository state before any resumed or inherited backport work is trusted. It prevents prior conversation claims, half-applied series, or misleading commit messages from being mistaken for proven progress.

If you are inheriting a started session (model switch, crash, new session), check `<repo>/.backport/RESUME.md` first — gate tools leave a re-anchor card there listing the evidence present and the commands to continue with.

This stage is the enforcement point of INV-3 (repository state beats narrative): progress claims must map to branch, diff, commit, or tool-output evidence.

## Tone Requirements

- trust repository state over prior narrative
- separate repository-confirmed work from conversation-claimed work
- call out uncertainty before recommending continuation

## Audit Questions

Before any continuation, answer these explicitly:

- what is the intended patch set or target behavior
- what branch is the real execution baseline
- what changes are actually present in the working branch
- which intended patches are confirmed landed, partially represented, folded, reordered, missing, or wrongly skipped
- whether the current branch is a safe continuation base or only a reference artifact

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/process_handoff.yaml`
- `../../knowledge/rules/chain_dependency.yaml`
- `../../knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`

### Dynamic Knowledge

- `../../knowledge/rules/source_lineage.yaml`
- `../../knowledge/rules/feature_strategy.yaml`
- `../../knowledge/rules/contract_semantics.yaml`
- `../../knowledge/rules/public_surface.yaml`
- `../../knowledge/rules/config_build.yaml`

### Templates

- `../../knowledge/templates/resume_audit_template.md`
- `../../knowledge/templates/stage_handoff_template.md`

### Tools

- `../../tools/state-ledger.py` — derived per-unit ledger: rebuilds each attempted patch's attempts, outcomes, bound conflict records, unpaired failures, and marker-based landed status from `.backport/` evidence + git history. Run it first to get the mechanical picture (`bk state-ledger --repo .`), then verify semantically: it is a derived view over evidence, not a verdict — evidence files missing identity fields (pre-2.0.17 runs) land in `unidentified_evidence`, and `unpaired_failed_attempts` still owe their conflict records before editing anything.
- `../../tools/backport-branch-audit.py` — draft the mechanical part of the audit (baseline diff + patch-id equivalence). Run it before step 2, then confirm the draft semantically; patch-id equivalence is text-level and adapted backports change patch-id.
- `../../tools/backport-absorbed.py` — fast-screen whether an upstream fix is already in the target tree, using marker hits, patch-id equivalence, and file-overlap signals, and tier the result (marker_equivalent / marker_modified / patchid_equivalent / overlap_candidate / missing). It is a candidate generator, not a verdict: different porters produce different commits, a transplant can carry no marker, and a marked commit can have modified content. Use the tier to pick what to confirm, then confirm with real evidence — diff the ported content against the upstream patch and verify the same root cause is closed (INV-3). Absence of a signal is not proof of absence.

Treat the absorbed-patch draft as evidence to verify, never proof (INV-3): a
marker can be present without equivalence, and an adapted backport can lose
its marker. In particular, never conclude "already selected" from a
`[Upstream commit ...]` marker or a pipeline sign-off alone — those are added
during candidate preparation and say nothing about acceptance.

Load the matching module profile from `../../knowledge/modules/README.md` when touched paths, symbols, or contracts concentrate inside one subsystem family.

## Operating Sequence

1. Identify the authoritative baseline branch and intended patch set or target behavior.
2. Compare the current branch state against that baseline.
3. Map landed commits or diffs to intended patches or behaviors.
4. Separate repository-confirmed progress from conversation-only claims.
5. Mark each intended patch or behavior as confirmed, partial, folded, reordered, missing, wrongly skipped, or unproven.
6. Decide whether the current branch is safe to continue, only useful as reference, or should be abandoned in favor of a fresh branch.
7. State the audit state transition: `BRANCH_AUDITED` with a safe-to-continue classification, or `BRANCH_UNTRUSTED` with an escalation per `../../docs/policy/escalation.md`.
8. Route to the next stage only after the audit result is explicit.

By default the agent applies the evidence-backed classification and continues; restart vs repair is not a routine user question. The user is asked only when the divergence trigger (`docs/policy/escalation.md` #14) applies or the user explicitly requests a choice.

## Hard Stops

Stop and escalate when:

- the claimed progress and the repository state materially diverge
- a skipped patch has not been proven skippable (INV-2)
- folded or reordered work lacks an equivalence argument
- commit messages or patch metadata are too misleading to trust the current branch as a continuation base
- the current branch would cost more to audit and repair than restarting from a clean baseline

## Output

Always produce:

- baseline branch
- audited working branch
- intended patch set or target behavior
- repository-confirmed progress
- conversation-claimed but unproven progress
- patch-to-commit or patch-to-diff mapping summary
- wrongly skipped or suspect items
- safe-to-continue decision
- audit state: `BRANCH_AUDITED` or `BRANCH_UNTRUSTED`
- recommended next step

Preferred output headings:

- Baseline Branch
- Audited Branch
- Intended Series Or Feature Goal
- Repository-Confirmed Progress
- Unproven Or Contradicted Claims
- Suspect Skip Or Fold Decisions
- Whether This Branch Is Safe To Continue
- Recommended Next Step
