# 审查发现结构化记账（review finding ledger）

Planned-with: GLM 5.4
Suggested-Impl-Model: GLM 5.4
Plan-Kind: single
Trace: 1

**起草时核对过的仓库状态：** 分支 `feat/review-finding-ledger`，从 `origin/main` `571bd8c`（2.7.3）切出，2026-12-30。下文行号是起草时的行号；实施时目标行已经移动的，以锚点代码为准，不要按旧行号整段替换。

## 1. Goal

让审查（内部 plan 审查与外部 PR 只读审查）发现的高/中严重度问题通过既有命令 `events record --code review_finding` 记入本机错题本，且同类问题在指纹聚类下必须聚成一类；摘要只写固定类别，文件名/行号/细节进独立字段；台账文件被 git 忽略、不提交；外部 PR 审查不突破只读红线。

## 2. 根因与证据

- **第二轮评审意见（2026-12-29）**：第一版规划的命令模板要求把文件名写进 `--summary`，而指纹由 `source + code + stage + summary` 计算，摘要不同就不聚类。实测：
  - 「缺少边界测试：src/a.py」「缺少边界测试：src/b.py」→ 0 个聚类；
  - 摘要同为「缺少边界测试」、文件写在 `--file` → 1 个聚类；
  - 摘要相同但一条带 `--stage build`、一条不带 → 0 个聚类（stage 参与指纹）。
  - 评审同时要求：`/.rdflow/events.jsonl` 加入根 `.gitignore`（本仓库设置，不改引擎、不改 init 模板）；台账重新 `start` 并记 `--verifier human`。
- **用户原话（需求来源，原文照录）**：「你拉取 agx-goalkit 最新代码，然后看下下面资料内容，整理并提一份 master plan 的分支到远端」；随附材料说明列有「调查代码来历、多方案比较、将反复提醒改为程序检查、生成个人工作方式」。本次只承接「将反复提醒改为程序检查」的数据入口部分；外部来源统称「外部调研材料」，本规划不出现第三方项目名或人名。
- **本仓事实（`571bd8c`）**：
  - `skills/agx-goal-flow/scripts/agx_events.py:17-21`：`CODES` 含 `review_finding`、`asset_stale`；`record_event:248-265` 以 `source="manual"` 构建事件，`stage` 缺省为 `""` 且参与指纹；`sanitize_line`/`check_public` 命中密钥或禁用词退出码 3 且不写文件。
  - `skills/agx-goal-flow/scripts/agx_flow.py:3334-3343`：`events record` parser 支持 `--code/--summary/--topic/--stage/--plan/--detail/--file`。
  - `append_auto(` 调用点只有 `agx_flow.py:1672`、`:1792`、`:1832`、`:2212`、`:2503`；审查流程无自动写入点。
  - `skills/agx-goal-review/`（`SKILL.md`、`references/review.md`、`scripts/agx_flow.py`）grep 不到 `events` 引导；`review.md:131-147` 为「修复循环」，`:149` 起为「审完之后」，新小节插在二者之间；`:172-178` 为外部 PR 只读红线。
  - `agx_retro.py:168-181` `summary_retro` 的 JSON 输出含 `clusters`（元素含 `code`、`count`、`fingerprint`），默认 `min_count=2`，`--window 0` 表示全部窗口。
  - 根 `.gitignore` 现状含 `/research/`、`/.agents/`、`/.claude/` 等，没有 events 行；`.rdflow/.gitignore` 仅 `local/`。
  - 文档契约测试先例：`tests/test_companion_skills.py`（字符串/区间断言）；CLI 记录测试先例：`tests/test_failure_ledger.py:151,172`。

## 3. In scope / Out of scope

### In scope

- 新建 `tests/test_review_finding_ledger.py`（TDD：先红后绿）。
- 修改 `skills/agx-goal-review/references/review.md`：新增「审查发现记账（错题本）」小节；外部 PR 只读节补本地记账与不提交边界。
- 修改 `skills/agx-goal-review/SKILL.md`：加索引。
- 修改根 `.gitignore`：新增 `/.rdflow/events.jsonl`。
- 修改 `CHANGELOG.md`：在 `## 2.7.3` 之前新增 `## 未发布` 并追加一条。

### Out of scope

- 不修改任何引擎脚本（`agx_events.py`、`agx_flow.py`、`agx_retro.py`、`agx_assets.py` 等）；不新增事件码或子命令；不改 `init` 生成的忽略规则；不把审查发现改成自动写入。
- 不做结构机制路由闭环、`asset_stale` 自动记账、外部材料其他机制；不引用第三方项目名或人名。
- 不向外部 PR 评论/approve/合并；不提交 `events.jsonl`；不升版本号、不动双插件清单与 README。
- 不运行 `advance --run` 离开实施阶段；不合并。验收人是用户本人（human），明确「验收通过」前工作项保持在实施阶段。

## 4. 契约（逐字规则）

### 4.1 命令模板（文档逐字给出）

```bash
python3 scripts/agx_flow.py events record --code review_finding \
  --summary "<固定类别，逐字取自类别清单>" \
  --file "<相对路径>" \
  --detail "<文件:行号> 问题、影响与建议" \
  [--topic <工作项>] [--plan <Plan-Id>]
```

- **`--summary` 只写类别本身**：不带文件名、行号、函数名或具体描述，保证同类别指纹一致。
- 文件名/路径写 `--file`（可重复），行号与具体问题写 `--detail`（可重复）。
- **不填 `--stage`**：stage 参与指纹，填了会让同一问题按阶段拆成多个聚类；文档必须写明此原因。
- 内部审查填 `--topic`/`--plan`；外部 PR 审查这两个参数留空。
- 记录前自行脱敏：疑似密钥/令牌不得抄入 `--detail`；引擎命中时退出码 3 且不写文件，需脱敏后重记。

### 4.2 固定类别清单（文档逐字列出，要求逐字使用）

1. `缺少测试`
2. `边界情况遗漏`
3. `实现偏离规格`
4. `错误处理缺失`
5. `安全问题`
6. `文档与实现不符`
7. `改动超出范围`

没有完全合适类别时，选最接近的一类，具体情况写进 `--detail`，并在审查报告里建议新增类别，由用户决定；审查过程中不修改技能文件、不自行扩充清单。

### 4.3 触发规则

高/中严重度发现，或同一类问题在本次审查重复出现才记；低严重度不记；修复后复审通过不补记，同一问题再次出现按新事件记一条。记账是报告之外的附带动作，不是过门条件。

### 4.4 外部 PR 边界

外部 PR 审查可把发现记入**本机** `.rdflow/events.jsonl`（学习/聚类用途），但记录只留本机、**不要提交、不随 PR 推送**；技能会安装到其他项目，那里默认没有本仓的忽略规则，不能声称「已被 .gitignore 忽略」——提交前先运行 `git check-ignore .rdflow/events.jsonl` 确认，未被忽略就不加入提交。项目还没初始化（无 `.rdflow/config.json`）时跳过记账，不为此运行 `init`。不发评论、不 approve、不合并、不 checkout/修改对方分支。这与「全程只读」不冲突：写的是本机学习台账，不是对 PR 的写操作。

### 4.5 聚类与忽略行为

- 同一类别、不同 `--file`/`--detail`、不带 `--stage` 的两条记录，`retro summary --window 0 --json`（默认 `--min-count 2`）返回 1 个 `review_finding` 聚类且 `count == 2`。
- 两条 `--summary` 分别带不同文件名（如 `缺少边界测试：src/a.py`、`缺少边界测试：src/b.py`）时，窗口内没有达阈值聚类（`clusters == []`）。
- 根 `.gitignore` 的 `/.rdflow/events.jsonl` 使该路径对 git 不可见（`git check-ignore` 命中），仓库内其他项目/目录的忽略规则不受影响。

## 5. 改动清单（TDD：先写 T-1 测试并看到失败，再做 T-2~T-5）

### T-1 新建 `tests/test_review_finding_ledger.py`（先红）

- 文档契约测试（`pathlib` 读真实文件，不依赖引擎）：覆盖矩阵 AC-1.1、AC-1.2、AC-2.1、AC-3.3、AC-5.1。
- CLI 冒烟（文件内自建轻量 `make_repo`/`call` helper，模式参考 `tests/test_failure_ledger.py`，不导入私有模块）：覆盖 AC-3.1（同类别不同文件 → 1 类 count=2）与 AC-3.2（摘要带不同文件名 → 0 聚类）。用 `retro summary --window 0 --json` 解析 `clusters`；事件文件落在临时仓库的 `.rdflow/`，不触碰本仓台账。
- 忽略测试：读根 `.gitignore` 断言含 `/.rdflow/events.jsonl`，并在仓库根运行 `git check-ignore .rdflow/events.jsonl` 断言退出码 0（路径不存在也可判定）。
- 先运行 `pytest tests/test_review_finding_ledger.py -q` 确认新测试因文档/忽略行缺失而失败，再进入实现。

### T-2 `skills/agx-goal-review/references/review.md`

- 在「修复循环」与「审完之后：离开实施阶段」之间新增二级节 `## 审查发现记账（错题本）`，含：触发规则（4.3）、命令模板（4.1）、类别清单（4.2）、不填 stage 的原因、脱敏与退出码 3、记完后用 `events stats`/`retro summary` 查看、记账不是过门条件。
- 在「外部合并请求（只读）」一节红线段落之后追加 4.4 的本地记账与不提交边界，不删除任何原有红线原词。

### T-3 `skills/agx-goal-review/SKILL.md`

- 在步骤 4 报告段后加一句索引：高/中或重复发现按 [review.md](references/review.md) 的「审查发现记账（错题本）」用 `events record --code review_finding` 记账；外部 PR 只记本机且不提交。

### T-4 根 `.gitignore`

- 末尾追加一行 `/.rdflow/events.jsonl`（保留现有行与顺序）。

### T-5 `CHANGELOG.md`

- 在 `# 变更记录` 下、`## 2.7.3` 之前插入 `## 未发布`，追加一条：审查技能新增「发现记入错题本」引导（固定类别摘要、文件/细节分字段、不填 stage），events.jsonl 加入忽略；引擎行为不变。

## 6. FR / NFR / AC

- **FR-1**：WHEN 审查产生高/中或重复发现，THEN 文档给出可直接复制的 `events record --code review_finding` 命令、固定类别清单与触发规则，并明确 `--summary` 不写文件名、不填 `--stage` 及原因。
  - AC-1.1 [doc_command_and_categories]：`tests/test_review_finding_ledger.py::test_review_doc_contains_record_command_and_categories`（含兜底：选最接近类别、细节进 `--detail`、报告建议、用户决定、审查中不改技能文件）
  - AC-1.2 [doc_trigger_rules]：`tests/test_review_finding_ledger.py::test_review_doc_states_trigger_rules`
- **FR-2**：WHEN 外部 PR 只读审查产生发现，THEN 文档允许记本机台账并写明不提交，同时完整保留「不 approve」「不评论」「不改对方分支」红线。
  - AC-2.1 [external_pr_boundary]：`tests/test_review_finding_ledger.py::test_external_pr_doc_keeps_read_only_boundary`（含提交前 `git check-ignore`、未初始化跳过且不 `init`、不得声称已被忽略）
- **FR-3**：WHEN 按文档记录两条同类别、不同文件/细节且不带 stage 的事件，THEN 聚成 1 类 count=2；摘要带不同文件名的对照记录不产生达阈值聚类。
  - AC-3.1 [same_category_clusters]：`tests/test_review_finding_ledger.py::test_same_category_different_files_cluster`
  - AC-3.2 [filename_summaries_do_not_cluster]：`tests/test_review_finding_ledger.py::test_filename_summaries_do_not_cluster`
- **FR-4**：WHEN 本改动落地，THEN 根 `.gitignore` 忽略 `/.rdflow/events.jsonl`（`git check-ignore` 命中），SKILL.md 能索引新小节。
  - AC-4.1 [gitignore_effective]：`tests/test_review_finding_ledger.py::test_gitignore_ignores_events_jsonl`
  - AC-4.2 [skill_index]：`tests/test_review_finding_ledger.py::test_skill_index_links_ledger_section`
- **FR-5**：WHEN 提交，THEN `CHANGELOG.md` 有 `## 未发布` 条目；双插件版本仍为 2.7.3。
  - AC-5.1 [changelog_entry]：`tests/test_review_finding_ledger.py::test_changelog_has_unreleased_entry`
- **NFR-1**：引擎脚本零改动；Python 3.8+ 标准库；既有 231 项 pytest、304 项 self-test、11 场景 151 检查不减少。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | doc_command_and_categories | Q-3 | T-2 | tests/test_review_finding_ledger.py::test_review_doc_contains_record_command_and_categories | 含逐字标题、`events record --code review_finding`、`--detail`、`--file`、退出码 3、7 个类别逐字、「summary 不写文件名」与「不填 --stage」；兜底为选最接近类别+报告建议+用户决定，且审查中不改技能文件、不出现「追加到本清单」 |
| AC-1.2 | doc_trigger_rules | Q-2 | T-2 | tests/test_review_finding_ledger.py::test_review_doc_states_trigger_rules | 含高/中、重复才记、低不记、复审通过不补记 |
| AC-2.1 | external_pr_boundary | Q-1 | T-2 | tests/test_review_finding_ledger.py::test_external_pr_doc_keeps_read_only_boundary | 外部 PR 节同时含本机 `.rdflow` 记账、不要提交、`git check-ignore .rdflow/events.jsonl` 确认、未初始化跳过且不 `init`，以及不 approve/不评论/不改对方分支；不得声称「已被忽略」 |
| AC-3.1 | same_category_clusters | Q-3 | T-1 | tests/test_review_finding_ledger.py::test_same_category_different_files_cluster | 两条同摘要「缺少测试」、不同 --file/--detail 后 retro JSON 恰有 1 个 review_finding 聚类 count=2 |
| AC-3.2 | filename_summaries_do_not_cluster | Q-3 | T-1 | tests/test_review_finding_ledger.py::test_filename_summaries_do_not_cluster | 摘要分别带 src/a.py、src/b.py 时 clusters 为空（min_count=2） |
| AC-4.1 | gitignore_effective | Q-4 | T-4 | tests/test_review_finding_ledger.py::test_gitignore_ignores_events_jsonl | `.gitignore` 含 `/.rdflow/events.jsonl`；`git check-ignore` 退出码 0 |
| AC-4.2 | skill_index | REQ | T-3 | tests/test_review_finding_ledger.py::test_skill_index_links_ledger_section | SKILL.md 含指向 review.md 的记账索引与 `review_finding`；self-test 链接检查在完成判定中通过 |
| AC-5.1 | changelog_entry | REQ | T-5 | tests/test_review_finding_ledger.py::test_changelog_has_unreleased_entry | `## 未发布` 位于 `## 2.7.3` 之前且条目含 `review_finding`；插件版本字符串仍为 2.7.3 |

## 7. 测试命令

在仓库根目录运行（全部离线）：

```bash
python3 -m pytest tests/test_review_finding_ledger.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
python3 skills/agx-goal-flow/scripts/agx_flow.py coverage --topic review-finding-ledger --check
```

### 7.1 完成判定（本次不执行离开实施阶段的门）

- 实施与自验命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py`
- 覆盖对账：`python3 skills/agx-goal-flow/scripts/agx_flow.py coverage --topic review-finding-ledger --check` 退出码 0。
- 以上通过后在新 PR 贴出结果与 review.md 新增小节原文；**不运行 `advance --run`**，等待验收人（human）明确「验收通过」。

### 7.2 验收门

| 检查项 | 命令 | 验证人 | 通过标准 |
| --- | --- | --- | --- |
| 新测试 | `pytest tests/test_review_finding_ledger.py -q` | human（用户本人） | 0 失败（先红后绿） |
| 全量回归 | `pytest tests -q` | human | 0 失败（基线 231 只增） |
| 自检 | `agx_flow.py self-test` | human | 失败 0 |
| 端到端 | `evals/run_evals.py` | human | 11 场景失败 0 |
| 覆盖对账 | `coverage --topic review-finding-ledger --check` | human | 退出码 0，矩阵位置全部存在 |

## 8. 回滚方式

- 改动仅五个文件（两文档、一测试、`.gitignore`、CHANGELOG）加规划/台账，回退提交即可；`.rdflow/events.jsonl` 若已产生本地记录，删除该文件即可，它现在被忽略且不影响门禁。
- 无引擎改动、无数据迁移、无版本号变更。

## 9. 越界边界（no-scope-creep）

本次仅允许改动以下范围的文件：

```text
skills/agx-goal-review/references/review.md
skills/agx-goal-review/SKILL.md
tests/test_review_finding_ledger.py
.gitignore
CHANGELOG.md
.cursor/plans/2026-12-30-review-finding-ledger.plan.md
.rdflow/items/review-finding-ledger.json
.rdflow/items/review-finding-ledger.log
```

- 不得碰的文件或函数：`skills/agx-goal-flow/scripts/` 下全部引擎脚本；`evals/` 全部文件；双插件 `plugin.json`；`README.md`/`README.en.md`；其他六个技能目录；`init` 生成忽略规则的代码与模板。
- 清单以外的改动一律先问用户。
