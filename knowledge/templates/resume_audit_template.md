# Resume Audit Template

## Recommended Output

- Baseline Branch: `<authoritative target branch>`
- Audited Branch: `<current working branch>`
- Intended Series Or Feature Goal: `<one sentence>`
- Repository-Confirmed Progress: `<list>`
- Conversation-Claimed But Unproven Progress: `<list or none>`
- Patch Or Behavior Mapping Summary: `<confirmed / partial / folded / reordered / missing>`
- Suspect Skip Or Fold Decisions: `<list or none>`
- Current Branch Reliability: `<safe continuation base / reference only / restart recommended>`
- Why This Reliability Rating: `<one sentence>`
- Recommended Next Step: `<one concrete action>`

## Guardrails

- keep repository-confirmed progress separate from conversation-only claims
- if a patch was folded or reordered, say what proves equivalence
- `restart recommended` needs a concrete reason, not just discomfort

## Short Example

- Baseline Branch: `vendor-6.6.y`
- Audited Branch: `vendor-6.6.y-backport-foo`
- Intended Series Or Feature Goal: `Backport guest-visible foo tracing support`
- Repository-Confirmed Progress: `prep struct changes, Kconfig plumbing, initial trap wiring`
- Conversation-Claimed But Unproven Progress: `claim that the first half of the series is complete`
- Patch Or Behavior Mapping Summary: `3 confirmed, 2 partial, 1 folded without proof, 5 missing`
- Suspect Skip Or Fold Decisions: `buffer-accounting patch was skipped after hunk failure with no semantic proof`
- Current Branch Reliability: `reference only`
- Why This Reliability Rating: `the current branch contains useful prep work but the claimed chain completion does not match the tree state`
- Recommended Next Step: `rebuild the minimum required chain from the clean baseline while using the current branch only as audited reference`
