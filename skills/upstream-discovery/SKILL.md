---
name: upstream-discovery
description: Use when Linux backport work lacks a confirmed upstream source, reliable lineage, or enough repository history to trace where a fix or feature came from
---

# Upstream Discovery

## Overview

This stage resolves the `SOURCE_UNCERTAIN → SOURCE_CONFIRMED` state gap (`docs/state-model.md`). It finds the most credible upstream lineage before dependency inference or implementation. It recommends a source order instead of pretending one source is already proven. While the source tier is unsettled, INV-6 (provenance must be explicit) blocks commit preparation.

## Tone Requirements

- present conclusions as "recommended order plus reasons"
- do not present candidate sources as confirmed sources
- follow-up-fix shaped asks: `bk fixes-chain missing-fixups --upstream <repo> --range <a>..<b> --check-tree <target>` mechanically lists candidate fixes whose fixed code the tree already carries; present the list for user selection (F6)
- when history is missing, state exactly what is missing

## Core Duties

- prioritize likely upstream sources
- explain why each source is ranked that way
- identify missing remote, branch, tag, or history data
- tell the orchestrator whether lineage is sufficient for the next phase

## Default Source Ranking

Unless the evidence says otherwise, rank sources in this order:

1. Linux mainline
2. Linux stable or stable backport branches
3. lineage-nearest community or maintainer tree
4. subsystem or architecture maintainer trees
5. vendor or distribution trees with known relevance

Do not promote vendor trees above mainline or stable without stating the reason explicitly.

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/source_lineage.yaml`

### Dynamic Knowledge

- `../../knowledge/rules/feature_strategy.yaml`
- `../../knowledge/rules/public_surface.yaml`
- `../../knowledge/rules/contract_semantics.yaml`
- `../../knowledge/playbooks/PB-SOURCE-UPSTREAM-DISCOVERY.md`
- `../../knowledge/playbooks/PB-WORKAROUND-QUIRK-INTERACTION.md`

### Templates

- `../../knowledge/templates/stage_handoff_template.md`

Load workaround interaction guidance when the target tree already carries quirks, hacks, or bug guards in the affected area. Also load any playbooks linked by dynamically matched rules and the matching module profile from `../../knowledge/modules/README.md` when the touched paths reveal a subsystem-specific lineage question.

## Operating Sequence

1. State whether the task is bugfix-driven, feature-driven, or patch-driven.
2. List all known candidate source trees.
3. Rank them and explain the ranking.
4. Identify the smallest missing history needed to continue.
5. Decide whether patch chain inference can begin safely.
6. State the source state transition: `SOURCE_CONFIRMED` only when a single credible source tier has an explicit reason; otherwise stay `SOURCE_UNCERTAIN` and escalate per `../../docs/policy/escalation.md`.

### Repository Research Tips

For complex source discovery across large kernel trees:
- use your platform's repository search or subagent capability for broad history and symbol exploration when available
- use fast text search such as `rg` or an equivalent search tool for targeted symbol or keyword queries
- use git history commands such as `git log`, `git blame`, and `git describe` for lineage tracing
- keep tool references platform-local instead of hardcoding one agent's tool names into the workflow

### Absorbed-Patch Evidence

When the question is "has this upstream fix already reached the target tree
(or a sibling branch)?", start from repository evidence rather than narrative.
Run `../../tools/backport-absorbed.py` against the tree to fast-screen the
upstream commits whose `[Upstream commit ...]` / `(cherry picked from ...)`
markers appear in the scanned branches, then use its per-candidate tiers
(marker / patch-id / file-overlap) to decide what to inspect. Use the result as:

- a missing-history reducer: absorbed-looking commits on sibling branches
  narrow the smallest missing lineage
- a source-ranking input: a fix with a strong equivalence signal in a stable
  branch is evidence for the stable-tier lineage of the same fix

The screen is a candidate generator, not a verdict. Porters produce different
commits: a transplant may carry no marker, a marked commit may have modified
content, and patch-id only proves text-level equivalence. Every conclusion
must be confirmed against the real tree state — diff the ported content
against the upstream patch and verify the same root cause is closed (INV-3,
INV-1). A `[Upstream commit ...]` marker or pipeline sign-off never proves
acceptance, and absence of a signal is not proof of absence.

## Hard Stops

Stop and escalate instead of pretending the source is good enough when:

- no candidate source is auditable
- only downstream references exist but root lineage is unknown
- different candidate trees imply different root causes
- the current repository history is too shallow to rank sources responsibly

## Output

Always produce:

- recommended source order
- rationale per source
- most promising immediate source
- whether current local information is sufficient
- missing repository information
- uncertainty and limitations
- whether patch chain inference can start safely
- source state after this stage: `SOURCE_CONFIRMED` or still `SOURCE_UNCERTAIN`

Preferred output headings:

- Best Source To Check First
- Why This Source Comes First
- Missing Repository Information
- Whether Patch Chain Analysis Can Start Safely
