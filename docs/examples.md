# Linux Kernel Backport Workflow Examples

These examples assume one of two entry styles:

- in Codex, the installed skills are named `linux-kernel-backport:linux-kernel-backport`, `linux-kernel-backport:using-linux-kernel-backport`, and `linux-kernel-backport:orchestrator`
- in opencode or manual workflows, the agent starts from `skills/linux-kernel-backport/SKILL.md`, `docs/mandatory-gate-checklist.md`, and `skills/orchestrator/SKILL.md`

## Example 1: Single Bugfix Backport

### User Request
```
Backport commit a1b2c3d4 "net: fix use-after-free in tcp_close" from mainline to our 5.10 kernel
```

### Expected Flow

1. **Orchestrator** classifies as "single-patch backport"
2. **Upstream Discovery** confirms mainline source
3. **Patch Chain Inference** identifies 2 prerequisite patches
4. **Pre-Merge Gate** checks semantic compatibility
5. **Merge Conflict Triage** (if conflicts occur)
6. **Post-Merge Validation** defines test requirements
7. **Handoff Writer** produces resumable notes

### Key Decision Points

- Does the bug exist in 5.10? (check target tree behavior)
- Are prerequisites semantic or just textual? (analyze dependencies)
- Can we cherry-pick cleanly or need adaptation? (conflict analysis)

---

## Example 2: Feature Subset Backport

### User Request
```
Backport io_uring polling improvements from 6.1 to our 5.15 kernel, but only the latency fixes, not the full feature set
```

### Expected Flow

1. **Orchestrator** classifies as "infer-chain-from-feature"
2. **Upstream Discovery** identifies feature patch series
3. **Patch Chain Inference** separates:
   - Required: latency fix core logic
   - Likely Required: polling infrastructure changes
   - Candidate: performance optimizations
   - Skippable: new API extensions
4. **Pre-Merge Gate** escalates: "Feature boundary needs user confirmation"
5. **User confirms** acceptable subset
6. Continue with merge and validation

### Key Decision Points

- Can we subset without breaking semantics?
- Which patches are infrastructure vs feature?
- Does subset change ABI/UAPI surface?

---

## Example 3: Conflict Triage

### User Request
```
I tried cherry-picking commit xyz123 but got conflicts in drivers/net/ethernet/foo.c
```

### Expected Flow

1. **Orchestrator** classifies as "active conflict triage"
2. **Merge Conflict Triage** analyzes conflict:
   - Conflict class: API change (old kernel uses different function signature)
   - Resolution path: chase prerequisites
3. **Patch Chain Inference** finds API transition patch
4. **Pre-Merge Gate** checks if prerequisite is safe
5. Continue with adapted backport

### Conflict Classification

- **Context conflict**: just line number shifts → safe to resolve
- **API conflict**: function signature changed → need prerequisite
- **Lifetime conflict**: object lifecycle differs → semantic analysis required
- **Concurrency conflict**: locking model changed → high risk, escalate

---

## Example 4: Escalation Scenario

### User Request
```
Backport the new XDP feature from 6.2
```

### Expected Flow

1. **Orchestrator** classifies as "infer-chain-from-feature"
2. **Patch Chain Inference** discovers 15+ patches required
3. **Pre-Merge Gate** triggers escalation:
   - Scope growth: expected 1-2 patches, found 15+
   - Public surface: changes UAPI headers
   - Validation gap: needs multi-arch testing

### Escalation Output

```
Current Objective: Backport XDP feature from 6.2
Current Risk Assessment: high - scope expanded and UAPI changes are involved
User Confirmation Required:
  Option 1: Accept the full 15-patch chain
  Option 2: Reduce scope to the core fix
  Option 3: Stop this path and consider an equivalent implementation
Recommended Next Step: First confirm whether the reduced scope is acceptable
```

---

## Common Patterns

### Pattern: "It compiles, ship it"
**Wrong approach**: Merge after build passes
**Correct approach**:
- Check semantic compatibility
- Validate error paths
- Test concurrent scenarios
- Verify platform-specific behavior

### Pattern: "Just take the whole series"
**Wrong approach**: Cherry-pick entire patch series to avoid thinking
**Correct approach**:
- Classify each patch role
- Identify true dependencies
- Skip cleanup/refactor patches
- Maintain minimum necessary chain

### Pattern: "Conflict resolved, done"
**Wrong approach**: Resolve textual conflict and move on
**Correct approach**:
- Classify conflict type
- Understand semantic implications
- Check if prerequisites needed
- Increase validation burden

---

## Integration with Codex or opencode

### Using with Codex

```
Use the linux-kernel-backport skill package. Start from linux-kernel-backport:linux-kernel-backport,
then linux-kernel-backport:using-linux-kernel-backport, then
linux-kernel-backport:orchestrator. I need help triaging an interrupted
backport with lifetime conflicts in the third patch.
```

### Using with opencode or a manual wrapper

```
Use this repository as the linux-kernel-backport skill package. Start from skills/linux-kernel-backport/SKILL.md,
then skills/orchestrator/SKILL.md. I need help triaging
an interrupted backport with lifetime conflicts in the third patch.
```

### Using with existing work

```
I'm in the middle of backporting commit abc123, already merged 2 of 3 patches,
now stuck on the third one with lifetime conflicts. Use the linux-kernel-backport
orchestrator from this repository to help triage.
```

The orchestrator will classify as interrupted or inherited work and should route through `resume-audit` before relying on the prior progress claim.

---

## Example 5: Partial Feature-Series Backport Audit

### User Request
```
Use this package to audit our partially landed network driver feature-series backport before deciding whether to continue on the current branch.
```

### Expected Flow

1. **Orchestrator** classifies as inherited-work audit
2. **Resume Audit** maps the working branch against the intended 20-patch series
3. Audit output distinguishes:
   - repository-confirmed early prep work
   - conversation-only completion claims
   - wrongly skipped or unproven late-series items
4. **Patch Chain Inference** is re-run only after the branch state is trusted
5. **Pre-Merge Gate** decides whether to continue on the audited branch or restart from clean baseline

### Key Decision Points

- Are early control-plane patches present, or only claimed to be present?
- Were any sysreg patches called inapplicable only because the hunk failed?
- Are late-series buffer, notifier, hugetlb, and locked-memory patches still missing?
- Is the current branch a safe continuation base, or only a reference artifact?

---

## Knowledge Lookup

When a stage needs subsystem context or risk-family guidance, load the matching module profile via `knowledge/modules/README.md` and query rules/playbooks through `bk kb-find`. The case library ships intentionally empty of concrete records: agents must re-derive every conclusion from the target tree, not from precedent narratives.

---

## Tips for Effective Usage

1. **Be specific about your goal**
   - Good: "Backport CVE-2024-1234 fix to 5.10"
   - Bad: "Help me with backporting"

2. **Provide context about your tree**
   - Mention kernel version
   - Note any local patches in affected area
   - Share previous backport attempts

3. **Trust the escalations**
   - If the skill says "escalate", there's a reason
   - Don't skip semantic analysis to save time
   - Validation gaps compound over time

4. **Use handoff artifacts**
   - Save the generated handoff notes
   - Share them with team members
   - Use them to resume interrupted work

5. **Iterate on scope**
   - Start with minimum chain
   - Add prerequisites only when proven necessary
   - Prefer subset over full feature when possible
