#!/usr/bin/env bash
# install.sh — register linux-kernel-backport for Codex or opencode
# Usage:
#   ./install.sh --codex          # install Codex skills + session-start hook
#   ./install.sh --uninstall-codex  # remove Codex skill symlink/clone + hook
#   ./install.sh --opencode       # install into opencode skill directory
#   ./install.sh --uninstall-opencode  # remove opencode skill symlink/clone

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
MARKER="linux-kernel-backport-session-start"
OPENCODE_SKILLS="${HOME}/.config/opencode/skills/linux-kernel-backport"
CODEX_HOME_DIR="${CODEX_HOME:-${HOME}/.codex}"
CODEX_SKILLS="${CODEX_HOME_DIR}/skills/linux-kernel-backport"
CODEX_HOOKS_JSON="${CODEX_HOME_DIR}/hooks.json"
CODEX_HOOK_COMMAND="bash \"${SCRIPT_DIR}/hooks/session-start\""
CODEX_HOOK_STATUS="${MARKER}"
if command -v cygpath >/dev/null 2>&1; then
  WINDOWS_SCRIPT_DIR="$(cygpath -w "${SCRIPT_DIR}")"
else
  WINDOWS_SCRIPT_DIR="${SCRIPT_DIR}"
fi
CODEX_HOOK_COMMAND_WINDOWS="\"${WINDOWS_SCRIPT_DIR}\\hooks\\run-hook.cmd\" session-start"

# ── helpers ──────────────────────────────────────────────────────────────────

die() { echo "error: $*" >&2; exit 1; }

require_python() {
  python3 -c "import json, sys" 2>/dev/null || die "python3 with json module required"
}

# ── shared skill-directory helpers ───────────────────────────────────────────

install_skill_dir() {
  local dest="$1"
  mkdir -p "$(dirname "$dest")"
  if [ -L "$dest" ]; then
    echo "already installed (symlink): $dest"
    return 0
  fi
  if [ -d "$dest" ]; then
    echo "updating: $dest"
    git -C "$dest" pull --ff-only 2>/dev/null || echo "pull failed; leaving existing directory"
    return 0
  fi
  # If this repo is a checkout, symlink rather than clone again
  if [ -d "$SCRIPT_DIR/.git" ]; then
    ln -s "$SCRIPT_DIR" "$dest"
    echo "installed symlink: $dest -> $SCRIPT_DIR"
  else
    REPO_URL=$(git -C "$SCRIPT_DIR" remote get-url origin 2>/dev/null || true)
    if [ -n "$REPO_URL" ]; then
      git clone "$REPO_URL" "$dest"
      echo "installed clone: $dest"
    else
      # No git metadata at all (e.g. a tarball/zip download): copy the
      # tree and mark it so --uninstall-* can safely remove it again.
      cp -a "$SCRIPT_DIR" "$dest"
      touch "$dest/.linux-kernel-backport-managed-install"
      echo "installed copy (source has no git metadata): $dest"
    fi
  fi
}

uninstall_skill_dir() {
  local dest="$1"
  if [ -L "$dest" ]; then
    rm "$dest"
    echo "removed symlink: $dest"
  elif [ -d "$dest" ] && [ -f "$dest/.linux-kernel-backport-managed-install" ]; then
    rm -rf "$dest"
    echo "removed managed copy: $dest"
  elif [ -d "$dest" ]; then
    echo "directory exists but is not a symlink: $dest"
    echo "remove manually if desired"
  else
    echo "nothing to uninstall (not found: $dest)"
  fi
}

# ── bk convenience symlink ───────────────────────────────────────────────────

install_bk_link() {
  local bin_dir="${HOME}/.local/bin"
  mkdir -p "$bin_dir"
  ln -sfn "${SCRIPT_DIR}/bk" "${bin_dir}/bk"
  echo "installed: ${bin_dir}/bk -> ${SCRIPT_DIR}/bk"
}

uninstall_bk_link() {
  local link="${HOME}/.local/bin/bk"
  if [ -L "$link" ]; then
    rm "$link"
    echo "removed: $link"
  fi
}

# ── opencode install ─────────────────────────────────────────────────────────

do_install_opencode() {
  install_skill_dir "$OPENCODE_SKILLS"
  install_bk_link
}

do_uninstall_opencode() {
  uninstall_skill_dir "$OPENCODE_SKILLS"
  uninstall_bk_link
}

# ── codex install ────────────────────────────────────────────────────────────

do_install_codex_hooks() {
  require_python
  mkdir -p "$CODEX_HOME_DIR"

  python3 - "$CODEX_HOOKS_JSON" "$CODEX_HOOK_COMMAND" "$CODEX_HOOK_COMMAND_WINDOWS" "$CODEX_HOOK_STATUS" <<'PYEOF'
import json, os, sys

hooks_path, hook_command, hook_command_windows, marker = sys.argv[1:5]

cfg = {}
if os.path.exists(hooks_path):
    with open(hooks_path) as f:
        cfg = json.load(f)

hooks = cfg.setdefault("hooks", {})
session_hooks = hooks.setdefault("SessionStart", [])

for group in session_hooks:
    for handler in group.get("hooks", []):
        if handler.get("statusMessage") == marker or marker in handler.get("command", ""):
            print(f"already installed in {hooks_path}")
            sys.exit(0)

entry = {
    "type": "command",
    "command": hook_command,
    "statusMessage": marker,
}
if hook_command_windows:
    entry["commandWindows"] = hook_command_windows

session_hooks.append({"hooks": [entry]})

with open(hooks_path, "w") as f:
    json.dump(cfg, f, indent=2)
    f.write("\n")

print(f"installed Codex hook in {hooks_path}")
PYEOF
}

do_uninstall_codex_hooks() {
  require_python
  [ -f "$CODEX_HOOKS_JSON" ] || { echo "nothing to uninstall (hooks.json not found)"; return 0; }

  python3 - "$CODEX_HOOKS_JSON" "$CODEX_HOOK_STATUS" <<'PYEOF'
import json, sys

hooks_path, marker = sys.argv[1], sys.argv[2]

with open(hooks_path) as f:
    cfg = json.load(f)

hooks = cfg.get("hooks", {})
session_hooks = hooks.get("SessionStart", [])
removed = 0
kept_groups = []

for group in session_hooks:
    handlers = group.get("hooks", [])
    kept = [
        handler for handler in handlers
        if not (handler.get("statusMessage") == marker
                or marker in handler.get("command", ""))
    ]
    removed += len(handlers) - len(kept)
    if kept:
        group["hooks"] = kept
        kept_groups.append(group)
    # a group that held only our handler disappears; a shared group keeps
    # every unrelated handler

session_hooks[:] = kept_groups

if not session_hooks:
    hooks.pop("SessionStart", None)
if not hooks:
    cfg.pop("hooks", None)

if removed:
    with open(hooks_path, "w") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    print(f"uninstalled Codex hook from {hooks_path}")
else:
    print("hook not found, nothing removed")
PYEOF
}

do_install_codex() {
  install_skill_dir "$CODEX_SKILLS"
  do_install_codex_hooks
  install_bk_link
}

do_uninstall_codex() {
  do_uninstall_codex_hooks
  uninstall_skill_dir "$CODEX_SKILLS"
  uninstall_bk_link
}

# ── main ──────────────────────────────────────────────────────────────────────

case "${1:-}" in
  --codex)              do_install_codex ;;
  --uninstall-codex)    do_uninstall_codex ;;
  --opencode)           do_install_opencode ;;
  --uninstall-opencode) do_uninstall_opencode ;;
  *)
    echo "usage: $0 [--codex | --uninstall-codex | --opencode | --uninstall-opencode]" >&2
    exit 1
    ;;
esac
