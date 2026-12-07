# PB-HANDOFF-WRITING

## Use

Use whenever a patch, phase, or escalation point needs to be resumable by another engineer or agent.

## Requirements

- record current goal
- record what is confirmed
- record what remains uncertain
- record what changed locally
- record the next action and the reason

## Minimum Evidence Bar

- at least one concrete identifier, such as a commit, title, path, or phase
- one explicit uncertainty
- one explicit next action

## Common Misreads

- "done for now" is not a handoff
- "no issue found" is not enough without validation scope
- "needs more work" is not a concrete next step

## Common Failure Modes

- writing only progress and omitting unresolved risk
- saying "done" when validation boundaries remain open
- failing to state whether a patch was adapted, rewritten, or carried cleanly

## Quality Bar

Another engineer should be able to resume from the handoff without reopening the entire decision process.

## Decision Rule

If the note hides uncertainty or omits the next concrete action, it is not a handoff yet.

## Escalation Wording

Use language like:

- "This is not a final conclusion; it is the current stopping point of the phase."
- "The following context is required for the next person to continue and does not mean the risk is closed."
