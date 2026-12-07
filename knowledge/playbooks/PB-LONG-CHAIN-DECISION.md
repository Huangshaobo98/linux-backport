# PB-LONG-CHAIN-DECISION

## Purpose

This playbook exists for one specific failure mode: the agent notices that a backport may require a long upstream prerequisite chain, but silently chooses a local old-kernel adaptation path instead of forcing a user decision.

That silent choice is not allowed once the chain is materially large or strategically ambiguous.

## Mandatory Decision Rule

When both of the following are true:

- a smallest credible local-adaptation path exists
- a smallest credible upstream-prerequisite path also exists

the agent must stop and present the user with exactly two strategy choices:

1. local minimum adaptation
2. pursue the minimum complete upstream prerequisite chain

Do not silently choose one of these on the user's behalf.

## What The Agent Must Provide Before Asking

Before asking the user to choose, provide:

- the current target patch or feature objective
- why the chain is now considered potentially long
- the smallest honest local-adaptation path
- the smallest honest upstream-prerequisite path
- the cost and benefit tradeoff of each path
- the current confidence level for the upstream-chain estimate

## Option Definitions

### Option A: Local Minimum Adaptation

This means:

- keep the backport scope as small as possible
- adapt to the target tree locally where needed
- do not silently claim upstream-shape fidelity if the local path diverges
- accept that future cleanup or replay may still be needed later

Use this option when:

- the upstream chain is clearly disproportionate
- the user prioritizes short-term delivery over strict upstream replay
- the local path can remain semantically honest and tightly scoped

### Option B: Pursue The Minimum Complete Upstream Prerequisite Chain

This means:

- chase the minimum complete upstream chain needed for the target patch or feature
- do not stop halfway once this option is chosen
- do not replace unresolved chain links with ad hoc local compatibility unless re-escalated to the user
- maintain periodic fixed-format chain documents while the chain is being proven

Use this option when:

- the user prioritizes provenance, replay cleanliness, and future auditability
- the missing framework is likely shared by later patches too
- local adaptation would visibly distort patch shape or commit history

## Mandatory Divergence-Debt Disclosure (present with Option A)

Local adaptation is a loan, not a saving. When offering Option A, state
all five items explicitly - omitting any of them is an incomplete offer:

1. **Semantic deltas**: list exactly which upstream semantics cannot be
   replicated on this tree (e.g. per-VM feature gating reduced to
   system-wide cpucap gating) and what behavior difference that implies.
2. **Follow-up fix reachability**: upstream fixes for this feature assume
   upstream shape; after local adaptation, each later fix may need its own
   re-adaptation, or may not apply at all.
3. **Compounding divergence**: every local edit widens the gap between
   this tree and mainline; adjacent future backports pay more each time.
   Estimate which upcoming work is likely affected.
4. **Infrastructure lock-in**: the tree freezes at the current API epoch;
   features that need newer frameworks will cost proportionally more.
5. **Mitigations being applied**: adaptations as separate INV-6 commits,
   upstream-shape-compatible local implementations preferred, and whether
   a periodic convergence review should be scheduled.

Present these as part of the two-option decision, not as a post-choice
footnote.

## Hard Rules After The User Chooses

If the user chooses local minimum adaptation:

- keep adaptation inside the current semantic unit whenever possible
- only add a separate local prerequisite repair if target-tree debt truly requires it
- do not continue to expand into upstream-chain pursuit without re-escalating

If the user chooses upstream-chain pursuit:

- keep chasing the minimum complete chain until the current estimate closes
- do not silently stop at a partial chain because the next step became inconvenient
- if the chain estimate grows materially again, re-escalate with an updated two-option choice
- write periodic chain-tracking documents using `long_chain_tracking_template.md`

## Hard Misreads To Reject

- "I can just do the local adaptation first and ask later"
- "The chain might be long, but I will see how far I get before telling the user"
- "I already know the user prefers upstream, so I do not need to ask here"
- "I can chase part of the upstream chain and patch the rest locally without another decision point"

## Required User-Facing Choice Shape

The user-facing choice must stay binary:

- `Option A: local minimum adaptation`
- `Option B: pursue the minimum complete upstream prerequisite chain`

You may recommend one, but do not hide the other.

## One-Line Summary

Potential long-chain decisions are user strategy decisions, not agent convenience decisions. Once both paths are credible, the agent must stop and ask.
