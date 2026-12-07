#!/usr/bin/env python3
"""Inventory vendor-convention markers in a commit range (facts only).

Purpose: landed vendor history is not judged (its own conventions are
authoritative); it is INVENTORIED. If the material ever leaves the
vendor environment - a public release branch, an upstream submission, a
GitHub mirror - this scan says exactly which commits carry marks that
would need scrubbing first:

  - internal email domains (author, committer, trailer sign-offs)
  - gerrit Change-Id trailers (workflow fingerprint)
  - vendor publish-intent lines (e.g. 'Mainline: Open-Source' - the
    tree's own open-sourcing decision flag, not an attribution claim)
  - any custom regex patterns from a local patterns file

No exit-code gate: this is an audit aid, not a pass/fail device.

Usage:
  bk publish-marks-scan --repo ./vendor-tree --base <baseline> \\
      [--email-domain corp.example.com] [--patterns my-patterns.txt]

The patterns file holds one `name<TAB>regex` pair per line (comments
with '#'); hits are reported per commit. Keep it outside the repository
when it embeds internal identifiers (the same discipline as the
maintainer's local banned-pattern list).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

TRAILER_EMAIL_RE = re.compile(
    r"^(?:Signed-off-by|Acked-by|Reviewed-by|Tested-by|Reported-by|"
    r"Cherry-picked-by|Cherry-pick-and-reworked-by|Backported-by|"
    r"Co-developed-by|Suggested-by):.*?<([^>]+)>",
    re.IGNORECASE | re.MULTILINE,
)
CHANGE_ID_RE = re.compile(r"^Change-Id:\s*I[0-9a-f]+", re.IGNORECASE | re.MULTILINE)
# Vendor publish-intent bookkeeping (open-sourcing decision flag), not
# an attribution claim.
MAINLINE_LINE_RE = re.compile(r"^Mainline:\s*(\S[^\n]*)$", re.IGNORECASE | re.MULTILINE)
IDENT_EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+)")


def git(repo: Path, *argv: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(repo), *argv],
                          text=True, capture_output=True)
    return proc.returncode, proc.stdout


def load_patterns(path: str | None) -> list[tuple[str, re.Pattern]]:
    out: list[tuple[str, re.Pattern]] = []
    if not path:
        return out
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "\t" not in line:
            raise ValueError(f"patterns file line lacks 'name<TAB>regex': {line!r}")
        name, rx = line.split("\t", 1)
        out.append((name, re.compile(rx)))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="publish-marks-scan", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--base", required=True, help="baseline rev; scan <base>..HEAD")
    ap.add_argument("--email-domain", action="append", default=[],
                    help="internal email domain to flag (repeatable)")
    ap.add_argument("--patterns", help="local patterns file: 'name<TAB>regex' per line")
    ap.add_argument("--output", help="write JSON here instead of stdout")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    code, out = git(repo, "rev-list", "--reverse", f"{args.base}..HEAD")
    if code != 0:
        print(json.dumps({"tool": "publish-marks-scan", "outcome": "ERROR",
                          "error": f"cannot list commits {args.base}..HEAD"}))
        return 2
    domains = [d.lower().lstrip("@") for d in args.email_domain]
    try:
        custom = load_patterns(args.patterns)
    except (OSError, ValueError) as exc:
        print(json.dumps({"tool": "publish-marks-scan", "outcome": "ERROR",
                          "error": str(exc)}))
        return 2

    marked: list[dict[str, object]] = []
    for sha in out.split():
        _, body = git(repo, "log", "--format=%B", "-1", sha)
        _, ids = git(repo, "log", "--format=%an <%ae>%n%cn <%ce>", "-1", sha)
        hits: dict[str, object] = {}
        internal_emails = sorted({
            email.strip().lower()
            for email in TRAILER_EMAIL_RE.findall(body)
            if any(email.strip().lower().endswith("@" + d) for d in domains)
        })
        identity_emails = sorted({
            em.lower()
            for ln in ids.splitlines()
            for em in IDENT_EMAIL_RE.findall(ln)
            if any(em.lower().endswith("@" + d) for d in domains)
        })
        if internal_emails:
            hits["internal_trailer_emails"] = internal_emails
        if identity_emails:
            hits["internal_identities"] = identity_emails
        if CHANGE_ID_RE.search(body):
            hits["change_id"] = True
        mainline = [m.group(1).strip() for m in MAINLINE_LINE_RE.finditer(body)]
        if mainline:
            hits["mainline_lines"] = mainline
        for name, rx in custom:
            found = sorted(set(rx.findall(body)))
            if found:
                hits[f"custom:{name}"] = found
        if hits:
            marked.append({"commit": sha, "marks": hits})

    summary = {
        "tool": "publish-marks-scan",
        "repo": str(repo),
        "base": args.base,
        "commits_scanned": len(out.split()),
        "marked_commits": marked,
        "marked_count": len(marked),
        "email_domains": domains,
        "note": "facts only; landed history is inventoried, not judged - "
                "scrub these marks before any public exposure of the material",
        "outcome": "FACTS",
    }
    text = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
