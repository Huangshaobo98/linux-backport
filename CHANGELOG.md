# Changelog

Public release notes for the linux-backport skill package. Each release is
also tagged in git.

## [3.0.1] - 2026-12-07

### Changed

- skills.sh now lists the package once via a root `SKILL.md` index.
- Public documentation and templates are English-only; Chinese usage
  guidance stays in `README.zh-CN.md`.

## [3.0.0] - 2026-12-07

### Changed

- Renamed the package and skill IDs to `linux-kernel-backport`.
- Added plugin manifests for Claude Code, Codex, and OpenCode.
- The entry skill now lives at `skills/linux-kernel-backport/SKILL.md`.

## [2.4.14] - 2026-12-07

### Changed

- README documents the author, official source, and MIT license terms.
- `CONTRIBUTING.md` added; contributions are inbound = outbound MIT.

## [2.4.13] - 2026-12-07

### Changed

- Public documentation no longer carries internal release history.

## [2.4.12] - 2026-12-07

### Fixed

- The alternative apply helper now requires an approved plan before editing.
- The delivery checkpoint states which parts were re-verified.

## [2.4.11] - 2026-12-07

### Fixed

- Uninstalling the Codex hook no longer removes unrelated SessionStart handlers.
- The apply helper verifies that the worktree was actually restored.
- Git excludes are written per worktree instead of to shared configuration.

## [2.4.10] - 2026-12-07

### Changed

- The catalog description is now one clean English paragraph.

## [2.4.9] - 2026-12-07

### Fixed

- Conflict resolution refuses `.git` paths and symlink targets.
- Multi-model consensus requires user approval before sending repository data.

## [2.4.8] - 2026-12-07

### Fixed

- Build commands no longer use a shell-injection-prone invocation.
- Kernel reproducers are documented to run in an isolated environment.

## [2.4.7] - 2026-12-07

### Changed

- The published package ships only the runtime skill; development tests stay internal.
- Dirty-tree recovery stops and asks instead of reverting user changes.

## [2.4.6] - 2026-12-07

### Fixed

- Public snapshot pushes replace the derived history instead of failing as non-fast-forward.
