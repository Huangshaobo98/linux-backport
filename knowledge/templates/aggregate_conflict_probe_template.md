# Aggregate Conflict Probe Template

## Recommended Output

- Probe Baseline: `<clean baseline branch or commit used for the probe>`
- Implementation Branch Under Review: `<real branch that would eventually carry delivery commits>`
- Probe Scope: `<which patch range, semantic slice, or final feature bundle was aggregated>`
- Conflict Hotspots:
  - `<plain-language summary: which file or framework families the conflicts cluster in>`
- Aggregated Conflict Buckets:
  - `<framework bucket + representative failures + why this looks like shared debt>`
- Suspected Shared Frameworks:
  - `<framework + earliest consuming patch + later consuming patches>`
- Recommended Forward Analysis:
  - `<which shared prerequisite chain to analyze first, e.g. probe/attach or state-transition layer, address translation or nested virtualization layer, memory notification or resource accounting layer>`
- Distorted Or Premature Landings:
  - `<already-landed local work that now looks late, folded, or out-of-order>`
- Safe To Replay Now:
  - `<semantic units that still look self-contained>`
- Must Close Before Replay:
  - `<framework closures or prerequisite chains that must be resolved first>`
- Recommended Next Step: `<return to patch-chain-inference / escalate long-chain choice / open framework-first implementation branch>`

## Guardrails

- do not describe the probe result as implementation progress
- each conflict bucket needs a framework interpretation, not only file names
- the first user-facing summary should answer `where the conflicts cluster`
- the forward-analysis summary should answer `which prerequisite chains to analyze first`
- if a bucket implies already-landed distortion, say so explicitly
- if a bucket is still ambiguous, say what evidence is missing
