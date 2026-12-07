# PB-INSTRUMENTATION-SIDE-EFFECTS

## Use

Use when logging, tracepoints, debug counters, stats, or diagnostic hooks are changed in paths that may be timing-sensitive, lock-sensitive, or hot.

## Inspect

- whether instrumentation runs on hot paths
- whether instrumentation runs under locks, in IRQ context, or during teardown
- whether debug-only code is actually active in target builds
- whether the change alters retry, wakeup, or contention timing indirectly

## Evidence That Matters

- where the instrumentation executes
- how often it executes
- whether it adds locking, string formatting, memory traffic, or tracing cost

## Minimum Evidence Bar

- identify the exact path where instrumentation was added or changed
- state whether that path is hot, lock-held, or timing-sensitive
- state whether instrumentation-on and instrumentation-off behavior both matter

## Common Misreads

- "just debug" is not proof of zero behavior impact
- extra counters can still alter contention or cache behavior
- tracepoint additions are not free merely because they are optional

## Decision Rule

Instrumentation changes in sensitive paths should be reviewed as timing-risk changes until proven otherwise.

## Escalation Wording

Use language like:

- "This adds observability, but it may also change hot-path timing and should not be treated as harmless by default."
- "Current analysis needs to confirm whether instrumentation changed lock hold time or contention windows."

## Escalate When

- instrumentation lives on a hot or lock-held path and no side-effect analysis exists
- validation ignores the target configuration where instrumentation is enabled
