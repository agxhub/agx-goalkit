# 可验证的项目经验与跨任务复用

Planned-with: GPT-6.3 Astra
Suggested-Impl-Model: GPT-6.3 Astra
Plan-Kind: sub
Parent-Plan: 2026-12-23-portable-delivery
Trace: 1

## 1. Goal

经验只有在证据足够、经人审核、验证通过且适用于当前路径时才回到后续开发。

## 2. 根因与证据

G-03：bda3634 `skills/agx-goal-flow/references/08-knowledge.md` 的「记下教训」只有提示；`skills/agx-goal-knowledge/scripts/scan_changes.py::plan_module` 管模块状态，不管经验使用资格。公共样例的 `canPromote` 只看外部布尔值，不能直接用作已执行的证明。

## 3. In scope / Out of scope

In scope：本地经验、来源校验、审核、验证命令、作用范围和后续召回。Out of scope：跨项目自动同步、专用集成、复制原始资料、写全局规则、修改模块检查点算法。

## 4. 契约引用

C-01、C-03、C-04。`asset record --id slug --kind rule|decision|recipe|case --scope glob --summary 文本 --why 文本 --evidence 仓库相对路径或git:提交号 [--incident] [--topic ID]`，scope、evidence 可重复。`asset promote --id slug --reviewer 审核人 --run 已授权命令`，`asset retire --id slug --reason 说明`，`asset list|check [--json]`。存储 `.rdflow/assets/<id>.json`：v、id、kind、scope、summary、why、topic、evidence、status、审核/验证记录和时间。可见状态 candidate/verified/stale/retired；校验失败或来源变动不能静默复用。

## 5. 改动清单

### T-1 有依据的候选

`skills/agx-goal-flow/scripts/agx_assets.py` 实现采集、检索和校验；`agx_flow.py::build_parser` 接入。来源使用仓库相对文件及内容摘要或规范化提交号，不存原文。拒绝链接越界、重复凑数、命中敏感模式、同名冲突。规则要至少三条独立记录或一次明确事故；其他类型不凑次数。

### T-2 显式晋级与撤销

复用 `_run_gate_command`，只运行本次显式输入，非零不晋级；记录审核人、命令及结果，不存命令输出。失效后再验证；退役保留原因。`cmd_context` 只读选择作用路径匹配的有效经验；`cmd_advance` 在 learn 关联本次资产 ID，保持无增量可跳过。

### T-3 让知识进入下一次交付

`skills/agx-goal-knowledge/SKILL.md`、`skills/agx-goal-flow/references/08-knowledge.md`、`skills/agx-goal-review/SKILL.md` 衔接，确定性项目检查优先。`evals/run_evals.py` 增加从接入到缺陷交付、验证、跨会话复用与失效演练。保留原有模块总结和 `checkpoint`。

## 6. FR / NFR / AC

- FR-1：只有可定位、去重、非敏感的来源可以记录。
  - AC-1.1 [sources,limits]：`tests/test_assets.py` 校验不同来源、重复与异常输入。
- FR-2：候选不作为指导，核验失败或过期不能当作有效。
  - AC-2.1 [promotion,drift]：`tests/test_assets.py` 实测命令返回值和证据变化。
- FR-3：换会话能按范围取回有效经验并追到原始工作项。
  - AC-3.1 [recall]：`tests/test_assets.py` 命中当前路径，排除无关和退役条目。
- NFR-1：不隐式执行资产命令，保留历史，拒绝损坏的结构。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | sources | REQ | T-1 | tests/test_assets.py::test_sources | 同一事件不重复计数 |
| AC-1.1 | limits | REQ | T-1 | tests/test_assets.py::test_limits | 不越界不带入敏感内容 |
| AC-2.1 | promotion | REQ | T-2 | tests/test_assets.py::test_promotion | 失败不能晋级 |
| AC-2.1 | drift | REQ | T-2 | tests/test_assets.py::test_drift | 来源变化后不再注入 |
| AC-3.1 | recall | REQ | T-3 | tests/test_assets.py::test_recall | 文件范围与状态均匹配 |

## 7. 测试命令与完成判定

`python3 -m pytest tests/test_assets.py -q`

## 8. 回滚

停用自动召回，保留候选、证据与退役记录供人工核查，不重写模块状态。

## 9. 越界边界

```text
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/scripts/agx_assets.py
skills/agx-goal-flow/scripts/agx_shared.py
skills/agx-goal-flow/references/08-knowledge.md
skills/agx-goal-knowledge/SKILL.md
skills/agx-goal-knowledge/references/assets.md
skills/agx-goal-review/SKILL.md
tests/test_assets.py
evals/run_evals.py
```
