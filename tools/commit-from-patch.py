#!/usr/bin/env python3
"""commit-from-patch: deterministic commit message construction from a patch file.

When `git am` cannot be used (conflict resolved by hand, partial apply), the
commit message must still carry the upstream author and subject. Hand-writing
it with a heredoc loses fields; this tool derives the message mechanically
from the patch header.

Prints the constructed message to stdout - pipe it into git:

  git commit -s -F - < <(python3 tools/commit-from-patch.py --patch NNNN-foo.patch \
      --note "adapted to target fault.c which lacks bad_area")

or use --write MSGFILE for `git commit -F MSGFILE`.

Message layout:
  <Subject with [PATCH n/m] prefix stripped>
  <blank>
  [<body paragraphs if any>]
  [<--note paragraph(s) marked as backport adaptation notes>]
  (cherry picked from commit <full-sha> upstream)
  Source-commit: <from patch header if present>
  Link: <from patch header if present>

  Signed-off-by: <--signoff value>
  (upstream authorship is recorded via `git commit --author`, not the body)

The upstream author is NOT embedded in the message body; pass it to git:
  git commit --author "<Name> <email>" ...
`--print-author` emits the parsed author as shell-quoted string on stderr
for easy reuse.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from email.parser import Parser
from pathlib import Path


def parse_patch_header(text: str) -> dict:
    """Extract From/Subject/Date/body from an RFC822-style patch header."""
    # split headers from body at first blank line
    head_end = text.find("\n\n")
    if head_end == -1:
        return {}
    header_text = text[:head_end]
    msg = Parser().parsestr(header_text)
    out = {
        "author_name": (msg.get("From") or "").strip(),
        "subject": (msg.get("Subject") or "").strip(),
        "date": (msg.get("Date") or "").strip(),
    }
    return out


def strip_patch_prefix(subject: str) -> str:
    return re.sub(r"^\[PATCH[^\]]*\]\s*", "", subject)


def extract_source_commit(text: str) -> str | None:
    m = re.search(r"^(?:commit|From)\s+([0-9a-f]{7,40})\b", text, re.MULTILINE)
    return m.group(1) if m else None


TRAILER_LINE_RE = re.compile(
    r"^(Signed-off-by|Reviewed-by|Acked-by|Tested-by|"
    r"Co-developed-by|Reported-by|Suggested-by|Fixes|Cc|Link):"
)


def split_body_trailers(body_text: str) -> tuple[list[str], list[str]]:
    """Split an upstream message into (non-trailer paragraphs, trailing
    trailer lines). Adaptation notes must be inserted between the two."""
    lines = body_text.rstrip().splitlines()
    i = len(lines)
    while i > 0 and (not lines[i - 1].strip() or TRAILER_LINE_RE.match(lines[i - 1])):
        i -= 1
    main = "\n".join(lines[:i]).strip()
    trailers = [ln for ln in lines[i:] if ln.strip()]
    paras = [p.strip() for p in re.split(r"\n\s*\n", main) if p.strip()]
    return paras, trailers


def build_message(
    subject: str,
    body_paragraphs: list[str],
    notes: list[str],
    source_commit: str | None,
    signoff: str | None,
    style: str = "cherry-picked",
    source_label: str = "upstream",
    backported_by: str | None = None,
    change_id: str | None = None,
    upstream_trailers: list[str] | None = None,
) -> str:
    """Attribution ordering contract: subject / body / adaptation notes
    (extra info first) → provenance marker → optional project trailers
    (Backported-by, Change-Id last when the target workflow uses gerrit)."""
    parts = [subject, ""]
    for para in body_paragraphs:
        parts.append(para)
        parts.append("")
    if notes:
        parts.append("Backport adaptation notes:")
        for note in notes:
            parts.append(f"- {note}")
        parts.append("")
    if style == "vendor-cherry":
        marker = "[ Backported from upstream. ]"
        if source_commit:
            parts.append(marker)
            parts.append(f"Source-commit: {source_commit}")
        else:
            parts.append(marker)
    elif style == "cherry-picked":
        if not source_commit:
            raise ValueError("style cherry-picked needs --source-commit")
        parts.append(f"(cherry picked from commit {source_commit} {source_label})")
    elif style == "upstream-bracket":
        if not source_commit:
            raise ValueError("style upstream-bracket needs --source-commit")
        parts.append(f"[ Upstream commit {source_commit} ]")
    else:
        raise ValueError(f"unknown style: {style}")
    if upstream_trailers:
        for line in upstream_trailers:
            parts.append(line)
        parts.append("")
    if signoff:
        parts.append("")
        parts.append(f"Signed-off-by: {signoff}")
    if backported_by:
        parts.append(f"Backported-by: {backported_by}")
    if change_id:
        parts.append(f"Change-Id: {change_id}")
    text = "\n".join(parts).rstrip() + "\n"
    return re.sub(r"\n{3,}", "\n\n", text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "example:\n"
            "  eval \"$(python3 tools/commit-from-patch.py --patch p.patch \\\n"
            "      --note 'target lacks FPMR' --signoff 'A B <a@b.c>' --print-author)\"\n"
            "  git commit -s -F \"$MSGFILE\" --author \"$AUTHOR\"\n"
            "use git am when possible; this tool is for hand-resolved conflicts where\n"
            "the author/subject must survive exactly."
        ),
    )
    parser.add_argument("--patch", required=True)
    parser.add_argument("--note", action="append", default=[],
                        help="adaptation note line (repeatable); recorded under 'Backport adaptation notes:'")
    parser.add_argument("--signoff", help="Signed-off-by trailer to append")
    parser.add_argument("--style", default="cherry-picked",
                        choices=["cherry-picked", "upstream-bracket", "vendor-cherry"],
                        help="provenance marker form; built-in preference order: "
                             "cherry-picked (default, corpus-dominant) > "
                             "upstream-bracket (stable-compatible) > vendor-cherry (legacy); "
                             "pure local repairs take no marker")
    parser.add_argument("--source-commit", help="full upstream sha for cherry-picked/upstream-bracket styles")
    parser.add_argument("--backported-by", help="'Name <email>' backporter identity trailer")
    parser.add_argument("--change-id", help="Gerrit Change-Id, emitted last")
    parser.add_argument("--source-label", default="upstream",
                        help="origin label after the sha in cherry-picked style "
                             "(default 'upstream'; e.g. openEuler-22.03.lts, "
                             "anolis8, <vendor-branch>)")
    parser.add_argument("--write", help="write message to this file instead of stdout")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    try:
        text = Path(args.patch).read_text(encoding="utf-8")
    except OSError as exc:
        print(json.dumps({"tool": "commit-from-patch", "outcome": "ERROR",
                          "error": f"cannot read {args.patch}: {exc}"}))
        return 2

    header = parse_patch_header(text)
    subject_raw = header.get("subject") or ""
    if not subject_raw:
        print(json.dumps({"tool": "commit-from-patch", "outcome": "ERROR",
                          "error": "no Subject: header in patch"}))
        return 2

    subject = strip_patch_prefix(subject_raw)

    # body = everything after the header blank line up to the diff start
    body_and_diff = text[text.find("\n\n") + 2:]
    diff_start = body_and_diff.find("\n---")
    body_text = body_and_diff[:diff_start] if diff_start != -1 else ""
    body_paragraphs, upstream_trailers = split_body_trailers(body_text)

    source_commit = extract_source_commit(text)

    message = build_message(
        subject, body_paragraphs, args.note,
        args.source_commit or source_commit, args.signoff,
        style=args.style,
        source_label=args.source_label,
        backported_by=args.backported_by,
        change_id=args.change_id,
        upstream_trailers=upstream_trailers,
    )

    if args.json:
        print(json.dumps({
            "tool": "commit-from-patch",
            "subject": subject,
            "author": header.get("author_name"),
            "date": header.get("date"),
            "source_commit": source_commit,
            "message_file": args.write,
        }, indent=2))
    elif args.write:
        Path(args.write).write_text(message, encoding="utf-8")
        if not args.json:
            print(f"message written to {args.write}", file=sys.stderr)
    else:
        sys.stdout.write(message)

    return 0


if __name__ == "__main__":
    sys.exit(main())
