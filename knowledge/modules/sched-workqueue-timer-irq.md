# Scheduler / Workqueue / Timer / IRQ Module Profile

## Use

Use when the backport touches `kernel/sched/`, workqueues, timers, completions, softirq, threaded irq handling, wakeups, delayed work, CPU hotplug, or irq-safe teardown.

## High-Signal Invariants

- wakeup, enqueue, completion, and cancellation ordering must stay explicit
- workqueue and timer teardown often rely on exact pairing between init, queue, cancel, flush, and free
- context changes between task, softirq, hardirq, and worker contexts are semantic boundaries
- scheduler or wakeup changes can regress fairness and tail latency even when functionality looks correct

## Frequent Backport Traps

- a timer or delayed-work fix assumes earlier cancellation-order prep
- `cancel_*`, `flush_*`, and completion helpers exist in both trees but differ in guarantees
- the fix only updates one half of an irq-safe or hotplug-sensitive lifecycle
- average-latency validation hides starvation or tail problems
- local adaptation moves a synchronization boundary from irq-safe context into process context without stating it

## API Epoch Markers

- workqueue lifecycle and affinity behavior changes
- timer setup, cancel, and shutdown helper evolution
- scheduler wakeup and fairness model changes
- completion and irq-threading contract changes

## Minimum Validation

- targeted wakeup, timer, or work-execution validation for the changed path
- cancellation, teardown, and CPU-hotplug coverage when lifecycle changed
- context-specific reasoning for task versus softirq versus hardirq execution
- at least one tail-sensitive observation or workload when scheduler behavior or wakeups changed
