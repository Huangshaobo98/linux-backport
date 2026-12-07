# Installation

## Overview

This repository is designed to be portable. Everything needed to use the package lives inside this tree.

The repository entrypoint is:

- `skills/linux-kernel-backport/SKILL.md`

The workflow entrypoint is:

- `skills/orchestrator/SKILL.md`

## Supported Usage Modes

- Codex-style skill usage
- opencode-style skill usage
- manual usage with any agent that can read repository files
- generic usage with other CLI agents or custom wrappers

## Install Options

### Option 1: Use The Repository In Place

Clone the repository anywhere you want and point your agent workflow at the repository root.

Minimum read order:

1. `skills/linux-kernel-backport/SKILL.md`
2. `docs/mandatory-gate-checklist.md`
3. `skills/orchestrator/SKILL.md`

### Option 2: Copy Or Vendor The Repository Into Another Workspace

Copy the whole `linux-kernel-backport/` tree into another repository or workspace. Keep the internal directory structure unchanged.

Required top-level files and directories:

- `skills/linux-kernel-backport/SKILL.md`
- `ENTRYPOINT.md` (entry reference page)
- `skills/`
- `knowledge/`
- `docs/`

### Option 3: Symlink The Repository

If your local workflow supports symlinks, you can keep one canonical checkout and symlink it into your preferred skills directory or workspace.

### Option 4: Install Script For Codex

From this repository, run:

```bash
./install.sh --codex
```

This is the recommended path for Codex:

- installs the whole repository at `$CODEX_HOME/skills/linux-kernel-backport` (default `~/.codex/skills/linux-kernel-backport`), so the entry skill `skills/linux-kernel-backport/SKILL.md` and every stage skill are discoverable;
- writes `$CODEX_HOME/hooks.json` with a user-level `SessionStart` hook that injects a lightweight trigger card at session start; the full entry guard is loaded only for an actual kernel backport task.

Uninstall with:

```bash
./install.sh --uninstall-codex
```

See `docs/install-codex.md` and `docs/usage.md` for details.

## Portability Contract

For this repository to remain self-contained:

- keep the entry skill at `skills/linux-kernel-backport/SKILL.md`
- keep `ENTRYPOINT.md` at the repository root (entry reference page)
- keep all rules under `knowledge/rules/`
- keep all playbooks under `knowledge/playbooks/`
- keep all templates under `knowledge/templates/`
- keep all module profiles under `knowledge/modules/`
- keep all reusable case records under `knowledge/cases/`
- keep all stage skills under `skills/`

Do not make the package depend on files outside this repository if you want it to remain portable.

## Updating

To update a deployed copy:

1. pull or copy the latest repository contents
2. keep the directory layout unchanged
3. re-read `skills/linux-kernel-backport/SKILL.md` and `ENTRYPOINT.md` (entry reference) if the workflow changed materially

## Quick Validation

After installation, confirm that these files exist:

- `skills/linux-kernel-backport/SKILL.md`
- `ENTRYPOINT.md` (entry reference page)
- `skills/orchestrator/SKILL.md`
- `knowledge/playbooks/PB-BACKPORT-PITFALLS-AND-HEURISTICS.md`
- `knowledge/modules/README.md`
- `knowledge/cases/README.md`

If those files are present, the repository is structurally usable.
