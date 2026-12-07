#!/usr/bin/env python3
"""commit-msg-lint: enforce backport commit-message attribution rules.

Mechanizes two rules from PB-COMMIT-MESSAGE-ATTRIBUTION so the attribution
discipline is verifiable instead of self-reported:

  R1  provenance lines ([ Backported from ... ] / Source-repo: / Source-branch: /
      Source-commit: / Link: / Backport-context:) must appear in the message
      body, never after the first trailer line (Signed-off-by: etc.).
  R2  the message must carry at least one source-tier marker so the
      "classify the source tier first" hard gate has a visible record.

Options:
  --allow-patch-prefix   for clean-apply path (git-am): the subject may
      carry a [PATCH n/m] prefix that will be stripped by mailinfo.
      R1/R2 still apply to the message body/trailers.

Usage:
  python3 commit-msg-lint.py <commit-msg-file>   # check a file
  git log -1 --format=%B | python3 commit-msg-lint.py -   # check last commit
  python3 commit-msg-lint.py --json <commit-msg-file>     # machine-readable

Exit code: 0 = pass; 1 = violations found; 2 = usage error.
Suitable for a git commit-msg hook or CI.
"""

import argparse
import json
import re
import sys

# Origin-reference family: any parenthesised cherry-pick variant
# (spelling/labels/colons vary across communities - git -x, Ubuntu SRU,
# Anolis "(cherry-pick from <tree> <branch>: <sha>)", ...), plus
# structured header blocks (openEuler inclusion headers, SUSE fields).
CHERRY_ORIGIN_RE = re.compile(
    r"\([^)]*cherry[- ]pick[^)]*[0-9a-f]{7,40}[^)]*\)", re.IGNORECASE,
)
INCLUSION_BLOCK_RE = re.compile(
    r"^(mainline|stable|hulk|hotfix|feature|driver|euleros)\s+inclusion\b", re.IGNORECASE,
)
SUSE_HEADER_RE = re.compile(r"^(Git-commit|Patch-mainline):")

PROVENANCE_RE = re.compile(
    r"^(\[\s*Backported from .*\]|\[\s*(?:Upstream|[A-Z][\w.-]*) commit [0-9a-f]{7,40}\s*\]|"
    r"Source-repo:|Source-branch:|"
    r"Source-commit:|Backport-context:|Git-commit:|Patch-mainline:|"
    r"(?:mainline|stable|hulk|hotfix|feature|driver|euleros)\s+inclusion\b)"
)

CHANGE_ID_RE = re.compile(r"^Change-Id:[ \t]+I[0-9a-f]+")
BACKPORTED_BY_RE = re.compile(r"^Backported-by:[ \t].+[ \t]<[^>]+>[ \t]*$")
BACKPORTED_BY_MALFORMED_RE = re.compile(r"^\(?Backported-by(?!:)[ \t]|^\(Backported-by:")

# Bare git-cherry-pick-x-style line, e.g. "commit 030e8a40fff6 upstream." or
# "(cherry picked from commit 030e8a40fff6 upstream)" without the verb, plus
# the bracketed vendor variant "[commit 030e8a40fff6 upstream.]".
BARE_ORIGIN_RE = re.compile(
    r"^[\[(]?\s*commit\s+[0-9a-f]{7,40}(?:\s+(?:upstream|in\s+mainline|"
    r"[A-Za-z0-9._+-]+))?\s*[\])]?\s*\.?\s*$",
    re.IGNORECASE,
)

TRAILER_RE = re.compile(
    r"^(Signed-off-by|Reviewed-by|Acked-by|Tested-by|"
    r"Co-developed-by|Reported-by|Suggested-by|Fixes|Cc):"
)

SOURCE_TIER_RE = re.compile(
    r"(\[\s*Backported from [^\]]+\s*\]|" +
    CHERRY_ORIGIN_RE.pattern +
    r"|\[\s*(?:Upstream|[A-Z][\w.-]*) commit [0-9a-f]{7,40}\s*\]|"
    + BARE_ORIGIN_RE.pattern +
    r"|Source-repo:|(?:mainline|stable|hulk|hotfix|feature|driver|euleros)\s+inclusion|"
    r"Local prerequisite repair for backport)",
    re.IGNORECASE,
)

MAINLINE_TOKENS = {"upstream", "mainline", "stable"}
UPSTREAM_ANCHOR_RE = re.compile(r"\[\s*Upstream commit [0-9a-f]{7,40}\s*\]")

# R9 advisory: Link lines pointing outside the kernel community are a
# hallucination signal (advisory only - internal lists legitimately exist).
LINK_LINE_RE = re.compile(r"^Link:\s*(\S+)", re.IGNORECASE)
LINK_HOST_RE = re.compile(r"https?://([^/\s]+)", re.IGNORECASE)
KNOWN_LINK_HOST_RE = re.compile(
    r"^(?:[a-z0-9-]+\.)*(?:kernel\.org|msgid\.link)$", re.IGNORECASE
)


def _origin_lines(lines):
    """Lines carrying an origin sha via any community spelling."""
    return [
        ln for ln in lines
        if CHERRY_ORIGIN_RE.search(ln) or SUSE_HEADER_RE.match(ln)
        or UPSTREAM_ANCHOR_RE.search(ln) or BARE_ORIGIN_RE.match(ln.strip())
    ]


def _is_mainline_origin(text):
    low = text.lower()
    return any(tok in low for tok in MAINLINE_TOKENS)


SUBJECT_PATCH_RE = re.compile(r"^\[PATCH[^\]]*\]\s*")

# Android-ACK style subject provenance tags (optional convention)
ACK_TAG_RE = re.compile(
    r"^(?:\[[^\]]*\]\s*)?(UPSTREAM|BACKPORT|FROMGIT|FROMLIST|ANDROID):\s*",
)


def lint(lines, allow_patch_prefix=False):
    """Return a list of violation strings (empty means pass)."""
    errors = []

    # Strip [PATCH n/m] prefix from subject if allowed
    if allow_patch_prefix and lines:
        lines = lines.copy()
        lines[0] = SUBJECT_PATCH_RE.sub("", lines[0])

    first_trailer_lineno = next(
        (i for i, line in enumerate(lines) if TRAILER_RE.match(line)),
        len(lines),
    )

    for i, line in enumerate(lines):
        if PROVENANCE_RE.match(line) and i >= first_trailer_lineno:
            errors.append(
                f"R1 line {i + 1}: provenance line inside the trailer block; "
                f"move it into the message body (before the first trailer line): "
                f"{line.strip()!r}"
            )

    if not any(SOURCE_TIER_RE.search(line) for line in lines):
        errors.append(
            "R2 no source-tier marker found "
            "([ Backported from ... ] / Source-repo: / "
            "[ Local prerequisite repair for backport. ]); "
            "cannot tell which source tier this commit belongs to"
        )

    # R4: Change-Id, when present, must be the last non-empty line
    change_id_linenos = [i for i, ln in enumerate(lines) if CHANGE_ID_RE.match(ln)]
    if change_id_linenos:
        last_content = next(
            (i for i in range(len(lines) - 1, -1, -1) if lines[i].strip()),
            None,
        )
        if last_content is not None and last_content != change_id_linenos[-1]:
            errors.append(
                f"R4 line {change_id_linenos[-1] + 1}: Change-Id must be the "
                "last non-empty line of the message"
            )

    # R5: Backported-by trailer well-formedness
    for i, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r"^\(?Backported-by", stripped, re.IGNORECASE) and not BACKPORTED_BY_RE.match(stripped):
            errors.append(
                f"R5 line {i + 1}: malformed Backported-by trailer; expected "
                f"'Backported-by: Name <email>' exactly: {stripped!r}"
            )

    # R6: ordering contract when a provenance marker is present
    marker_lineno = next(
        (i for i, line in enumerate(lines) if PROVENANCE_RE.match(line)),
        None,
    )
    backported_by_linenos = [
        i for i, line in enumerate(lines)
        if line.strip().lower().startswith("backported-by:")
    ]
    if marker_lineno is not None and backported_by_linenos:
        # marker must precede every Backported-by occurrence
        if marker_lineno > backported_by_linenos[0]:
            errors.append(
                f"R6 line {marker_lineno + 1}: provenance marker appears after "
                f"Backported-by (line {backported_by_linenos[0] + 1}); marker "
                "belongs before the first Signed-off-by/trailer block"
            )

    # R7 advisory: non-mainline source label without a mainline anchor.
    # Non-blocking - such commits may be genuinely original work on that
    # tree - but provenance climbing should be attempted first: many
    # distribution/community commits embed their own [ Upstream commit ]
    # reference one hop further back.
    advisories = []

    # R8 advisory (optional ACK convention): a provenance subject tag should
    # be accompanied by a matching origin reference in the body.
    ack_tag = next((m.group(1) for m in
                    (ACK_TAG_RE.match(lines[0]) for lines in [lines]) if m), None) if lines else None
    if ack_tag in ("UPSTREAM", "BACKPORT", "FROMGIT", "FROMLIST"):
        has_origin = any(CHERRY_ORIGIN_RE.search(ln) for ln in lines)
        if not has_origin:
            advisories.append(
                f"R8 advisory: subject carries '{ack_tag}:' but no origin "
                "reference line found - add the source sha line "
                "(e.g. '(cherry picked from commit <sha> ...)')"
            )

    origins = _origin_lines(lines)
    has_anchor = any(UPSTREAM_ANCHOR_RE.search(line) for line in lines)
    non_mainline = [
        ln.strip()[:120] for ln in origins
        if not _is_mainline_origin(ln)
    ]
    if non_mainline and not has_anchor:
        advisories.append(
            "R7 advisory: origin reference without a mainline/upstream token - "
            "climb provenance through the source tree's own embedded markers "
            f"(candidates: {non_mainline})"
        )

    # R9 advisory: hallucinated lore links are a known failure mode; hosts
    # outside the kernel community set get flagged for verification.
    for ln in lines:
        m = LINK_LINE_RE.match(ln)
        if not m:
            continue
        hm = LINK_HOST_RE.match(m.group(1))
        if hm and not KNOWN_LINK_HOST_RE.match(hm.group(1)):
            advisories.append(
                f"R9 advisory: Link host '{hm.group(1)}' is outside the kernel "
                "community set - verify the URL is real (hallucinated lore "
                "links are a known failure mode)"
            )

    return errors, advisories


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="commit-msg-lint",
        description="Enforce backport commit-message attribution rules (R1/R2).",
    )
    ap.add_argument("path", help="commit-message file, or '-' to read stdin")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ap.add_argument(
        "--allow-patch-prefix",
        action="store_true",
        help="strip [PATCH n/m] prefix from subject before linting (for git-am clean-apply path)",
    )
    args = ap.parse_args(argv)

    try:
        text = sys.stdin.read() if args.path == "-" else open(
            args.path, encoding="utf-8"
        ).read()
    except OSError as e:
        print(f"error: cannot read {args.path}: {e}", file=sys.stderr)
        return 2

    lines = [l for l in text.splitlines() if not l.startswith("#")]
    errors, advisories = lint(lines, allow_patch_prefix=args.allow_patch_prefix)

    if args.json:
        payload = {
            "tool": "commit-msg-lint",
            "ok": not errors,
            "violations": errors,
            "advisories": advisories,
        }
        sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        return 0 if not errors else 1

    for a in advisories:
        print(f"NOTE: {a}")
    if not errors:
        print("commit message attribution check passed")
        return 0

    print("commit message attribution check FAILED:")
    for e in errors:
        print(f"  - {e}")
    return 1


if __name__ == "__main__":
    sys.exit(main())