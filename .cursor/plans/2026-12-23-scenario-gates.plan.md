# 逐场景验收和缺陷短规格

Planned-with: GPT-6.3 Astra
Suggested-Impl-Model: GPT-6.3 Astra
Plan-Kind: sub
Parent-Plan: 2026-12-23-portable-delivery
Trace: 1

## 1. Goal

让每条关键决定、已声明的边界场景和缺陷不变行为在交付时有可查的验证依据。

## 2. 根因与证据

G-02：bda3634 的 `skills/agx-goal-flow/scripts/agx_flow.py` 中 `_brief_problems`（1562）只查三个标题；`lint_plan`（484）从全文抓编号；`cmd_advance`（1755）只记录退出码。`agx-goal-review/SKILL.md` 把缺测试标为低。一个场景有测试不证明另一场景也运行了。

## 3. In scope / Out of scope

In scope：新模板和工作项、覆盖查询、门禁、项目检查、短缺陷、评审指导和实测。Out of scope：改写历史规格、要求所有项目换测试框架、改变现有提交 trailer、以字符串查找冒充语义审查。

## 4. 契约引用

C-02、C-04。`start --size B` 从 plan 开始，`new-plan --kind bugfix`。新工作项记 `trace_version=1`。简报表列：编号、类型、原文、问题与选项、影响（critical/normal）、状态（pending/confirmed）、结论、确认人、落点（ac/scope/out）。规划 `Trace: 1`，`- AC-n.m [场景列表]：行为`，任务 `### T-n 名称`。表列为 AC、场景、来源（REQ、Q-数字；缺陷用 REPRO、INV-数字）、任务、验证位置（相对文件::测试标识或 manual:证据文件）、断言。`coverage --topic ID [--check] [--json]`。`advance` 新增可重复 `--check 名称` 及可选 `--junit 相对路径`；项目可设 `require_junit`。无报告只记录映射和整套结果，不冒称逐项执行。

## 5. 改动清单

### T-1 规格对账

`agx_spec.py` 新建 Markdown 解析与对账：只接受正文声明（不把示例代码当定义），场景 `[a-z0-9][a-z0-9_-]*` 必须恰好对应一行，任务、来源、FR、AC 均可解析。`agx_flow.py` 的 `lint_plan`、`_brief_problems` 和 `_plan_problems` 在规划/交付时复查；新工作项不能靠删标记绕过。模板 `brief.md`、`sub.plan.md` 加稳定编号与可验证场景，主规划沿用冻结契约。

### T-2 缺陷分流

改 `cmd_start`、`cmd_new_plan`、`_next_text`、`build_parser` 与 `agx-goal-fix/SKILL.md`。不明根因先诊断，纯诊断不改；复发或高风险缺陷只写 `templates/bugfix.plan.md`，复现和每一条 `INV-n` 都必须有测试，接口变化转 M/L。不取消独立验收、范围检查和预算。

### T-3 证据

`cmd_advance` 的 build 分支：检查真实文件与符号，明确选择匹配项目检查并优先执行，最后跑整套。提供报告时核对由本次命令更新的 JUnit，缺失、跳过、失败或歧义均拒绝；同一标识未执行不能用整套绿灯代替。沿用现有台账。更新 `references/01-clarify.md`、`03-plan.md`、`04-implement.md`、评审技能与 `references/review.md`。同步 `_fill_placeholders` 与 `evals/run_evals.py` 的真实场景，不能把旧样例一概降为兼容模式。

## 6. FR / NFR / AC

- FR-1：阻断关键未决、无归属问题和场景缺失。
  - AC-1.1 [questions,matrix]：`tests/test_scenarios.py` 对照有效和故意损坏的简报、计划。
- FR-2：高风险缺陷有短规格和防回归门。
  - AC-2.1 [bug]：`tests/test_scenarios.py` 检查 B 及漏不变行为。
- FR-3：项目检查与真实执行结果可复核。
  - AC-3.1 [evidence,checks]：`tests/test_scenarios.py` 核验过时报告、缺测试、跳过、未选择的命令和正常交付。
- NFR-1：保持旧版 `check-plan`/`advance` 和模型校验，不运行模板命令。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | questions | REQ | T-1 | tests/test_scenarios.py::test_questions | 关键未决拒绝，澄清可追溯 |
| AC-1.1 | matrix | REQ | T-1 | tests/test_scenarios.py::test_matrix | 漏年末、重复或孤儿场景拒绝 |
| AC-2.1 | bug | REQ | T-2 | tests/test_scenarios.py::test_bug | 不得漏掉不变行为 |
| AC-3.1 | evidence | REQ | T-3 | tests/test_scenarios.py::test_evidence | 报告必须本轮产生且用例通过 |
| AC-3.1 | checks | REQ | T-3 | tests/test_scenarios.py::test_checks | 项目检查先于整套且必须显式选取 |

## 7. 测试命令与完成判定

`python3 -m pytest tests/test_scenarios.py -q`

## 8. 回滚

降级前完成使用新规格的工作项；保留项目证据，移除当前新增的检查接线。

## 9. 越界边界

```text
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/scripts/agx_spec.py
skills/agx-goal-flow/scripts/agx_portable.py
skills/agx-goal-flow/templates/*.md
skills/agx-goal-flow/references/*.md
skills/agx-goal-flow/SKILL.md
skills/agx-goal-fix/SKILL.md
skills/agx-goal-review/SKILL.md
skills/agx-goal-review/references/review.md
tests/test_scenarios.py
evals/run_evals.py
```
