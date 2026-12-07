# Installing Linux Kernel Backport for Codex

Enable `linux-kernel-backport` in Codex via native skill discovery and install the session-start hook so the `using-linux-kernel-backport` entry guard is injected at session start.

## Prerequisites

- Git
- Codex CLI (hooks support is stable in Codex 0.129+; verified with 0.147.0)

## Quick Install

From this repository:

```bash
./install.sh --codex
```

By default this:

1. installs the whole repository at `$CODEX_HOME/skills/linux-kernel-backport` (a symlink when run from a checkout, a clone when only a remote URL is known, and a managed copy for sources without git metadata such as a tarball download; uninstall removes managed copies), so both the root `skills/linux-kernel-backport/SKILL.md` and all stage skills are discovered;
2. writes `$CODEX_HOME/hooks.json` with a `SessionStart` hook that injects a lightweight `linux-kernel-backport` trigger card on every new session.

`CODEX_HOME` defaults to `~/.codex`. Set it explicitly to test or use a non-default home:

```bash
CODEX_HOME=/path/to/codex-home ./install.sh --codex
```

Then restart Codex so skill discovery picks up the new files.

## What Codex Will See

After installation, Codex discovers:

- `linux-kernel-backport:linux-kernel-backport` — package root skill
- `linux-kernel-backport:using-linux-kernel-backport` — session-start entry guard
- `linux-kernel-backport:orchestrator` — workflow orchestrator
- the remaining stage skills under the same `linux-kernel-backport:` namespace

The hook is written to `$CODEX_HOME/hooks.json` (user level), so it does **not** depend on the current project being trusted. Project-level `.codex/hooks.json` is also supported, but Codex only loads it for trusted projects.

Because the hook is user-level, it injects only a lightweight trigger card at the start of every Codex session. The card explicitly excludes skill-package maintenance, documentation/research review, and generic branch audits. If you prefer project-scoped injection, put the same `SessionStart` matcher group in the target project's `.codex/hooks.json` instead.

If you previously installed the older `skills/`-only symlink at `~/.agents/skills/linux-kernel-backport`, remove it before running the installer. Codex scans both `~/.agents/skills` and `$CODEX_HOME/skills`, so leaving both in place shows the same skills twice.

## Verify

```bash
find "$CODEX_HOME/skills/linux-kernel-backport" -name SKILL.md
python3 -m json.tool "$CODEX_HOME/hooks.json"
```

The hooks file should contain a `SessionStart` command pointing at `hooks/session-start` with `statusMessage: "linux-kernel-backport-session-start"`.

Then start a new Codex session and ask for a backport or interrupted-backport audit. The first workflow step should route through `linux-kernel-backport/skills/orchestrator/SKILL.md` (via `using-linux-kernel-backport` when the hook is active).

## Manual Alternative

If you do not want to run the installer:

```bash
mkdir -p "$CODEX_HOME/skills"
ln -s /absolute/path/to/linux-kernel-backport "$CODEX_HOME/skills/linux-kernel-backport"
```

Then create `$CODEX_HOME/hooks.json` with a `SessionStart` matcher group whose command is:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash /absolute/path/to/linux-kernel-backport/hooks/session-start",
            "statusMessage": "linux-kernel-backport-session-start"
          }
        ]
      }
    ]
  }
}
```

On Windows, add `commandWindows` pointing at `hooks/run-hook.cmd`.

## Updating

```bash
./install.sh --codex
```

The installer is idempotent: an existing symlink is left in place, and an existing directory is updated with `git pull --ff-only`. Re-run it after pulling this repository.

## Uninstalling

```bash
./install.sh --uninstall-codex
```

This removes the `linux-kernel-backport` skill directory and the `linux-kernel-backport-session-start` hook group from `$CODEX_HOME/hooks.json`. Other hooks you may have configured are preserved.
