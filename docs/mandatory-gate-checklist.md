# Mandatory Gate Checklist

Use this checklist before any real backport execution, and re-check it whenever the workflow changes state per `docs/state-model.md`. If any item below is not satisfied, stay in analysis mode.

These gates are automatic checks, not confirmation requests: pass → continue, block → fix the evidence or escalate per `docs/policy/escalation.md`. Do not stop for user confirmation unless the escalation policy marks the decision USER.

The mechanical portions can be checked independently with `tools/gate-evaluate.py`. It only verifies evidence fields and transition structure; it does not decide whether the evidence proves semantic correctness.

## Gates Mapped To State Transitions

| Gate | Transition it guards | Blocking if |
| --- | --- | --- |
| Requirements pre-flight | REQUIREMENTS_UNRESOLVED → REQUIREMENTS_CLARIFIED | no `.backport/task-brief.md`, or pre-flight items unresolved, or owed questions unanswered, or Execution Plan (`.backport/plan.md`) not user-approved, or the `plan approved by user` marker absent from `task-brief.md` while the working tree is dirty outside `.backport/` |
| Source lineage / provenance | SOURCE_UNCERTAIN → SOURCE_CONFIRMED | source tier unknown; commit attribution started too early (INV-6) |
| Interrupted-work audit | BRANCH_UNTRUSTED → BRANCH_AUDITED | resumed work relies on narrative, not branch evidence (INV-3) |
| Patch classification | CHAIN_UNCERTAIN → CHAIN_CONFIRMED | meaningful patches unclassified; any skip without `Proven Skippable` (INV-2) |
| Aggregated probe | FRAMEWORK_UNCERTAIN → FRAMEWORK_CLOSED | feature series replay without probe; probe evidence leaked into delivery history |
| Semantic-unit discipline | MERGE_BLOCKED → MERGE_READY | adaptation bleeds across units; trailing local fixups un justified (INV-5) |
| History shape | Any execution transition | planned "compat now, remove later" history (INV-5) |
| Long-chain decision | EXECUTION_NOT_READY → EXECUTION_READY | two credible strategies and no user choice (escalation policy #10) |
| Local repairs | Any execution transition | local prerequisite repair mislabeled as upstream (INV-6) |
| Commit-message readiness | EXECUTION_NOT_READY → EXECUTION_READY | attribution style does not match source tier (INV-6) |
| Provenance truth | pre-merge / final / CI | claimed upstream sha unverifiable in the source tree; verbatim replay with drifted author; diverging content without disclosed adaptation; hallucinated `Fixes:` tags; squashed or double-claimed units (INV-6) |
| Pre-merge content checks | MERGE_BLOCKED → MERGE_READY | a commit in `<base>..HEAD` fails `bk precommit-check` (conflict markers, lock imbalance, helper-epoch violations, unattributed message) |
| Baseline pinning | any delivery | `--base` disagrees with the plan-declared gate baseline (INV-3) |
| Validation burden | LANDED → VALIDATION_PENDING → VALIDATED | only compile/smoke/short-run evidence (INV-1, INV-8) |
| Apply evidence | apply attempt → MERGE_BLOCKED / MERGE_READY | reject files, unmerged paths, or active Git operations are not recorded and classified |
| Batch replay evidence | scripted/batch apply loop → post-apply gate | batch replay finished without a handoff-state-validate --phase post-apply pass supplying every result file |
| Stop-path gate | ANY stop (delivery, escalation, question to user) | stop without a handoff-state-validate verdict (`PROCEED`); escalation froze independently executable layers |
| Auxiliary-content ban | ANY commit or staged file | workflow auxiliary content (`.backport/`, patch/mbox/rej files, evidence JSONs, helper scripts) staged or committed into the delivery repo — kernel repos only ever carry kernel code |
| Handoff state | final delivery gate | final checkpoint, validation result, handoff document (outside the repo), and actual Git state disagree |
| Scope | All transitions | current path exceeds user-approved scope (INV-4) |


> **Tier L note**: a linear task (zero conflicts, no prerequisites, single
> subsystem) satisfies every execution/delivery row above through one
> `bk deliver` invocation - the bundled final gate performs pairing,
> purity scans and validation checks. The provenance row needs
> `--upstream <clone>` on that invocation. Tier and gate baseline are
> declared in `.backport/plan.md` and act as contracts: tier L requires
> zero-conflict probe evidence, tier C refuses the floor, and a `--base`
> that drifts from the declared baseline blocks. Any mid-run signal
> change escalates to Tier C.
## Fast Stop Conditions

Stop and re-route through the orchestrator if any of these thoughts appear:

- `it compiles, so it is probably fine` (INV-1)
- `this patch failed to apply, so it is probably not needed` (INV-2)
- `I can adapt locally now and decide the long chain later` (INV-4)
- `I can keep replaying until the real framework dependency becomes obvious` (INV-7)
- `I will clean up the compat or fixup in a later patch` (INV-5)
- `the branch already looks half done` (INV-3)
- `the source repo is obvious enough; I do not need to spell it out` (INV-6)

The authoritative definitions of these invariants live in `docs/policy/invariants.md`.

## Mechanical Enforcement

Use the repository tools at the corresponding boundaries. Apply and validation
evidence defaults to the repository's canonical evidence directory
`<repo>/.backport/` (apply-runner auto-numbers `apply-0001.json`, ...;
auto-apply auto-numbers `auto-apply-0001.json`, ... - both carry the
`passed`/`returncode` fields the phase gates pair on), so
evidence survives with the worktree instead of being scattered into temporary
directories. Untracked files under `.backport/` and `.backport-*` are workflow
artifacts: they are exempt from the clean-tree requirement and are never part
of the delivery.

```bash
# apply one patch (optional audit aid; agents may also use git apply/git am directly)
python3 tools/apply-runner.py --repo . --method git-apply --patch patch.diff

# format-patch series: git-am applies AND commits with a normalized subject
python3 tools/apply-runner.py --repo . --method git-am --patch 0001-foo.patch

# after applying all patches: phase gate (pairing enforced, clean tree)
python3 tools/handoff-state-validate.py --repo . --phase post-apply \
  --checkpoint .backport/checkpoint.json \
  --apply-result .backport/apply-0001.json --apply-result .backport/apply-0002.json \
  --conflict-record .backport/conflict-0001.json

# before committing adapted work: phase gate (conflict records must exist)
python3 tools/handoff-state-validate.py --repo . --phase pre-merge \
  --checkpoint .backport/checkpoint.json \
  --apply-result .backport/apply-0001.json \
  --conflict-record .backport/conflict-0001.json

# run the validation matrix
python3 tools/validation-runner.py validation-matrix.json \
  --output .backport/validation.json

# final delivery gate (VALIDATED checkpoint + validation result required)
python3 tools/handoff-state-validate.py --repo . --phase final \
  --checkpoint .backport/checkpoint.json \
  --validation-result .backport/validation.json \
  --apply-result .backport/apply-0001.json --apply-result .backport/apply-0002.json \
  --conflict-record .backport/conflict-0001.json

# mid-work stop gate (escalation, user decision, session handoff):
# no validation result required; pairing and clean tree still enforced
python3 tools/handoff-state-validate.py --repo . --phase partial \
  --checkpoint .backport/checkpoint.json \
  --apply-result .backport/apply-0001.json \
  --conflict-record .backport/conflict-0001.json
```

The final handoff must pass every recorded apply result. A failed apply is
allowed only when it has a corresponding, structurally valid `MERGE_BLOCKED`
conflict record whose `apply_result` field points to that exact result, supplied
in failed-apply order; a successful apply must not be paired with a conflict
record. Omitting apply evidence is a hard block. Every failed apply gets ONE
record (not one per file); list each failing file inside that record's
`conflicts` array:

```json
{
  "state": "MERGE_BLOCKED",
  "apply_result": ".backport/apply-0001.json",
  "conflicts": [
    {
      "path": "drivers/cpufreq/foo.c",
      "class": "context-drift",
      "decision": "adapted-pick",
      "evidence": ["apply failed at this file", "target API differs at line N"]
    }
  ]
}
```

When a record is missing or invalid, `merge-state-guard` and
`handoff-state-validate` include a fill-in `conflict_record_template` (plus
`next_steps`) directly in the BLOCK payload, and every tool's `--help` carries
a complete invocation example - there is no need to read tool sources to learn
the contracts.

## Stop-Path Rules

- Every stop — final delivery, an escalation, a question to the user — runs
  `handoff-state-validate` with the appropriate phase: `--phase final` for
  delivery, `--phase partial` for mid-work stops. A stop without a verdict
  is an unguarded handoff.
- An escalation freezes only the layer it blocks. Independently executable
  layers must be completed, or explicitly deferred with a reason in the
  handoff, before stopping. Never bundle runnable work into an escalation
  stop.
- After a scripted or batch replay, run `handoff-state-validate --phase
  post-apply` with every result file — the pairing and clean-tree checks
  close the batch cleanly.

These tools report facts and enforce mechanical preconditions; they do not
replace semantic conflict classification or runtime correctness evidence.
