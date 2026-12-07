#!/usr/bin/env python3
"""Match patch paths and text against the package's YAML rule declarations.

This is a lightweight matcher for the repository's intentionally simple rule
shape; it is not a general YAML parser and does not execute rule decisions.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path


def parse_rule(path: Path) -> tuple[str | None, list[str], list[str]]:
    rule = None
    sections: dict[str, list[str]] = {"match_by_paths": [], "match_by_keywords": []}
    active: str | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("rule:"):
            rule = line.split(":", 1)[1].strip().strip("'\"")
            active = None
        elif not raw.startswith(" ") and line.endswith(":"):
            active = line[:-1]
        elif active in sections and line.startswith("-"):
            value = line[1:].strip().strip("'\"")
            if value:
                sections[active].append(value)
    return rule, sections["match_by_paths"], sections["match_by_keywords"]


def path_matches(path: str, pattern: str) -> bool:
    return path.startswith(pattern) if pattern.endswith("/") else fnmatch.fnmatch(path, pattern)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules-dir", default="knowledge/rules")
    parser.add_argument("--path", action="append", default=[])
    parser.add_argument("--paths-file")
    parser.add_argument("--text")
    parser.add_argument("--text-file")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    paths = list(args.path)
    try:
        if args.paths_file:
            paths.extend(x.strip() for x in Path(args.paths_file).read_text(encoding="utf-8").splitlines() if x.strip())
        text = args.text or ""
        if args.text_file:
            text += "\n" + Path(args.text_file).read_text(encoding="utf-8")
        matches: list[dict[str, object]] = []
        for rule_file in sorted(Path(args.rules_dir).glob("*.yaml")):
            rule, path_patterns, keywords = parse_rule(rule_file)
            if not rule:
                continue
            path_hits = sorted({p for p in paths for pattern in path_patterns if path_matches(p, pattern)})
            keyword_hits = sorted({k for k in keywords if k.lower() in text.lower()})
            if path_hits or keyword_hits:
                matches.append({"rule": rule, "file": str(rule_file), "path_hits": path_hits, "keyword_hits": keyword_hits})
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    payload = {"tool": "rule-match", "matches": matches, "facts_only": True}
    output = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
