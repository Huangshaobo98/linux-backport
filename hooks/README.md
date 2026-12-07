# Hook Files

This directory contains the session-start injection used by the Codex installer.

- `session-start` — the hook body. It emits `SessionStart` JSON with `additionalContext` containing a lightweight trigger card; the full entry guard is loaded only when the task is an actual kernel backport workflow.
- `run-hook.cmd` — cross-platform launcher used by Codex `commandWindows` on Windows.

For Codex, run:

```bash
./install.sh --codex
```

The installer writes `$CODEX_HOME/hooks.json` with a `bash <repo>/hooks/session-start` command (plus `commandWindows` pointing at `run-hook.cmd`).
