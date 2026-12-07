# PB-STABLE-SUBMISSION-MECHANICS

## Use

Use when a backport is intended for Linux stable or a downstream stable-maintenance workflow, or when submission metadata such as `Fixes:` and `Cc: stable@vger.kernel.org` matters.

## Core Requirements

- anchor the backport to an equivalent fix already present upstream
- keep the change minimal, reviewable, and tested
- treat prerequisite metadata as part of correctness, not optional paperwork
- if the backport deviates from upstream, explain the delta explicitly

## What To Inspect

- the upstream commit that the backport is derived from
- whether `Fixes:` tags already identify the broken commit
- whether `Cc: stable@vger.kernel.org` or version-floor notes are needed
- whether prerequisite picks or exclusions need to be documented
- whether the backport diverges from upstream due to older APIs or target-tree quirks

## Evidence That Matters

- one credible upstream anchor commit
- a tested minimal fix rather than a convenience refactor
- clear prerequisite notes when stable tooling cannot infer them automatically
- explicit justification when using `stable+noautosel` or version-specific notes

## Minimum Evidence Bar

- identify the upstream anchor commit and why it is credible
- state whether the fix is minimal or whether collateral changes are present and why
- list prerequisites or exclusions that stable tooling cannot infer automatically
- if stable metadata is omitted or deferred, state the reason explicitly

## Stable Metadata Reminders

- use `Fixes:` when it accurately anchors the broken commit
- use `Cc: stable@vger.kernel.org` when the fix should propagate to stable trees
- if stable handling needs prerequisites, version floors, or timing notes, put them in the stable tag comments
- if a submission deviates from upstream, call that out in the changelog with the upstream commit reference and the reason for adaptation
- security fixes should follow the kernel security process rather than relying only on the normal stable review path

## Stable Acceptance Criteria (production-calibrated)

The stable team's production classifier encodes the following decision
criteria; use them as the calibration for "is this actually stable material":

- must be obviously correct and tested
- must fix a real bug that affects users
- must fix an important issue (security, data corruption, serious crash,
  deadlock, hang)
- must be small and contained (no large refactoring, no architectural change)
- must not introduce new features or new user-visible APIs
- must apply cleanly or come with a defensible backport

Exception categories that are routinely accepted despite being "additions":

- new device IDs for drivers already present in the stable tree
- hardware quirks and workarounds for broken devices
- device-tree updates for already-supported hardware
- build fixes
- documentation and comment fixes

Strong "not stable" signals:

- new driver, new API, new syscall, new user-visible attribute
- large refactoring without a bug fix
- optimization-only changes that fix no user-visible bug
- staging-driver churn
- "preparation" commits that only refactor for a later fix

Recognize fixes disguised as non-fix language: "clean up error handling",
"improve locking", "initialize X", "balance refcount", "add missing check"
often fix real bugs (see `PB-SECURITY-CVE-BACKPORT.md`); conversely, a
security fix must not smuggle unrelated cleanup in the other direction.

## Anti-Circular-Reasoning Guard

When auditing whether a target tree has already absorbed an upstream fix, do
not conclude "already selected" from pipeline artifacts. A `[Upstream commit
...]` marker or a pipeline sign-off is added during candidate preparation and
proves nothing about whether the fix was actually accepted (INV-3). The
mechanical `tools/backport-absorbed.py` screen is a candidate generator, not
a verdict: it tiers marker / patch-id / file-overlap signals, but different
porters produce different commits, so landing conclusions must be confirmed
against the real tree state — diff the ported content against the upstream
patch and verify the same root cause is closed. In stable review, the same
guard applies in reverse: a candidate is a candidate because it has no
`Cc: stable` tag, so the absence of that tag is expected and is not a reason
to reject it.

## Regression Evidence For The Evidence Bar

Backport regressions are a documented, recurring cost; treat them as the
reason the evidence bar is strict:

- a set of random-number-generator patches backported to stable "passed all
  of the CI tests that the stable maintainers had available" yet still brought
  significant regressions (2022 Maintainers Summit)
- the community's testing is acknowledged to be far from complete, and
  "half of the supported architectures get no CI testing at all"
- on 2026-07-29, three stable kernels (6.12.99, 6.6.146, 6.1.179) were
  released the same day to fix a single regression introduced by one
  backported commit
- the kernel community has been moving toward an explicit policy: a patch
  that causes a regression and is not fixed within a set period is
  automatically reverted

Implication for submission readiness: state what was tested, what was not
tested, and which architectures/configs are uncovered. "It is minimal" and
"it builds" are not substitutes for stating the uncovered boundaries.

## Common Misreads

- "it is already backported locally" does not mean it is stable-ready
- "the upstream commit exists" does not remove the need to explain local deviations
- "the fix is urgent" does not justify collateral cleanup in a stable submission
- "stable tooling will figure it out" is not enough when prerequisites or exclusions are unusual

## Decision Rule

If someone outside the current session cannot tell which upstream fix this is, why it differs locally, and what prerequisites it needs, the change is not submission-ready.

## Escalation Wording

Use language like:

- "No upstream-equivalent fix can be identified, so stable submission cannot proceed on this basis."
- "The backport is materially broader than the upstream fix and needs explicit scope justification."
- "Stable metadata is missing while stable-readiness is being claimed."
- "Security handling or disclosure timing changes the normal stable workflow and must be addressed first."

## Escalate When

- no upstream-equivalent fix can be identified
- the backport is materially broader than the upstream fix
- stable metadata is missing but stable-readiness is being claimed
- security handling or disclosure timing changes the normal stable workflow
