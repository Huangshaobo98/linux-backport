#!/usr/bin/env python3
"""Derived per-unit state ledger over backport ground truth.

Facts-only index built from the repository's ground truth - the
``.backport/`` evidence files and git history - answering, per attempted
patch: last mechanical outcome, attempt count, which conflict records are
bound, whether a marker-bearing landing commit already exists, and which
failed attempts are still unpaired (no conflict record).  A resuming agent
(skills/resume-audit) reads this instead of correlating evidence files by
hand.

This view is DERIVED, never authoritative (INV-3): regenerate it any time
with ``bk state-ledger --repo <repo>``; hand edits are meaningless.  The
authoritative facts stay in the evidence files and git history.

Evidence correlation key is ``patch_sha256`` (fallback: the resolved
patch path; fallback: unidentifiable).  Landing detection reuses the
package's marker conventions: ``From <sha>`` mbox headers and
``(cherry picked from commit <sha>)`` / ``[ Upstream commit <sha> ]`` /
``Source-commit: <sha>`` markers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

EVIDENCE_GLOBS = ("apply-*.json", "auto-apply-*.json")

MBOX_FROM_RE = re.compile(r"^From ([0-9a-f]{40}) ", re.MULTILINE)
CHERRY_PICK_RE = re.compile(r"\(cherry picked from commit ([0-9a-f]{7,40})\)")
UPSTREAM_COMMIT_RE = re.compile(r"\[\s*[Uu]pstream [Cc]ommit\s+([0-9a-f]{7,40})\s*\]")
SOURCE_COMMIT_RE = re.compile(r"^Source-commit: ([0-9a-f]{7,40})", re.MULTILINE)


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args],
                           text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def repo_root(path: Path) -> Path:
    return Path(git(path, "rev-parse", "--show-toplevel").strip())


def load_json(path: Path) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


EVIDENCE_STATUSES = {"applied", "needs_ai", "needs_deps", "failed"}


def evidence_status(data: dict) -> str | None:
    """Normalize the outcome of one evidence file."""
    status = data.get("status")
    if status is not None:
        return status if isinstance(status, str) and status in EVIDENCE_STATUSES else None
    if data.get("passed") is True:
        return "applied"
    return "failed"


def upstream_shas_from_patch(text: str) -> list[str]:
    """Mechanically extract upstream commit ids a patch refers to."""
    found: list[str] = []
    for pattern in (MBOX_FROM_RE, CHERRY_PICK_RE, UPSTREAM_COMMIT_RE, SOURCE_COMMIT_RE):
        for match in pattern.finditer(text):
            sha = match.group(1).lower()
            if sha not in found:
                found.append(sha)
    return found


def landing_commits(repo: Path, sha: str, base: str | None) -> list[str]:
    """Commits with an explicit provenance marker for the upstream SHA."""
    rng = [f"{base}..HEAD"] if base else ["HEAD"]
    out = git(repo, "log", *rng, "--format=%H%x00%B")
    marker = re.compile(
        rf"(?:\(cherry picked from commit|\[\s*[Uu]pstream [Cc]ommit|^Source-commit:)\s*{re.escape(sha)}",
        re.MULTILINE,
    )
    landed: list[str] = []
    fields = out.split("\x00")
    for index in range(0, len(fields) - 1, 2):
        commit, body = fields[index:index + 2]
        if commit and marker.search(body):
            landed.append(commit.strip())
    return landed


def unit_label(latest: dict) -> str:
    if latest.get("unit"):
        return str(latest["unit"])
    if latest.get("patch"):
        return Path(str(latest["patch"])).name
    return str(latest["key"])[:19]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base",
                        help="baseline commit; limits the landing scan to <base>..HEAD")
    parser.add_argument("--write", action="store_true",
                        help="also persist the ledger to <repo>/.backport/ledger.json "
                             "(a derived convenience snapshot; regenerate anytime)")
    args = parser.parse_args(argv)

    try:
        root = repo_root(Path(args.repo).resolve())
        branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
        head = git(root, "rev-parse", "HEAD").strip()
        dirty = bool(git(root, "status", "--porcelain", "-uno").strip())
    except (OSError, RuntimeError) as exc:
        print(json.dumps({"tool": "state-ledger", "outcome": "ERROR",
                          "error": str(exc)}))
        return 2

    evidence_dir = root / ".backport"
    evidence_files: list[Path] = []
    for pattern in EVIDENCE_GLOBS:
        evidence_files.extend(evidence_dir.glob(pattern))
    evidence_files.sort(key=lambda p: p.stat().st_mtime)

    # conflict records: map evidence file -> bound record files
    record_bindings: dict[Path, list[str]] = {}
    for record_path in sorted(evidence_dir.glob("conflict-*.json")):
        record = load_json(record_path)
        if not isinstance(record, dict):
            continue
        bound = record.get("apply_result")
        conflicts = record.get("conflicts")
        if (record.get("state") != "MERGE_BLOCKED"
                or not isinstance(bound, str)
                or not isinstance(conflicts, list)
                or not conflicts):
            continue
        target = Path(bound)
        if not target.is_absolute():
            target = root / target
        target = target.resolve()
        if not target.is_relative_to(root.resolve()):
            continue
        apply = load_json(target)
        if (not isinstance(apply, dict)
                or apply.get("passed") is not False
                or apply.get("returncode") == 0):
            continue
        record_bindings.setdefault(target, []).append(str(record_path.relative_to(root)))

    units: dict[str, dict] = {}
    unidentified: list[dict] = []
    for ev_path in evidence_files:
        data = load_json(ev_path)
        if not isinstance(data, dict):
            continue
        status = evidence_status(data)
        returncode = data.get("returncode")
        passed = data.get("passed")
        consistent = isinstance(returncode, int) and isinstance(passed, bool) and passed == (returncode == 0)
        if status is None or not consistent:
            unidentified.append({
                "file": str(ev_path.relative_to(root)),
                "status": data.get("status"),
                "note": "unknown evidence status or passed/returncode mismatch" if status is None else "passed/returncode mismatch",
            })
            continue
        patch_path = data.get("patch")
        sha = data.get("patch_sha256")
        patch_file: Path | None = None
        if isinstance(patch_path, str) and patch_path:
            candidate = Path(patch_path)
            patch_file = candidate if candidate.is_absolute() else root / candidate
            patch_file = patch_file.resolve()
        computed_sha = None
        if patch_file is not None:
            try:
                computed_sha = hashlib.sha256(patch_file.read_bytes()).hexdigest()
            except OSError:
                pass
        if isinstance(sha, str) and computed_sha and sha.lower() != computed_sha:
            unidentified.append({
                "file": str(ev_path.relative_to(root)),
                "status": status,
                "note": "patch_sha256 does not match patch contents",
            })
            continue
        key: str | None = None
        if computed_sha:
            key = f"sha256:{computed_sha}"
        elif isinstance(sha, str) and re.fullmatch(r"[0-9a-fA-F]{64}", sha):
            key = f"sha256:{sha.lower()}"
        elif patch_file is not None:
            key = f"path:{patch_file}"
        if key is None:
            unidentified.append({
                "file": str(ev_path.relative_to(root)),
                "status": status,
                "note": "no patch identity recorded (pre-2.0.17 evidence)",
            })
            continue
        entry = units.setdefault(key, {
            "key": key,
            "patch": patch_path,
            "unit": data.get("unit"),
            "attempts": 0,
            "evidence": [],
            "outcomes": [],
            "passed": [],
            "processed_at": [],
            "last_seen": None,
        })
        entry["attempts"] += 1
        entry["evidence"].append(str(ev_path.relative_to(root)))
        entry["outcomes"].append(status)
        entry["passed"].append(data.get("passed") is True)
        entry["processed_at"].append(data.get("processed_at"))
        if isinstance(patch_path, str) and not entry.get("patch"):
            entry["patch"] = patch_path
        if data.get("unit"):
            entry["unit"] = data["unit"]

    rows: list[dict] = []
    for key, entry in units.items():
        rel_evidence = entry["evidence"]
        records_bound: list[str] = []
        unpaired_failed: list[str] = []
        for rel, passed in zip(rel_evidence, entry["passed"]):
            bound = record_bindings.get((root / rel).resolve(), [])
            records_bound.extend(bound)
            if len(bound) > 1:
                unpaired_failed.append(rel)
            elif not passed and not bound:
                unpaired_failed.append(rel)
        shas: list[str] = []
        patch_text = None
        if isinstance(entry.get("patch"), str):
            patch_file = Path(entry["patch"])
            if not patch_file.is_absolute():
                patch_file = root / patch_file
            try:
                patch_text = patch_file.read_text(
                    encoding="utf-8", errors="replace")
            except OSError:
                patch_text = None
        if patch_text:
            shas = upstream_shas_from_patch(patch_text)
        landings: list[str] = []
        for sha in shas:
            landings.extend(landing_commits(root, sha, args.base))
        landings = sorted(set(landings))
        times = [t for t in entry["processed_at"] if isinstance(t, str)]
        rows.append({
            "unit": str(entry.get("unit") or unit_label(
                {"unit": entry.get("unit"), "patch": entry.get("patch"), "key": key})),
            "patch": entry.get("patch"),
            "patch_key": key,
            "upstream_commits": shas,
            "landed": bool(landings),
            "landing_commits": landings,
            "attempts": entry["attempts"],
            "outcomes": entry["outcomes"],
            "last_outcome": entry["outcomes"][-1],
            "records_bound": sorted(set(records_bound)),
            "unpaired_failed_attempts": unpaired_failed,
            "last_seen": max(times) if times else None,
            "evidence": rel_evidence,
        })
    rows.sort(key=lambda r: r["unit"])

    payload = {
        "tool": "state-ledger",
        "repo": str(root),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base": args.base,
        "git": {"branch": branch, "head": head, "tracked_clean": not dirty},
        "units": rows,
        "unidentified_evidence": unidentified,
        "derived": True,
        "facts_only": True,
        "note": "derived view; regenerate with bk state-ledger; never hand-edit",
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    if args.write:
        evidence_dir.mkdir(exist_ok=True)
        out = evidence_dir / "ledger.json"
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                       encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
