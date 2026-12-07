# PB-SOURCE-UPSTREAM-DISCOVERY

## Use

Use when source lineage is incomplete, ambiguous, or split across mainline, stable, maintainer, and vendor trees.

## Inspect

- current remotes, branches, tags, and history depth
- subsystem lineage versus platform lineage
- whether mainline or stable already contains the root fix
- whether vendor trees contain only adaptation layers

## Evidence That Matters

- earliest credible upstream introduction or fix
- maintainer-tree references that bridge to mainline
- stable backport references that reduce adaptation uncertainty
- downstream-only patches that encode older-kernel adaptation clues

## Minimum Evidence Bar

- at least one auditable source anchor, such as a commit, tag, mailing-list reference, or maintainer tree reference
- a clear explanation of why this source outranks the next candidate source
- a statement of what repository history is still missing
- a source-tier classification clear enough to support truthful commit-message attribution

## Common Misreads

- "same symptom in vendor tree" does not prove same root cause
- "same patch title" does not prove same semantic lineage
- "stable has it" does not prove stable is the original source

## Escalation Wording

Use language like:

- "The current source is still only a candidate and should not be presented as confirmed."
- "The available history is not enough for reliable lineage analysis; continuing now would be too risky."
- "Different candidate sources may imply different root causes, so source selection must be narrowed first."

## Next Phase Handoff

Only hand off to patch-chain inference when:

- a primary source ranking exists
- the source uncertainty is explicitly bounded
- the minimum missing history is written down
- commit-message attribution would not have to guess about source tier

## False Positives

- newest vendor patch is not automatically the best lineage anchor
- similar patch title does not prove same semantic root
- local folklore about "this came from tree X" is not evidence by itself

## Decision Rule

If no source can be ranked confidently, or different candidate sources imply different root causes, stop and narrow the source selection before continuing. Source-tier ambiguity is not something to resolve later during attribution.

## Escalate When

- no source can be ranked confidently
- source differences imply different root causes
- repository history is too shallow to continue responsibly

## Search Budget Discipline

When lineage research needs web or remote-repo lookups, bound them:

- one fact point gets at most one search. If it does not answer, switch to a known structured URL (git web, mailing-list archive, CVE feed) or mark the fact `unavailable` - never re-search the same fact with reworded queries;
- fetch any given URL at most once;
- missing data stays missing: write down what was not found instead of guessing a value.

This applies per fact, not per task: different facts each get their own single query.

## Intermediate And Non-Mainline Sources

Sources are not limited to mainline/stable. Distribution and community
trees (openEuler, Anolis, CentOS, Debian, Ubuntu, Kylin, vendor BSPs, or
any other git tree a task names) are legitimate sources under the same
rules:

- **Rank below mainline/stable by default** unless the task names them
  explicitly - their patches may carry their own local adaptations.
- **Climb provenance one hop**: most distribution commits embed their own
  `(cherry picked from commit <sha> …)` / `[ Upstream commit <sha> ]`
  reference. Follow that anchor back toward mainline before treating the
  community sha as the origin (`commit-msg-lint` emits an R7 advisory
  when a non-mainline label lacks such an anchor).
- **Attribute honestly**: keep the actual acquisition sha AND the climbed
  anchor when both exist, e.g. cherry-picked marker from the community
  plus `[ Upstream commit … ]`.
- `bk fixes-chain` works against any source repo - point `--upstream` at
  whatever tree the range lives in.

## Attribution Ordering Contract (summary)

Full contract: `PB-COMMIT-MESSAGE-ATTRIBUTION.md`. Slot order:
subject → upstream body → adaptation notes → provenance marker →
original trailers verbatim → vendor sign-off → Backported-by →
Change-Id last (gerrit users only; non-gerrit users omit it entirely).
