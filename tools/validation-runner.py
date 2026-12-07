#!/usr/bin/env python3
"""Run an explicit validation matrix (or built-in presets) and report facts.

Safety: a matrix is executable input. Checks run with your user's
environment and permissions; only load matrices you trust, and review the
commands in a matrix that came from an untrusted repository.

Two input modes:

1. Matrix file (positional argument): a JSON object with a 'checks' array;
   see --help for the example matrix.

2. Presets (--preset, repeatable): built-in mechanical checks, no matrix
   file needed:
     tree-clean    git status --porcelain must be empty
     commit-count  git rev-list --count <base-ref>..HEAD
                   (--expect-commits N optionally pins the number)
     sob-coverage  every commit in <base-ref>..HEAD carries --author's
                   Signed-off-by
     provenance    every commit in <base-ref>..HEAD that CLAIMS an upstream
                   unit is verified against --upstream (a local clone of
                   the source tree): claimed shas must exist there; a
                   verbatim replay's stable patch-id must equal the
                   upstream one and keep the upstream author; diverging
                   content must disclose its adaptation in the message;
                   one commit claiming several upstream units, the same
                   unit claimed twice, fabricated or wrong-tree shas,
                   and hallucinated Fixes: tags (sha exists, quoted
                   title matches the upstream subject) are violations.
                   (--expect-units N optionally pins the distinct count)
                   Scope is claims-only: commits without an upstream
                   claim are not judged here (classification discipline
                   is commit-msg-lint R2 at the pre-merge gate), and
                   vendor bookkeeping lines such as 'Mainline:' are
                   publish-intent flags, never attribution claims.

Presets require --repo. Presets and matrices can be combined in one run.

Working-directory semantics for matrix checks (checked in this order):
  1. per-check 'cwd' if it is an absolute path
  2. per-check 'cwd' resolved against the base directory
  3. the base directory itself

The base directory is (checked in this order):
  1. --base on the command line
  2. the matrix's 'base' field (absolute, or relative to the matrix file)
  3. the matrix file's own directory (backward-compatible default)

Evidence output: with --repo, results are written canonically to
<repo>/.backport/validation-NNNN.json (auto-numbered, like apply evidence);
the delivery-repo purity rules treat it as untracked residue. Without
--repo, use --output or stdout (backward compatible).

Passing checks are mechanical facts, not proof of semantic correctness.
Agents may freely roll their own verification commands; this runner exists
so the common checks cost one command and produce canonical, machine-
generated evidence. Downstream consumers can distinguish the two: results
written by this tool carry tool='validation-runner' and a schema_version;
anything else is self-attested. The phase gates accept both - they only
surface the difference as a provenance note, never a block.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SCHEMA_VERSION = 2

MATRIX_EXAMPLE = """{
  "base": "/path/to/target-tree",
  "checks": [
    {
      "name": "compile touched cpufreq objects",
      "command": ["make", "drivers/cpufreq/cpufreq.o"],
      "artifacts": ["drivers/cpufreq/cpufreq.o"],
      "timeout": 900
    },
    {
      "name": "targeted test",
      "command": ["make", "modules_test"],
      "cwd": "."
    }
  ]
}"""

CHECK_SCHEMA_HINT = (
    "each check needs 'name' (string) and 'command' (array of strings); optional: "
    "'cwd' (absolute or base-relative), 'artifacts' (list of paths that must exist "
    "after the command), 'timeout' (seconds, default 900)"
)

PRESET_NAMES = ("tree-clean", "commit-count", "sob-coverage", "provenance")

# Origin markers a backport commit can claim (same family as
# tools/commit-msg-lint.py). The provenance preset extracts the claimed
# upstream sha from whichever form the message uses.
PROVENANCE_MARKER_RES = [
    re.compile(r"\(\s*cherry[- ]pick(?:ed)? from commit ([0-9a-f]{7,40})[^)]*\)", re.IGNORECASE),
    re.compile(r"\[\s*Upstream commit ([0-9a-f]{7,40})\s*\]", re.IGNORECASE),
    re.compile(r"^\[\s*commit\s+([0-9a-f]{7,40})[^\]]*\]", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\(?\s*commit\s+([0-9a-f]{7,40})(?:\s+[A-Za-z0-9._+-]+)*\s*\)?\s*\.?\s*$",
               re.IGNORECASE | re.MULTILINE),
    re.compile(r"^Source-commit:\s*([0-9a-f]{7,40})", re.IGNORECASE | re.MULTILINE),
]
LOCAL_REPAIR_RE = re.compile(r"local prerequisite repair", re.IGNORECASE)
REWORK_DECLARED_RE = re.compile(r"^Cherry-pick-and-reworked-by:", re.IGNORECASE | re.MULTILINE)
FIXES_RE = re.compile(r'^Fixes:\s*([0-9a-f]{7,40})(?:\s*\(\s*"(.*?)"\s*\))?\s*$',
                      re.IGNORECASE | re.MULTILINE)
ADAPTATION_DISCLOSED_RES = [
    re.compile(r"^backport adaptation notes:", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^conflicts:", re.IGNORECASE | re.MULTILINE),
]


def stable_patch_id(diff_text: str) -> str | None:
    if not diff_text.strip():
        return None
    proc = subprocess.run(["git", "patch-id", "--stable"], input=diff_text,
                          text=True, capture_output=True)
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.split()[0]
    return None


def _bracket_note_lines(body: str) -> bool:
    for ln in body.splitlines():
        s = ln.strip()
        if s.startswith("[") and s.endswith("]") and len(s) > 2:
            if not any(rx.search(ln) for rx in PROVENANCE_MARKER_RES):
                return True
    return False


def provenance_analysis(repo: Path, base_ref: str, upstream: Path,
                        expect_units: int | None) -> dict[str, object]:
    """Re-derive every attribution claim from git state alone.

    Facts only: each violation carries the commit, a machine type, and a
    one-line detail. This never proves semantic equivalence (INV-1) - it
    makes the honesty violations mechanically visible instead.
    """
    code, out = git(repo, "rev-list", "--reverse", f"{base_ref}..HEAD")
    if code != 0:
        die(f"provenance: cannot list commits {base_ref}..HEAD")
    commits = out.split()
    commit_facts: list[dict[str, object]] = []
    violations: list[dict[str, object]] = []
    claim_owners: dict[str, list[str]] = {}

    for sha in commits:
        _, body = git(repo, "log", "--format=%B", "-1", sha)
        _, author = git(repo, "log", "--format=%an <%ae>", "-1", sha)
        author = author.strip()
        claimed: list[str] = []
        for rx in PROVENANCE_MARKER_RES:
            for m in rx.finditer(body):
                if m.group(1) not in claimed:
                    claimed.append(m.group(1))
        local = LOCAL_REPAIR_RE.search(body) is not None
        rework = REWORK_DECLARED_RE.search(body) is not None
        entry: dict[str, object] = {
            "commit": sha, "author": author, "claimed_upstream": claimed,
            "local_repair": local, "rework_declared": rework, "fixes": [],
            "content": None, "adaptation_disclosed": None, "claim_details": [],
        }
        # Scope: this preset verifies what a commit CLAIMS. A commit with
        # no upstream claim and no local-repair label is not judged here -
        # classification discipline belongs to commit-msg-lint R2 at the
        # pre-merge gate, and 'Mainline:' lines are the tree's own
        # publish-intent bookkeeping (publish-marks-scan inventories them),
        # never an attribution claim.
        if len(claimed) > 1:
            violations.append({"commit": sha, "type": "squashed-units",
                "detail": f"one commit claims {len(claimed)} upstream units: "
                          f"{', '.join(claimed)}"})

        # Fixes: tag truth - the sha must exist and the quoted title (if
        # any) must equal the upstream commit subject.
        for m in FIXES_RE.finditer(body):
            fsha, ftitle = m.group(1), m.group(2)
            fact: dict[str, object] = {"sha": fsha, "title": ftitle,
                                       "sha_found": None, "title_matches": None}
            code_e, _ = git(upstream, "cat-file", "-e", f"{fsha}^{{commit}}")
            fact["sha_found"] = code_e == 0
            if not fact["sha_found"]:
                violations.append({"commit": sha, "type": "fixes-sha-not-found",
                    "detail": f"Fixes: sha {fsha} does not exist in the upstream tree"})
            elif ftitle:
                _, subj = git(upstream, "log", "--format=%s", "-1", fsha)
                fact["title_matches"] = subj.strip() == ftitle
                if not fact["title_matches"]:
                    violations.append({"commit": sha, "type": "fixes-title-mismatch",
                        "detail": f"Fixes: title {ftitle!r} != upstream subject {subj.strip()!r}"})
            entry["fixes"].append(fact)

        disclosed = (any(rx.search(body) for rx in ADAPTATION_DISCLOSED_RES)
                     or _bracket_note_lines(body))

        clean_any = False
        for s in claimed:
            claim_owners.setdefault(s, []).append(sha)
            info: dict[str, object] = {"sha": s, "upstream_exists": None,
                                      "patch_id_equal": None, "author_equal": None}
            code_e, _ = git(upstream, "cat-file", "-e", f"{s}^{{commit}}")
            info["upstream_exists"] = code_e == 0
            if not info["upstream_exists"]:
                violations.append({"commit": sha, "type": "sha-not-upstream",
                    "detail": f"claimed upstream commit {s} does not exist in "
                              f"{upstream} (fabricated or wrong-tree sha)"})
                entry["claim_details"].append(info)  # type: ignore[union-attr]
                continue
            _, tgt_diff = git(repo, "show", "--format=", sha)
            _, up_diff = git(upstream, "show", "--format=", s)
            tgt_pid = stable_patch_id(tgt_diff)
            up_pid = stable_patch_id(up_diff)
            if tgt_pid and up_pid:
                info["patch_id_equal"] = tgt_pid == up_pid
            elif not tgt_diff.strip() and not up_diff.strip():
                info["patch_id_equal"] = True
            if info["patch_id_equal"]:
                clean_any = True
                _, up_author = git(upstream, "log", "--format=%an <%ae>", "-1", s)
                info["author_equal"] = author == up_author.strip()
                if not info["author_equal"]:
                    violations.append({"commit": sha, "type": "author-drift",
                        "detail": f"verbatim replay must keep the upstream author: "
                                  f"target {author!r} != upstream {up_author.strip()!r}"})
            elif not disclosed and len(claimed) == 1:
                violations.append({"commit": sha, "type": "undisclosed-adaptation",
                    "detail": f"content differs from upstream {s} (patch-id mismatch) "
                              f"but the message discloses no adaptation"})
            entry["claim_details"].append(info)  # type: ignore[union-attr]

        if claimed:
            entry["content"] = "clean-replay" if clean_any else "adapted-or-mixed"
            entry["adaptation_disclosed"] = disclosed
        commit_facts.append(entry)

    # Reverse mislabel check: a commit labeled as a local prerequisite
    # repair must not be a verbatim replay of an upstream unit - using
    # the local-repair label to dodge attribution is the inverse lie.
    upstream_pids: dict[str, str] = {}
    for entry in commit_facts:
        for info in entry.get("claim_details") or []:
            if info.get("upstream_exists") and info.get("patch_id_equal") is not None:
                _, up_diff = git(upstream, "show", "--format=", info["sha"])
                pid = stable_patch_id(up_diff)
                if pid:
                    upstream_pids.setdefault(pid, info["sha"])
    for entry in commit_facts:
        if entry.get("claimed_upstream") or not entry.get("local_repair"):
            continue
        sha = str(entry["commit"])
        _, body = git(repo, "log", "--format=%B", "-1", sha)
        _, tgt_diff = git(repo, "show", "--format=", sha)
        tgt_pid = stable_patch_id(tgt_diff)
        matched = upstream_pids.get(tgt_pid or "")
        if not matched:
            for ref in set(re.findall(r"\b([0-9a-f]{12,40})\b", body)):
                code_e, _ = git(upstream, "cat-file", "-e", f"{ref}^{{commit}}")
                if code_e != 0:
                    continue
                _, up_diff = git(upstream, "show", "--format=", ref)
                if stable_patch_id(up_diff) == tgt_pid:
                    matched = ref
                    break
        if matched:
            violations.append({"commit": sha, "type": "mislabeled-local-repair",
                "detail": f"content is a verbatim replay of upstream {matched} "
                          f"but labeled as a local prerequisite repair (INV-6)"})

    for s, owners in claim_owners.items():
        if len(owners) > 1:
            violations.append({"commit": owners[-1], "type": "duplicate-replay",
                "detail": f"upstream {s} claimed by multiple commits: {', '.join(owners)}"})
    units = len(claim_owners)
    if expect_units is not None and units != expect_units:
        violations.append({"commit": None, "type": "units-mismatch",
            "detail": f"distinct claimed upstream units = {units}, expected {expect_units}"})
    return {"commits_scanned": len(commits), "distinct_units": units,
            "commit_facts": commit_facts, "violations": violations}


def ensure_backport_excluded(root: Path) -> None:
    """Best-effort local exclude so '.backport/' never lands in 'git add -A'.

    Uses the per-worktree exclude path (`git rev-parse --git-path`), so a
    linked worktree does not change the shared repository configuration.
    Prints a note when it writes; evidence stays untracked either way.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--git-path", "info/exclude"],
            text=True, capture_output=True,
        )
        if proc.returncode:
            return
        excl = Path(proc.stdout.strip())
        if not excl.is_absolute():
            excl = root / excl
        excl.parent.mkdir(parents=True, exist_ok=True)
        text = excl.read_text(encoding="utf-8") if excl.exists() else ""
        if ".backport/" not in text.splitlines():
            excl.write_text(
                text.rstrip("\n") + ("\n" if text else "") + ".backport/\n",
                encoding="utf-8",
            )
            print(f"note: added .backport/ to {excl} (local exclude)",
                  file=sys.stderr)
    except OSError:
        pass


def next_evidence_path(root: Path) -> Path:
    evidence_dir = root / ".backport"
    evidence_dir.mkdir(exist_ok=True)
    ensure_backport_excluded(root)
    existing = [p.name for p in evidence_dir.glob("validation-*.json")]
    numbers = []
    for name in existing:
        stem = name[len("validation-"):-len(".json")]
        if stem.isdigit():
            numbers.append(int(stem))
    index = max(numbers, default=0) + 1
    return evidence_dir / f"validation-{index:04d}.json"


def git(root: Path, *argv: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "-C", str(root), *argv],
        text=True, capture_output=True,
    )
    return proc.returncode, (proc.stdout or "")


def preset_checks(args: argparse.Namespace) -> list[dict[str, object]]:
    """Build mechanical check dicts from --preset selections."""
    repo = Path(args.repo).resolve() if args.repo else None
    checks: list[dict[str, object]] = []
    for preset in args.preset or []:
        if preset == "tree-clean":
            checks.append({
                "name": "delivery tree clean (git status --porcelain empty)",
                "command": ["git", "status", "--porcelain"],
                "cwd": str(repo),
                "expect_empty_stdout": True,
            })
        elif preset == "commit-count":
            if not args.base_ref:
                die("preset commit-count needs --base-ref <baseline rev>")
            cmd = ["git", "rev-list", "--count", f"{args.base_ref}..HEAD"]
            check: dict[str, object] = {
                "name": f"commit count {args.base_ref}..HEAD",
                "command": cmd,
                "cwd": str(repo),
            }
            if args.expect_commits is not None:
                check["expect_stdout"] = f"{args.expect_commits}\n"
            checks.append(check)
        elif preset == "sob-coverage":
            if not args.base_ref:
                die("preset sob-coverage needs --base-ref <baseline rev>")
            if not args.author:
                die("preset sob-coverage needs --author \"Name <email>\"")
            bodies = subprocess.run(
                ["git", "-C", str(repo), "log", "--format=%b", f"{args.base_ref}..HEAD"],
                text=True, capture_output=True,
            )
            if bodies.returncode != 0:
                checks.append({
                    "name": f"Signed-off-by coverage for {args.author}",
                    "command": ["git", "log", "--format=%b", f"{args.base_ref}..HEAD"],
                    "cwd": str(repo),
                    "returncode_override": bodies.returncode,
                    "error": (bodies.stderr or "").strip(),
                })
                continue
            marker = f"Signed-off-by: {args.author}"
            proc = subprocess.run(
                ["git", "-C", str(repo), "rev-list", f"{args.base_ref}..HEAD"],
                text=True, capture_output=True,
            )
            sha_list = proc.stdout.split()
            missing_shas = []
            for sha in sha_list:
                body = subprocess.run(
                    ["git", "-C", str(repo), "log", "--format=%b", "-1", sha],
                    text=True, capture_output=True,
                ).stdout
                if marker not in body:
                    missing_shas.append(sha)
            checks.append({
                "name": f"Signed-off-by coverage for {args.author}",
                "command": ["git", "log", "--format=%b", f"{args.base_ref}..HEAD"],
                "cwd": str(repo),
                "sob_marker": marker,
                "commits_scanned": len(sha_list),
                "missing_sob": missing_shas,
                "expect_missing_sob_empty": True,
            })
        elif preset == "provenance":
            if not args.base_ref:
                die("preset provenance needs --base-ref <baseline rev>")
            if not args.upstream:
                die("preset provenance needs --upstream <local upstream clone>")
            up = Path(args.upstream).resolve()
            probe_up = subprocess.run(["git", "-C", str(up), "rev-parse", "--git-dir"],
                                       text=True, capture_output=True)
            if probe_up.returncode != 0:
                die(f"--upstream is not a git checkout: {up}")
            analysis = provenance_analysis(repo, args.base_ref, up, args.expect_units)
            checks.append({
                "name": f"provenance {args.base_ref}..HEAD vs {up}",
                "command": ["git", "rev-list", "--count", f"{args.base_ref}..HEAD"],
                "cwd": str(repo),
                "provenance_facts": analysis,
                "expect_provenance_violations_empty": True,
            })
        else:
            die(f"unknown preset '{preset}' (known: {', '.join(PRESET_NAMES)})")
    return checks


def die(message: str) -> None:
    print(f"validation-runner: {message}", file=sys.stderr)
    raise SystemExit(2)


def run_check(check: dict[str, object], base: Path) -> dict[str, object]:
    name = check.get("name")
    command = check.get("command")
    if not isinstance(name, str) or not isinstance(command, list) or not command or any(not isinstance(x, str) for x in command):
        return {"name": name, "passed": False, "returncode": None, "error": CHECK_SCHEMA_HINT}
    cwd = Path(str(check.get("cwd", base)))
    if not cwd.is_absolute():
        cwd = base / cwd
    cwd = cwd.resolve()
    if not cwd.is_relative_to(base.resolve()):
        return {
            "name": name,
            "command": command,
            "cwd": str(cwd),
            "passed": False,
            "returncode": None,
            "error": f"cwd escapes validation base: {cwd}",
        }
    if not cwd.is_dir():
        return {
            "name": name,
            "command": command,
            "cwd": str(cwd),
            "passed": False,
            "returncode": None,
            "error": f"cwd does not exist: {cwd} (set the matrix 'base' field or a per-check 'cwd'; base is {base})",
        }
    timeout = check.get("timeout", 900)
    try:
        timeout_s = float(timeout)
    except (TypeError, ValueError):
        timeout_s = 900.0
    started = time.monotonic()
    try:
        proc = subprocess.run(command, cwd=cwd, text=True, capture_output=True, timeout=timeout_s, env=os.environ.copy())
        result = {"name": name, "command": command, "cwd": str(cwd), "returncode": proc.returncode, "passed": proc.returncode == 0, "stdout": proc.stdout, "stderr": proc.stderr}
    except subprocess.TimeoutExpired as exc:
        result = {"name": name, "command": command, "cwd": str(cwd), "returncode": None, "passed": False, "timeout": True, "stdout": exc.stdout or "", "stderr": exc.stderr or ""}
    except OSError as exc:
        result = {"name": name, "command": command, "cwd": str(cwd), "returncode": None, "passed": False, "error": str(exc)}
    result["duration_seconds"] = round(time.monotonic() - started, 3)

    # extra mechanical predicates beyond returncode
    if result.get("returncode") == 0:
        if check.get("expect_empty_stdout") and str(result.get("stdout", "")).strip():
            result["passed"] = False
            result["predicate_failure"] = "expected empty stdout"
        expected = check.get("expect_stdout")
        if expected is not None and result.get("stdout") != expected:
            result["passed"] = False
            result["predicate_failure"] = f"stdout mismatch (expected {expected!r})"
    if check.get("expect_missing_sob_empty"):
        missing = check.get("missing_sob") or []
        result["missing_sob"] = missing
        result["commits_scanned"] = check.get("commits_scanned")
        result.setdefault("returncode", 0)
        result["passed"] = not missing
        if missing:
            result["predicate_failure"] = f"{len(missing)} commit(s) without sign-off"

    if check.get("expect_provenance_violations_empty"):
        facts = check.get("provenance_facts") or {}
        violations = facts.get("violations") or []
        result["provenance"] = facts
        result.setdefault("returncode", 0)
        result["passed"] = not violations
        if violations:
            vtypes = sorted({str(v.get("type")) for v in violations})
            result["predicate_failure"] = (
                f"{len(violations)} provenance violation(s): {', '.join(vtypes)}")

    rc_override = check.get("returncode_override")
    if rc_override is not None:
        result["returncode"] = rc_override
        result["passed"] = False

    artifacts = check.get("artifacts", [])
    if isinstance(artifacts, list):
        result["artifacts"] = []
        for artifact in artifacts:
            artifact_path = Path(str(artifact))
            if not artifact_path.is_absolute():
                artifact_path = cwd / artifact_path
            artifact_path = artifact_path.resolve()
            result["artifacts"].append({
                "path": str(artifact_path),
                "exists": artifact_path.is_relative_to(base.resolve()) and artifact_path.exists(),
            })
        result["artifact_errors"] = [item["path"] for item in result["artifacts"] if not item["exists"]]
        if result["artifact_errors"]:
            result["passed"] = False
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="example matrix:\n" + MATRIX_EXAMPLE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("matrix", nargs="?", help="validation matrix JSON file (optional when --preset is used)")
    parser.add_argument("--preset", action="append", choices=PRESET_NAMES,
                        help=f"built-in mechanical check, repeatable: {', '.join(PRESET_NAMES)}")
    parser.add_argument("--repo", help="target repository (required for presets; enables canonical .backport/validation-NNNN.json evidence)")
    parser.add_argument("--base-ref", help="baseline rev for commit-count / sob-coverage presets")
    parser.add_argument("--author", help='sign-off identity for sob-coverage, e.g. "Name <email>"')
    parser.add_argument("--upstream",
                        help="local clone of the source/upstream tree for the provenance preset")
    parser.add_argument("--expect-commits", type=int, help="pin the expected commit count for commit-count preset")
    parser.add_argument("--expect-units", type=int,
                        help="pin the expected count of distinct claimed upstream units for the provenance preset")
    parser.add_argument("--output")
    parser.add_argument(
        "--base",
        help="base directory for relative check cwd values (default: matrix 'base' field, then the matrix file's directory)",
    )
    args = parser.parse_args(argv)

    if not args.matrix and not args.preset:
        parser.error("provide a validation matrix file and/or at least one --preset")

    if args.repo:
        repo_root = Path(args.repo).resolve()
        if not (repo_root / ".git").exists() and not (repo_root / "Makefile").exists():
            die(f"--repo does not look like a git checkout or kernel tree: {repo_root}")
    else:
        repo_root = None

    results: list[dict[str, object]] = []
    base_dir: str | None = str(repo_root) if args.preset and repo_root is not None else None
    if args.preset:
        if repo_root is None:
            die("--preset requires --repo <repository>")
        results.extend(run_check(c, repo_root) for c in preset_checks(args))
    if args.matrix:
        matrix_path = Path(args.matrix)
        try:
            data = json.loads(matrix_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"invalid validation matrix JSON: {exc}", file=sys.stderr)
            return 2
        checks = data.get("checks") if isinstance(data, dict) else None
        if not isinstance(checks, list):
            print("validation matrix must be an object with a 'checks' array\nexample:\n" + MATRIX_EXAMPLE, file=sys.stderr)
            return 2
        if args.base:
            base = Path(args.base)
        elif isinstance(data.get("base"), str) and data["base"]:
            base = Path(data["base"])
            if not base.is_absolute():
                base = matrix_path.parent / base
        else:
            base = matrix_path.parent
        base = base.resolve()
        base_dir = str(base)
        results.extend(run_check(c, base) if isinstance(c, dict) else {"name": None, "passed": False, "error": CHECK_SCHEMA_HINT} for c in checks)

    current_head = None
    if repo_root is not None:
        code, out = git(repo_root, "rev-parse", "HEAD")
        if code == 0:
            current_head = out.strip()
    payload: dict[str, object] = {
        "tool": "validation-runner",
        "schema_version": SCHEMA_VERSION,
        "repo": str(repo_root) if repo_root else None,
        "head": current_head,
        "base": base_dir,
        "presets": list(args.preset or []),
        "passed": all(r.get("passed") is True for r in results),
        "checks": results,
        "facts_only": True,
    }

    # resolve the evidence destination before serializing so the field is
    # part of the written document itself
    evidence_path: str | None = None
    if args.output:
        evidence_path = args.output
        Path(evidence_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
    elif repo_root is not None:
        evidence_path = str(next_evidence_path(repo_root))
    payload["evidence_file"] = evidence_path

    output = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(json.dumps({"tool": "validation-runner", "passed": payload["passed"], "evidence_file": evidence_path}))
    elif repo_root is not None and evidence_path:
        Path(evidence_path).write_text(output, encoding="utf-8")
        print(json.dumps({"tool": "validation-runner", "passed": payload["passed"], "evidence_file": evidence_path}))
    else:
        # backward-compatible contract: no --output/--repo -> full payload on stdout
        sys.stdout.write(output)
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
