#!/usr/bin/env python3
"""precommit-check: mechanical pre-commit checks for C/H backport changes.

Runs the non-semantic checks a backport unit should pass before it is
committed: conflict markers left in the change, lock/unlock balance
prompts, return/goto added in files that take locks, newer helper syntax
the target headers do not provide, obvious duplicate definitions, and -
in --commit mode - the commit-message attribution contract via
commit-msg-lint.

Facts only: every finding is a mechanical prompt; none of them proves
semantic equivalence. WARN-level findings are advisory and do not fail
the run.

Usage:
  bk precommit-check                      # inspect the staged C/H changes
  bk precommit-check --commit HEAD        # inspect an existing commit

Exit code: 0 = passed (review warnings may remain); 1 = blocking
failure; 2 = usage or environment error.
"""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

LOCK_RE = re.compile(
    r"\b(mutex_lock|spin_lock|read_lock|write_lock|"
    r"down_read|down_write|down_interruptible)\s*\("
)
UNLOCK_RE = re.compile(
    r"\b(mutex_unlock|spin_unlock|read_unlock|write_unlock|"
    r"up_read|up_write|up)\s*\("
)
CONFLICT_RE = re.compile(r"^(<<<<<<<|=======$|>>>>>>>)")
RETURN_GOTO_RE = re.compile(r"\b(?:return|goto)\b")
DEF_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_ \t*]*\b([a-z_][A-Za-z0-9_]*)\s*\(")

KEYWORDS = [
    "guard", "scoped_guard", "__free", "DEFINE_FREE", "dev_err_probe",
    "sysfs_emit", "str_enable_disable", "str_on_off", "str_yes_no",
]

MESSAGE_LINT = Path(__file__).resolve().parent / "commit-msg-lint.py"


def die(msg):
    print(f"precommit-check: {msg}", file=sys.stderr)
    sys.exit(2)


def run(cmd, input_text=None):
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, input=input_text
        )
    except OSError as e:
        die(f"cannot run {cmd[0]}: {e}")


def added_lines_by_file(diff_text):
    result = {}
    current = None
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
            result.setdefault(current, [])
        elif line.startswith("+") and not line.startswith("+++"):
            if current is not None:
                result[current].append(line[1:])
    return result


def blob_for(file, mode, commit):
    spec = f":{file}" if mode == "staged" else f"{commit}:{file}"
    proc = run(["git", "show", spec])
    return proc.stdout if proc.returncode == 0 else None


def symbol_in_tree(keyword, mode, commit):
    pattern = rf"(^|[^[:alnum:]_]){keyword}[[:space:]]*[(=]"
    if mode == "staged":
        cmd = ["git", "grep", "--cached", "-E", pattern, "--", "include/linux/*.h"]
    else:
        cmd = ["git", "grep", "-E", pattern, commit, "--", "include/linux/*.h"]
    return run(cmd).returncode == 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="precommit-check",
        description=(
            "Mechanical pre-commit checks for staged or committed C/H changes."
        ),
    )
    ap.add_argument(
        "--commit",
        metavar="COMMIT",
        default=None,
        help="inspect an existing commit instead of the staged changes",
    )
    args = ap.parse_args(argv)

    toplevel = run(["git", "rev-parse", "--show-toplevel"])
    if toplevel.returncode != 0:
        die("not inside a git repository")

    mode = "commit" if args.commit else "staged"
    commit = None
    if mode == "commit":
        resolved = run(
            ["git", "rev-parse", "--verify", "--quiet", f"{args.commit}^{{commit}}"]
        )
        if resolved.returncode != 0:
            die(f"unknown commit: {args.commit}")
        commit = resolved.stdout.strip()
        diff_text = run(["git", "show", args.commit]).stdout
        files_out = run(
            ["git", "show", "--name-only", "--format=", "--diff-filter=ACM",
             args.commit]
        ).stdout
    else:
        diff_text = run(["git", "diff", "--cached"]).stdout
        files_out = run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"]
        ).stdout
    files = [f for f in files_out.splitlines() if re.search(r"\.[ch]$", f)]

    if mode == "staged" and not diff_text.strip():
        die("staged area is empty; run git add first")

    added = added_lines_by_file(diff_text)
    added_flat = [ln for lines in added.values() for ln in lines]

    fail = []
    warn = []

    conflict_markers = {}
    for f in files:
        content = blob_for(f, mode, commit)
        if content is None:
            continue
        hits = [
            f"{n}:{ln}"
            for n, ln in enumerate(content.splitlines(), 1)
            if CONFLICT_RE.match(ln)
        ]
        if hits:
            conflict_markers[f] = hits
    if conflict_markers:
        fail.append("conflict-markers")

    locks = sum(1 for ln in added_flat if LOCK_RE.search(ln))
    unlocks = sum(1 for ln in added_flat if UNLOCK_RE.search(ln))
    lock_balance = {"locks": locks, "unlocks": unlocks}
    if locks != unlocks:
        warn.append("lock-balance")

    return_goto = {}
    for f in files:
        content = blob_for(f, mode, commit)
        if content is None or not LOCK_RE.search(content):
            continue
        hits = [ln for ln in added.get(f, []) if RETURN_GOTO_RE.search(ln)]
        if hits:
            return_goto[f] = hits
    if return_goto:
        warn.append("lock-paths")

    missing_symbols = []
    provided_symbols = []
    for kw in KEYWORDS:
        kw_re = re.compile(rf"\b{re.escape(kw)}\s*\(")
        if not any(kw_re.search(ln) for ln in added_flat):
            continue
        if symbol_in_tree(kw, mode, commit):
            provided_symbols.append(kw)
        else:
            missing_symbols.append(kw)
    if missing_symbols:
        fail.append("missing-symbols")

    duplicates = {}
    for f in files:
        if not f.endswith(".c"):
            continue
        content = blob_for(f, mode, commit)
        if content is None:
            continue
        names = []
        for ln in content.splitlines():
            if ln.rstrip().endswith(";"):
                continue
            m = DEF_RE.match(ln)
            if m:
                names.append(m.group(1))
        dups = sorted(n for n, c in Counter(names).items() if c > 1)
        if dups:
            duplicates[f] = dups
    if duplicates:
        warn.append("duplicate-definitions")

    provenance = None
    if mode == "commit":
        message = run(["git", "show", "-s", "--format=%B", args.commit]).stdout
        lint = run(
            [sys.executable, str(MESSAGE_LINT), "--json", "-"],
            input_text=message,
        )
        try:
            lint_json = json.loads(lint.stdout)
        except json.JSONDecodeError:
            die("commit attribution checker failed to produce JSON")
        provenance = {
            "ok": bool(lint_json.get("ok")),
            "violations": lint_json.get("violations", []),
            "advisories": lint_json.get("advisories", []),
        }
        if not provenance["ok"]:
            fail.append("provenance")

    ok = not fail
    payload = {
        "tool": "precommit-check",
        "mode": mode,
        "commit": commit,
        "repo": toplevel.stdout.strip(),
        "c_h_files": files,
        "fail": fail,
        "warn": warn,
        "conflict_markers": conflict_markers,
        "lock_balance": lock_balance,
        "return_goto": return_goto,
        "missing_symbols": missing_symbols,
        "provided_symbols": provided_symbols,
        "duplicate_definitions": duplicates,
        "provenance": provenance,
        "ok": ok,
        "facts_only": True,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
