---
name: patch-chain-inference
description: Use when Linux backport work needs a minimum necessary patch chain, dependency layering, or series-order reasoning instead of bulk-importing every related patch
---

# Patch Chain Inference

## Overview

This stage resolves the `CHAIN_UNCERTAIN → CHAIN_CONFIRMED` state gap (`../../docs/state-model.md`). It identifies the minimum necessary patch set for the target behavior. It distinguishes direct code dependencies from semantic dependencies and avoids carrying cleanup patches without evidence. INV-7 (dependency closure over patch order) and INV-5 (convergent history shape) are the governing invariants here; their bodies live in `../../docs/policy/invariants.md`.

## Tone Requirements

- center the reasoning on the target problem, not the patch count
- state why each patch should be carried or skipped
- acknowledge what remains unproven
- translate the chain result into user-facing execution language, not only patch taxonomy
- when the user is working in another language, localize the summary labels but keep the same content

## Required Chain Layers

- Required Chain
- Likely Required Chain
- Candidate Chain
- Proven Skippable Chain

Every patch under consideration must be placed in one of these layers. Do not leave important patches unclassified.

Compatibility-only shims and later cleanup commits must also be classified explicitly. Do not hide them inside "implementation detail" wording.

For interrupted patch-series work, classify both:

- source patches or semantic units
- local delivery patches that were created to repair target-tree debt or bridge old API epochs

Do not allow local delivery patches to hide the fact that multiple upstream semantic units are still unresolved.

## Dependency Dimensions

For each patch, test these dependency dimensions separately:

- build or compile dependency
- helper or API dependency
- data layout or field dependency
- behavior or semantic dependency
- lock, lifetime, or state-machine dependency
- config, module, ABI, or UAPI dependency

Semantic dependencies matter even when build dependencies do not. `bk fixes-chain deps --upstream <repo> --commit <sha>` gives a tag-derived prerequisite closure (`Stable-dep-of:` / `Fixes:`) as mechanical hints; classify semantically before accepting.

## Knowledge Hooks

### Default Knowledge

- `../../knowledge/rules/chain_dependency.yaml`
- `../../knowledge/playbooks/PB-CHAIN-MINIMAL-SET.md`
- `../../knowledge/playbooks/PB-CHAIN-SERIES-ORDER.md`
- `../../knowledge/playbooks/PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md` when the task is a feature series or interrupted replay

### Dynamic Knowledge

- `../../knowledge/rules/concurrency.yaml`
- `../../knowledge/rules/lifetime.yaml`
- `../../knowledge/rules/public_surface.yaml`
- `../../knowledge/rules/config_build.yaml`
- `../../knowledge/rules/feature_strategy.yaml`
- `../../knowledge/rules/long_chain_decision.yaml`
- `../../knowledge/rules/contract_semantics.yaml`
- `../../knowledge/rules/security_backport.yaml`
- `../../knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`

### Templates

- `../../knowledge/templates/minimal_chain_template.md`
- `../../knowledge/templates/aggregate_conflict_probe_template.md` when feature-series framework closure still needs proof
- `../../knowledge/templates/stage_handoff_template.md`

Load additional rules when patch text, touched files, or known failures indicate concurrency, teardown, public-surface, config-sensitive behavior, or security handling. Load the playbooks linked by those matched rules, load the matching module profile from `../../knowledge/modules/README.md` when touched paths indicate a specific subsystem family

## Operating Sequence

1. Identify the final target patch or final target behavior.
2. For interrupted work, map the current branch against the intended source series before trusting any in-tree progress.
3. Walk backward to detect prerequisite semantics.
4. For feature series, scan forward far enough to detect whether later patches consume the same framework, helper family, trap path, or state machine.
5. Separate prep, cleanup, follow-up, compatibility patches, and local prerequisite repairs.
6. Record order-sensitive patches.
7. Place every meaningful patch into a chain layer.
8. State what breaks if only the final patch is carried.
9. If repeated late-series conflicts or forward scan evidence suggest hidden shared framework debt, require aggregate conflict probe before pre-merge gate.
10. If both a smallest credible local-adaptation path and a smallest credible upstream-chain path exist, stop and present the binary choice to the user.
11. Decide whether aggregate conflict probe or pre-merge gate can begin.
12. Summarize the chain in plain language:
   - which framework layer should be implemented first
   - which patch range should be deferred
   - what evidence is still missing before replay resumes
13. State the chain state transition: `CHAIN_CONFIRMED` only when all meaningful patches are classified and unresolved dependencies are named; otherwise stay `CHAIN_UNCERTAIN`. A long-chain fork (two credible strategies) transitions to USER decision per `../../docs/policy/escalation.md`.

Skip candidates with `Proven Skippable` evidence proceed automatically and are recorded in the checkpoint. Stop for the user only when a skip would remove user-visible behavior the user asked for (feature-boundary trigger in `../../docs/policy/escalation.md`).

When a compatibility patch is introduced only to be removed by a later patch in the same backport line, stop and re-evaluate the series shape. This is the INV-5 (convergent history shape) violation; prefer one of these instead:

- fold the necessary compatibility shape directly into the first semantic patch that needs it
- carry the real prerequisite chain that eliminates the compatibility need
- respin the earlier patch so the final series never contains a "introduce shim, later remove shim" pair

Do not treat a backport like ordinary feature development where temporary scaffolding is acceptable in history. A reviewable backport series should converge in patch order, not zig-zag through transient compatibility states.

If the same framework is both a prerequisite for the current target patch and a shared dependency of later patches, prefer framing it as a framework-first chain instead of repeatedly hand-adapting one patch at a time (INV-7).

If a large combined diff would expose missing shared framework families earlier than patch-by-patch replay, treat aggregate conflict probe as mandatory analysis rather than optional convenience.

If a source patch can only be represented locally by introducing a compat bridge that a later source patch would immediately delete, treat that as a chain-shape bug. Rebuild the earlier patch or land the real prerequisite so the final delivery history does not oscillate through temporary local scaffolding (INV-5).

## Hard Stops

Stop and escalate when:

- the proposed minimum chain is mostly guesswork
- a manual adaptation is being used to avoid understanding prerequisites
- a likely required patch changes public contracts or broad feature scope
- the required chain is much larger than the user expected
- a forward scan shows that later patches consume the same missing framework, making the current "minimal" chain artificially small
- repeated late-series failures suggest hidden framework closure debt, but no aggregate conflict probe has been completed yet
- the reasoning has devolved into "just carry the final fix and see"
- two credible strategies now exist, local minimum adaptation versus upstream-chain pursuit, and the user has not chosen one yet

## Output

Always produce:

- minimum suggested chain
- four-layer chain classification
- patch role per item
- ordering constraints
- user-facing framework-first summary
- skip candidates with reasons (each skip needs `Proven Skippable` reasoning, INV-2)
- local prerequisite repairs with reasons
- branch-audit findings for interrupted work
- whether aggregate conflict probe is required before execution
- whether a long-chain binary decision is now required
- unresolved dependencies
- chain state: `CHAIN_CONFIRMED` or `CHAIN_UNCERTAIN`
- evidence and uncertainty

Preferred output headings:

- Current Minimum Suggested Chain
- Required / Likely Required / Candidate / Proven Skippable
- Framework-First Execution View
- What Breaks If Only The Final Patch Lands
- Whether Aggregate Conflict Probe Is Required
- Remaining Unproven Areas
