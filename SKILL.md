---
name: linux-kernel-backport
description: "Use when backporting Linux kernel fixes or feature series to an older tree: patch-series replay, cherry-pick/git-am conflict triage, prerequisite-chain analysis, landed-backport validation, and delivery gates. Ships local validation tools, a publication-readiness inventory for landed vendor ranges, and an optional installer. Not for forward-port work or generic Git conflicts unrelated to kernel backports."
license: MIT
metadata:
  version: 3.0.1
---

# Linux Kernel Backport

This is the package index skill used by single-skill installers such as
skills.sh. The full entry is `skills/linux-kernel-backport/SKILL.md`; load it
first, then `docs/mandatory-gate-checklist.md` and
`skills/orchestrator/SKILL.md`.

The package also ships plugin manifests for Claude Code (`.claude-plugin/`),
Codex (`.codex-plugin/` and `.agents/plugins/`), and an `opencode.json`
skills path for OpenCode. All of them point at the same `skills/` tree.
