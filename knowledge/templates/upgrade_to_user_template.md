# Upgrade To User Template

## Why This Needs User Confirmation

Use this section to explain why the workflow cannot continue silently:

- name the exact trigger, such as scope growth, public-contract change, unresolved semantic gap, security-handling constraint, or stable-submission constraint
- state what changed relative to the original expectation
- state why the agent cannot responsibly choose on the user's behalf
- state which user decision would unblock the next safe step

## Recommended Output

- Current Task: `<one sentence>`
- Escalation Trigger: `<scope growth / re-implementation required / public interface change / key semantic uncertainty / validation gap / history gap>`
- What Changed Relative To The Original Expectation: `<one sentence>`
- Why Silent Continuation Is Unsafe: `<one sentence>`
- Current Evidence: `<commit / conflict / history gap / validation gap>`
- Options:
  - `<option 1>`
  - `<option 2>`
  - `<option 3, optional>`
- Recommended Path: `<recommended option>`
- Remaining Risk If Work Continues: `<one sentence>`

## Guardrails

- write for the user in their language; internal package terms
  (state names, gate labels) must be translated into effects - what
  happened, what it means, what the options change
- do not just say "there is risk"; say where the risk comes from
- the recommended path must match the current evidence
- if scope has expanded, say exactly how far it expanded
- if this is a long-chain strategy choice, keep the options explicitly binary:
  - `Option A: local minimum adaptation`
  - `Option B: pursue the minimum complete upstream prerequisite chain`
- if the user chooses Option B later, periodic chain notes must use `long_chain_tracking_template.md`

## Short Example

- Current Task: `Backport the final enable patch for a feature into the target tree`
- Escalation Trigger: `scope growth`
- What Changed Relative To The Original Expectation: `this looked like a single-patch backport, but it now requires a full set of capability prep patches`
- Why Silent Continuation Is Unsafe: `continuing would change both the feature boundary and the implementation cost`
- Current Evidence: `chain analysis shows that the final patch depends on four semantic prerequisites`
- Options:
  - `accept the larger scope and proceed with the minimum necessary chain`
  - `shrink the feature boundary and carry only a subset`
  - `stop this path and replace it with an equivalent implementation`
- Recommended Path: `decide first whether a subset is acceptable`
- Remaining Risk If Work Continues: `if the boundary is not narrowed first, merge and validation scope will keep drifting`
