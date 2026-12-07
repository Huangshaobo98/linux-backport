# Minimal Chain Template

## Recommended Output

- Target Fix Or Feature: `<one sentence>`
- Final Target Patch: `<sha / title>`
- Required Chain:
  - `<patch + why it is required>`
- Likely Required Chain:
  - `<patch + what still needs to be proven>`
- Candidate Chain:
  - `<patch + why it is only a candidate>`
- Proven Skippable Chain:
  - `<patch + why it is safe to skip>`
- Framework-First Execution View:
  - `<which framework layer to land first, then which patch group, in plain language>`
- Ordering Constraints: `<list>`
- What Breaks If Only The Final Patch Lands: `<one sentence>`
- Main Uncertainties: `<list>`
- Recommended Next Step: `<enter pre-merge / continue chain analysis / escalate to user>`

## Guardrails

- every patch entry needs a reason, not just a title
- "Likely Required" must say what evidence is still missing
- "Proven Skippable" must explain why omission is safe
- the framework-first summary should make it obvious which chain should be analyzed or implemented before replay resumes

## Short Example

- Target Fix Or Feature: `Fix a use-after-free during foo device teardown in the target tree`
- Final Target Patch: `abc1234 foo: fix teardown UAF`
- Required Chain:
  - `abc1234 foo: fix teardown UAF + the final fix itself`
- Likely Required Chain:
  - `def5678 foo: serialize release path + the teardown ordering looks like a semantic prerequisite, but target-tree helper equivalence is still unproven`
- Candidate Chain:
  - `ghi9999 foo: rename cleanup helper + this still looks more like textual prep than semantic prep`
- Proven Skippable Chain:
  - `jkl8888 foo: comment cleanup + comment-only cleanup with no behavior change`
- Ordering Constraints: `serialize release path must land before the final fix`
- What Breaks If Only The Final Patch Lands: `the target tree may still lack the release-path semantic precondition, leaving the real UAF window intact`
- Main Uncertainties: `whether the old helper in the target tree already provides equivalent serialization`
- Recommended Next Step: `confirm helper semantics before entering pre-merge`
