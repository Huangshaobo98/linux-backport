#!/usr/bin/env python3
"""kb-find: deterministic topic lookup for backport knowledge assets.

Given touched paths and/or keywords, find which rules (+ linked playbooks),
module profiles, playbooks, and cases are relevant. This replaces
"agent greps the package to guess what applies" with a single query command,
so the agent does not need to repeatedly search the skill tree for themes.

Data sources (all inside knowledge/):

- rules/*.yaml      : match_by_paths, match_by_keywords, purpose, linked_playbooks
- modules/README.md : routing guide lines (`path/, keyword, ... -> profile.md`)
- cases/README.md   : case index lines ([date-subsystem-topic.md](./...): desc)
- playbooks/*.md    : file-name matching (PB-<THEME>-<SUBTHEME>.md)

Matching is deterministic (path prefix + keyword substring), so results are
reproducible and testable. This is a lookup aid, not a verdict: the agent
still decides which loaded knowledge actually applies.

Usage:
  python3 kb-find.py --paths net/core/dev.c --keywords lock,workqueue
  python3 kb-find.py --paths drivers/gpu/drm/foo.c --keywords refcount,teardown --json
  python3 kb-find.py --paths arch/arm64/kvm/spe.c

Exit code 0 on success (no matches is a valid result); 2 on usage errors.
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

VERSION = 1

KB = Path(__file__).resolve().parent.parent / "knowledge"
RULES_DIR = KB / "rules"
MODULES_README = KB / "modules" / "README.md"
CASES_README = KB / "cases" / "README.md"
PLAYBOOKS_DIR = KB / "playbooks"

MODULE_LINE_RE = re.compile(r"^-\s+`([^`]+)`,\s+(.+?)\s+->\s+`([^`]+)`$")
CASE_LINE_RE = re.compile(r"^-\s+\[([^\]]+)\]\(\./([^)]+)\):\s*(.+)$")


def norm_path(p):
    """Normalize a path for prefix matching: strip ./ and trailing slashes."""
    return p.strip().lstrip("./").rstrip("/")


def path_hits(match_paths, input_paths):
    """Return input paths that fall under any of match_paths (prefix match)."""
    hits = []
    for p in input_paths:
        np = norm_path(p)
        for mp in match_paths or []:
            if np == norm_path(mp) or np.startswith(norm_path(mp) + "/"):
                hits.append(np)
                break
    return hits


def keyword_hits(match_keywords, input_keywords, extra_text=None):
    """Return input keywords found in match_keywords or extra_text.

    Word-boundary match (allows suffixes, rejects substrings inside other
    words): 'lock' matches 'locking'/'locks' but not 'superblock'/'unlock'.
    """
    hits = []
    haystacks = [k.lower() for k in (match_keywords or [])]
    if extra_text:
        haystacks.append(extra_text.lower())
    for kw in input_keywords:
        pat = re.compile(r"\b" + re.escape(kw.lower()) + r"\w*")
        if any(pat.search(h) for h in haystacks):
            hits.append(kw)
    return hits


def load_rules():
    """Return [{rule, purpose, match_by_paths, match_by_keywords,
    linked_playbooks, checks, decision_prompts}] for every rules/*.yaml."""
    rules = []
    for path in sorted(RULES_DIR.glob("*.yaml")):
        if yaml is None:
            print("error: PyYAML is required to read rules/*.yaml", file=sys.stderr)
            sys.exit(2)
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        rules.append(
            {
                "rule": data.get("rule", path.stem),
                "purpose": data.get("purpose", ""),
                "match_by_paths": data.get("match_by_paths") or [],
                "match_by_keywords": data.get("match_by_keywords") or [],
                "linked_playbooks": data.get("linked_playbooks") or [],
                "checks": data.get("checks") or [],
                "decision_prompts": data.get("decision_prompts") or [],
            }
        )
    return rules


def load_modules():
    """Parse the modules/README.md routing guide into
    [{profile, paths, keywords}] entries."""
    entries = []
    if not MODULES_README.exists():
        return entries
    for line in MODULES_README.read_text(encoding="utf-8").splitlines():
        m = MODULE_LINE_RE.match(line)
        if not m:
            continue
        profile = m.group(3)
        tokens = [m.group(1)] + [t.strip("` ").strip() for t in m.group(2).split(",")]
        paths = [t for t in tokens if t.endswith("/") or t == t.rstrip("`").rstrip(" ")]
        paths = [norm_path(t) for t in tokens if t.endswith("/")]
        keywords = [t for t in tokens if not t.endswith("/")]
        entries.append({"profile": profile, "paths": paths, "keywords": keywords})
    return entries


def load_cases():
    """Parse the cases/README.md index into [{file, topic, description}],
    where topic is the subsystem segment of the file name."""
    entries = []
    if not CASES_README.exists():
        return entries
    for line in CASES_README.read_text(encoding="utf-8").splitlines():
        m = CASE_LINE_RE.match(line)
        if not m:
            continue
        fname, desc = m.group(1), m.group(3)
        topic = ""
        m2 = re.match(r"^\d{4}-\d{2}-\d{2}-([^-]+)-", fname)
        if m2:
            topic = m2.group(1)
        entries.append({"file": fname, "topic": topic, "description": desc})
    return entries


def load_playbooks():
    return sorted(p.name for p in PLAYBOOKS_DIR.glob("PB-*.md"))


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="kb-find",
        description="Deterministic topic lookup for backport knowledge assets.",
    )
    ap.add_argument("--paths", nargs="+", help="touched file paths (prefix matched)")
    ap.add_argument("--keywords", help="comma-separated keywords (substring matched)")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ap.add_argument(
        "--top",
        type=int,
        default=5,
        help="max rules to show (default 5); use --top 0 to show all",
    )
    args = ap.parse_args(argv)

    input_paths = [norm_path(p) for p in (args.paths or [])]
    input_keywords = [k.strip() for k in (args.keywords or "").split(",") if k.strip()]
    if not input_paths and not input_keywords:
        print("error: provide at least one of --paths or --keywords", file=sys.stderr)
        return 2

    rules = load_rules()
    modules = load_modules()
    cases = load_cases()
    playbooks = load_playbooks()

    rule_hits = []
    for r in rules:
        ph = path_hits(r["match_by_paths"], input_paths)
        kh = keyword_hits(r["match_by_keywords"], input_keywords)
        if ph or kh:
            rule_hits.append(
                {
                    "rule": r["rule"],
                    "purpose": r["purpose"],
                    "matched_paths": ph,
                    "matched_keywords": kh,
                    "linked_playbooks": r["linked_playbooks"],
                    "checks": r["checks"],
                    "score": 2 * len(kh) + len(ph),
                }
            )
    rule_hits.sort(key=lambda h: h["score"], reverse=True)
    shown_rules = rule_hits if args.top == 0 else rule_hits[: args.top]

    module_hits = []
    for m in modules:
        ph = path_hits(m["paths"], input_paths)
        kh = keyword_hits(m["keywords"], input_keywords)
        if ph or kh:
            module_hits.append(
                {
                    "profile": m["profile"],
                    "matched_paths": ph,
                    "matched_keywords": kh,
                    "score": 2 * len(ph) + len(kh),
                }
            )
    module_hits.sort(key=lambda h: h["score"], reverse=True)

    case_hits = []
    for c in cases:
        hay = c["file"].lower() + " " + c["description"].lower()
        kh = []
        for k in input_keywords:
            pat = re.compile(r"\b" + re.escape(k.lower()) + r"\w*")
            if pat.search(hay):
                kh.append(k)
        ph = [p for p in input_paths if p.split("/")[0] in c["file"]]
        if kh or ph:
            case_hits.append(
                {
                    "file": c["file"],
                    "topic": c["topic"],
                    "matched_paths": ph,
                    "matched_keywords": kh,
                    "score": 2 * len(kh) + len(ph),
                }
            )
    case_hits.sort(key=lambda h: h["score"], reverse=True)

    playbook_hits = sorted(
        p for p in playbooks if any(k.lower() in p.lower() for k in input_keywords)
    )

    result = {
        "version": VERSION,
        "tool": "kb-find",
        "inputs": {"paths": input_paths, "keywords": input_keywords},
        "rules": shown_rules,
        "modules": module_hits,
        "cases": case_hits,
        "playbooks": playbook_hits,
        "note": (
            "Deterministic lookup only: the agent still decides which loaded "
            "knowledge actually applies to the task."
        ),
    }

    if args.json:
        sys.stdout.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        return 0

    def fmt_paths_kw(ph, kh):
        parts = []
        if ph:
            parts.append("paths: " + ", ".join(ph))
        if kh:
            parts.append("keywords: " + ", ".join(kh))
        return "; ".join(parts)

    print(f"inputs: paths={input_paths or '-'} keywords={input_keywords or '-'}")
    print()
    print("== Rules ==")
    if not shown_rules:
        print("  (none)")
    for h in shown_rules:
        print(f"- {h['rule']} ({fmt_paths_kw(h['matched_paths'], h['matched_keywords'])})")
        if h["linked_playbooks"]:
            print(f"  linked: {', '.join(h['linked_playbooks'])}")
    print()
    print("== Module Profiles ==")
    if not module_hits:
        print("  (none)")
    for h in module_hits:
        print(f"- {h['profile']} ({fmt_paths_kw(h['matched_paths'], h['matched_keywords'])})")
    print()
    print("== Cases ==")
    if not case_hits:
        print("  (none)")
    for h in case_hits:
        print(f"- {h['file']} ({fmt_paths_kw(h['matched_paths'], h['matched_keywords'])})")
    print()
    print("== Playbooks (name match) ==")
    if not playbook_hits:
        print("  (none)")
    for p in playbook_hits:
        print(f"- {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())