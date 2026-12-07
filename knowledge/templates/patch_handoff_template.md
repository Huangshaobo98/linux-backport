# Patch Handoff Template

## Recommended Output

- Patch Identifier: `<sha / title / source link>`
- Source Tier: `<mainline / stable / maintainer / vendor>`
- Source Semantic Unit: `<single upstream patch / local prerequisite repair / folded local adaptation>`
- Commit Message Attribution Style: `<default upstream / default non-mainline repo style / default local prerequisite repair style / user override>`
- Role In Current Objective: `<required / likely required / candidate / proven skippable>`
- Current Objective: `<what this patch is meant to accomplish in the current backport>`
- Current Status: `<not started / in progress / merged / deferred / rejected>`
- Merge Method: `<clean pick / adapted / manual transplant / equivalent re-implementation>`
- Adaptation Placement: `<inside same semantic unit / separate local prerequisite repair / deferred local fixup>`
- Conflict Seen: `<yes / no>`
- Conflict Class: `<context / API / lifetime / concurrency / ordering / local private patch / public interface>`
- Resolution Path: `<manual adaptation / chase prerequisites / re-implement equivalently / escalated to user>`
- Why This Resolution: `<one sentence>`
- Known Risks: `<short list>`
- Validation Completed: `<minimum validation>`
- Validation Missing: `<key gaps>`
- Next Step: `<one concrete action>`

## Guardrails

- do not just say "resolved"; state how it was resolved
- if the result is adapted or re-implemented, say why a clean pick was not valid
- if validation only covers minimum smoke tests, state the uncovered boundary explicitly
- if the patch is local rather than upstream-attributed, say so explicitly
- if the patch folds multiple source semantics, explain why this was unavoidable or mark it as a debt to replay cleanly later
- if adaptation was deferred into a later local fixup, explain why it could not be folded into the original semantic unit
- if a user override format is being used, say so explicitly instead of implying it is the package default

## Short Example

- Patch Identifier: `abc1234 net: fix race in foo teardown`
- Source Tier: `mainline`
- Source Semantic Unit: `single upstream patch`
- Commit Message Attribution Style: `default upstream`
- Role In Current Objective: `required`
- Current Objective: `close the race window in the target-tree foo teardown path`
- Current Status: `merged`
- Merge Method: `adapted`
- Adaptation Placement: `inside same semantic unit`
- Conflict Seen: `yes`
- Conflict Class: `lifetime`
- Resolution Path: `chase prerequisites`
- Why This Resolution: `the target-tree teardown helper differs from upstream, so carrying only the final patch would leave the semantics incomplete`
- Known Risks: `the unload path still needs enhanced validation`
- Validation Completed: `build passes, basic smoke test passes`
- Validation Missing: `concurrent unload and failure paths`
- Next Step: `confirm whether the prerequisite helper patch must also be carried`
