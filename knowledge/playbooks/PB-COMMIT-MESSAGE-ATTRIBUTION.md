# PB-COMMIT-MESSAGE-ATTRIBUTION

## Purpose

This playbook standardizes how backport commit messages should preserve source provenance and add local backport metadata.

It exists to prevent three common failures:

- losing the original source attribution
- pretending a non-upstream source came from mainline
- inventing inconsistent local backport trailers from patch to patch

## Mandatory Rule

Before preparing a backport commit message, classify the source tier first:

- mainline upstream
- stable
- maintainer tree
- vendor or staging tree
- local prerequisite repair with no single upstream source patch

Do not write the commit message until that classification is clear enough.

## Default Policy

If the user did not provide a project-specific commit-message format, use the package default.

If the user explicitly provided a required format, follow the user's format instead, while still preserving truthful provenance.

## Required Commit-Message Properties

Every backport commit message must:

- preserve the original patch subject in normal kernel style
- keep normal kernel commit-message structure: subject, blank line, body, provenance/backport metadata block, blank line, trailers
- preserve original authorship and sign-off structure where applicable
- carry enough source metadata to identify the source repository, branch when relevant, source commit, and link when available
- distinguish upstream-origin patches from non-upstream-origin patches honestly
- distinguish local prerequisite repairs from replayed upstream semantic units honestly

## Placement Rule

Backport provenance lines such as:

- `[ Backported from ... ]`
- `Source-repo:`
- `Source-branch:`
- `Source-commit:`
- `Link:`
- `Backport-context:`

belong in the commit-message text body, not in the trailer block.

Default placement:

1. subject line
2. normal explanatory body, if any
3. provenance/backport metadata block
4. blank line
5. trailers such as `Signed-off-by:`, `Reviewed-by:`, `Acked-by:`, `Tested-by:`, `Co-developed-by:`

Do not place provenance lines after `Signed-off-by:` trailers.

## Default Format: Mainline Or Stable

Use this default shape when the source is mainline or stable and the user did not override the format:

```text
<subsystem>: <subject>

[optional explanatory body]

[ Backported from upstream. ]
Source-commit: <sha>
Link: <lore or source URL if available>

<short adaptation note if needed>

Signed-off-by: <original signers and local signers as applicable>
```

Notes:

- if the patch came through stable but the real origin is known, prefer the true upstream origin over pretending stable is the root source
- if stable context materially helps review, mention it in the adaptation note, not by replacing the source tier dishonestly

## Default Format: Maintainer, Vendor, Or Staging Tree

Use this default shape when the source is not mainline and the user did not override the format:

```text
<subsystem>: <subject>

[optional explanatory body]

[ Backported from <source-project> <source-branch>. ]
Source-repo: <repo URL>
Source-branch: <branch>
Source-commit: <sha>
Link: <mailing-list, thread, or source URL if available>

<short adaptation note if needed>

Signed-off-by: <original signers and local signers as applicable>
```

Notes:

- do not label these patches as upstream if they are not upstream
- include the repository identity explicitly for non-mainline sources

## Default Format: Local Prerequisite Repair

Use this default shape when the patch is a local prerequisite repair rather than a direct replay of one source patch:

```text
<subsystem>: <subject>

[optional explanatory body]

[ Local prerequisite repair for backport. ]
Backport-context: <what source patch or chain this unblocks>

<short explanation of target-tree debt or mismatch>

Signed-off-by: <local signer>
```

Notes:

- do not fabricate `Source-commit` for a patch that is not honestly one source patch
- if several upstream patches motivated the repair, say so in prose instead of faking one-to-one attribution

## Hard Misreads To Reject

- "the code came from a vendor tree, but I will call it upstream for simplicity"
- "the source repo is obvious from context, so I can omit it"
- "this local fixup is small enough to pretend it belongs to the upstream patch"
- "the user did not specify a format, so any trailer style is fine"

## Mechanical Enforcement

Two of the rules above are deterministic and can be verified instead of trusted:
`tools/commit-msg-lint.py` checks R1 (provenance lines stay in the message body,
never after the first trailer) and R2 (at least one source-tier marker present).
Run it on the commit message before finalizing, or wire it into a commit-msg hook.

## One-Line Summary

Truthful source-tier classification comes first. Commit-message formatting comes second.

## Stable-Tree Attribution Convention

When a backport is destined for a stable tree (or may be submitted there),
the community-standard first body line is:

    [ Upstream commit <full-sha> ]

and conflict resolutions are summarised in lines directly above the
final `Signed-off-by`. The package's internal conventions
(`Backported-from:` / `[backport: ...]`) are vendor-tree equivalents;
if either destination is possible, emit both - provenance must survive
every reviewer's tooling.

Marker-style selection and message layout follow the table above; the
lint accepts every community form of the origin reference. Trees whose
review workflow defines additional backport trailers should declare
them in the task's commit-message format; the package default remains
the community forms.

## External Origin Forms Catalogue

Communities spell origin references differently; the lint accepts the
whole family (any parenthesised cherry-pick variant carrying a sha,
openEuler inclusion headers, SUSE fields). When porting FROM such a tree
you may preserve its marker verbatim - deleting the source's own
reference is always wrong.

| Community | Form |
|---|---|
| git `-x` / mainline | `(cherry picked from commit <sha>)` |
| stable-style suffix | `(cherry picked from commit <sha> upstream\|linux-6.6.y)` |
| vendor bracketed origin | `Mainline: Open-Source` tier line + `[commit <sha> upstream.]` + `Cherry-picked-by:` / `Cherry-pick-and-reworked-by:` trailers |
| Anolis | `(cherry-pick from anolis 6.6: <sha>)` |
| openEuler | header block: `mainline\|stable\|hulk\|hotfix\|feature\|driver\|euleros inclusion` + `from <ver>` + `commit <sha>` + `category/bugzilla/CVE` |
| SUSE | `Git-commit: <sha>` + `Patch-mainline: <ver>` |
| Ubuntu SRU | `[SRU][N]` subject + `(cherry picked from commit <sha> linux-6.6.y)` + `[person: note]` brackets |

R7 advisory logic: any of these lacking an upstream/mainline token and a
`[ Upstream commit <sha> ]` anchor suggests climbing one more hop - most
distribution commits embed their own upstream reference.

## Subject-Provenance Tags (Android ACK taxonomy, optional)

The Android common kernels classify every patch by provenance in the
subject itself; useful wherever many hands port many patches:

| Tag | Meaning | Origin marker expected |
|---|---|---|
| `UPSTREAM:` | verbatim mainline cherry-pick | `(cherry picked from commit <sha>)` |
| `BACKPORT:` | mainline pick WITH changes | marker + `[who: what changed]` notes |
| `FROMGIT:` | from a maintainer tree, not yet mainline | `(cherry picked from commit <sha> <repo> <branch>)` - non-rebased branch only |
| `FROMLIST:` | from a mailing list, never applied anywhere | `Link: <lore.kernel.org url>` |
| `ANDROID:` | original vendor work | none |

If these tags are adopted, lint emits an R8 advisory when the tag promises
an origin that no body reference delivers.
