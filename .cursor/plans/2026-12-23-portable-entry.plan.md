# 项目级可移植入口与任务路由

Planned-with: GPT-6.3 Astra
Suggested-Impl-Model: GPT-6.3 Astra
Plan-Kind: sub
Parent-Plan: 2026-12-23-portable-delivery
Trace: 1

## 1. Goal

只用项目内文件和相对路径即可让下一位开发者或另一工具找到同一个交付入口。

## 2. 根因与证据

G-01：bda3634 `evals/RESULTS.md` 的触发、引擎查找失败个案；`skills/agx-goal-flow/scripts/agx_flow.py` 的 `cmd_init`（860）只初始化配置，`build_parser`（2386）没有接入、选择任务或诊断项目的命令。`_self_test_skill_files` 检查清单时向上多走了一层。

## 3. In scope / Out of scope

In scope：项目内分发、只读上下文、六技能入口、清单和文档；Out of scope：用户全局目录、删除本地修改、自动配置网络和钩子、改写模块检查点。

## 4. 契约引用

C-01、C-03、C-04。`connect [--target agents|claude|gemini|copilot|cursor]... [--apply|--check]`，默认 agents，指向 `.agents/skills/agx-goal-flow/scripts/agx_flow.py`。锁 `.rdflow/portable.json` 含版本、目标、文件和块摘要。`.rdflow/project.json` 由项目维护，含 v、entrypoints、checks（name、scope 字符串数组、command）。`context [--intent auto|read|diagnose|fix|feature|review|commit|resume|learn|ship] [--topic ID] [--path 文件]... [--small] [--risk recurring|critical|contract|multi] [--json]`。输出包含技能、车道、下一步、工作项、项目入口、检查、模块及经验。

## 5. 改动清单

### T-1 接入与保留

`skills/agx-goal-flow/scripts/agx_portable.py` 新增 `connect`；`agx_shared.py` 复用 `agx_flow.py` 原有 `Stop`、原子写和 glob 语义。先算允许的分发文件和入口块，再检查路径、现有内容与上次摘要，冲突整批拒绝；只在 apply 写入，手写区与项目配置保留。`agx_flow.py` 在 `build_parser` 注册命令，直接、转发、按文件导入都能定位同级模块。

### T-2 任务路由和项目事实

`agx_portable.py` 从已存在的项目文件与模块登记表选入口，`agx_flow.py` 新增 `cmd_context`：只读请求不变更，冻结优先于写动作，不猜多工作项；安全小修改走 S、复发或关键缺陷走 B、契约和跨栈走 M/L。固定 JSON 字段与可读摘要。查询不自动初始化。

### T-3 分发一致性

`_self_test_skill_files` 和 `evals/run_evals.py::scenario_manifest` 校验双清单和实际入口。六个 `SKILL.md` 同步版本、缩短触发说明并把决策放前面；`README*.md`、`references/{faq,quickstart-en,maintenance,examples}.md`、`CHANGELOG.md` 给出最短路径、边界、旧版迁移与离线演练。

## 6. FR / NFR / AC

- FR-1：接入可预览、可检查、可重复，冲突不改用户文件。
  - AC-1.1 [move,conflict]：`tests/test_portable.py` 在带空格目录接入并迁移，修改托管内容后拒绝覆盖。
- FR-2：按意图和状态给出不越权的下一步。
  - AC-2.1 [routing,scope]：`tests/test_portable.py` 验证缺陷风险覆盖文件数、选择性加载项目知识。
- FR-3：清单、技能和可运行命令一致。
  - AC-3.1 [manifest]：`tests/test_portable.py` 双清单和短入口指向一致。
- NFR-1：仅标准库，不读本机凭证，不在包中夹带台账、缓存或参考包。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | move | REQ | T-1 | tests/test_portable.py::test_move | 换目录仍能运行，无重复块 |
| AC-1.1 | conflict | REQ | T-1 | tests/test_portable.py::test_conflict | 冲突退出 2 且不部分写入 |
| AC-2.1 | routing | REQ | T-2 | tests/test_portable.py::test_routing | 风险覆盖小修，诊断只读 |
| AC-2.1 | scope | REQ | T-2 | tests/test_portable.py::test_scope | 只给当前模块及检查 |
| AC-3.1 | manifest | REQ | T-3 | tests/test_portable.py::test_manifest | 版本、技能和目标路径可验证 |

## 7. 测试命令与完成判定

`python3 -m pytest tests/test_portable.py -q`

## 8. 回滚

还原该功能的分发和入口实现；既有接入项目不自动清理。

## 9. 越界边界

```text
.cursor-plugin/plugin.json
.claude-plugin/plugin.json
README*.md
CHANGELOG.md
skills/*/SKILL.md
skills/agx-goal-flow/references/*.md
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/scripts/agx_shared.py
skills/agx-goal-flow/scripts/agx_portable.py
tests/test_portable.py
evals/run_evals.py
```
