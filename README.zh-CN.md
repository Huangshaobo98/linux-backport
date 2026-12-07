# Linux Kernel Backport Skill Package

[English](README.md) | [简体中文](README.zh-CN.md)

Linux kernel backport 技能包仓库。

仓库地址：

`https://github.com/Huangshaobo98/linux-kernel-backport.git`

## 来源、作者与许可

- 作者 / 维护者：Shaobo Huang <shaobohuang.1998@gmail.com>
- 官方来源：上方 GitHub 仓库
- 许可证：MIT（`SPDX-License-Identifier: MIT`）。允许使用、修改、分发和商业使用；副本需保留版权与许可声明；不提供担保。

---

## 这是什么

这是一个面向 Linux kernel backport 的技能包仓库。它把 stage skill、rules、playbooks、templates 和 module profiles 放在一个目录里，方便安装到技能目录后直接使用。

适用场景：

- backport 上游 bugfix 或 feature 到老内核树
- 推断最小必要 patch chain
- 分析 cherry-pick / `git am` / 手工 transplant 冲突
- 做 pre-merge gate、post-merge validation 和 handoff

它不是“给模型一些 backport 提示词”，而是一个带硬门槛的工作流包。尤其是大 patch series、恢复中断工作、以及 target tree 已经被旧尝试污染过的场景，必须按入口加载并经 orchestrator 路由执行，不能只口头说“使用了 linux-kernel-backport skill”。

当前 workflow 的关键硬门槛：

- 新任务必须先过 `requirement-clarification`（只读预研 + 动手前必查项；有模糊点必须提问并等用户澄清）
- 对继承/中断/半成品 backport，必须先做 `resume-audit`
- 对可能隐藏共享前置框架的大 feature series，必须先做 `aggregate-conflict-probe`

`aggregate-conflict-probe` 只做分析，不产生实现提交；它的作用是提前暴露冲突热点和建议优先前向分析的链路。

## 入口一览

- Codex 安装入口：`./install.sh --codex`（安装到 `~/.codex/skills/linux-kernel-backport`）
- Codex 执行入口：`linux-kernel-backport:linux-kernel-backport` -> `linux-kernel-backport:using-linux-kernel-backport` -> `linux-kernel-backport:orchestrator`
- opencode 安装入口：`~/.config/opencode/skills/linux-kernel-backport`
- opencode 执行入口：`skills/linux-kernel-backport/SKILL.md` -> `docs/mandatory-gate-checklist.md` -> `skills/orchestrator/SKILL.md`
- opencode 自动发现：`~/.agents/skills/`、`~/.config/opencode/skills/`

如果你的环境把 skills 目录放在别的位置，以该环境自己的 skills 目录为准，但目录名建议固定为 `linux-kernel-backport`。

## 让 Codex 自行安装

推荐方式：先让 Codex 把仓库 clone 到本机，然后运行 `./install.sh --codex`。该命令会安装 skills 并写入 `$CODEX_HOME/hooks.json` 的 SessionStart hook（启动时注入 `using-linux-kernel-backport`，不依赖项目信任）。

可直接复制给 Codex 的提示词：

```text
Please clone https://github.com/Huangshaobo98/linux-kernel-backport.git, then run ./install.sh --codex from the repository root. If the target already exists, update it with git pull and re-run the installer. After installation, tell me the final path and verify that a package-entry SKILL.md exists under $CODEX_HOME/skills/linux-kernel-backport (find "$CODEX_HOME/skills/linux-kernel-backport" -name SKILL.md) and $CODEX_HOME/hooks.json contains a linux-kernel-backport SessionStart hook.
```

Codex 不依赖 `/linux-kernel-backport` 这样的 slash command。安装后，Codex 会发现以下技能：

1. `linux-kernel-backport:linux-kernel-backport`
2. `linux-kernel-backport:using-linux-kernel-backport`
3. `linux-kernel-backport:orchestrator`
4. 其余 stage 技能（`linux-kernel-backport:resume-audit` 等）

也可以直接给 Codex 一个执行提示词：

```text
Use the linux-kernel-backport skill package installed from https://github.com/Huangshaobo98/linux-kernel-backport.git. Start from linux-kernel-backport:linux-kernel-backport, then linux-kernel-backport:using-linux-kernel-backport, then linux-kernel-backport:orchestrator. Keep the stage boundaries intact and use conservative backport reasoning.
```

## 让 OpenCode 自行安装

推荐方式：先让 opencode 把仓库 clone 到本机，然后运行 `./install.sh --opencode`。该命令会在 `~/.config/opencode/skills/linux-kernel-backport` 建立符号链接（仓库已在本机时）。opencode 原生发现技能，不需要 hook；也可以直接打开仓库目录，仓库内 `opencode.json` 已声明 `skills: ["./skills"]`，技能会自动出现。

可直接复制给 opencode 的提示词：

```text
Please clone https://github.com/Huangshaobo98/linux-kernel-backport.git, then run ./install.sh --opencode from the repository root. If the target already exists, update it with git pull and re-run the installer. After installation, tell me the final path and verify that a package-entry SKILL.md exists under ~/.config/opencode/skills/linux-kernel-backport (find ~/.config/opencode/skills/linux-kernel-backport -name SKILL.md).
```

opencode 不依赖 `/linux-kernel-backport` 这样的 slash command。安装后（或直接打开仓库后），opencode 会通过 skill 工具发现以下技能：

1. `linux-kernel-backport`
2. `orchestrator`
3. `resume-audit` 等其余 stage 技能

也可以直接给 opencode 一个执行提示词：

```text
Use the linux-kernel-backport skill package. Start from skills/linux-kernel-backport/SKILL.md, then docs/mandatory-gate-checklist.md, then skills/orchestrator/SKILL.md. Keep the stage boundaries intact and use conservative backport reasoning. If the work is inherited or partly landed, route through skills/resume-audit/SKILL.md before other repository actions.
```

## 人工手动安装

如果不是让 Agent 自行安装，而是人手动准备仓库，推荐直接 clone：

```bash
git clone https://github.com/Huangshaobo98/linux-kernel-backport.git
cd linux-kernel-backport
```

然后阅读：

1. `docs/install.md`
2. `docs/usage.md`
3. `skills/linux-kernel-backport/SKILL.md`
4. `docs/mandatory-gate-checklist.md`
5. `skills/orchestrator/SKILL.md`

如果你要复制到其他 workspace，请保持这些路径不变：

- `skills/linux-kernel-backport/`（包入口技能）
- `ENTRYPOINT.md`（入口参考页）
- `skills/`
- `knowledge/`
- `docs/`

## 插件打包

- `.claude-plugin/plugin.json`：Claude Code 插件清单
- `.claude-plugin/marketplace.json`：Claude Code marketplace 条目
- `.codex-plugin/plugin.json`：Codex 插件清单（`skills: ./skills/`）
- `.agents/plugins/marketplace.json`：Codex 仓库 marketplace 条目
- `opencode.json`：为 OpenCode 声明 `skills: ["./skills"]`

## 快速开始

准备好仓库后：

- Codex：`./install.sh --codex`，然后 `linux-kernel-backport:using-linux-kernel-backport` -> `linux-kernel-backport:orchestrator`
- opencode：`./install.sh --opencode`，然后打开仓库即可自动发现
- 人工手动：先读 `docs/install.md` 和 `docs/usage.md`

然后给出任务，例如：

- `Backport commit abc1234 from mainline to this kernel tree`
- `Analyze the minimum patch chain needed for fixing CVE-2024-xxxxx`
- `Triage the merge conflict in drivers/net/foo.c`

## 仓库结构

- `SKILL.md`：skills.sh 使用的单技能包索引（指向完整入口）
- `skills/linux-kernel-backport/SKILL.md`：完整包入口（位于 `skills/` 插件目录内）
- `ENTRYPOINT.md`: 入口参考页（执行入口在 orchestrator）
- `docs/state-model.md`: 状态机（状态-证据驱动模型）
- `docs/policy/invariants.md`: 全局不变式（INV-1 ~ INV-8）
- `docs/policy/escalation.md`: 升级策略和格式
- `docs/checkpoint-format.md`: 机器可读 checkpoint 记录格式（含增强恢复字段 `meta` / `dimensions` / `execution`）
- `tools/backport-probe.py`: 聚合冲突探测工具（确定性证据）
- `tools/commit-msg-lint.py`: 提交信息归属格式检查器
- `tools/backport-branch-audit.py`: 分支审计机械草稿（landed/missing 候选）
- `tools/backport-absorbed.py`: 已吸收补丁快筛（marker/patch-id/文件重叠分级候补；落地仍需真实 diff 证据确认）
- `tools/kb-find.py`: 主题经验检索（rule / module profile 确定性查询）
- `tools/validation-runner.py`: 验证预置执行器（tree-clean / sob-coverage / commit-count / provenance）
- `tools/baseline-diff.py`: 编译基线建立与新增诊断差集（JSON facts；arm64 默认）
- `tools/precommit-check.py`: 提交前冲突标记、锁路径、新语法和来源标注检查（JSON facts）
- `tools/deliver.py`: 线性任务的一条命令交付地板（Tier L）
- `tools/ci-final-gate.py`: CI 侧最终门（在 agent 控制之外重推导机械检查）
- `tools/publish-marks-scan.py`: 发布前标记盘点（对已落地区间做待清洗项的 facts-only 清单）
- `knowledge/playbooks/PB-BACKPORT-COMPILE-BASELINE.md`: 编译基线与配置覆盖规则
- `knowledge/playbooks/PB-BACKPORT-SEMANTIC-REVIEW.md`: 语义等价与锁/资源路径清单
- `knowledge/playbooks/PB-BACKPORT-CONFLICT-PATTERNS.md`: 常见冲突分类与处理顺序
- `skills/orchestrator/`: 状态检测与路由入口
- `skills/*/`: 各 stage skill（每个解决一个状态缺口）
- `knowledge/rules/`: 触发规则和风险升级条件
- `knowledge/playbooks/`: 分析方法和证据标准
- `knowledge/templates/`: 标准输出模板（含 checkpoint）
- `knowledge/modules/`: 子系统级 backport 知识档案
- `knowledge/cases/`: 先例案例库（默认为空：具体移植记录属维护者内部材料，不入包、不路由）
- `docs/`: 安装、使用、架构和知识路由

## 工作流（状态驱动）

系统不走固定阶段顺序。orchestrator 检测八个状态维度（requirements / source / branch audit / chain / framework / execution readiness / merge / validation），报告缺什么证据，路由到唯一能补那个缺口的 stage skill。

状态机定义在 `docs/state-model.md`，核心不变式在 `docs/policy/invariants.md`。

关键硬门槛：

- 对继承/中断/半成品 backport，必须先做 `resume-audit`（BRANCH_UNTRUSTED → BRANCH_AUDITED）
- 对可能隐藏共享前置框架的大 feature series，必须先做 `aggregate-conflict-probe`（FRAMEWORK_UNCERTAIN → FRAMEWORK_CLOSED）
- 出现潜在长链时，必须让用户在"本地最小适配"和"追最小完整上游链"之间二选一
- patch failure 不等于 skip（INV-2），compile success 不等于 correctness（INV-1），repository state 优先于 narrative（INV-3）

详细流程见 `docs/state-model.md`。

## 更多文档

- `docs/install.md`
- `docs/usage.md`
- `docs/state-model.md`
- `docs/policy/invariants.md`
- `docs/policy/escalation.md`
- `docs/checkpoint-format.md`
- `docs/architecture.md`
- `docs/knowledge-routing-map.md`
- `docs/examples.md`
