# Linux Kernel Backport Entry Point

This file is a reference page. The package cover is `skills/linux-kernel-backport/SKILL.md`; the only execution entry is `skills/orchestrator/SKILL.md`. Read this page for the invocation summary, output-heading guidance, and knowledge navigation.

New tasks start at `skills/requirement-clarification/SKILL.md`: read-only recon → pre-flight checklist → Execution Plan approval (`.backport/plan.md`) before any tree modification.

## Invocation Summary

Treat the package as one workflow:

1. read `skills/linux-kernel-backport/SKILL.md` — cover: what the package is, when to use it, Tier 0 files
2. re-check `docs/mandatory-gate-checklist.md` before analysis or execution
3. enter `skills/orchestrator/SKILL.md`
4. let the orchestrator detect the current state per `docs/state-model.md` and route to the stage skill that closes the state gap
5. produce output through the matching template
6. write a checkpoint after every state change; write a handoff when a stage ends or escalation occurs

The state-driven routing table, the interrupted-work rule (`resume-audit`), and the feature-series rule (`aggregate-conflict-probe`) live in `skills/orchestrator/SKILL.md`, `docs/state-model.md`, and `docs/knowledge-routing-map.md`. The authoritative escalation list lives in `docs/policy/escalation.md`; every global trigger applies package-wide, and stage skills keep only their stage-specific stops.

## Output Heading Localization

When responding in Chinese or another language, translate the active stage's
preferred headings, but keep the stage structure intact instead of inventing a
new package-wide schema.

Common headings used across stages:

- Current Objective
- Task Type
- Current State
- Missing Evidence
- Current Mode
- Recommended Next Stage
- Default Knowledge To Load
- Known Information
- Missing Information
- Current Risk Assessment
- Recommended Next Step
- User Confirmation Required
- Handoff Required Now

## Knowledge Navigation

Use these package sections together:

- `docs/state-model.md` — the state machine: what state you are in, what evidence is missing, what the next action is and why
- `docs/policy/invariants.md` — global invariants (INV-1 … INV-8)
- `docs/policy/escalation.md` — when and how to stop and escalate
- `docs/knowledge-routing-map.md` — orchestrator reference for knowledge routing
- `knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md` — package-wide risk reminder
- `knowledge/modules/` and `knowledge/cases/` on demand, per the active stage
