# Long Chain Tracking Template

## Required Fields

- Objective: `<target patch / feature / final behavior>`
- Decision Mode: `<user chose local minimum adaptation / user chose upstream minimum complete chain>`
- Baseline Branch Or Commit: `<target baseline>`
- Active Branch: `<current replay or experiment branch>`
- Current Chain Estimate: `<N patches / semantic units>`
- Chain Estimate Confidence: `<high / medium / low>`
- Confirmed Required Patches: `<list>`
- Likely Required Patches: `<list>`
- Candidate Patches: `<list>`
- Proven Skippable Patches: `<list>`
- Local Repairs Still Present: `<list or none>`
- What Changed Since Last Chain Note: `<new prerequisite found / estimate unchanged / estimate narrowed / estimate expanded>`
- Why The Estimate Changed: `<one sentence>`
- Current Blocking Point: `<one sentence>`
- Next Proof Step: `<one concrete action>`
- Re-Escalation Needed: `<yes / no>`

## Guardrails

- use this template periodically when the user chose upstream-chain pursuit
- if the estimate expands materially, mark `Re-Escalation Needed: yes`
- keep source patches separate from local repairs
- do not write vague entries like `still investigating`; name the exact blocking point

## Minimal Example

- Objective: `Backport final feature enable patch for foo`
- Decision Mode: `user chose upstream minimum complete chain`
- Baseline Branch Or Commit: `vendor/linux-6.6.y`
- Active Branch: `vendor/linux-6.6.y-foo-chain-v2`
- Current Chain Estimate: `11 patches`
- Chain Estimate Confidence: `medium`
- Confirmed Required Patches: `0003, 0004, 0007, 0010`
- Likely Required Patches: `0002, 0005, 0006`
- Candidate Patches: `0008, 0009`
- Proven Skippable Patches: `0011`
- Local Repairs Still Present: `none`
- What Changed Since Last Chain Note: `estimate expanded`
- Why The Estimate Changed: `later consumers proved the same framework is shared outside the original target patch`
- Current Blocking Point: `need to prove whether helper patch 0006 is required or only convenience`
- Next Proof Step: `map helper 0006 call sites and compare them against the target-tree landing zone`
- Re-Escalation Needed: `yes`
