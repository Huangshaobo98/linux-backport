#!/usr/bin/env python3
"""baseline-diff: compile-baseline capture and new-diagnostic diff.

Records the pre-existing compiler diagnostics of the target tree so a
backport can prove that diagnostics seen after landing each semantic
unit are new (introduced by the backport) rather than inherited.

Mechanical evidence only: it separates pre-existing diagnostics from
new ones; it does not establish semantic correctness or runtime
behavior. A non-zero baseline build is usable; a new error, or a
post-change compile that fails without extractable error lines, is not.

Usage (the tree is the current directory):
  bk baseline-diff init                          # record the baseline
  bk baseline-diff check drivers/net/.../foo/    # diff after one unit
  bk baseline-diff check                         # whole-tree final diff

The baseline lives at <tree>/.backport/baseline/baseline.json
(--base-dir overrides) and records the tree path and .config hash, so
`check` flags a baseline recorded in another tree or under a different
configuration.

Exit code: 0 = no new errors (new warnings may be listed); 1 = new
errors or a failed compile; 2 = usage or environment error.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

WARNING_LINE_RE = re.compile(r"warning:.*\[-W")


def die(msg):
    print(f"baseline-diff: {msg}", file=sys.stderr)
    sys.exit(2)


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True)
    except OSError as e:
        die(f"cannot run {cmd[0]}: {e}")


def require_tree():
    if not (os.path.isfile("Makefile") and os.path.isdir("kernel")):
        die("current directory is not a kernel source tree")


def tree_identity():
    head = run(["git", "rev-parse", "HEAD"])
    config_sha = None
    if os.path.isfile(".config"):
        with open(".config", "rb") as f:
            config_sha = hashlib.sha256(f.read()).hexdigest()
    return {
        "tree": os.path.realpath(os.getcwd()),
        "git_head": head.stdout.strip() if head.returncode == 0 else None,
        "config_sha256": config_sha,
    }


def collect(arch, jobs, scope):
    cmd = ["make", f"ARCH={arch}", f"-j{jobs}"]
    if scope:
        scope = f"{scope.rstrip('/')}/"
        cmd.append(scope)
        label = scope
    else:
        label = "whole tree"
    print(f"==> compile scope: {label} (ARCH={arch} -j{jobs})", file=sys.stderr)
    proc = run(cmd)
    log = proc.stdout + proc.stderr
    errors = sorted({ln.strip() for ln in log.splitlines() if "error:" in ln})
    warnings = sorted(
        {ln.strip() for ln in log.splitlines() if WARNING_LINE_RE.search(ln)}
    )
    return proc.returncode, errors, warnings


def base_dir_for(args):
    return os.path.abspath(args.base_dir or os.path.join(".backport", "baseline"))


def cmd_init(args):
    require_tree()
    base_dir = base_dir_for(args)
    os.makedirs(base_dir, exist_ok=True)
    if not os.path.isfile(".config"):
        print(
            f"==> no .config found; generating defconfig for {args.arch}",
            file=sys.stderr,
        )
        if run(["make", f"ARCH={args.arch}", "defconfig"]).returncode != 0:
            die("defconfig generation failed")
    compile_rc, errors, warnings = collect(args.arch, args.jobs, "")
    if compile_rc != 0:
        print(
            f"note: baseline compile exited {compile_rc}; "
            "captured diagnostics remain usable",
            file=sys.stderr,
        )
    baseline = {"tool": "baseline-diff", "action": "init"}
    baseline.update(tree_identity())
    baseline.update(
        {
            "arch": args.arch,
            "jobs": args.jobs,
            "errors": errors,
            "warnings": warnings,
            "compile_rc": compile_rc,
        }
    )
    baseline_file = os.path.join(base_dir, "baseline.json")
    with open(baseline_file, "w", encoding="utf-8") as f:
        json.dump(baseline, f, indent=2)
        f.write("\n")
    payload = {
        "tool": "baseline-diff",
        "action": "init",
        "arch": args.arch,
        "jobs": args.jobs,
        "base_dir": base_dir,
        "baseline_file": baseline_file,
        "baseline_errors": len(errors),
        "baseline_warnings": len(warnings),
        "compile_rc": compile_rc,
        "ok": True,
        "facts_only": True,
    }
    print(json.dumps(payload, indent=2))
    return 0


def cmd_check(args):
    require_tree()
    base_dir = base_dir_for(args)
    baseline_file = os.path.join(base_dir, "baseline.json")
    if not os.path.isfile(baseline_file):
        die(
            f"baseline not found at {baseline_file}; "
            "run 'bk baseline-diff init' first"
        )
    with open(baseline_file, encoding="utf-8") as f:
        baseline = json.load(f)
    compile_rc, errors, warnings = collect(args.arch, args.jobs, args.scope or "")
    new_errors = sorted(set(errors) - set(baseline.get("errors", [])))
    new_warnings = sorted(set(warnings) - set(baseline.get("warnings", [])))
    identity = tree_identity()
    identity_warnings = []
    if baseline.get("tree") != identity["tree"]:
        identity_warnings.append(
            "baseline was recorded in a different tree/worktree: "
            f"{baseline.get('tree')}"
        )
    if baseline.get("config_sha256") != identity["config_sha256"]:
        identity_warnings.append(
            "baseline was recorded under a different .config; "
            "consider re-running init"
        )
    ok = not new_errors and compile_rc == 0
    payload = {
        "tool": "baseline-diff",
        "action": "check",
        "scope": args.scope,
        "arch": args.arch,
        "compile_rc": compile_rc,
        "new_errors": new_errors,
        "new_warnings": new_warnings,
        "identity_warnings": identity_warnings,
        "ok": ok,
        "facts_only": True,
    }
    print(json.dumps(payload, indent=2))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="baseline-diff",
        description="Record a compile baseline and diff new diagnostics.",
    )
    sub = ap.add_subparsers(dest="action", required=True)

    p_init = sub.add_parser(
        "init", help="compile the whole tree and save baseline diagnostics"
    )
    p_init.add_argument(
        "--arch",
        default="arm64",
        help="target architecture (default: arm64; this platform is arm64-first)",
    )
    p_init.add_argument(
        "--jobs",
        type=int,
        default=os.cpu_count() or 1,
        help="parallel build jobs (default: cpu count)",
    )
    p_init.add_argument(
        "--base-dir",
        default=None,
        help="baseline directory (default: <tree>/.backport/baseline)",
    )
    p_init.set_defaults(func=cmd_init)

    p_check = sub.add_parser(
        "check", help="compile and compare against the baseline"
    )
    p_check.add_argument(
        "scope",
        nargs="?",
        default=None,
        help="tree subdirectory to compile (e.g. drivers/net/ethernet/foo/)",
    )
    p_check.add_argument(
        "--arch",
        default="arm64",
        help="target architecture (default: arm64; this platform is arm64-first)",
    )
    p_check.add_argument(
        "--jobs",
        type=int,
        default=os.cpu_count() or 1,
        help="parallel build jobs (default: cpu count)",
    )
    p_check.add_argument(
        "--base-dir",
        default=None,
        help="baseline directory (default: <tree>/.backport/baseline)",
    )
    p_check.set_defaults(func=cmd_check)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
