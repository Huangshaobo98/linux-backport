# Using linux-kernel-backport

Installation and usage guidance for every supported environment: Codex, opencode, manual file-based use, and other agents. Environment-specific differences are limited to the install path and entry command; the workflow itself is identical everywhere.

## Common Entry Flow

Every environment enters the package the same way:

1. `skills/linux-kernel-backport/SKILL.md` — package overview, Tier 0 files, when to use
2. `docs/mandatory-gate-checklist.md` — gate checklist
3. `skills/orchestrator/SKILL.md` — state detection and routing

New tasks start with `skills/requirement-clarification/SKILL.md` - read-only reconnaissance plus the pre-flight checklist, recorded in `.backport/task-brief.md`; if anything is unresolved, ask the user and wait before touching the tree. Then let the orchestrator detect the current state per `docs/state-model.md` and choose the active stage. The workflow is automation-first: it proceeds by default, records checkpoints, and stops only at the true USER/ESCALATE decision points in `docs/policy/escalation.md`. For interrupted or partly landed work, route through `skills/resume-audit/SKILL.md` before other repository actions.

## Codex

### Install

From this repository:

```bash
./install.sh --codex
```

This installs the package at `$CODEX_HOME/skills/linux-kernel-backport` (default `~/.codex/skills/linux-kernel-backport`) and registers a user-level `SessionStart` hook in `$CODEX_HOME/hooks.json`. The hook injects a lightweight trigger card at session start and does not require project trust; the full entry guard is loaded only for an actual kernel backport task. Restart Codex after installing. Alternatively, tell Codex to follow the packaged instructions:

```text
Fetch and follow instructions from <repo-url>/docs/install-codex.md
```

### What Codex Will See

Codex discovers the package root and every stage skill under the `linux-kernel-backport:` namespace:

- `linux-kernel-backport:linux-kernel-backport` — package root
- `linux-kernel-backport:using-linux-kernel-backport` — entry guard
- `linux-kernel-backport:orchestrator` — orchestrator
- `linux-kernel-backport:resume-audit`, `linux-kernel-backport:merge-conflict-triage`, etc. — stage skills

The user-level hook applies to every Codex session. If you only want injection inside specific repositories, place the same `SessionStart` matcher group in each target project's `.codex/hooks.json`.

### Recommended Prompts

- `Use the linux-kernel-backport skill package in this repository to plan a backport for <bugfix or feature>.`
- `Use the repository's linux-kernel-backport orchestrator to infer the minimum patch chain for commit <sha>.`
- `Use the linux-kernel-backport package to triage this backport conflict conservatively and explain whether it needs prerequisite patches, manual adaptation, or re-implementation.`
- `Use linux-kernel-backport. Start from using-linux-kernel-backport, then the orchestrator, before doing anything else.`

### Notes

- the workflow is automation-first: proceed by default, record checkpoints, and stop only at true USER/ESCALATE points in `docs/policy/escalation.md`
- do not jump straight into a deep stage unless the task is already clearly in that stage
- when confidence rises too quickly, load `knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`
- for feature-series replay, also load `knowledge/playbooks/PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md`
- do not treat the package as advisory prose; the hard gates in `skills/linux-kernel-backport/SKILL.md` and `skills/orchestrator/SKILL.md` are meant to constrain execution

### Mechanical Tools

Use the tools as separate steps, not as one combined automation layer:

```bash
python3 tools/backport-preflight.py --repo . --baseline <target> --work <branch>
python3 tools/checkpoint-validate.py checkpoint.json --previous-state <state>
python3 tools/chain-manifest-lint.py chain.json
python3 tools/gate-evaluate.py --from EXECUTION_NOT_READY --to EXECUTION_READY evidence.json
python3 tools/validation-runner.py validation-matrix.json --output .backport/validation.json
python3 tools/backport-probe.py --repo . --base <ref> --series <patch> --output .backport/probe-0001.json
python3 tools/apply-runner.py --repo . --method git-am --patch patch.diff
python3 tools/apply-runner.py --repo . --method git-apply --patch patch.diff
python3 tools/apply-runner.py --repo . --method git-apply --3way --patch patch.diff
python3 tools/auto-apply.py --repo . --patch 0001-foo.patch --unit 0001 \
  --upstream ../mainline --build-cmd "make -j4"
python3 tools/state-ledger.py --repo . --write
# or limit the scan to a known baseline:
python3 tools/state-ledger.py --repo . --base <baseline> --write
python3 tools/checkpoint-compose.py --repo . --checkpoint .backport/checkpoint.json [--task-id <id>] [--current-unit <unit>] [--output .backport/checkpoint.json]
python3 tools/merge-state-guard.py --repo . --mode after-apply \
  --apply-result .backport/apply-0001.json --apply-result .backport/apply-0002.json
python3 tools/merge-state-guard.py --repo . --mode before-edit --conflict-record .backport/conflict-0001.json
python3 tools/handoff-state-validate.py --repo . --phase partial \
  --checkpoint .backport/checkpoint.json \
  --apply-result .backport/apply-0001.json --conflict-record .backport/conflict-0001.json
python3 tools/handoff-state-validate.py --repo . --phase final \
  --checkpoint .backport/checkpoint.json --validation-result .backport/validation.json \
  --apply-result .backport/apply-0001.json --conflict-record .backport/conflict-0001.json
python3 tools/public-surface-diff.py --base <target> --head <backport>
python3 tools/rule-match.py --path drivers/foo.c --text-file patch.txt
bk baseline-diff init
bk baseline-diff check drivers/net/ethernet/foo/
bk precommit-check
bk precommit-check --commit HEAD
python3 tools/symbol-lookup.py --repo . --symbol CPACR_ELx_E0POE
python3 tools/prereq-probe.py --repo . --patch patches/0012-foo.patch
python3 tools/commit-from-patch.py --patch patches/0017-foo.patch \
  --note "target lacks bad_area" --signoff "Name <email>" --write /tmp/msg.txt
python3 tools/upstream-diff-hint.py --repo . --mainline-root ../mainline \
  --path arch/arm64/kernel/signal.c
```

Each command has one responsibility and produces JSON facts. None of them replaces semantic review by the active stage skill.

Optional helper tools (use when they help; plain grep/git works too):

- **symbol-lookup** caches every lookup in `.backport/symbol-cache.json` - a repeated query costs one JSON read instead of another grep sweep. Add `--refresh` to force re-search.
- **prereq-probe** lists identifiers a patch references but the target tree does not define (missing-prerequisite candidates). Run it when an apply fails or before adapting.
- **commit-from-patch** builds the commit message from the patch header deterministically (strips `[PATCH n/m]`, keeps upstream body, appends notes + signoff). Use with `git commit -F` when `git am` is not possible.
- **upstream-diff-hint** compares one file between mainline and target, listing definitions unique to each side plus first divergence - use instead of reading both files repeatedly.
- **baseline-diff** records pre-existing compile diagnostics (`--arch` defaults to `arm64` on this arm64-first platform), then reports only new errors/warnings after each semantic unit. The baseline lives at `<tree>/.backport/baseline/baseline.json` and records tree identity, so a baseline recorded in another tree or under a different `.config` is flagged. A non-zero baseline build is usable; new errors or a failed post-change compile are not. Exit codes: 0 = no new errors, 1 = new errors or failed compile, 2 = usage/environment error.
- **precommit-check** checks staged or committed C/H changes for conflict markers and obvious duplicate definitions, prompts review of lock/resource exit paths, checks newer helper syntax against target headers, and verifies provenance in `--commit` mode. It does not prove semantic equivalence. Exit codes: 0 = passed (review warnings may remain), 1 = blocking failure, 2 = usage/environment error.

Key behavior notes:

- **apply-runner** defaults to `--method git-am` (commits with normalized subject, upstream author). Use `--method git-apply` to apply only; add `--3way` for a safer 3-way merge fallback.
- **auto-apply** is the mechanical first attempt per semantic unit (three-tier degradation; see `skills/merge-conflict-triage/SKILL.md` Automation First). It writes `.backport/auto-apply-NNNN.json` carrying `passed`/`returncode` alongside `status`, so the phase gates pair it exactly like an apply-runner result: supply every evidence file via `--apply-result` in attempt order, one conflict record per non-`applied` file. Pass `--unit <label>` so the ledger can name the semantic unit.
- **state-ledger** rebuilds the per-unit picture (attempts, outcomes, records bound, unpaired failures, landed-by-marker) from `.backport/` evidence + git history - read it when resuming or auditing instead of correlating evidence files by hand. It is a derived view: regenerate with `bk state-ledger --repo .` any time (`--write` drops a snapshot at `.backport/ledger.json`); never treat it as the source of truth (INV-3).
- **checkpoint-compose** refreshes the machine-readable checkpoint with current git and evidence anchors (`meta`, `dimensions`, `execution`). It is preferred over hand-maintaining multi-patch checkpoint state: read the latest checkpoint, merge ledger/task-brief/plan facts, and write a composed checkpoint for resume. It is still derived, not authoritative.
- **merge-state-guard** `--apply-result` is appendable: pass one per patch for batch analysis; the payload reports total and failed apply counts.
- **handoff-state-validate** supports `--phase partial` for mid-work stops (no validation required, blocked/landed pairing enforced, `PROCEED` outcome when all supplied evidence is paired) and `--phase final` for final delivery (requires `--validation-result`).
- **bisect safety**: for feature series, add a per-commit compile check to the validation matrix so every intermediate commit builds (`git rev-list --reverse <base>..HEAD | while read s; do git checkout -q $s && make CC=... -n >/dev/null || exit 1; done`) - future bisections depend on it
- **per-patch style gate**: `bk apply-runner … --checkpatch scripts/checkpatch.pl` runs checkpatch on every applied patch inside the evidence loop; only findings ABSENT from the original upstream patch fail the gate (upstream-inherited issues are recorded and allowed), attribution-marker line length is whitelisted, and a failed gate marks the apply evidence for rework
- **style gate**: `scripts/checkpatch.pl --no-signoff -f <changed files>` runs on any kernel tree and catches mechanical drift introduced during adaptation
- **validation-runner** presets replace hand-written matrices for the common checks: `bk validation-runner --repo . --preset tree-clean --preset sob-coverage --base-ref <baseline> --author "Name <email>" [--preset commit-count --expect-commits N] [--preset provenance --upstream ../upstream --expect-units N]` → canonical `.backport/validation-NNNN.json`. The provenance preset re-derives attribution honesty from git state: claimed upstream shas must exist in the upstream clone, verbatim replays match by stable patch-id and keep the upstream author, diverging content must disclose its adaptation, `Fixes:` tags must be real and titled correctly, units must not be squashed or double-claimed.

### CI-side final gate (external verification)

Agent-side tools can be skipped or their outputs forged by a lazy model; the end-to-end guarantee needs verification where the model has no hands. Run the final gate in CI:

- this repository: `.gitlab-ci.yml` re-runs the full guard suite on every push.
- vendor kernel trees: add a merge-request pipeline job that runs
  `bk ci-final-gate --repo . --base <baseline> --upstream <upstream-clone> --author "Name <email>" [--expect-commits N]`
  It re-derives tree-clean, commit-count, sob-coverage and provenance from repository state alone and blocks the merge on any finding.
- **fixes-chain**: `missing-fixups` mechanically lists upstream follow-up fixes whose fixed code the target carries (present candidates, user selects); `deps` gives the tag-derived prerequisite closure of one commit
- **deliver (Tier L)**: linear series with zero conflicts/prerequisites/subsystem spread may satisfy every gate row in one command: `bk deliver --repo . --base <sha> --author "Name <email>" --handoff ../handoff.md [--upstream <clone>]` - it runs validation presets, reconstructs apply facts from history, synthesizes the checkpoint and executes the full final gate; `--upstream` adds provenance verification. A plan-declared gate baseline pins `--base` (drift blocks), a declared tier C refuses the floor, and a declared tier L requires zero-conflict probe evidence. Anything adapted or conflicted belongs to Tier C instead
- **backport-probe** default output is `.backport/probe-NNNN.json` (auto-numbered); the payload is also written to stdout.

### Troubleshooting

**Skills not showing up**

1. Verify the install target: `ls -la "$CODEX_HOME/skills/linux-kernel-backport"`
2. Check the entry skill exists: `find "$CODEX_HOME/skills/linux-kernel-backport" -name SKILL.md`
3. Restart Codex

If skills appear twice, remove the older `skills/`-only symlink at `~/.agents/skills/linux-kernel-backport`; Codex scans both roots.

**Hook not firing**

1. Confirm `$CODEX_HOME/hooks.json` contains a `SessionStart` group whose command points at `hooks/session-start`.
2. Confirm the command is an absolute path that starts with `bash` on Unix (or uses `commandWindows` on Windows). User/project hooks only receive literal commands; plugin-scoped variables are not expanded.
3. Re-run `./install.sh --codex` to regenerate it.

The hook injects a short trigger card (`hooks/session-trigger-card.txt`): what tasks enter the package and which entry files to load. It does not inject the full entry skill text, so unrelated sessions pay only a small context cost; the complete guard is loaded from `skills/using-linux-kernel-backport/SKILL.md` when a task actually matches.

**Agent still skips the workflow**

If the model still jumps straight to file reads or `git am`, add an explicit user prompt:

```text
Use linux-kernel-backport. Start from using-linux-kernel-backport, then the orchestrator, before doing anything else.
```

With the user-level hook installed, this should only be needed as a fallback.

## opencode

### How opencode Discovers the Package

opencode scans configured skill directories for nested `SKILL.md` files. The package entry is `skills/linux-kernel-backport/SKILL.md`; stage skills under `skills/*/SKILL.md` are discovered as individual skills.

opencode automatically scans `~/.agents/skills/` and `~/.config/opencode/skills/`. If the package is installed into any of these, no extra configuration is needed.

### Install Options

**Option A: Global skill directory (recommended)**

```bash
git clone <repo-url> ~/.config/opencode/skills/linux-kernel-backport
```

All future opencode sessions automatically discover `linux-kernel-backport` and its stage sub-skills. Update with `git pull`. `./install.sh --opencode` does the same and is idempotent.

**Option B: symlink into ~/.agents**

```bash
git clone <repo-url> ~/.agents/linux-kernel-backport
mkdir -p ~/.agents/skills
ln -s ~/.agents/linux-kernel-backport ~/.agents/skills/linux-kernel-backport
```

**Option C: Open the repository directly in opencode**

If you already have the repository checked out, open it in opencode and it will use the `opencode.json` included in the repo (adds `skills.paths: ["."]`):

```bash
cd /path/to/linux-kernel-backport
opencode
```

The root `linux-kernel-backport` skill and all stage sub-skills are discovered.

### Trigger Prompt

```text
Use the linux-kernel-backport skill package. Start from skills/linux-kernel-backport/SKILL.md, then
docs/mandatory-gate-checklist.md, then skills/orchestrator/SKILL.md.
Keep the stage boundaries intact and use conservative backport reasoning.
If the work is inherited or partly landed, route through skills/resume-audit/SKILL.md
before other repository actions.
```

## Manual Usage (No Native Skill Loading)

Use this mode when your agent or workflow does not natively support skills but can read repository files or pasted instructions.

### Minimum Manual Load Order

Read these files in order:

1. `skills/linux-kernel-backport/SKILL.md`
2. `docs/mandatory-gate-checklist.md`
3. `docs/architecture.md`
4. `docs/knowledge-routing-map.md`
5. `skills/orchestrator/SKILL.md`

Then load the active stage skill and its linked knowledge files as needed.

### Manual Activation Prompts

```text
Use this repository as a self-contained linux-kernel-backport workflow. Start at skills/linux-kernel-backport/SKILL.md, then docs/mandatory-gate-checklist.md, then skills/orchestrator/SKILL.md. Route the task conservatively, load any linked rules/playbooks/templates plus any module profiles or close cases needed for the active stage, and do not treat compile success or resolved text conflicts as proof that the backport is correct.
```

For interrupted work or feature-series replay, prefer this stronger prompt:

```text
Use this repository as a self-contained linux-kernel-backport workflow. Start at skills/linux-kernel-backport/SKILL.md, then docs/mandatory-gate-checklist.md, then skills/orchestrator/SKILL.md. Because this is resumed or series-based backport work, begin with branch audit and landed-patch mapping before any merge, skip, manual adaptation, long-chain choice, or commit-message attribution decision.
```

### Manual Stage Escalation

After the orchestrator picks a stage:

1. open that stage skill under `skills/`
2. load its default knowledge files
3. load any dynamic rules or playbooks triggered by the task
4. load the matching module profile and any close case the stage calls for
5. use the relevant template to format output

### Manual Risk Control

If the reasoning starts sounding like any phrase in the anti-recklessness list in `knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`, go back to that playbook (and `PB-FEATURE-SERIES-REPLAY-DISCIPLINE.md` for interrupted or feature-series work) and reset the analysis.

## Other Agents

### Scope

This section covers CLI agents, wrappers, and custom systems that do not share Codex or opencode conventions but can still consume repository files.

### Integration Model

Treat this repository as a self-contained prompt-and-knowledge package:

- `skills/linux-kernel-backport/SKILL.md` is the repository-level entrypoint
- `skills/` contains the stage prompts
- `knowledge/rules/` contains trigger rules
- `knowledge/playbooks/` contains evidence standards
- `knowledge/templates/` contains output shapes
- `knowledge/modules/` contains subsystem profiles
- `knowledge/cases/` contains close precedents and reusable case records

### Minimal Integration Contract

Your agent integration should support:

- loading one root entry file
- loading additional files by relative path
- preserving stage boundaries
- using templates for output shape
- loading subsystem profiles and close precedents when the stage asks for them

### Suggested Wrapper Logic

1. load `skills/linux-kernel-backport/SKILL.md`
2. load `docs/mandatory-gate-checklist.md`
3. load `skills/orchestrator/SKILL.md`
4. let the orchestrator choose a stage
5. load the stage skill
6. load the stage's default knowledge
7. load dynamic rules and playbooks triggered by the task
8. load the matching module profile and any close case the stage calls for
9. render output using the stage template

### Suggested Generic Prompts

```text
Use this repository as a self-contained linux-kernel-backport skill package. Start from skills/linux-kernel-backport/SKILL.md, docs/mandatory-gate-checklist.md, and skills/orchestrator/SKILL.md, load the active stage and its linked rules/playbooks/templates plus any module profiles or close cases it calls for, and optimize for conservative semantic correctness rather than fast patch movement.
```

For interrupted work or series replay, strengthen it to:

```text
Use this repository as a self-contained linux-kernel-backport skill package. Start from skills/linux-kernel-backport/SKILL.md, docs/mandatory-gate-checklist.md, and skills/orchestrator/SKILL.md, and because this is resumed or patch-series work, require branch audit and landed-patch mapping before any merge, skip, adaptation choice, long-chain strategy choice, or commit-message attribution decision.
```

### Warnings

- do not flatten the whole repository into one huge prompt unless you must
- do not skip the orchestrator on ambiguous tasks
- do not treat playbooks as independent task entries; they are supporting guidance for active stages
- do not let the wrapper continue from "previous session summary" alone when the task is interrupted work; force the agent to re-establish branch state and patch mapping
