# Escalation Policy

## Purpose

This file is the single authoritative source for *when* and *how* the package escalates. Stage skills and the orchestrator reference it instead of restating the full list.

## Automation-First Default

The package is automation-first. The default is **AUTO**: when the required gate evidence exists, the agent proceeds, records the decision in a checkpoint, and continues. Do not stop for confirmation merely because a decision was made, a recommendation exists, or the user has not spoken.

Ask the user **only** when a decision genuinely affects backport quality and cannot be responsibly defaulted:

- it changes the delivered behavior, feature boundary, or scope;
- it changes an external contract (ABI, UAPI, sysfs, procfs, tracepoint, exported symbols);
- it replaces transplant with re-implementation;
- it requires accepting residual risk that only the user can accept;
- it irreversibly commits to a strategy whose alternatives have materially different cost or auditability, and no defensible default exists.

Everything else is AUTO with an evidence checkpoint. If the agent is unsure whether a stop is needed, the default is to continue with the conservative evidence-based option, not to block.

## Decision Classes

| Class | Meaning | Default behavior |
| --- | --- | --- |
| AUTO | Gate evidence exists and the choice has a defensible default. | Proceed, write checkpoint, continue. |
| USER | A true quality decision with no defensible default. | Stop, present the exact choice, wait for the user. |
| ESCALATE | The agent cannot continue responsibly at all. | Stop, report the blocker, ask how to proceed. |

## Global Escalation Triggers

Stop and escalate (USER or ESCALATE, per class below) only when one of these applies:

1. The minimum required chain expands materially beyond the user-approved scope. (USER)
2. The path turns from adapted backport into re-implementation. (USER)
3. The feature boundary changes, including delivering a subset that omits user-visible behavior the user asked for. (USER)
4. ABI, UAPI, sysfs, procfs, tracepoint, or exported-symbol surface changes. (USER)
5. A critical semantic dependency cannot be proven. (ESCALATE)
6. Platform, config, or architecture validation is clearly insufficient for the claimed risk level, and the user has not accepted the residual risk. (ESCALATE; the acceptance itself is a USER decision)
7. Repository history is too incomplete to continue responsibly. (ESCALATE)
8. Resumed work lacks a trustworthy branch-audit baseline. (ESCALATE)
9. The user explicitly insists on a history shape that violates INV-5 (for example compat-now/cleanup-later) after the clean alternative was shown. (USER; otherwise the agent reworks the plan automatically)
10. Two credible strategy paths exist (local minimum adaptation vs upstream-chain pursuit) and the user has not chosen. (USER)
11. Source-tier classification is ambiguous and different candidates imply different root causes. (ESCALATE)
12. The aggregate probe reveals shared framework debt materially larger than expected, making the long-chain strategy choice unavoidable. (USER)
13. The only remaining path involves changing unrelated subsystem behavior. (USER — scope expansion, see INV-4)
14. A previous agent's claims and the repository state materially diverge. (ESCALATE)
15. Validation fails or cannot be closed, and the user must decide between fix-forward, revert, or accepting residual risk. (USER only when acceptance or acceptance-criteria change is needed; otherwise the agent defaults to revert or re-enters `MERGE_BLOCKED` automatically)

## Automatic Defaults For Common Situations

These are **not** user decision points. The agent applies the default, records it in a checkpoint, and continues:

- **Skip decisions:** a candidate patch may be skipped when `Proven Skippable` evidence exists and the skip does not remove user-visible behavior the user asked for. If the skip would remove requested behavior, trigger 3 applies.
- **Restart vs repair:** `resume-audit` chooses the evidence-backed classification (safe to continue / reference only / restart) and proceeds. The user may override later, but the agent does not ask first.
- **Validation failure:** failed validation automatically re-enters `MERGE_BLOCKED` with a revert or fix-forward recommendation. The user is asked only if residual risk must be accepted or acceptance criteria changed.
- **Validation matrix:** the agent uses the default matrix (build + configs covering touched paths + targeted functional check when feasible) and expands it when triggered rules demand more.
- **Attribution:** the agent uses the package default for the confirmed source tier (upstream-style, non-mainline source style, or explicit local prerequisite-repair label). No question is needed unless the source tier is itself ambiguous (trigger 11).
- **Commit granularity:** patch-aligned semantic units by default. No question is needed unless the user has already specified a different delivery shape.
- **Delivery target:** current branch with patch-aligned commits by default. The user's original request defines the target; no confirmation is needed to proceed with it.

## Escalation Format

Every escalation must contain, in this order:

1. **Trigger** — which condition (numbered above) or state-model rule fired.
2. **Evidence** — the repository-observed facts that make the trigger real. No narrative-only evidence.
3. **Decision requested** — the exact choice the user must make (e.g. "Option A: local minimum adaptation. Option B: pursue the minimum complete upstream chain.").
4. **Recommended option** — one honest recommendation with the tradeoffs named.
5. **State impact** — what state the task will hold while waiting (checkpoint required).

Use `knowledge/templates/upgrade_to_user_template.md` as the output shape.

## Anti-Recklessness Phrases

If current reasoning matches any of these, reduce confidence and re-check the relevant invariant:

- "The patch is small, so the risk must be small." → INV-1
- "It compiles, so it is probably fine." → INV-1
- "The conflict is resolved, so the backport is done." → INV-1
- "Upstream did it this way, so the old kernel can copy it directly." → INV-6, INV-7
- "This patch failed to apply, so it is probably not needed here." → INV-2
- "The branch already looks half done, so we can continue from there." → INV-3
- "We can add a local shim first and clean it up later." → INV-5
- "We did not reproduce it in a short run, so it is fixed." → INV-8

These phrases do not justify asking the user; they mean the agent must fix the reasoning or gather evidence first.

## Interaction With Stage Skills

- Stage skills keep only their *stage-specific* hard stops; global triggers above are not restated inside them.
- When a stage stop fires, the stage writes a checkpoint (`docs/checkpoint-format.md`), escalates in the format above, and returns control to the orchestrator. The orchestrator is not a second escalation step; it only records the state hold.
