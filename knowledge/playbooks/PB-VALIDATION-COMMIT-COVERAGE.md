# PB-VALIDATION-COMMIT-COVERAGE

## Use

Use when validation must prove that the lines a landed backport introduced actually execute - "it built" and "the happy path ran" are not coverage evidence. Requires a gcov-instrumented kernel and lcov data cross-referenced with `git blame`.

## Scope: surviving lines only

Blame the target commit at HEAD and keep the lines that still exist. Lines later rewritten, moved, or deleted are no longer the commit's contribution and are out of scope. Every surviving uncovered line must end up classified; none may be dropped silently.

## Classify every uncovered line

- **Cat 1 - reachable by a new test** on the current platform (sysfs/debugfs write, module reload, ioctl, fault injection, syscall variant).
- **Cat 2 - unreachable as-is**, sub-typed: 2a hardware absent, 2b defensive error path (predicate possible only on faulty hardware), 2c dead code (predicate impossible on any hardware), 2d undecidable - needs human review, also the default bucket for anything that does not fit. Assign 2a/2b/2c only at >=95% confidence; the 2b-vs-2c discriminator is "could this predicate ever be true on any hardware?".
- **Cat 3 - coverable after reconfiguration** on the same hardware: 3a kparam reboot, 3b Kconfig rebuild, 3c BIOS setting, 3d VM-guest-only path. Document the exact change and the predicted `DA:0` lines that would flip.

**Count conservation:** `Cat1 + Cat2 + Cat3 = total uncovered`. If the sums disagree, the classification is incomplete - find the missing lines before drawing conclusions.

**Two failure classes, both mandatory:** lines in never-called functions (`FNDA:0`) and lines in called functions whose branch was never taken (`FNDA:>0`). A function called 100k times can still have entire untaken branches; never treat a high hit count as full coverage.

## Honesty rules

- Reading a sysfs attribute populated at init time does not re-execute the init code that filled it.
- Feeding different input through an interface that has no data-dependent branch on it is not new-branch coverage.
- A test counts only if the kernel path actually executed; map each test to the exact commit/file/line it claims to cover.

## Retry discipline

- **Script bug** (command not found, wrong match pattern, wrong path, wrong initial-state assumption): fix the script and retry. Cap fix-and-retry cycles at 10 per test.
- **Real kernel problem** (`Call Trace`, oops, panic, hang, return codes contradicting the source): stop immediately - do not retry; this is a finding, not a broken test.
- At the cap: keep the artifacts, mark the test **unresolved** with its last error and dmesg excerpt, and exclude it from the commit. Only verified tests land; unresolved tests stay in the workspace for manual follow-up.

## Evidence bar

- per-commit instrumented/covered/uncovered counts and the surviving-line basis
- the classification table with count conservation satisfied
- per-test proof of which lines moved from `DA:0` to covered
- unresolved tests with failure evidence, listed separately from passing ones

## Common misreads

- "overall file coverage is high" says nothing about the lines this commit added
- "the test ran" does not mean the target branch was taken
- "unreachable" claimed without the 2b/2c evidence is a guess, and a wrong one hides a real bug

## Decision rule

Coverage claims bind to measured `DA:` deltas on surviving commit lines. Anything unclassified or unresolved is reported as such, never rounded up to covered.
