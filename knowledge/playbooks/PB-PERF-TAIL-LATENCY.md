# PB-PERF-TAIL-LATENCY

## Use

Use when performance claims or risks involve contention, jitter, scheduling, or hot-path changes.

## Inspect

- tail latency, not just averages
- fairness and starvation behavior
- mode-shift behavior under burst or sustained load
- observation hooks that can detect regressions after landing

## Evidence That Matters

- representative load shape
- tail-focused metrics or event traces
- rollback thresholds for unacceptable latency spikes

## Minimum Evidence Bar

- identify the likely user-visible perf symptom
- identify at least one tail-sensitive metric or trace
- state what load shape the current evidence does and does not cover

## Common Misreads

- average throughput gain can coexist with worse p99
- short benchmark success does not prove sustained fairness
- no visible complaint yet does not mean no regression

## Decision Rule

Do not claim "no regression" from throughput-only evidence when the change affects scheduling, contention, or hot-path latency.

## Escalation Wording

Use language like:

- "Current evidence only shows acceptable averages, not that tail-latency risk is closed."
- "If rollout continues, observation metrics and rollback thresholds need to be defined first."

## Escalate When

- validation only measures average throughput
- the rollout lacks any runtime observation plan
