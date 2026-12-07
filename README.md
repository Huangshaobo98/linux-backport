# Linux Kernel Backport Skill Package

[English](README.md) | [简体中文](README.zh-CN.md)

Linux kernel backport skill repository.

Repository URL:

`https://github.com/Huangshaobo98/linux-kernel-backport.git`

## Source, Author, and License

- Author / maintainer: Shaobo Huang <shaobohuang.1998@gmail.com>
- Official source: the GitHub repository above
- License: MIT (`SPDX-License-Identifier: MIT`). Use, modification, distribution, and commercial use are permitted; copies must retain the copyright and permission notice. No warranty.

---

## What This Repository Is

This is a Linux kernel backport skill repository. It keeps the stage skills, rules, playbooks, templates, and module profiles in one place so an agent can install it into its own skills directory and use it directly.

Use it when you need to:

- backport an upstream bugfix or feature to an older kernel tree
- infer the minimum necessary patch chain
- classify cherry-pick / `git am` / manual transplant conflicts
- run pre-merge gate, post-merge validation, and handoff workflows

It is not "some backport prompts for a model" — it is a workflow package with hard gates. For large patch series, resumed interrupted work, and target trees already polluted by earlier attempts, you must enter through the defined entrypoints and let the orchestrator route; verbally claiming "I used the linux-kernel-backport skill" is not enough.

Key hard gates in the current workflow:

- every new task must pass `requirement-clarification` first (read-only recon + pre-flight checklist; ambiguity means ask-and-wait)
- resumed, inherited, or partially landed backports must start with `resume-audit`
- feature-series replay that may hide shared framework debt must run `aggregate-conflict-probe` before execution

`aggregate-conflict-probe` is analysis-only. It is meant to surface conflict hotspots and forward-analysis chains early, not to justify landing one giant folded patch.

## Entrypoints

- Codex installation entrypoint: `./install.sh --codex` (installs to `~/.codex/skills/linux-kernel-backport`)
- Codex execution entrypoint: `linux-kernel-backport:linux-kernel-backport` -> `linux-kernel-backport:using-linux-kernel-backport` -> `linux-kernel-backport:orchestrator`
- opencode installation entrypoint: `~/.config/opencode/skills/linux-kernel-backport`
- opencode execution entrypoint: `skills/linux-kernel-backport/SKILL.md` -> `docs/mandatory-gate-checklist.md` -> `skills/orchestrator/SKILL.md`
- opencode auto-discovered from: `~/.agents/skills/`, `~/.config/opencode/skills/`

If your environment uses a different skills directory, use that directory instead, but keep the final directory name as `linux-kernel-backport` when possible.

## Let Codex Install Itself

Recommended: clone the repository locally, then run `./install.sh --codex`. The installer registers the skills and a user-level `SessionStart` hook in `$CODEX_HOME/hooks.json` (injects a lightweight trigger card at startup without requiring project trust).

Copy this prompt to Codex:

```text
Please clone https://github.com/Huangshaobo98/linux-kernel-backport.git, then run ./install.sh --codex from the repository root. If the target already exists, update it with git pull and re-run the installer. After installation, tell me the final path and verify that a package-entry SKILL.md exists under $CODEX_HOME/skills/linux-kernel-backport (find "$CODEX_HOME/skills/linux-kernel-backport" -name SKILL.md) and $CODEX_HOME/hooks.json contains a linux-kernel-backport SessionStart hook.
```

Codex does not depend on a `/linux-kernel-backport` slash command. After installation, Codex discovers these skills:

1. `linux-kernel-backport:linux-kernel-backport`
2. `linux-kernel-backport:using-linux-kernel-backport`
3. `linux-kernel-backport:orchestrator`
4. the remaining stage skills (for example `linux-kernel-backport:resume-audit`)

You can also give Codex a direct execution prompt:

```text
Use the linux-kernel-backport skill package installed from https://github.com/Huangshaobo98/linux-kernel-backport.git. Start from linux-kernel-backport:linux-kernel-backport, then linux-kernel-backport:using-linux-kernel-backport, then linux-kernel-backport:orchestrator. Keep the stage boundaries intact and use conservative backport reasoning.
```

## Let OpenCode Install Itself

Recommended: clone the repository locally, then run `./install.sh --opencode`. The installer creates a symlink at `~/.config/opencode/skills/linux-kernel-backport` when the repository is already local. opencode discovers skills natively, so no hook is needed; you can also open the repository directory directly — the included `opencode.json` declares `skills: ["./skills"]` and the skills appear automatically.

Copy this prompt to opencode:

```text
Please clone https://github.com/Huangshaobo98/linux-kernel-backport.git, then run ./install.sh --opencode from the repository root. If the target already exists, update it with git pull and re-run the installer. After installation, tell me the final path and verify that a package-entry SKILL.md exists under ~/.config/opencode/skills/linux-kernel-backport (find ~/.config/opencode/skills/linux-kernel-backport -name SKILL.md).
```

opencode does not depend on a `/linux-kernel-backport` slash command. After installation (or when opening the repository directly), opencode discovers these skills through its skill tool:

1. `linux-kernel-backport`
2. `orchestrator`
3. the remaining stage skills (for example `resume-audit`)

You can also give opencode a direct execution prompt:

```text
Use the linux-kernel-backport skill package. Start from skills/linux-kernel-backport/SKILL.md, then docs/mandatory-gate-checklist.md, then skills/orchestrator/SKILL.md. Keep the stage boundaries intact and use conservative backport reasoning. If the work is inherited or partly landed, route through skills/resume-audit/SKILL.md before other repository actions.
```

## Human Manual Installation

If a human is preparing the repository manually instead of asking the agent to install it, the recommended path is a normal clone:

```bash
git clone https://github.com/Huangshaobo98/linux-kernel-backport.git
cd linux-kernel-backport
```

Then read:

1. `docs/install.md`
2. `docs/usage.md`
3. `skills/linux-kernel-backport/SKILL.md`
4. `docs/mandatory-gate-checklist.md`
5. `skills/orchestrator/SKILL.md`

If you copy the repository into another workspace, keep these paths intact:

- `skills/linux-kernel-backport/` (package entry skill)
- `ENTRYPOINT.md` (entry reference page)
- `skills/`
- `knowledge/`
- `docs/`

## Plugin Packaging

- `.claude-plugin/plugin.json` — Claude Code plugin manifest
- `.claude-plugin/marketplace.json` — Claude Code marketplace entry
- `.codex-plugin/plugin.json` — Codex plugin manifest (`skills: ./skills/`)
- `.agents/plugins/marketplace.json` — Codex repository marketplace entry
- `opencode.json` — declares `skills: ["./skills"]` for OpenCode

## Quick Start

Once the repository is available:

- Codex: `./install.sh --codex`, then `linux-kernel-backport:using-linux-kernel-backport` -> `linux-kernel-backport:orchestrator`
- opencode: `./install.sh --opencode` or open the repository directly (auto-discovered via `opencode.json`)
- Human manual mode: read `docs/install.md` and `docs/usage.md` first

Then provide a task such as:

- `Backport commit abc1234 from mainline to this kernel tree`
- `Analyze the minimum patch chain needed for fixing CVE-2024-xxxxx`
- `Triage the merge conflict in drivers/net/foo.c`

## Repository Layout

- `SKILL.md`: single-skill package index used by skills.sh (points to the full entry)
- `skills/linux-kernel-backport/SKILL.md`: full package entry (inside the `skills/` plugin directory)
- `ENTRYPOINT.md`: entry reference page (execution entry is the orchestrator)
- `docs/state-model.md`: state machine (state/evidence-driven model)
- `docs/policy/invariants.md`: global invariants (INV-1 … INV-8)
- `docs/policy/escalation.md`: escalation policy and output format
- `docs/checkpoint-format.md`: machine-readable checkpoint record format
- `tools/backport-probe.py`: aggregate conflict probe tool (deterministic evidence)
- `tools/commit-msg-lint.py`: commit-message attribution checker
- `tools/backport-branch-audit.py`: resume-audit mechanical draft
- `tools/backport-absorbed.py`: absorbed-patch fast-screen (tiers marker / patch-id / file-overlap candidates; landing still needs real diff evidence)
- `tools/kb-find.py`: deterministic topic lookup for rules and module profiles
- `tools/validation-runner.py`: validation presets (tree-clean / sob-coverage / commit-count / provenance)
- `tools/baseline-diff.py`: compile baseline and new-diagnostic diff (JSON facts; arm64-first default)
- `tools/precommit-check.py`: pre-commit conflict, lock-path, syntax, and provenance checks (JSON facts)
- `tools/deliver.py`: one-command delivery floor for linear tasks (Tier L)
- `tools/ci-final-gate.py`: CI-side final gate (re-derives the machine checks outside the agent's control)
- `tools/publish-marks-scan.py`: facts-only inventory of marks to scrub before publishing a landed range
- `knowledge/playbooks/PB-BACKPORT-COMPILE-BASELINE.md`: compile baseline and config-coverage rules
- `knowledge/playbooks/PB-BACKPORT-SEMANTIC-REVIEW.md`: semantic-equivalence and lock/resource-path checklist
- `knowledge/playbooks/PB-BACKPORT-CONFLICT-PATTERNS.md`: conflict classification and handling order
- `skills/orchestrator/`: state detection and routing
- `skills/*/`: stage skills (each closes one state gap)
- `knowledge/rules/`: trigger rules and escalation conditions
- `knowledge/playbooks/`: analysis guidance and evidence bars
- `knowledge/templates/`: standardized output templates (incl. checkpoint)
- `knowledge/modules/`: subsystem-specific backport profiles
- `knowledge/cases/`: precedent library (ships empty by design: concrete porting records are maintainer-internal and never routed)
- `docs/`: installation, usage, architecture, and knowledge routing

## Workflow (State-Driven)

The system does not follow a fixed phase order. The orchestrator detects eight state dimensions (requirements / source / branch audit / chain / framework / execution readiness / merge / validation), reports what evidence is missing, and routes to the one skill that closes the gap.

The state machine is defined in `docs/state-model.md`. Global invariants are in `docs/policy/invariants.md`.

Key hard gates:

- resumed, inherited, or partially landed backports must start with `resume-audit` (BRANCH_UNTRUSTED → BRANCH_AUDITED)
- feature-series replay that may hide shared framework debt must run `aggregate-conflict-probe` (FRAMEWORK_UNCERTAIN → FRAMEWORK_CLOSED)
- when a potentially long chain appears, force an explicit user choice between local minimum adaptation and upstream-chain pursuit
- apply failure is not skippable (INV-2), compile success is not correctness (INV-1), repository state beats narrative (INV-3)

See `docs/state-model.md` for the full model.

## Further Reading

- `docs/install.md`
- `docs/usage.md`
- `docs/state-model.md`
- `docs/policy/invariants.md`
- `docs/policy/escalation.md`
- `docs/checkpoint-format.md`
- `docs/architecture.md`
- `docs/knowledge-routing-map.md`
- `docs/examples.md`
