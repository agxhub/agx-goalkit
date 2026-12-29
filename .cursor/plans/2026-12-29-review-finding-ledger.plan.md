# 审查发现结构化记账（review finding ledger）

Planned-with: GLM 5.4
Suggested-Impl-Model: GLM 5.4
Plan-Kind: single
Trace: 1

**起草时核对过的仓库状态：** 当前特性分支（已合入 `origin/main` `571bd8c`，2.7.3），2026-12-29。下文行号是起草时的行号；实施时目标行已经移动的，以锚点代码为准，不要按旧行号整段替换。

## 1. Goal

让审查（内部 plan 审查与外部 PR 只读审查）中发现的高/中严重度问题有结构化入口：按 `agx-goal-review` 文档的规则用既有命令 `events record --code review_finding` 记入本仓错题本，使同类问题可被 `events stats` 与 `retro summary` 聚类；记账只写本地 `.rdflow/`，不改变审查报告、不触碰外部 PR 只读红线。

## 2. 根因与证据

- **评审反馈（2026-12-29，针对前一版规划）**：原「结构路由」规划的 P0 证据不足——自动落盘事件只有四类硬检查失败（`gate_failed`、`plan_lint_error`、`commit_format_error`、`coverage_mismatch`），它们本来就是硬检查拦下的；`review_finding`、`asset_stale` 没有自动写入点；建议先做「审查发现如何记入 events record」的小规划，积累真实数据后再评估结构路由。
- **用户原话（需求来源，原文照录）**：「你拉取 agx-goalkit 最新代码，然后看下下面资料内容，整理并提一份 master plan 的分支到远端」；随附资料说明中列有「调查代码来历、多方案比较、将反复提醒改为程序检查、生成个人工作方式」。本次仅承接其中「将反复提醒改为程序检查」所需的**数据入口**部分；外部材料统称「外部调研材料」，本规划不引用任何第三方项目名或人名。
- **本仓事实（`571bd8c`，2.7.3）**：
  - `skills/agx-goal-flow/scripts/agx_events.py:17-21`：`CODES` 已含 `review_finding`、`asset_stale`。
  - `skills/agx-goal-flow/scripts/agx_flow.py:3334-3343`：`events record` parser 已支持 `--code/--summary/--topic/--stage/--plan/--detail/--file`，help 文本即「手工记录一条审查偏差」；`agx_flow.py:1320` `cmd_events` 走手工记录与 `check_public` 校验。
  - `append_auto(` 全部调用点只有 `agx_flow.py:1672`（check-plan）、`:1792` 与 `:1832`（check-commit）、`:2212`（coverage）、`:2503`（advance）；审查流程没有自动写入点。
  - `skills/agx-goal-review/` 全文（`SKILL.md`、`references/review.md`、`scripts/agx_flow.py`）grep 不到 `events` 或 `record` 引导；`review.md:131-147` 是「修复循环」，`:149` 起是「审完之后：离开实施阶段」，新小节插在二者之间；`:172-178` 是「外部合并请求（只读）」红线（不建项、不 commit/push/合并/approve）。
  - 既有 CLI 行为已有测试：`tests/test_failure_ledger.py:151` `test_manual_record_rejects_secret_with_code_3`（密钥退出码 3 且不写文件）、`:172` `test_manual_record_and_filtered_list`（review_finding 记录、过滤）；本规划不重复这些断言，只补文档契约与聚类冒烟。
  - 文档契约测试有先例：`tests/test_companion_skills.py`（2.7.3 新增）用字符串/区间断言锁定技能文档路由。
- **为什么是文档接线而不是自动写入**：审查定级含主观判断，自动落账噪音大；外部 PR 要求全程只读；`events record` 能力与脱敏校验齐备，缺的只是流程引导（需求简报方案 A/C 的取舍已记录）。

## 3. In scope / Out of scope

### In scope

- 修改 `skills/agx-goal-review/references/review.md`：新增「审查发现记账（错题本）」小节；在「外部合并请求（只读）」一节补一段本地记账边界。
- 修改 `skills/agx-goal-review/SKILL.md`：在步骤或报告相关位置加一句索引，链接到新小节。
- 新建 `tests/test_review_finding_ledger.py`：文档契约测试 + 两条同类发现的聚类冒烟。
- `CHANGELOG.md` 顶部新增 `## 未发布` 节并追加一条（2.7.3 发布后该节已被消费）。

### Out of scope

- 不修改 `agx_events.py`、`agx_flow.py`、`agx_assets.py` 等任何引擎脚本；不新增事件码或 CLI 子命令；不把审查发现改为自动写入。
- 不做失败聚类到结构机制（lint/CI/helper/runtime）的路由闭环，不做 `asset_stale` 自动记账。
- 不做外部调研材料中的多候选评审、个人方式生成、证据类别扩充等机制；不引用第三方项目名或人名。
- 不向外部 PR 发表评论、不 approve、不改对方分支；不运行 `start`/`advance` 等写操作针对外部 PR。
- 不升版本号、不动 `.claude-plugin/`、`.cursor-plugin/` 清单、`README.md`、`evals/` 既有场景。
- 本次只交付规划；实施另按本规划 TDD 进行，验证人在实施前由用户指定。

## 4. 契约引用

本工作项是既有契约的**流程接线**，不新增引擎契约；引用主仓既有事实：

- **事件码**：`review_finding`（`agx_events.CODES` 六码之一），手工记录 `source="manual"`、`v=1` 事件格式不变。
- **命令（逐字写进文档）**：
  ```bash
  python3 scripts/agx_flow.py events record --code review_finding \
    --summary "<一句话：问题类别与文件，≤240 字，先确认不含密钥>" \
    --detail "<文件:行号> 问题、影响与建议" \
    --file "<相对路径>" [--topic <工作项>] [--plan <Plan-Id>]
  ```
- **脱敏与退出码**：手工记录走 `agx_shared.check_public`，命中疑似密钥或 `banned_words` 时退出码 `3` 且不写文件；文档必须写明不得把 PR diff 中的疑似密钥原样抄入。
- **触发规则（需求简报 Q-2，已确认）**：高/中严重度发现、或同一类问题在本次审查重复出现才记；低严重度不记；修复后复审通过不补记，同一问题再次出现按新事件记一条。
- **外部 PR 边界（需求简报 Q-1，已确认）**：外部 PR 审查可把发现记入**本仓** `.rdflow/events.jsonl`（本地学习记录），但不发评论、不 approve、不合并、不改对方分支、不 checkout 对方分支；该记账不构成对「全程只读」红线的突破，文档须把这句边界写在外部 PR 一节。
- **聚类去向**：两条以上同类记录后可用 `events stats --json` 与 `retro summary --window 0` 看到聚类；达到 `retro propose` 阈值前不产生提案。

### 关键决策与不变量

- 记账是助手在报告之外的**可选附带动作**，不是审查过门条件；`advance` 不检查是否记过账（`review.md:170` 已有「审查有没有做、结论是什么，脚本不查」，保持一致）。
- 不变量：引擎脚本零改动；外部 PR 红线条款一字不删，只追加本地记账说明；`events.jsonl` 格式与既有测试不受影响。

## 5. 改动清单

### T-1 `skills/agx-goal-review/references/review.md`：新增记账小节与外部 PR 边界

- 位置：在 `## 修复循环` 一节结束（约 `:147`）与 `## 审完之后：离开「实施、提交、审查」`（约 `:149`）之间，新增二级节 `## 审查发现记账（错题本）`。
- 改之前：审查发现只存在于对话报告；`events record` 能力没有流程引导。
- 改之后包含四块：
  1. 何时记：照第 4 节触发规则（高/中、重复；低不记；修复通过不补记）。
  2. 怎么记：第 4 节命令模板；`--topic`/`--plan` 在内部审查时填当前工作项与 Plan-Id，外部 PR 审查留空。
  3. 脱敏：密钥/禁用词退出码 3 的处理；先脱敏再记录。
  4. 记完之后：`events stats`/`retro summary` 可聚类；记账不是过门条件，不替代报告与修复循环。
- 在 `## 外部合并请求（只读）` 一节（约 `:176-178` 的红线段落之后）追加一段：外部 PR 的发现只记本仓本地台账，不发评论、不 approve、不改对方分支；与「全程只读」的关系显式说明。
- 为什么：命令与校验都在引擎里，文档是唯一缺口；插入位置保证内部流程与外部流程各自可见。

### T-2 `skills/agx-goal-review/SKILL.md`：加索引

- 位置：步骤 4 报告段（约 `:79`）或门表之后，加一句「高/中严重度发现按 [review.md](references/review.md#审查发现记账错题本) 用 `events record --code review_finding` 记入错题本；外部 PR 只记本地台账」。
- 改之前：SKILL.md 只链接 review.md 的报告格式。
- 改之后：新增的相对链接由 self-test 的链接存在性检查覆盖（锚点不校验，文件存在即可）；不新增子命令，不触发「SKILL.md 必须提到所有子命令」的检查（`events` 已在 flow 技能族文档中）。

### T-3 新建 `tests/test_review_finding_ledger.py`：文档契约与聚类冒烟

- 用 `pathlib` 读 `review.md`/`SKILL.md`/`CHANGELOG.md`（不依赖引擎），断言见第 6 节 AC；CLI 冒烟沿用 `tests/test_failure_ledger.py` 的 `make_repo`/`call` 模式（本文件内自建轻量 helper，不导入私有模块）：`events record` 两条同类 `review_finding`（summary 含同一类别词，不同细节），断言 `events stats --json` 与 `retro summary --window 0 --json` 出现 `code == "review_finding"` 且 count ≥ 2 的聚类。
- 为什么：文档是本工作项的主要产物，契约测试防止后续重构把流程引导删掉；冒烟证明文档里的命令在 2.7.3 引擎上确实走得通。

### T-4 `CHANGELOG.md`：未发布条目

- 在 `# 变更记录` 下、`## 2.7.3` 之前插入 `## 未发布`，追加一条：审查技能新增「发现记入错题本」引导（`events record --code review_finding`），明确外部 PR 本地记账边界；引擎行为不变。

## 6. FR / NFR / AC

- **FR-1**：WHEN 内部审查出现高/中严重度发现或同类重复问题，THEN 流程文档给出可直接复制的 `events record --code review_finding` 命令与触发规则，且明确低严重度不记、修复通过不补记。
  - AC-1.1 [doc_command_contract]：`tests/test_review_finding_ledger.py::test_review_doc_contains_record_command`
  - AC-1.2 [doc_trigger_rules]：`tests/test_review_finding_ledger.py::test_review_doc_states_trigger_rules`
- **FR-2**：WHEN 外部 PR 只读审查产生发现，THEN 文档允许写本仓本地台账并同时保留「不 commit、不 push、不合并、不 approve、不评论」红线，两处表述不矛盾。
  - AC-2.1 [external_pr_boundary]：`tests/test_review_finding_ledger.py::test_external_pr_doc_keeps_read_only_boundary`
- **FR-3**：WHEN 助手按文档连续记录两条同类审查发现，THEN 它们进入同一聚类并可被 `events stats`/`retro summary` 看到；SKILL.md 能索引到该小节，self-test 链接检查通过。
  - AC-3.1 [ledger_clustering_smoke]：`tests/test_review_finding_ledger.py::test_two_findings_cluster_in_stats_and_retro`
  - AC-3.2 [skill_index_and_selftest]：`tests/test_review_finding_ledger.py::test_skill_index_links_ledger_section`
- **FR-4**：WHEN 本改动合入，THEN `CHANGELOG.md` 顶部存在 `## 未发布` 节并记录该能力，版本号与双插件清单不变。
  - AC-4.1 [changelog_unreleased]：`tests/test_review_finding_ledger.py::test_changelog_has_unreleased_entry`
- **NFR-1**：引擎脚本零改动，仅文档与测试；Python 3.8+ 标准库；全量回归与离线评测不减少既有覆盖。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | doc_command_contract | REQ | T-1 | tests/test_review_finding_ledger.py::test_review_doc_contains_record_command | review.md 含逐字标题「审查发现记账（错题本）」、`events record --code review_finding`、`--detail`、`--file` 与退出码 `3` 脱敏说明 |
| AC-1.2 | doc_trigger_rules | REQ | T-1 | tests/test_review_finding_ledger.py::test_review_doc_states_trigger_rules | 文档含「高/中」「重复」触发条件、低严重度不记、复审通过不补记三句规则 |
| AC-2.1 | external_pr_boundary | Q-1 | T-1 | tests/test_review_finding_ledger.py::test_external_pr_doc_keeps_read_only_boundary | 外部 PR 一节同时含本地 `.rdflow` 记账说明与「不 approve」「不发评论/评论」「不改对方分支」红线原词 |
| AC-3.1 | ledger_clustering_smoke | REQ | T-3 | tests/test_review_finding_ledger.py::test_two_findings_cluster_in_stats_and_retro | 两条同类记录后 events stats 与 retro summary 均有 review_finding 聚类且 count≥2，记录 source=manual |
| AC-3.2 | skill_index_and_selftest | REQ | T-2 | tests/test_review_finding_ledger.py::test_skill_index_links_ledger_section | SKILL.md 含指向 review.md 的记账索引句与 `review_finding`；`self-test` 退出码 0 由完成判定命令覆盖 |
| AC-4.1 | changelog_unreleased | REQ | T-4 | tests/test_review_finding_ledger.py::test_changelog_has_unreleased_entry | CHANGELOG 在 `## 2.7.3` 之前有 `## 未发布` 且条目含 `review_finding`；双插件版本仍为 2.7.3 |

## 7. 测试命令

在仓库根目录运行（全部离线）：

```bash
python3 -m pytest tests/test_review_finding_ledger.py tests/test_failure_ledger.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests/test_review_finding_ledger.py tests/test_failure_ledger.py -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py`

### 7.2 验收门

| 检查项 | 命令 | 验证人 | 通过标准 |
| --- | --- | --- | --- |
| 新测试与错题本回归 | `python3 -m pytest tests/test_review_finding_ledger.py tests/test_failure_ledger.py -q` | 待用户指定（不得是实施模型） | 0 失败 |
| 全量回归 | `python3 -m pytest tests -q` | 待用户指定 | 0 失败（2.7.3 基线 231 项只增） |
| 引擎自检 | `python3 skills/agx-goal-flow/scripts/agx_flow.py self-test` | 待用户指定 | 失败 0 项 |
| 端到端评测 | `python3 evals/run_evals.py` | 待用户指定 | 11 场景失败 0 项 |

## 8. 回滚方式

- 改动仅四个文件（两个文档、一个新测试、CHANGELOG），回退本工作项提交即可；`.rdflow/events.jsonl` 中若已产生 `review_finding` 记录，属于本地台账数据，删除对应行或整个文件不影响门禁与既有行为（`AGX_EVENTS=off` 可停止落盘）。
- 无数据迁移、无配置变更、无版本号变更。

## 9. 越界边界（no-scope-creep）

本次仅允许改动以下范围的文件：

```text
skills/agx-goal-review/references/review.md
skills/agx-goal-review/SKILL.md
tests/test_review_finding_ledger.py
CHANGELOG.md
.cursor/plans/2026-12-29-review-finding-ledger.plan.md
```

- 不得碰的文件或函数：`skills/agx-goal-flow/scripts/agx_events.py`、`agx_flow.py`、`agx_assets.py`、`agx_spec.py`；`evals/run_evals.py` 与 `run_trigger_evals.py`；双插件 `plugin.json`；`README.md`/`README.en.md`；其他六个技能目录。
- 清单以外的改动一律先问用户。用户同意了，过门时加 `--allow-out-of-scope "原因"`，原因会记进台账。
