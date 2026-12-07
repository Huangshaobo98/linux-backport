# Delivery Report Template

<!-- Presented to the user as the final chat message after the port
     finishes. Speak Plainly rules apply in full: complete sentences that
     describe effects; no internal vocabulary. All seven blocks are
     mandatory - a report missing any block is not allowed to claim
     completion. -->

**Audience and wording**: the reader knows git and basic porting. Normal
git and kernel vocabulary (conflict, context, cherry-pick, compile, Fixes
tag, function name, sha) is welcome and usually the clearest way to be
precise. What must not appear is this package's process vocabulary, which
belongs in `.backport/` files:

| Internal term (do not use) | Say instead |
|---|---|
| gate PROCEED / BLOCK / gate | all checks passed / checks stopped at X: reason ... |
| Tier L / C | (do not mention; describe the checks actually run) |
| F1-F7 / MES / checkpoint state names | (do not mention) |
| evidence | process record (which file under .backport/ records what) |
| handoff | handoff document |
| marker style | how the commit message credits the source |

**Conflict explanations**: saying "conflict" is fine, but give the concrete
technical reason - "the upstream patch changes `fault_from_pkey()`, which
has an extra `esr` argument in this tree, so the hunk context does not
match; I placed it manually using this tree's signature." Do not write
compressed phrases such as "context drift re-anchoring".

1. **One-sentence conclusion**: <what was ported + which baseline it landed
   on + whether every check passed. If something failed, put this block
   first and in bold: state where it was stopped.>

2. **Commit list**: <one line per commit: index + subject -> source upstream
   commit (subject + short sha) -> one plain sentence describing what it
   fixes. The count must match the approved plan; explain any difference.>

3. **How it landed**: <N commits cherry-picked/applied verbatim; M commits
   had conflicts or missing dependencies. For each of those, state where it
   did not match (different function signature / missing rename dependency /
   framework absent in this tree), what was done, and whether behavior
   matches upstream. Name the process-record file for each.>

4. **What was and was not validated**: <list each check actually run and its
   result in plain language ("the whole kernel cross-compiled for arm64 and
   passed"); explicitly say "this was not validated" for anything skipped.>

5. **Constraint compliance**: <for each user constraint: what was required ->
   what was done -> why that claim is supportable (e.g. "do not touch
   existing ports: all 7 commits are new; no existing commit was changed").>

6. **Where everything is**: <process records: the repository's `.backport/`
   directory; list key files> - <handoff document: full path outside the
   repository>

7. **Remaining issues and recommendations**: <pre-existing problems with
   evidence that they predate this work, e.g. reproduced at the baseline
   commit; follow-up actions such as runtime validation that needs hardware;
   write "none" if there are none.>
