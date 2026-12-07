#!/usr/bin/env python3
"""Automated backport application with three-tier degradation.

Facts-only automation participant under the linux-kernel-backport state machine.
It never makes semantic decisions and never calls an LLM.  When the
mechanical path needs judgment it emits a structured ``resolution_request``
and stops with ``needs_ai`` so the agent can take over inside the
MERGE_BLOCKED state (see tools/merge-state-guard.py).

Tiers:

  Tier 1  mechanical apply
          ``git apply --3way`` -> ``git apply`` -> ``git am --3way``.
          A successful ``--3way`` leaves the change staged (implies
          ``--index``).  An optional ``--build-cmd`` then compiles; a build
          failure routes to Tier 3 (undefined symbols) or back to the agent
          as a semantic-conflict suspicion (no symbols extractable).

  Tier 2  anchor preparation + resolution cache (no LLM)
          On apply failure the tool parses each conflicting hunk, locates
          anchor candidates in the target file, and checks the resolution
          cache (``.backport/auto-resolved/``).  On a cache hit whose target
          file state still matches, the stored decision is replayed without
          consulting the agent.  Otherwise the tool emits a
          ``resolution_request``; the agent classifies the conflict, writes a
          decision JSON and feeds it back via ``--resolve-request``.  The
          tool verifies the anchor pattern before editing, applies the
          decision locally, and remembers it in the cache keyed by patch
          content + target file state.

  Tier 3  dependency candidate search
          On a build failure with undefined symbols, ``git log -S`` searches
          the upstream repository for commits that introduce each symbol.
          Candidates are facts only (INV-1): the agent validates each one
          and folds it into the chain decision (CHAIN_CONFIRMED /
          FRAMEWORK_CLOSED).  Dependencies are never applied recursively by
          this tool - verification order belongs to the state machine.

Contract: tracked files must be clean before entry (``git status
--porcelain -uno`` empty).  The tool restores a clean tree whenever it
returns a non-``applied`` status.  Evidence lands in
``<repo>/.backport/auto-apply-NNNN.json`` and carries ``passed`` /
``returncode`` fields so the phase gates (``handoff-state-validate.py``)
and ``merge-state-guard.py --mode after-apply`` accept it like an
apply-runner result: every non-``applied`` evidence file is a failed
attempt that owes exactly one MERGE_BLOCKED conflict record bound to it.
Each evidence file also self-identifies (``patch``, ``patch_sha256``,
optional ``--unit`` label, ``processed_at``) so the derived ledger
(``tools/state-ledger.py``) can correlate attempts to units mechanically.
Pre-existing ``*.rej`` files are foreign evidence and are never deleted
by this tool - they belong to the manual ``git apply --reject`` flow.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

STATUS_APPLIED = "applied"
STATUS_NEEDS_AI = "needs_ai"
STATUS_NEEDS_DEPS = "needs_deps"
STATUS_FAILED = "failed"

# Gate-compatible view of each status: handoff-state-validate and
# merge-state-guard pair evidence files by (passed, returncode).
EXIT_CODE = {
    STATUS_APPLIED: 0,
    STATUS_NEEDS_AI: 10,
    STATUS_NEEDS_DEPS: 10,
    STATUS_FAILED: 11,
}

CONTEXT_PREFIX = " "
DEL_PREFIX = "-"
ADD_PREFIX = "+"


def die(msg: str, code: int = 2) -> None:
    print(f"auto-apply: {msg}", file=sys.stderr)
    raise SystemExit(code)


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], text=True, capture_output=True
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def repo_root(path: Path) -> Path:
    return Path(git(path, "rev-parse", "--show-toplevel").strip())


def next_evidence_path(repo: Path) -> Path:
    d = repo / ".backport"
    d.mkdir(exist_ok=True)
    existing = [p.name for p in d.glob("auto-apply-*.json")]
    nums = [int(n[11:-5]) for n in existing if n[11:-5].isdigit()]
    return d / f"auto-apply-{max(nums, default=0) + 1:04d}.json"


def ensure_backport_excluded(root: Path) -> None:
    """Best-effort local exclude so '.backport/' never lands in 'git add -A'.

    Uses the per-worktree exclude path and prints a note when it writes; the
    shared repository configuration is never edited silently."""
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


def _active_operations(repo: Path) -> list[str]:
    """Git operation markers that indicate an unfinished apply attempt."""
    git_dir = Path(git(repo, "rev-parse", "--git-dir").strip())
    if not git_dir.is_absolute():
        git_dir = repo / git_dir
    markers = ("rebase-apply", "rebase-merge", "CHERRY_PICK_HEAD", "MERGE_HEAD", "AM_HEAD", "REVERT_HEAD", "BISECT_LOG")
    return [m for m in markers if (git_dir / m).exists()]


def require_clean_tree(repo: Path) -> None:
    """Precondition: no unfinished apply attempt and tracked files clean."""
    ops = _active_operations(repo)
    if ops:
        die(f"an apply attempt is still in progress ({', '.join(ops)}): "
            "classify that attempt first if it failed (it enters MERGE_BLOCKED "
            "and owes a conflict record), then abort it (e.g. git am --abort) "
            "or finish it, and re-run auto-apply - the re-attempt writes the "
            "evidence file a record can bind to")
    out = git(repo, "status", "--porcelain", "-uno")
    if out.strip():
        die("tracked files are not clean; land or stash real work before running "
            "auto-apply (git status --porcelain -uno shows "
            f"{len(out.splitlines())} entries); if this is residue from a manual "
            "apply attempt, classify that attempt and restore the tree first")


def require_plan_approval(repo: Path) -> None:
    """Pre-execution gate: a user-approved plan must exist before any edit."""
    plan = repo / ".backport" / "plan.md"
    brief = repo / ".backport" / "task-brief.md"
    marker = re.compile(r"(?m)^plan approved by user, .+$")
    approved = (
        plan.is_file()
        and brief.is_file()
        and marker.search(brief.read_text(encoding="utf-8", errors="replace"))
    )
    if not approved:
        die("pre-execution plan gate: no user-approved .backport/plan.md; "
            "complete requirement-clarification Phase B (present the plan, get "
            "approval) before touching the tree")


def clean_tree(repo: Path) -> bool:
    """Restore the pre-entry clean state: abort am, reset index+worktree.

    Never touches *.rej: tier-1 methods (git apply [--3way], git am --3way)
    do not create .rej files, so any .rej present is foreign evidence from a
    manual git-apply --reject attempt and must survive for classification.
    Returns True only when the tracked tree is verifiably clean afterwards."""
    git_dir = Path(git(repo, "rev-parse", "--git-dir").strip())
    if not git_dir.is_absolute():
        git_dir = repo / git_dir
    if (git_dir / "rebase-apply").exists():
        subprocess.run(["git", "-C", str(repo), "am", "--abort"],
                       capture_output=True)
    subprocess.run(["git", "-C", str(repo), "reset", "--hard", "HEAD"],
                   capture_output=True)
    return tree_state(repo) == "clean"


def tree_state(repo: Path) -> str:
    """Report the tracked worktree state as 'clean' or 'dirty' (verified)."""
    proc = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "-uno"],
        text=True, capture_output=True,
    )
    if proc.returncode:
        return "unknown"
    return "dirty" if proc.stdout.strip() else "clean"


# --------------------------------------------------------------------------
# Tier 1: mechanical apply
# --------------------------------------------------------------------------

def tier1_apply(repo: Path, patch: Path) -> dict:
    """Try to apply the patch mechanically.  Cleans up after each failure so
    later attempts (and the returned conflict surface) see a clean tree."""
    methods = [
        (["apply", "--3way", "--whitespace=fix", str(patch)], "git apply --3way"),
        (["apply", "--whitespace=fix", str(patch)], "git apply"),
        (["am", "--3way", "--whitespace=fix", str(patch)], "git am --3way"),
    ]
    last_stderr = ""
    for argv, label in methods:
        proc = subprocess.run(
            ["git", "-C", str(repo), *argv],
            text=True, capture_output=True,
        )
        if proc.returncode == 0:
            return {"ok": True, "method": label, "stderr": proc.stderr.strip()}
        last_stderr = proc.stderr.strip()
        if not clean_tree(repo):
            return {"ok": False, "method": None, "stderr": last_stderr,
                    "tree_state": "dirty"}
    return {"ok": False, "method": None, "stderr": last_stderr,
            "tree_state": "clean"}


def run_build(repo: Path, build_cmd: Optional[str]) -> Optional[dict]:
    if not build_cmd:
        return None
    proc = subprocess.run(
        ["bash", "-lc", build_cmd], cwd=repo, text=True, capture_output=True
    )
    missing = extract_missing_symbols(proc.stderr + proc.stdout)
    return {
        "ok": proc.returncode == 0,
        "log_tail": (proc.stderr + proc.stdout)[-2000:],
        "missing_symbols": missing,
    }


def extract_missing_symbols(log: str) -> list[str]:
    """Pull undefined / implicit symbols from a build log (facts only)."""
    syms: list[str] = []
    pats = [
        re.compile(r"undefined reference to `([^']+)'"),
        re.compile(r"'([A-Za-z_][A-Za-z0-9_]*)' undeclared"),
        re.compile(r"implicit declaration of function '([^']+)'"),
        re.compile(r"use of undeclared identifier '([^']+)'"),
    ]
    for pat in pats:
        for m in pat.finditer(log):
            if m.group(1) not in syms:
                syms.append(m.group(1))
    return syms


# --------------------------------------------------------------------------
# Patch parsing for Tier 2
# --------------------------------------------------------------------------

@dataclass
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    func: str
    context: list[str] = field(default_factory=list)
    dels: list[str] = field(default_factory=list)
    adds: list[str] = field(default_factory=list)


@dataclass
class FilePatch:
    path: str
    hunks: list[Hunk] = field(default_factory=list)


def parse_patch(patch_text: str) -> list[FilePatch]:
    files: list[FilePatch] = []
    cur: Optional[FilePatch] = None
    cur_hunk: Optional[Hunk] = None
    for line in patch_text.splitlines():
        if line.startswith("diff --git"):
            match = re.search(r" b/(.+)$", line)
            if not match:
                raise ValueError("malformed diff header: missing b/ path")
            cur = FilePatch(path=match.group(1))
            files.append(cur)
            cur_hunk = None
        elif line.startswith("@@") and cur is not None:
            m = re.match(
                r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)", line
            )
            if not m:
                raise ValueError("malformed hunk header")
            cur_hunk = Hunk(
                old_start=int(m.group(1)),
                old_count=int(m.group(2) or "1"),
                new_start=int(m.group(3)),
                new_count=int(m.group(4) or "1"),
                func=m.group(5).strip(),
            )
            cur.hunks.append(cur_hunk)
        elif cur_hunk is not None:
            if line.startswith(DEL_PREFIX):
                cur_hunk.dels.append(line[1:])
                cur_hunk.context.append(line[1:])
            elif line.startswith(ADD_PREFIX):
                cur_hunk.adds.append(line[1:])
                cur_hunk.context.append(line[1:])
            elif line.startswith(CONTEXT_PREFIX):
                cur_hunk.context.append(line[1:])
            elif line.startswith("\\"):
                pass  # "\ No newline" marker
    return files


def anchor_candidates(repo: Path, target_rel: str, hunk: Hunk) -> list[dict]:
    """Rank anchor hints for one hunk by *rarity in the target file*.

    A good anchor is a token that appears in the hunk's deleted/context lines
    and rarely in the target - rare tokens locate a stable line.  Pure facts;
    the agent picks the anchor, the tool only ranks the hints."""
    target = (repo / target_rel).resolve()
    if not target.is_relative_to(repo.resolve()) or target.is_symlink() or not target.exists():
        return []
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    tokens: list[str] = []
    for d in hunk.dels:
        tokens.extend(_identifiers(d))
    for c in hunk.context:
        tokens.extend(_identifiers(c))
    unique = sorted(set(tokens))
    scored: list[tuple[int, str, list[int]]] = []
    for tok in unique:
        hits = [i for i, ln in enumerate(lines, 1) if tok in ln]
        if hits:
            scored.append((len(hits), tok, hits))
    scored.sort(key=lambda t: t[0])  # rarest first
    cands: list[dict] = []
    for occurrences, tok, hits in scored[:8]:
        cands.append({
            "token": tok,
            "occurrences_in_target": occurrences,
            "line_nos": hits[:5],
            "sample_lines": {i: lines[i - 1] for i in hits[:5]},
        })
    return cands


def _identifiers(line: str) -> list[str]:
    toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", line)
    return [t for t in toks if len(t) > 3]


def tier2_analyze(repo: Path, patch: Path, apply_fact: dict,
                  cache_status: str) -> dict:
    """Produce a facts-only resolution request for the agent.

    The agent (our state machine, MERGE_BLOCKED) reads ``resolution_request``,
    classifies the conflict, then answers with a decision JSON consumed by
    ``--resolve-request``.  The semantic call is the agent's; this tool only
    ranks anchor hints."""
    text = patch.read_text(encoding="utf-8", errors="replace")
    files = parse_patch(text)
    requests = []
    for fp in files:
        for hunk in fp.hunks:
            requests.append({
                "file": fp.path,
                "hunk_func": hunk.func,
                "del_lines": hunk.dels,
                "add_lines": hunk.adds,
                "anchor_candidates": anchor_candidates(repo, fp.path, hunk),
                "is_pure_add": not hunk.dels,
                "is_pure_del": not hunk.adds,
            })
    return {
        "resolution_request": requests,
        "cache_status": cache_status,
        "apply_stderr": apply_fact.get("stderr", ""),
    }


# --------------------------------------------------------------------------
# Tier 3: dependency candidate search
# --------------------------------------------------------------------------

def search_dependency_candidates(upstream: Path, symbols: list[str],
                                 cap_per_symbol: int) -> list[dict]:
    """Facts-only ``git log -S`` search, oldest-first (natural replay order).

    No recursion and no application: each candidate is validated by the agent
    and folded into the chain decision (INV-1)."""
    found: list[dict] = []
    seen: set[str] = set()
    for sym in symbols:
        # trailing %x00 makes every record end with NUL before git's newline,
        # giving an unambiguous "\x00\n" record separator (same trick as
        # fixes-chain.py); without it multi-commit logs would not split.
        proc = subprocess.run(
            ["git", "-C", str(upstream), "log", "--no-merges", "--reverse",
             f"-S{sym}", "--format=%H%x00%s%x00"],
            text=True, capture_output=True,
        )
        count = 0
        for block in proc.stdout.split("\x00\n"):
            parts = block.split("\x00")
            if len(parts) != 2 or not parts[0]:
                continue
            sha, subj = parts
            if sha in seen:
                continue
            seen.add(sha)
            found.append({"commit": sha, "subject": subj, "symbol": sym})
            count += 1
            if count >= cap_per_symbol:
                break
    return found


# --------------------------------------------------------------------------
# Resolution: apply the agent's decision locally (+ cache)
# --------------------------------------------------------------------------

def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def cache_path(repo: Path, patch: Path) -> Path:
    sha = hashlib.sha256(patch.read_bytes()).hexdigest()
    return repo / ".backport" / "auto-resolved" / f"{sha[:12]}.json"


def load_cache(repo: Path, patch: Path) -> Optional[dict]:
    """Load a stored resolution when the target files still match its state."""
    path = cache_path(repo, patch)
    if not path.exists():
        return None
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    files_before = entry.get("files_before")
    if not isinstance(files_before, dict):
        return None
    for rel, sha_before in files_before.items():
        if not isinstance(rel, str) or not isinstance(sha_before, str):
            return None
        if ".git" in Path(rel).parts:
            return None  # never replay a cache that targets git metadata
        target = (repo / rel).resolve()
        if (not target.is_relative_to(repo.resolve()) or target.is_symlink()
                or not target.exists() or _sha256_file(target) != sha_before):
            return None  # stale: target moved on
    return entry


def save_cache(repo: Path, patch: Path, files_before: dict[str, str],
               decision: list[dict]) -> None:
    path = cache_path(repo, patch)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
        "created": datetime.now().isoformat(timespec="seconds"),
        "files_before": files_before,
        "decision": decision,
    }
    path.write_text(json.dumps(entry, indent=2, ensure_ascii=False),
                    encoding="utf-8")


def _context_type(item: dict) -> str:
    """Return the normalized anchor context type."""
    return str(item.get("anchor_context_type", "before_context"))


def _validate_item(repo: Path, item: dict, file_lines: dict[str, list[str]]) -> Optional[str]:
    """Phase-1 validation for one decision item.  Returns a reject reason or None."""
    if not item.get("mergeable", False):
        return "agent marked not mergeable"
    adds = item.get("add_lines", [])
    if not isinstance(adds, list) or any(not isinstance(line, str) for line in adds):
        return "add_lines must be an array of strings"
    rel = item.get("file")
    if not isinstance(rel, str) or not rel:
        return "file must be a non-empty relative path"
    if ".git" in Path(rel).parts:
        return "refusing to edit git metadata"
    raw_target = repo / rel
    if raw_target.is_symlink():
        return "refusing to edit a symlink"
    target = raw_target.resolve()
    if not target.is_relative_to(repo.resolve()):
        return "file path escapes repository"
    if not item.get("add_lines") and _context_type(item) == "current_line":
        return "current-line decision requires non-empty add_lines"
    if not target.is_file():
        return "target file missing"
    if item["file"] not in file_lines:
        file_lines[item["file"]] = target.read_text(
            encoding="utf-8", errors="replace").splitlines()
    lines = file_lines[item["file"]]
    try:
        anchor = int(item["anchor_line"])
    except (KeyError, TypeError, ValueError):
        return "anchor_line missing or not an integer"
    if anchor < 1 or anchor > len(lines):
        return f"anchor_line {anchor} out of range (1..{len(lines)})"
    pattern = str(item.get("anchor_pattern", "")).strip()
    if pattern:
        actual = lines[anchor - 1].strip()
        if pattern != actual and pattern not in actual:
            return (f"anchor_pattern mismatch at line {anchor}: "
                    f"expected {pattern!r}, found {actual!r}")
    return None


def apply_resolution(repo: Path, items: list[dict]) -> dict:
    """Two-phase application of the agent's decision.

    Phase 1 validates every item (file exists, anchor in range, anchor
    pattern matches) so a bad item cannot leave a half-edited tree.
    Phase 2 applies items grouped per file in descending anchor order, so
    earlier insertions cannot shift later anchors.  The tool only edits
    text; the agent owns the semantic verdict."""
    if not items:
        return {"ok": False, "reason": "decision must contain at least one item", "tree_state": tree_state(repo)}
    file_lines: dict[str, list[str]] = {}
    for item in items:
        reason = _validate_item(repo, item, file_lines)
        if reason:
            return {"ok": False, "reason": reason, "item": item,
                    "tree_state": tree_state(repo)}

    files_before: dict[str, str] = {}
    per_file: dict[str, list[dict]] = {}
    for item in items:
        per_file.setdefault(item["file"], []).append(item)
        if item["file"] not in files_before:
            files_before[item["file"]] = _sha256_file(repo / item["file"])

    original_lines = {rel: list(lines) for rel, lines in file_lines.items()}
    try:
        for rel, file_items in per_file.items():
            lines = file_lines[rel]
            for item in sorted(file_items, key=lambda it: -int(it["anchor_line"])):
                anchor = int(item["anchor_line"])
                adds = item.get("add_lines", [])
                ctype = _context_type(item)
                if ctype == "before_context":
                    lines = lines[:anchor] + adds + lines[anchor:]
                elif ctype == "after_context":
                    lines = lines[:anchor - 1] + adds + lines[anchor - 1:]
                else:
                    lines = lines[:anchor - 1] + adds + lines[anchor:]
            target = (repo / rel).resolve()
            target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except (OSError, TypeError, ValueError) as exc:
        for rel, lines in original_lines.items():
            try:
                (repo / rel).write_text("\n".join(lines) + "\n", encoding="utf-8")
            except OSError:
                pass
        return {"ok": False, "reason": f"resolution write failed: {exc}",
                "tree_state": ("restored" if tree_state(repo) == "clean"
                               else "restore-failed")}

    return {"ok": True, "files_touched": sorted(per_file),
            "files_before": files_before}


# --------------------------------------------------------------------------
# Shared post-apply handling (build -> tier3 / needs_ai / applied)
# --------------------------------------------------------------------------

def post_apply(repo: Path, args: argparse.Namespace, tier: int,
               method: str, extra: dict) -> dict:
    build = run_build(repo, args.build_cmd)
    if build and not build["ok"]:
        base = {"tier": tier, "method": method, "build": build,
                "tree_state": "clean"}
        base.update(extra)
        if build["missing_symbols"]:
            if not args.upstream:
                base["tree_state"] = "clean" if clean_tree(repo) else "dirty"
                base["status"] = STATUS_NEEDS_AI
                base["reason"] = ("build failed with undefined symbols but no "
                                  "--upstream given for dependency search")
                return base
            deps = search_dependency_candidates(
                Path(args.upstream), build["missing_symbols"], args.max_deps)
            base["tree_state"] = "clean" if clean_tree(repo) else "dirty"
            base["status"] = STATUS_NEEDS_DEPS
            base["found_dependencies"] = deps
            return base
        base["tree_state"] = "clean" if clean_tree(repo) else "dirty"
        base["status"] = STATUS_NEEDS_AI
        base["reason"] = "build failed without extractable symbols"
        return base
    out = {"status": STATUS_APPLIED, "tier": tier, "method": method,
           "build": build}
    out.update(extra)
    return out


def run_auto_apply(args: argparse.Namespace) -> dict:
    repo = repo_root(Path(args.repo).resolve())
    patch = Path(args.patch)

    fact = tier1_apply(repo, patch)
    if fact["ok"]:
        return post_apply(repo, args, tier=1, method=fact["method"], extra={})

    # Tier 2: resolution cache replay, else prepare the agent request.
    cache_entry = load_cache(repo, patch)
    if cache_entry is not None:
        res = apply_resolution(repo, cache_entry["decision"])
        if res.get("ok"):
            return post_apply(
                repo, args, tier=2, method="cached-resolution",
                extra={"cached": True, "files_touched": res["files_touched"]})
        cache_status = f"stale: {res.get('reason', 'replay rejected')}"
    else:
        cache_status = "miss"

    analysis = tier2_analyze(repo, patch, fact, cache_status)
    return {
        "status": STATUS_NEEDS_AI,
        "tier": 2,
        "apply_method": fact["method"],
        "analysis": analysis,
        "tree_state": tree_state(repo),
    }


def decision_coverage(patch: Optional[Path], items: list[dict]) -> Optional[dict]:
    """Facts-only completeness view: does the decision cover the patch?

    A partial decision (some patch file or hunk unanswered) would otherwise
    apply silently as ``applied`` with missing content.  The tool cannot know
    which omissions are intentional (e.g. proven-skippable missing files), so
    it reports the counts and the undecided file names; the agent must
    reconcile them before trusting the resolution."""
    if patch is None:
        return None
    try:
        files = parse_patch(patch.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None
    if not files or not any(fp.hunks for fp in files):
        return None
    patch_files = {fp.path for fp in files}
    decided_files = {str(it.get("file")) for it in items if it.get("file")}
    coverage = {
        "patch_files": sorted(patch_files),
        "decided_files": sorted(decided_files),
        "patch_hunks": sum(len(fp.hunks) for fp in files),
        "decision_items": len(items),
    }
    undecided = patch_files - decided_files
    if undecided:
        coverage["undecided_files"] = sorted(undecided)
    if len(items) < coverage["patch_hunks"]:
        coverage["note"] = ("fewer decision items than patch hunks - confirm the "
                            "mapping is intentional (an item may express several "
                            "hunks, but a partial decision lands partial content)")
    coverage["complete"] = not undecided and len(items) >= coverage["patch_hunks"]
    return coverage


def run_resolve(args: argparse.Namespace) -> dict:
    repo = repo_root(Path(args.repo).resolve())
    decision = json.loads(Path(args.resolve_request).read_text(encoding="utf-8"))
    items = decision if isinstance(decision, list) else [decision]

    coverage = decision_coverage(Path(args.patch) if args.patch else None, items)
    if coverage is None or coverage.get("complete") is not True:
        return {"status": STATUS_FAILED, "reason": "resolution does not cover every patch file and hunk", "decision_coverage": coverage, "tree_state": tree_state(repo)}

    res = apply_resolution(repo, items)
    if not res.get("ok"):
        return {"status": STATUS_FAILED, "reason": res.get("reason"),
                "item": res.get("item"), "tree_state": tree_state(repo)}

    extra = {"files_touched": res["files_touched"], "decision_coverage": coverage}

    result = post_apply(repo, args, tier=2, method="agent-resolution",
                         extra=extra)


    # Remember a mechanically-proven resolution: cache on applied and on
    # needs_deps (build failure there is dependency-related, not anchor
    # related).  Do NOT cache a needs_ai build failure - unproven.
    if args.patch and result["status"] in (STATUS_APPLIED, STATUS_NEEDS_DEPS):
        save_cache(repo, Path(args.patch), res["files_before"], items)
    return result


def main() -> int:
    started = datetime.now(timezone.utc)
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="target git worktree")
    ap.add_argument("--patch", help="patch file to apply (also keys the resolution cache)")
    ap.add_argument("--upstream", default=None,
                    help="upstream repo for dependency symbol search (Tier 3); "
                         "only required when a build failure yields symbols")
    ap.add_argument("--build-cmd", default=None,
                    help="optional build command; runs after a successful apply")
    ap.add_argument("--max-deps", type=int, default=5,
                    help="max dependency commits collected per missing symbol")
    ap.add_argument("--unit", default=None,
                    help="optional semantic-unit label (series position or patch "
                         "name) recorded in the evidence; feeds the derived "
                         "per-unit ledger (tools/state-ledger.py)")
    ap.add_argument("--resolve-request", default=None,
                    help="agent-produced resolution JSON to apply locally; "
                         "pass --patch too so the resolution is cached")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    try:
        repo = repo_root(repo)
        ensure_backport_excluded(repo)
        require_clean_tree(repo)
        require_plan_approval(repo)
        if args.patch:
            patch_path = Path(args.patch)
            if not patch_path.is_absolute():
                patch_path = Path.cwd() / patch_path
            args.patch = str(patch_path.resolve())
        if args.upstream:
            upstream_path = Path(args.upstream)
            if not upstream_path.is_absolute():
                upstream_path = Path.cwd() / upstream_path
            args.upstream = str(upstream_path.resolve())

        if args.resolve_request:
            if not args.patch:
                die("--patch is required with --resolve-request "
                    "(the patch keys the resolution cache)")
            result = run_resolve(args)
        else:
            if not args.patch:
                die("--patch is required unless --resolve-request is given")
            result = run_auto_apply(args)
    except (RuntimeError, ValueError, OSError, json.JSONDecodeError, SystemExit) as exc:
        if not repo.is_dir():
            print(json.dumps({
                "tool": "auto-apply",
                "outcome": "ERROR",
                "error": str(exc),
                "facts_only": True,
            }))
            return 2
        result = {"status": STATUS_FAILED, "reason": str(exc), "tree_state": tree_state(repo)}

    status = result["status"]
    out = next_evidence_path(repo)
    payload = {"status": status, "tool": "auto-apply", "repo": str(repo), **result}
    # Gate compatibility: handoff-state-validate and merge-state-guard pair
    # evidence via (passed, returncode); make every auto-apply evidence file
    # drop-in compatible with the apply-runner result schema.
    payload["passed"] = status == STATUS_APPLIED
    payload["returncode"] = EXIT_CODE.get(status, 2)
    # Self-identification so a resuming agent can correlate evidence to units
    # without conversation context (feeds tools/state-ledger.py).
    if args.patch:
        patch_path = Path(args.patch)
        payload["patch"] = str(patch_path.resolve())
        try:
            payload["patch_sha256"] = hashlib.sha256(
                patch_path.read_bytes()).hexdigest()
        except OSError:
            pass
    if args.unit:
        payload["unit"] = args.unit
    payload["processed_at"] = started.isoformat()
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(json.dumps({"evidence": str(out), "status": status},
                     ensure_ascii=False))
    return 0 if status == STATUS_APPLIED else EXIT_CODE.get(status, 2)
    raise SystemExit(EXIT_CODE.get(status, 2))


if __name__ == "__main__":
    raise SystemExit(main())
