# Stage Handoff Template

## Recommended Output

- Overall Goal: `<bugfix / feature / backport objective>`
- Baseline Branch Or Commit: `<target baseline branch / fork point>`
- Active Replay Branch: `<current work branch>`
- Current Phase: `<discovery / chain inference / pre-merge / merge / validation / handoff>`
- Confirmed Sources: `<list>`
- Candidate Sources: `<list>`
- Current Minimum Necessary Chain: `<one-sentence summary>`
- Landed Patch Mapping: `<which source patches or semantic units are truly landed>`
- Completed Patches: `<list>`
- Pending Patches: `<list>`
- Local Prerequisite Repairs: `<list or none>`
- Local Compatibility Points: `<list or none>`
- Conflict Distribution: `<one-sentence summary>`
- Current Risk Level: `<low / medium / high>`
- Why This Risk Level: `<one sentence>`
- User Decisions Needed: `<list or none>`
- Validation Coverage: `<what was covered / what remains uncovered>`
- Recommended Next Step: `<one concrete action>`

## Guardrails

- keep confirmed sources separate from candidate sources
- risk level needs a reason, not just a label
- the next step must be executable, not vague
- if this is interrupted work, do not omit baseline branch, replay branch, or landed-patch mapping
- if there are local repairs or compat points, name them explicitly instead of hiding them inside generic "adaptation" wording

## Short Example

- Overall Goal: `Backport a NIC teardown bugfix to a target 5.x tree`
- Baseline Branch Or Commit: `vendor/linux-5.10.y`
- Active Replay Branch: `vendor/linux-5.10.y-foo-backport-v2`
- Current Phase: `chain inference`
- Confirmed Sources: `mainline fix, stable backport reference`
- Candidate Sources: `an earlier adaptation in a maintainer tree`
- Current Minimum Necessary Chain: `the final fix plus two likely teardown semantic prerequisites`
- Landed Patch Mapping: `no source patches landed yet; one local exploratory branch exists but is not trusted`
- Completed Patches: `source ranking`
- Pending Patches: `confirm whether the prerequisite patches are all required`
- Local Prerequisite Repairs: `none`
- Local Compatibility Points: `none`
- Conflict Distribution: `no code conflicts yet; uncertainty is concentrated in the semantic chain`
- Current Risk Level: `medium`
- Why This Risk Level: `the final patch is identified, but the teardown prerequisites are not fully proven`
- User Decisions Needed: `none`
- Validation Coverage: `implementation validation has not started; chain inference has only reached an initial conclusion`
- Recommended Next Step: `confirm the teardown-helper prerequisite patches`
