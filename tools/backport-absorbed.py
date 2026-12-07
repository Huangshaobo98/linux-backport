#!/usr/bin/env python3
"""backport-absorbed: fast-screen which upstream commits a target tree may have absorbed.

CONTRACT: this tool is a FAST-SCREENING FILTER and candidate generator, NOT a
landing verdict. Different porters produce different commits: a backport can
be a manual transplant with no marker, or a marked commit whose content was
adapted. Marker hits, patch-id hits, and file-overlap hits are screening
signals only. Before any "already absorbed" conclusion is recorded, the agent
must confirm with real evidence: diff the ported content against the upstream
patch and verify the same root cause is closed in the target tree
(INV-3, INV-1). Absence of any signal is NOT proof that the fix is absent.

Two layers:

1. Branch scan (fast, marker-based label bootstrap, AUTOSEL-style):
   for each scanned branch, extract upstream SHAs from `[Upstream commit ...]`
   and `(cherry picked from ...)` markers. This answers "which upstream
   commits did this tree visibly carry" as a candidate list. Because a
   transplant may carry no marker, this list is intentionally incomplete.

2. Per-candidate check (targeted, multi-signal):
   for each --candidates SHA, classify by signal strength:
     - marker_equivalent : marker found AND patch-id equal or diff similarity high
     - marker_modified   : marker found but ported content differs materially
     - patchid_equivalent: no marker, but a target commit has the same patch-id
     - overlap_candidate : no marker/patch-id, but target commits touch the same files
     - missing           : no screening signal found (NOT proof of absence)
     - unknown           : SHA does not resolve in this repository

Usage:
  python3 backport-absorbed.py --repo /path/to/linux --upstream origin/master
  python3 backport-absorbed.py --repo /path/to/linux --upstream origin/master \
      --target-branch linux-5.10.y --candidates <sha>... --output screen.json

Exit code 0 on success, 2 on usage/validation errors.
"""

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

VERSION = 2

UPSTREAM_MARKER_RE = re.compile(r"\[\s*[Uu]pstream [Cc]ommit\s+([0-9a-f]{7,40})\s*\]")
CHERRY_PICK_MARKER_RE = re.compile(r"\(cherry picked from commit ([0-9a-f]{7,40})\)")

SIMILAR_EQUIVALENT = 0.95
OVERLAP_COMMIT_CAP = 200


def run(cmd, cwd=None, input_text=None):
    """Run a command, return (exitcode, stdout, stderr)."""
    proc = subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, input=input_text,
    )
    return proc.returncode, proc.stdout, proc.stderr


def rev_exists(repo, ref):
    code, _, _ = run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", ref])
    return code == 0


def list_branches(repo, patterns):
    """Return remote and local branch names matching any glob pattern."""
    names = []
    code, out, _ = run(["git", "-C", str(repo), "for-each-ref",
                        "--format=%(refname:short)", "refs/remotes", "refs/heads"])
    if code == 0:
        names = [b for b in out.splitlines() if b.strip()]
    if not names:
        code, out, _ = run(["git", "-C", str(repo), "branch", "-r"])
        if code == 0:
            names = [b.strip() for b in out.splitlines() if b.strip()]
    if not names:
        return None, "no branches found in repository"

    matched = []
    for b in names:
        if any(Path(b).match(p.replace("origin/", "*/")) for p in patterns):
            matched.append(b)
        elif any(b == p or b.startswith(p.rstrip("*")) for p in patterns):
            matched.append(b)
    return list(dict.fromkeys(matched)), None


def upstream_sha_from_message(message, markers):
    """Return the first upstream SHA referenced by an enabled marker, or None."""
    if "upstream" in markers:
        m = UPSTREAM_MARKER_RE.search(message)
        if m:
            return m.group(1)
    if "cherry-pick" in markers:
        m = CHERRY_PICK_MARKER_RE.search(message)
        if m:
            return m.group(1)
    return None


def commit_message(repo, sha):
    code, out, _ = run(["git", "-C", str(repo), "log", "-1", "--pretty=format:%B", sha])
    if code != 0:
        return None
    return out


def commit_files(repo, sha):
    """Return the list of files changed by a commit ([] on failure)."""
    code, out, _ = run(["git", "-C", str(repo), "show", "--name-only", "--format=", sha])
    if code != 0:
        return []
    return [f for f in out.splitlines() if f.strip()]


def diff_lines(repo, sha):
    """Return normalized added/removed content lines of a commit's diff."""
    code, out, _ = run(["git", "-C", str(repo), "show", "--format=", sha])
    if code != 0:
        return None
    lines = []
    for line in out.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            lines.append(line[1:].strip())
        elif line.startswith("-") and not line.startswith("---"):
            lines.append(line[1:].strip())
    return lines


def diff_similarity(lines_a, lines_b):
    """Similarity of two normalized +/- line sets (0..1), heuristic only."""
    if not lines_a and not lines_b:
        return 1.0
    if not lines_a or not lines_b:
        return 0.0
    return difflib.SequenceMatcher(None, lines_a, lines_b).ratio()


def patch_id(repo, sha):
    """Return the git patch-id of a commit's diff, or None (text-level key)."""
    code, out, _ = run(["git", "-C", str(repo), "show", "--format=", sha])
    if code != 0 or not out.strip():
        return None
    for flag in ("--stable", "--verbatim"):
        proc = subprocess.run(
            ["git", "patch-id", flag], input=out, capture_output=True, text=True,
        )
        if proc.returncode == 0:
            first = proc.stdout.splitlines()
            if first and first[0].split():
                return first[0].split()[0]
    return None


def scan_branch(repo, branch, upstream, markers):
    """Return (marker_absorbed, local_only) for one branch (fast marker scan)."""
    code, base, err = run(["git", "-C", str(repo), "merge-base", upstream, branch])
    if code != 0:
        return None, err.strip()
    merge_base = base.strip()
    code, out, err = run(
        ["git", "-C", str(repo), "rev-list", "--no-merges", f"{merge_base}..{branch}"]
    )
    if code != 0:
        return None, err.strip()

    marker_absorbed = []
    local_only = []
    for sha in out.splitlines():
        if not sha.strip():
            continue
        msg = commit_message(repo, sha.strip())
        if msg is None:
            continue
        subject = (msg.splitlines() or [""])[0]
        up = upstream_sha_from_message(msg, markers)
        if up:
            marker_absorbed.append(
                {
                    "branch": branch,
                    "upstream_sha": up,
                    "target_commit": sha.strip(),
                    "subject": subject,
                }
            )
        else:
            local_only.append(
                {
                    "branch": branch,
                    "target_commit": sha.strip(),
                    "subject": subject,
                }
            )
    return marker_absorbed, local_only


def branch_commits_touching(repo, branch, upstream, files):
    """Target-side commits in upstream..branch that touch any of `files`."""
    code, base, _ = run(["git", "-C", str(repo), "merge-base", upstream, branch])
    if code != 0:
        return []
    if not files:
        return []
    code, out, _ = run(
        ["git", "-C", str(repo), "log", "--format=%H", f"{base.strip()}..{branch}",
         "--", *files]
    )
    if code != 0:
        return []
    return [s for s in out.splitlines() if s.strip()]


def check_candidate(repo, cand, branches, upstream, markers, marker_index):
    """Classify one candidate SHA by signal strength."""
    if not rev_exists(repo, cand):
        return {
            "status": "unknown",
            "note": "SHA does not resolve in this repository",
        }

    marker_hits = marker_index.get(cand, [])
    if marker_hits:
        # Marker found: verify whether the ported content matches the upstream.
        # Multiple target commits may carry the same upstream marker (e.g. the
        # fix was replayed more than once); take the strongest evidence.
        cand_pid = patch_id(repo, cand)
        cand_lines = diff_lines(repo, cand) or []
        best_target = None
        best_pid_equal = False
        best_similarity = 0.0
        for target in marker_hits:
            tgt_pid = patch_id(repo, target["target_commit"])
            tgt_lines = diff_lines(repo, target["target_commit"]) or []
            similarity = diff_similarity(cand_lines, tgt_lines)
            pid_equal = bool(tgt_pid) and tgt_pid == cand_pid
            if (
                best_target is None
                or (pid_equal and not best_pid_equal)
                or (pid_equal == best_pid_equal and similarity > best_similarity)
            ):
                best_target = target
                best_pid_equal = pid_equal
                best_similarity = similarity
        equivalent = best_pid_equal or best_similarity >= SIMILAR_EQUIVALENT
        return {
            "status": "marker_equivalent" if equivalent else "marker_modified",
            "signal": "marker",
            "patch_id_equal": best_pid_equal,
            "diff_similarity": round(best_similarity, 3),
            "target_commits": marker_hits,
            "note": (
                "Marker found. marker_equivalent still needs semantic "
                "confirmation; marker_modified means the ported content "
                "differs from upstream and MUST be diffed before trusting it."
            ),
        }

    # No marker: search for text-level equivalence (patch-id) then overlap.
    cand_pid = patch_id(repo, cand)
    cand_files = commit_files(repo, cand)
    overlap_hits = []
    for branch in branches:
        hits = branch_commits_touching(repo, branch, upstream, cand_files[:40])
        for sha in hits[:OVERLAP_COMMIT_CAP]:
            if cand_pid and patch_id(repo, sha) == cand_pid:
                subject = (commit_message(repo, sha) or "").splitlines() or [""]
                return {
                    "status": "patchid_equivalent",
                    "signal": "patch-id",
                    "patch_id_equal": True,
                    "target_commits": [
                        {"branch": branch, "target_commit": sha,
                         "subject": subject[0]}
                    ],
                    "note": (
                        "No marker, but a target commit has the same patch-id "
                        "(text-level equivalence). Confirm semantics before "
                        "recording 'already absorbed'."
                    ),
                }
            if len(overlap_hits) < OVERLAP_COMMIT_CAP:
                subject = (commit_message(repo, sha) or "").splitlines() or [""]
                overlap_hits.append(
                    {"branch": branch, "target_commit": sha, "subject": subject[0]}
                )

    if overlap_hits:
        return {
            "status": "overlap_candidate",
            "signal": "file-overlap",
            "target_commits": overlap_hits,
            "note": (
                "No marker and no patch-id match, but target commits touch "
                "the same files. Likely a manual transplant; diff each "
                "candidate against the upstream patch before concluding."
            ),
        }

    return {
        "status": "missing",
        "note": (
            "No screening signal (marker / patch-id / file overlap) found. "
            "This is NOT proof the fix is absent: an unrecognizable transplant "
            "can exist. Confirm against the real tree state."
        ),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="backport-absorbed",
        description=(
            "Fast-screen which upstream commits a target tree may have absorbed "
            "(marker scan + per-candidate patch-id/overlap signals). "
            "Screening only; landing requires real diff evidence."
        ),
    )
    ap.add_argument("--repo", help="path to the git repository (defaults to cwd)")
    ap.add_argument(
        "--upstream",
        default="origin/master",
        help="upstream ref to compute merge-base against (default origin/master)",
    )
    ap.add_argument(
        "--branches",
        nargs="+",
        default=["origin/linux-*", "stable/linux-*"],
        help="branch glob patterns to scan (default origin/linux-* stable/linux-*)",
    )
    ap.add_argument(
        "--target-branch",
        help="scan a single explicit branch instead of the --branches patterns",
    )
    ap.add_argument(
        "--markers",
        nargs="+",
        choices=["upstream", "cherry-pick"],
        default=["upstream"],
        help="marker styles to trust (default: upstream [Upstream commit ...])",
    )
    ap.add_argument(
        "--candidates",
        nargs="+",
        help="upstream SHAs to screen: absorbed-equivalent / candidate / missing",
    )
    ap.add_argument("--output", help="write JSON to this file instead of stdout")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve() if args.repo else Path.cwd().resolve()
    if not (repo / ".git").exists():
        code, _, _ = run(["git", "-C", str(repo), "rev-parse", "--git-dir"])
        if code != 0:
            print("error: --repo must be inside a git repository", file=sys.stderr)
            return 2

    if not rev_exists(repo, args.upstream):
        print(f"error: upstream ref does not exist: {args.upstream}", file=sys.stderr)
        return 2

    branches = []
    if args.target_branch:
        if not rev_exists(repo, args.target_branch):
            print(f"error: ref does not exist: {args.target_branch}", file=sys.stderr)
            return 2
        branches = [args.target_branch]
    else:
        branches, err = list_branches(repo, args.branches)
        if err:
            print(f"error: git branch -r: {err}", file=sys.stderr)
            return 2
        if not branches:
            print(
                "error: no branches matched the given patterns "
                "(use --target-branch to scan one explicit branch)",
                file=sys.stderr,
            )
            return 2

    marker_absorbed_by_branch = {}
    marker_absorbed_index = {}
    local_only = []
    for branch in branches:
        absorbed, branch_local = scan_branch(repo, branch, args.upstream, args.markers)
        if absorbed is None:
            print(f"error: scanning {branch}: {branch_local}", file=sys.stderr)
            return 2
        marker_absorbed_by_branch[branch] = absorbed
        for entry in absorbed:
            marker_absorbed_index.setdefault(entry["upstream_sha"], []).append(entry)
        local_only.extend(branch_local)

    candidate_check = {}
    for cand in args.candidates or []:
        cand = cand.strip()
        if cand:
            candidate_check[cand] = check_candidate(
                repo, cand, branches, args.upstream, args.markers,
                marker_absorbed_index,
            )

    result = {
        "version": VERSION,
        "tool": "backport-absorbed",
        "upstream": args.upstream,
        "branches_scanned": branches,
        "markers": args.markers,
        "contract": (
            "FAST-SCREENING FILTER ONLY. This tool generates candidates, it "
            "does not prove landing. Porters produce different commits: a "
            "transplant may carry no marker, and a marked commit may have "
            "modified content. Before recording 'already absorbed', diff the "
            "ported content against the upstream patch and confirm the same "
            "root cause is closed in the target tree (INV-3, INV-1). Absence "
            "of any signal is not proof of absence."
        ),
        "marker_absorbed_by_branch": marker_absorbed_by_branch,
        "marker_absorbed_upstream_shas": sorted(marker_absorbed_index.keys()),
        "target_local_commits": local_only,
        "candidate_check": candidate_check,
        "note": (
            "Marker scan is a fast, intentionally incomplete candidate list; "
            "candidate_check tiers marker/patch-id/overlap signals. Every "
            "conclusion must be confirmed against the real tree state."
        ),
    }
    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(payload)
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
