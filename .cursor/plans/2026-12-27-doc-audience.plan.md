# 文档按读者分流

Planned-with: Claude Opus 5.6
Suggested-Impl-Model: Claude Opus 5.6
Plan-Kind: single
Trace: 1

**起草时核对过的仓库状态：** `feat/2.7.0-doc-audience`，基于 `main` 的 `bebda96`，版本 2.6.0，2026-12-27。下文行号是起草时的行号。实施时目标行已经移动的，以锚点代码为准，不要按旧行号整段替换。

---

## 1. Goal

写任何要落盘或要发给别人的文档时，助手先判断给谁看：给人看的写完按内置清单改一遍，给 AI 看的保持字段齐全、不润色，两者都看的只改段落里的句子。不走八个阶段、直接说「写一份调研报告」时同样生效。

## 2. 根因与证据

对应需求简报：`research/doc-audience/brief.md`。没有主规划。

**根因：** 技能族只规定了文档要有哪些节、证据怎么引用，没有问过读者是谁；六个技能的触发描述里也没有「写文档」这件事。

| 事实 | 路径与锚点（文件、函数或类） | 起草时的行号 |
| --- | --- | --- |
| 方案书只规定章节和证据编号，没有写法要求，和证据底稿用同一套标准 | `skills/agx-goal-flow/references/02-research.md`，锚点 `### S7 方案书` | 166 |
| 目录说明没有标出每份产物给谁看 | 同上，锚点 `## 目录` | 19 |
| 审查报告、发布说明、合并请求正文没有写法要求 | `skills/agx-goal-review/SKILL.md` 的 `### 4. 写报告`；`skills/agx-goal-review/references/review.md` 的 `## 报告`；`skills/agx-goal-flow/references/07-ship.md` 的 `合并请求 \|` 和 `写发布说明` | 75；89；43、56 |
| 意图清单没有写文档 | `skills/agx-goal-flow/scripts/agx_portable.py`：`INTENTS`、`RULES`、`route` | 39；43–47；384–408 |
| 技能族成员写在两个元组里，分发、自检、复盘导出都读它 | 同上：`FAMILY`、`FORWARDERS`；`_distribution` 要求每个成员都有 `SKILL.md` 和 `scripts/agx_flow.py` | 30–31；94–108 |
| 测试和评测写死了六个技能、11 个场景 144 项检查、24 条触发样例 | `tests/test_portable.py:47`、`tests/test_git_hooks.py:518`、`tests/test_release_2_6_0.py`、`tests/test_external_pr_review.py:203`、`evals/run_evals.py:442`、`evals/run_trigger_evals.py:30` | 见左 |

起草时三条检查的基线：`pytest` 195 项通过，自检 274 项失败 0 项，评测 11 个场景 144 项失败 0 项。

## 3. In scope / Out of scope

### In scope

- 新增 `skills/agx-goal-write/`：`SKILL.md`、`references/human-writing.md`、`scripts/agx_flow.py`（和另外四个入口脚本逐字节相同）。
- `agx_portable.py`：`FAMILY`、`FORWARDERS`、`INTENTS`、`RULES`、`route`。
- `agx_flow.py`：文件头说明、`cmd_context` 的一处判断、自检里写死数量的三条文案。
- 各阶段细则和同族技能里各加一两行，指向新技能。
- README 两份、FAQ、quickstart-en、maintenance、credits、CHANGELOG、`evals/`、`tests/`。
- 版本号 2.6.0 升到 2.7.0。

### Out of scope

- 不用脚本给文风打分，不新增子命令，不改任何门的判定：`cmd_advance`、`_brief_problems`、`_research_problems`、`lint_plan`、`check_message` 不动。
- 不改提交说明的格式。
- 不重写仓库里已有的文档、历史 plan 和 `evals/RESULTS.md` 的历史记录。
- 不改 `docs/roadmap-next.md`，它是 2.4.0 时的规划。
- 不改本机已安装的技能副本。

## 4. 接口与数据约定

### C-1 读者三分

| 读者 | 默认归到这里的产出 | 写法 |
| --- | --- | --- |
| 给人看 | 技术调研报告、竞品调研报告、`proposal.md`、技术方案、审查报告、README、更新记录、发布说明、合并请求正文、上手文档、给用户的汇报 | 结论在前，写完按 `human-writing.md` 改一遍 |
| 给 AI 看 | 子规划、单份 plan、`meta.md`、`source_notes.md`、`SKILL.md`、`AGENTS.md`、规则文件、台账 | 字段齐全、没有歧义，不润色 |
| 两者都看 | `brief.md`、主规划、`gap_analysis.md`、模块总结、提交说明 | 骨架、编号、表头不动，只改段落里的句子 |

优先级：用户当场说的 > 上表 > 判断不出来按给人看。同一份材料两种读者都要时，拆成一份正文和一份底稿，正文链接到底稿。

### C-2 改写时原样保留的内容

引文、数字、单位、日期、版本号、名称、链接；证据编号（`E-`、`G-`、`SRC-`）和需求编号（`FR-`、`NFR-`、`AC-`、`Q-`、`C-`、`T-`）；`Verdict:` 这类由脚本读取的行；代码、命令、路径、表头、YAML 头；结论和它的把握程度（「未核实」「推断」不能改没，「可能」不能改成「会」）；限制条件、截止时间、需要读者做的事。

### C-3 `context --intent write`

`route("write", ...)` 返回 `("agx-goal-write", None, WRITE)`，放在受阻和冻结的判断之前，因为写文档不碰工作项。`WRITE` 是：

```text
先定读者：给人看、给 AI 看，还是两者都看；给人看的写完按技能里的清单改一遍。只写用户要的那份文档，不建项、不推进台账。
```

未 `init` 的仓库里不提示初始化，不写任何文件。

### C-4 `description`

```text
Use when the user asks to write, draft or rewrite a document that will be saved or sent to others, such as a technical research report, a competitor analysis, a design doc, a README, release notes or a status report, or says a document reads like AI wrote it. Decide first whether people or AI agents will read it. 用户说「写一份调研报告」「写竞品分析」「写个技术方案文档」「写 README」「写发布说明」「这份文档 AI 味太重」「改得像人写的」时启用。需要先定方案、拆 plan 再实施的需求，用 agx-goal-flow；提交说明用 agx-goal-commit。不用于闲聊里改一句话、翻译和代码注释。
```

### 关键决策与不变量

- 新技能而不是参考文件：参考文件只有走流程时才读得到（简报 Q-1，用户已确认）。
- 规则只写在新技能里，其它技能只给一行指引，避免两处说法不一致。
- 规则用自己的话写，例句自己造。来源按仓库惯例记在 `credits.md`（简报 Q-2，用户已确认）。
- 不变量：任何门的结果都不因文风而变。

## 5. 改动清单

### T-1 新增技能 `skills/agx-goal-write/`

- 位置：新目录。
- 改之前：没有。
- 改之后：
  - `scripts/agx_flow.py`：从 `skills/agx-goal-fix/scripts/agx_flow.py` 原样复制。
  - `SKILL.md`：头部字段和同族一致，版本 `2.7.0`，`description` 用 C-4。正文依次是：读者三分表（C-1）和优先级；步骤（定读者 → 收集事实 → 起草 → 给人看的改一遍 → 对照原文 → 交付）；给 AI 看的写法；两者都看的写法；和流程的关系；常见错误。写明属于 AGX 目标技能族、引擎在 agx-goal-flow。
  - `references/human-writing.md`：动笔前想清楚的三件事；不能动的内容（C-2）；怎么改；通用毛病；中文里常见的；英文里常见的；什么时候不改；技术调研报告和竞品调研报告的排法；交付前核对。

### T-2 注册与路由：`agx_portable.py`、`agx_flow.py`

- 位置：`agx_portable.py` 的 `FAMILY`、`FORWARDERS`、`INTENTS`、`RULES`、`route`；`agx_flow.py` 的文件头、`cmd_context`、`_self_test_skill_files`。
- 改之前：六个成员、四个入口；意图没有 `write`；`if not initialized and skill and args.intent != "review":`。
- 改之后：
  - `FAMILY` 和 `FORWARDERS` 末尾各加 `"agx-goal-write"`；`INTENTS` 在 `"review"` 后加 `"write"`；`_distribution` 报错里的「六技能」改成「完整」。
  - `route` 在只读判断之后、受阻判断之前加 `if intent == "write": return "agx-goal-write", None, "<C-3 的整行>"`；`auto` 的提示加上 `write`。
  - `RULES` 的 intent 清单加 `write`，再加一行：`- 写要落盘或发给别人的文档时用 --intent write：先定给人看还是给 AI 看。Decide the reader first.`（`--intent write` 带反引号）。
  - `cmd_context` 改成 `args.intent not in ("review", "write")`。
  - 自检文案里的「六个技能」「四个入口脚本」改成按 `len(FAMILY)`、`len(FORWARDERS)` 输出。

### T-3 各阶段和同族技能指向新技能

- 位置与改之后（都是加行，不改已有规则）：
  - `agx-goal-flow/SKILL.md`：车道表加一行「写文档」；阶段一节末尾加一句「落盘的文档先定读者」。
  - `01-clarify.md` 的「简报怎么写」、`03-plan.md` 的主规划和子规划两节：各写明归哪一类读者。
  - `02-research.md`：「目录」之后写明 `proposal.md` 给人看，`meta.md`、`source_notes.md` 给 AI 看，`gap_analysis.md` 两者都看；S7 末尾要求按新技能改一遍，`Decision` 的字段和证据编号不动。
  - `07-ship.md`：合并请求正文、发布说明各加指引。
  - `agx-goal-review/SKILL.md` 第 4 步、`review.md` 的「报告」、`agx-goal-knowledge/SKILL.md` 的「写得好的总结」：各加一句。
  - 六个技能里「六个技能用的是同一套命令」改成「七个技能」。

### T-4 文档、评测、版本

- 位置：`README.md`、`README.en.md`、`faq.md`、`quickstart-en.md`、`maintenance.md`、`credits.md`、`CHANGELOG.md`、两份 `plugin.json`、全部 `SKILL.md` 头部、`evals/run_evals.py`、`evals/run_trigger_evals.py`、`tests/`。
- 改之前：六个技能、144 项检查、24 条样例、2.6.0。
- 改之后：
  - 技能数改成七个，另外五个改成另外六个；技能表加 `agx-goal-write`；特点加一条「文档先分读者」。
  - `run_evals.py`：`FAMILY`、`FORWARDED` 加成员，文案同步；`plugin-manifest` 加一项检查 `agx-goal-write` 的描述覆盖调研报告。检查总数以实际输出为准，同步到 README 和测试。
  - `run_trigger_evals.py`：加 `write-01`、`write-02`（中文）和 `write-03`（英文）三条正例，共 27 条。原有反例「这段话帮我改得通顺一点」保留。
  - FAQ 加一条「为什么要分给人看和给 AI 看」。`credits.md` 表格加一行，「三个项目」改「四个项目」。
  - CHANGELOG 顶部加 `## 2.7.0`。历史版本的条目不改。

## 6. FR / NFR / AC

- **FR-1**：WHEN 要写一份文档，THEN 先按 C-1 定读者；用户当场说的优先，判断不出来按给人看。
  - AC-1.1 [table,priority]：技能正文有三类读者和各自的产出，并写明优先级。
- **FR-2**：WHEN 文档给人看，THEN 写完按内置清单改一遍，C-2 的内容原样保留。
  - AC-2.1 [zh_en,reports,protected]：清单覆盖中文和英文的常见毛病，给出两种调研报告的排法，列全不能动的内容。
  - AC-2.2 [sample]：拿一份已有的方案书照清单改写，编号、数字、结论不变，用户读过认可。
- **FR-3**：WHEN 文档给 AI 看，THEN 不润色，字段、编号、路径写全。
  - AC-3.1 [no_polish]：技能正文写明不润色，并列出要保证的内容。
- **FR-4**：WHEN 不走流程直接要一份文档，THEN 也能进入新技能。
  - AC-4.1 [description,route,blocked]：描述含常见说法；`context --intent write` 返回新技能；工作项受阻时不转去续跑。
  - AC-4.2 [connect,upgrade]：接入项目后有新技能和规则；从六个技能的旧接入升级不报错。
- **FR-5**：WHEN 走流程产出文档，THEN 对应的细则指向新技能。
  - AC-5.1 [stages]：六份细则和三个同族技能都有指引。
- **FR-6**：WHEN 没有安装任何别的写作插件，THEN 规则照常可用，文风也不影响过门。
  - AC-6.1 [independent,no_gate]：技能正文不要求安装或调用别的插件；满是套话的简报仍能过澄清的门。
- **FR-7**：WHEN 安装 2.7.0，THEN 清单、版本、文档和评测一致。
  - AC-7.1 [metadata,docs,evals]：版本号、技能数、检查数、样例数处处相同。
- **NFR-1**：脚本只用 Python 3.8 标准库，不联网。由已有的 `test_engine_scripts_never_import_network_modules` 覆盖。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | table | REQ | T-1 | tests/test_doc_audience.py::test_audience_table_covers_outputs | 三行读者都在，每类产出出现在对应的行 |
| AC-1.1 | priority | REQ | T-1 | tests/test_doc_audience.py::test_reader_priority_is_explicit | 用户说的在前，判断不出来按给人看 |
| AC-2.1 | zh_en | REQ | T-1 | tests/test_doc_audience.py::test_human_rules_cover_chinese_and_english | 中文、英文各有一节，关键毛病都列出 |
| AC-2.1 | reports | REQ | T-1 | tests/test_doc_audience.py::test_human_rules_lay_out_research_reports | 技术和竞品调研报告都有排法 |
| AC-2.1 | protected | REQ | T-1 | tests/test_doc_audience.py::test_protected_content_is_listed | 数字、引文、编号、Verdict、把握程度都在保护清单 |
| AC-2.2 | sample | REQ | T-1 | manual:research/doc-audience/manual-check.md | 改写前后对照，编号、数字、结论不变，用户认可 |
| AC-3.1 | no_polish | REQ | T-1 | tests/test_doc_audience.py::test_agent_docs_are_not_polished | 写明不润色和要保证的内容 |
| AC-4.1 | description | REQ | T-1 | tests/test_doc_audience.py::test_description_triggers_on_document_requests | 常见说法在描述里，安装器能解析 |
| AC-4.1 | route | REQ | T-2 | tests/test_doc_audience.py::test_write_route_is_read_only | 返回新技能，不写文件，不提示 init |
| AC-4.1 | blocked | REQ | T-2 | tests/test_doc_audience.py::test_blocked_item_does_not_divert_writing | 受阻时仍返回新技能 |
| AC-4.2 | connect | REQ | T-2 | tests/test_doc_audience.py::test_connected_project_gets_write_skill | 技能副本和 AGENTS.md 规则都在 |
| AC-4.2 | upgrade | REQ | T-2 | tests/test_doc_audience.py::test_upgrade_from_six_skill_connection | 旧接入记录升级后多出新技能，检查通过 |
| AC-5.1 | stages | REQ | T-3 | tests/test_doc_audience.py::test_stage_docs_point_to_write_skill | 每份文件都提到新技能 |
| AC-6.1 | independent | REQ | T-1 | tests/test_doc_audience.py::test_rules_do_not_depend_on_other_plugins | 正文没有安装或调用别的插件的要求 |
| AC-6.1 | no_gate | REQ | T-2 | tests/test_doc_audience.py::test_style_never_blocks_a_gate | 满是套话的简报通过澄清的门 |
| AC-7.1 | metadata | REQ | T-4 | tests/test_doc_audience.py::test_release_metadata_2_7_0 | 七个技能、两份清单、CHANGELOG 都是 2.7.0 |
| AC-7.1 | docs | REQ | T-4 | tests/test_doc_audience.py::test_docs_count_seven_skills | README、FAQ、quickstart 不再写六个技能 |
| AC-7.1 | evals | REQ | T-4 | tests/test_release_2_6_0.py::test_run_evals_new_scenarios_and_json_out | 场景数和检查数等于 README 写的 |

## 7. 测试命令

```bash
python3 -m pytest tests/test_doc_audience.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
python3 evals/run_trigger_evals.py --dry-run
```

运行前要装 `pytest`，其余只用标准库。

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py && python3 evals/run_trigger_evals.py --dry-run`

## 8. 回滚方式

回退这份 plan 名下的提交。没有数据迁移。已经接入 2.7.0 的项目回退时，旧引擎会报「接入记录中有当前发行包缺少的文件」，需要手工删掉 `.agents/skills/agx-goal-write/` 和 `.rdflow/portable.json` 里对应的记录。

## 9. 越界边界（no-scope-creep）

```text
skills/**
tests/**
evals/run_evals.py
evals/run_trigger_evals.py
README.md
README.en.md
CHANGELOG.md
.cursor-plugin/plugin.json
.claude-plugin/plugin.json
```

- 不得碰的文件或函数：`cmd_advance`、`_brief_problems`、`_research_problems`、`lint_plan`、`check_message`、`scan_changes.py`、`docs/roadmap-next.md`、`evals/RESULTS.md`。
- 清单以外的改动一律先问用户。用户同意了，过门时加 `--allow-out-of-scope "原因"`，原因会记进台账。
