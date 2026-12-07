#!/usr/bin/env python3
"""backport-branch-audit: draft the mechanical part of a resume-audit.

Compares a work branch against a baseline and (optionally) an upstream ref,
and emits a structured JSON draft of:

  - landed candidates: local commits present on the work branch since baseline
  - missing candidates: upstream patches without a patch-id equivalent on the
    work branch (requires --upstream)
  - revert-sync candidates: upstream "This reverts commit <sha>" commits whose
    reverted commit is still carried by the work branch (by ancestry or by
    subject substring, since backports re-SHA); each candidate also records
    whether the revert itself is already carried (synced state, informational)
    (requires --upstream)

This is a draft only. patch-id equivalence is text-level equivalence; adapted
backports change patch-id, so every candidate still needs semantic
confirmation by the agent before it becomes an audit conclusion
(INV-3: repository state beats narrative, but only after interpretation).

Usage:
  python3 backport-branch-audit.py --baseline v6.6 --work my-backport \
      --upstream origin/mainline
  python3 backport-branch-audit.py --baseline v6.6 --work my-backport --output audit.json

Exit code 0 on success, 2 on usage/validation errors.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

VERSION = 1


def run(cmd, cwd=None):
    """Run a command, return (exitcode, stdout, stderr)."""
    proc = subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


def rev_exists(repo, ref):
    code, _, _ = run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", ref])
    return code == 0


def log_entries(repo, refspec):
    """Return [{hash, subject}] for `git log <refspec>` (newest first)."""
    code, out, err = run(
        ["git", "-C", str(repo), "log", "--oneline", "--no-decorate", refspec]
    )
    if code != 0:
        return None, err.strip()
    entries = []
    for line in out.splitlines():
        m = re.match(r"^([0-9a-f]{7,40})\s+(.*)$", line)
        if m:
            entries.append({"hash": m.group(1), "subject": m.group(2)})
    return entries, None


REVERT_RE = re.compile(r"This reverts commit ([0-9a-f]{7,40})")


def cherry_missing(repo, work, upstream, baseline):
    """Return '+' candidates from `git cherry <work> <upstream> [<baseline>]`.

    git cherry lists upstream commits not yet reachable from the work branch;
    '+' marks a commit with no patch-id equivalent within baseline..work,
    i.e. a missing candidate. '-' would mean an equivalent is already landed.
    """
    code, out, err = run(
        ["git", "-C", str(repo), "cherry", "-v", work, upstream, baseline]
    )
    if code != 0:
        return None, err.strip()
    missing = []
    for line in out.splitlines():
        m = re.match(r"^\+ ([0-9a-f]{7,40})(?:\s+(.*))?$", line)
        if m:
            missing.append({"hash": m.group(1), "subject": m.group(2) or ""})
    return missing, None


def message_in_range(repo, needle, refspec):
    """True if any commit message in <refspec> contains this string.

    git --grep is a fixed-string substring match over the whole message, so
    callers must treat a hit as "some message mentions this", never as an
    exact subject identity (a revert message quoting another subject also
    matches that subject).
    """
    code, out, _ = run(
        ["git", "-C", str(repo), "log", "--format=%s", "--fixed-strings",
         "--grep", needle, refspec]
    )
    return code == 0 and bool(out.strip())


def revert_sync_candidates(repo, work, upstream, baseline):
    """Return upstream revert commits whose reverted commit is still carried.

    Scans baseline..upstream for "This reverts commit <sha>" messages; every
    citation in a message produces one candidate. Per candidate:

      carried_in_work  the reverted commit is an ancestor of the work branch
                       or a work commit mentions its subject (re-SHA tolerant)
      revert_carried   the revert commit itself is already carried by the
                       work branch (same two tests) - when true the pair is a
                       synced state, informational, not an alarm

    Facts only: all matching is mechanical (message substring for subjects,
    ancestry for shas), interpretation is the agent's.
    """
    code, out, err = run(
        ["git", "-C", str(repo), "log", "--format=%H%x00%s%x00%b%x00",
         f"{baseline}..{upstream}", "--grep", "This reverts commit"]
    )
    if code != 0:
        return None, err.strip()
    candidates = []
    for block in out.split("\x00\n"):
        parts = block.split("\x00")
        if len(parts) != 3 or not parts[0]:
            continue
        sha, subject, body = parts
        cited = []
        for m in REVERT_RE.finditer(body):
            if m.group(1) not in cited:
                cited.append(m.group(1))
        revert_carried = run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", sha, work]
        )[0] == 0
        if not revert_carried and subject.strip():
            revert_carried = message_in_range(
                repo, subject.strip(), f"{baseline}..{work}"
            )
        for reverted_sha in cited:
            resolved = run(
                ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet",
                 reverted_sha + "^{commit}"]
            )
            if resolved[0] != 0:
                candidates.append({
                    "revert": {"hash": sha, "subject": subject},
                    "reverted": {"hash": reverted_sha, "subject": None},
                    "carried_in_work": None,
                    "revert_carried": revert_carried,
                    "note": "reverted commit not resolvable in this repository",
                })
                continue
            full = resolved[1].strip()
            _, rev_subject, _ = run(
                ["git", "-C", str(repo), "log", "--format=%s", "-1", full]
            )
            carried = run(
                ["git", "-C", str(repo), "merge-base", "--is-ancestor", full, work]
            )[0] == 0
            if not carried and rev_subject.strip():
                carried = message_in_range(
                    repo, rev_subject.strip(), f"{baseline}..{work}"
                )
            candidates.append({
                "revert": {"hash": sha, "subject": subject},
                "reverted": {"hash": full, "subject": rev_subject.strip() or None},
                "carried_in_work": carried,
                "revert_carried": revert_carried,
            })
    return candidates, None


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="backport-branch-audit",
        description="Draft the mechanical part of a resume-audit (baseline diff + patch-id equivalence).",
    )
    ap.add_argument("--baseline", required=True, help="baseline ref (fork point / target branch)")
    ap.add_argument("--work", required=True, help="work branch under audit")
    ap.add_argument("--upstream", help="upstream ref for patch-id equivalence (optional)")
    ap.add_argument("--repo", help="path to the git repository (defaults to cwd)")
    ap.add_argument("--output", help="write JSON to this file instead of stdout")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve() if args.repo else Path.cwd().resolve()
    if not (repo / ".git").exists():
        code, _, _ = run(["git", "-C", str(repo), "rev-parse", "--git-dir"])
        if code != 0:
            print("error: --repo must be inside a git repository", file=sys.stderr)
            return 2

    for ref in (args.baseline, args.work):
        if not rev_exists(repo, ref):
            print(f"error: ref does not exist: {ref}", file=sys.stderr)
            return 2
    if args.upstream and not rev_exists(repo, args.upstream):
        print(f"error: ref does not exist: {args.upstream}", file=sys.stderr)
        return 2

    landed, err = log_entries(repo, f"{args.baseline}..{args.work}")
    if err:
        print(f"error: git log {args.baseline}..{args.work}: {err}", file=sys.stderr)
        return 2

    missing = None
    revert_sync = None
    if args.upstream:
        missing, err = cherry_missing(repo, args.work, args.upstream, args.baseline)
        if err:
            print(f"error: git cherry: {err}", file=sys.stderr)
            return 2
        revert_sync, err = revert_sync_candidates(repo, args.work, args.upstream, args.baseline)
        if err:
            print(f"error: git log (revert scan): {err}", file=sys.stderr)
            return 2

    result = {
        "version": VERSION,
        "tool": "backport-branch-audit",
        "baseline": args.baseline,
        "work": args.work,
        "upstream": args.upstream,
        "landed_candidates": landed,
        "missing_candidates": missing,
        "revert_sync_candidates": revert_sync,
        "note": (
            "Draft only: patch-id equivalence is text-level, and adapted "
            "backports change patch-id. Confirm every candidate semantically "
            "before writing the audit conclusion. In revert_sync_candidates, "
            "carried_in_work=true with revert_carried=false is a potential "
            "unsynced revert; revert_carried=true means the revert itself is "
            "already carried (synced) and the entry is informational."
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