# Backport Case Library

This directory is the slot for reusable backport precedents. It is currently
intentionally empty of concrete records: real porting histories are internal
engineering records and are kept outside this knowledge base entirely, in a
maintainer-only archive that is never routed to agents. Agents working a
backport must re-derive every conclusion from the target tree; precedent
narratives from other ports are not input to that derivation.

## What A Good Case Captures

- upstream anchor commit or patch series
- target kernel range or tree family
- subsystem family
- root-cause shape
- minimum required chain and why the final patch alone was insufficient
- conflict class and final resolution path
- validation that mattered
- what remained open after landing, if anything

## Suggested Layout

- one markdown file per case
- file name format: `YYYY-MM-DD-<subsystem>-<short-topic>.md`
- start from `case-template.md`

## How To Use

1. Load the matching module profile first.
2. Search this directory for the same subsystem, API epoch, or failure shape.
3. Use a close case as a reasoning aid, not as permission to skip re-verifying the target tree.

## Guardrails

- do not store confidential or embargoed details in a reusable public case file
- for embargoed or confidential work, either use a private overlay repository or internal case library, or skip recording the case until disclosure allows a sanitized version
- do not write "same as case X" without restating the key dependency and validation differences
- keep each case short enough to scan quickly during active backport work
