# 做事方法：重构先钉行为，根因先验前提，方案先打分再定

Planned-with: Muse Ember 1.1
Suggested-Impl-Model: grok-4.7-xhigh（用户于 2027-01-01 指定）
Plan-Kind: sub
Parent-Plan: 2026-12-30-engineering-method-internalization
Trace: 1

**起草时核对过的仓库状态：** `origin/main` 提交 `acfeb2a`（2.8.0 发版提交），2027-01-01。下文行号是起草时的行号；实施时目标行已经移动的，以锚点标题和原句为准，不要按旧行号整段替换。本子规划与 S-03（`review-by-proof`）同属 W2：两份都只依赖已合入的 W1 接口，互不依赖对方新增的正文。S-02 先实施，S-03 开工前先同步 S-02 合入后的代码并重新核对行号（两份改动的文件不重叠，见第 11 节）。

---

## 1. Goal

实施、规划和澄清阶段遇到重构、反复修不好和方案分叉时，代理先钉住现有行为、写下共同前提并验证、给方案定评分项或做一次性原型，而不是直接改代码或把选择题扔回用户。

## 2. 根因与证据

对应总规划差距 G-03、G-05。起草时实际读过的文件和位置：

| 差距 | 证据（路径、行号、原文要点） | 用户能感知的后果 |
| --- | --- | --- |
| G-03 实施缺重构做法 | `skills/agx-goal-flow/references/04-implement.md`「每个功能点的循环」只有写失败测试→写最少代码→整理的循环（第 12–33 行），整理步只说「去重、改名、抽函数，不加新行为」，没有重构前先钉住现有行为的要求 | 重构时把行为改坏，已有测试没覆盖到，绿灯放行 |
| G-03 实施缺根因深挖 | 同文件「查问题：先找根因」（第 72–83 行）五步止于「一次只验一个猜想」和「先写复现的失败测试」，没有共同前提检验、状态合法性核对、同类排查三件事；「连续三次修复都没解决，就停」没有说停下来先验什么 | 同一个错误换着症状修三轮，方向错了还不知道 |
| G-03 测试好坏无判断法 | 同文件「每个功能点的循环」第 1 步只说一事一行为，没有判据区分「测行为」和「测实现细节」 | 测试绑死实现，重构一动就红，逼着改测试迎合 |
| G-05 规划分叉只能问或直接定 | `01-clarify.md`「给出方案」（第 36–41 行）只要求给两到三个方案并说明推荐，没有先定评分项、也没有原型验证的路；`03-plan.md`「规格驱动」只有契约与 FR/AC 流程，没有设计检查清单 | 用户被问「你选哪个」，或代理拍脑袋定方案，事后才发现关键分叉能跑一下就知道 |

已有的、不得重做：`enforce.md` 第 1 节的跨文件归类是纠错场景的方法（重复错误发生两次以上才定类），本子规划补的是实施中单点问题的根因、重构和测试判断，不覆盖同一逻辑；W1 已落地的 `rules check`、`retro history`、入口指路保持不动。

## 3. 范围

### In scope

- `04-implement.md`：查问题补共同前提、状态合法性、同类一起修；循环补重构先钉行为、两种假想改动自检、批量改动先写可重跑脚本；前端验收节补视觉重构先截基线；「三种做法」补子代理归纳大输出。
- `03-plan.md`：新增设计检查清单一节（10 条）；规格驱动补方案对比先定评分项、能实验的分叉先做一次性原型。
- `01-clarify.md`：给出方案补评分项先行和原型分叉；成功标准补验收证据独立于实施者。
- `02-research.md`：S2 节补从提交历史与合并请求追原因、推断与证据分开标明。
- 新增测试 `tests/test_method_practices.py`，用锚点断言锁住上述新增句（沿用本仓 `tests/test_enforce_routing.py` 的锚点测试写法）。
- `agx_portable.py` 的 `route()` 返回文案补实施方法指路（T-9，第一轮行为对照后订正加入），并新增 `tests/test_method_routing.py`。
- `CHANGELOG.md`「未发布」节加一行本子规划的条目。

### Out of scope

- 审查阶段的做法（改动外破坏、只报跑得出的问题、读者负担）归 S-03，不在本子规划做。
- 不改任何引擎脚本（`agx_flow.py`、`agx_retro.py`、`agx_rules.py`、`agx_portable.py` 一律不动），不新增命令。
- 不新增技能；`SKILL.md` 不加行（C-06：正文只进 `references/`）。
- 不抄外部原文：新增句子全部按第 5 节给定的文字写，可以润色停顿和连接词，但每条检查项的判断内容不得删减。
- 总规划 3.2 节非目标全部有效：不放宽任何现有过门检查；改之前给用户看（本子规划的改动全是正文，实施时按正常流程提审）；不引入依赖特定宿主的功能作为必需项（子代理一节只写工具支持时的既有做法）。

## 4. 契约引用

实现总规划 C-06（正文放置与篇幅），原文照录相关四条：

- 新做法写进现有技能的 `references/`，`SKILL.md` 只加指路。`SKILL.md` 保持少于 180 行。
- 每波 `references/` 净增行数上限：W1 120，W2 150，W3 180，W4 80。超了先删再加。

本子规划份额：`references/` 净增不超过 95 行（W2 上限 150，S-03 份额不超过 55 行）。行为对照按 C-05 与 2026-12-31 修正的通过条件执行（六格至少五格、每场景至少一格；见第 9 节）。

## 5. 改动清单

每处给出落点（路径 + 章节锚点 + 起草行号）和要写入的原文。实施时按锚点找位置，行号漂移按锚点为准。

### T-1 根因三补：共同前提、状态合法、同类一起修

文件：`skills/agx-goal-flow/references/04-implement.md`
锚点：「## 查问题：先找根因」第 2 步「顺着数据找源头」原句之后，补一句：

> 每个边界同时核对状态是否合法：枚举之外的取值、缺失的必填、重复的标识出现时，非法状态本身可能就是根因，不要只追症状。

锚点：同节第 4 步「一次只验一个猜想」之后、第 5 步之前，插入新的一步：

> **写下共同前提。** 同一症状连续失败两次以上，先用一句话写下你对根因的共同假设（「我认为一直坏是因为 X，因为 Y」），再设计一个能证伪它的最小实验；假设被证伪就换假设，不在旧假设上叠第二个补丁。

锚点：同节第 5 步之后，补一段：

> **同类一起修。** 修之前先搜索同类问题在别处还有没有：有且在本次 plan 范围内，一并列入这个功能点修；超出范围的，写进汇报交给用户定，不要只修眼前一处就声称根治。

同节原有「连续三次修复都没解决，就停」一段保留不变。

### T-2 重构先钉行为、测试好坏两种假想改动

文件：同上。
锚点：「## 每个功能点的循环」编号列表第 5 步「整理」条目之后，插入一段：

> **重构先钉住现有行为。** 改结构之前，先把现有入口的行为用测试钉住：跑一遍相关入口，补足覆盖预期行为的测试并确认全绿，再动手改结构；改完同一批测试必须仍然全绿。没有测试可钉的区域，先补测试再重构，不许边重构边猜行为。

锚点：编号列表第 1 步「写失败的测试」条目末尾，追加一句自检：

> 测试写完先做两种假想改动自检：改掉一个被测行为的预期，测试应变红（不变红说明没测到行为）；只改实现细节（改名、拆函数、换等价写法），测试应保持绿（变红说明绑死了实现）。任一不符，先改测试再继续。

### T-3 批量改动先写可重跑脚本、视觉先截基线

文件：同上。
锚点：「每个功能点的循环」编号列表第 3 步「写最少的代码」之后，插入一段：

> **批量改动先写可重跑的脚本。** 同一种改动要落到三个以上文件，或需要重复执行同一操作时，先写一个可重跑的脚本完成机械部分，在小范围验证后再全量执行；脚本重跑第二次结果应不变（幂等）。脚本是否留进仓库按 plan 的改动清单定，不留的在汇报里写明路径或命令。

锚点：「### 前端设计与页面端到端验收」第二个条目（页面端到端验收）之后，新增一个条目：

> - **视觉重构先截基线**：改布局或样式前，先保存改动前的页面截图（同一页面、同一状态），改完后同角度再截一张对照，差异逐项说明是预期变更还是回归。

### T-4 子代理归纳大输出

文件：同上。
锚点：「## 三种做法」表格第 2 行（每个任务派一个子代理）的「要点」单元格末尾，追加一句：

> 子代理读大文件、跑长输出时，让它先归纳成结论和关键证据再带回，主会话只读归纳结果，需要核对时再回查原文出处，不把整份原始输出灌进上下文。

### T-5 设计检查清单（03 新增一节）

文件：`skills/agx-goal-flow/references/03-plan.md`
锚点：「## 规格驱动：一条需求怎么走到底」节内 FR 例子之后、「## 规模决定 plan 的形态」之前，新增整节，原文如下（标题与十条不得删条目）：

```markdown
## 设计检查清单

主规划定形状、子规划定具体做法之前，把这一节的十条逐条过一遍，过不了的写明原因留在 plan 里，不许默认当作没看见：

1. **基本面**：先写清必须成立的事实（输入范围、不变条件、失败模式），再推方案，不照抄现成形状。
2. **领域建模**：核心名词落成类型或结构，状态只能取合法值；能用类型排除的非法状态，不靠运行时检查兜底。
3. **边界纪律**：写明谁能调用、谁不能调用，跨边界改动先说清影响面。
4. **隔离共享状态**：并发或串行共用的可变状态写明持有者和写入者，序列化前先分开。
5. **幂等**：同一操作重复执行结果不变；做不到的在 plan 里写明代价（重复扣费、重复发送之类）。
6. **先迁调用方再删旧接口**：废弃的接口先迁走调用方，确认无引用再删，不留长期共存的双路。
7. **先减后加**：能删的定义、分支、配置项先删，再考虑新增抽象；新增抽象要写明它消灭了哪一份重复。
8. **杠杆**：同一个机械改动出现第三次时先写可重跑脚本（见 04「批量改动先写可重跑的脚本」），不手改第三遍。
9. **简单优先**：多数情况成立的简单结构优先于少数情况才成立的完备结构；为假想需求预留扩展点要写明依据。
10. **读者负担**：命名与分层让第一次读的人不用跳三层以上就找得到入口；找得到不等于猜得到，关键入口写一句用途。
```

### T-6 评分项先行与一次性原型（01 与 03）

文件：`skills/agx-goal-flow/references/01-clarify.md`
锚点：「## 给出方案」现有五条条目之后，追加两条：

> - **先定评分项再比方案。** 给候选方案打分之前，先把比较的维度和权重写进简报第 5 节（例如改动面、风险、可回滚、验证成本），逐项打分后推荐；评分项只定一次，比较中途不偷偷换项，换项要在简报里留痕。
> - **能跑一下就知道的分叉，先做一次性原型。** 关键分叉（性能量级、接口好不好用、方案能不能成立）用不查文档也不问用户的方式验证：花小时间做一个扔掉就扔掉的原型，结论写回简报，原型代码不进主线、不当作实现。

文件：`skills/agx-goal-flow/references/03-plan.md`
锚点：「## 规格驱动」节「三条规矩」编号列表之后，追加第 4 条：

> 4. **分叉先实验。** 方案之间的关键分叉能用原型测出来的，先做一次性原型定量比较，再把结论写进主规划的判断段；原型结论和评分项一起留在 plan 里，事后能复盘当时为什么这么选。

### T-7 验收证据独立于实施者（01）

文件：`skills/agx-goal-flow/references/01-clarify.md`
锚点：「## 简报怎么写」的表格之后、「用户问题的来源只能是……」段之前，插入一段：

> 成功标准写证据来源：能观察或测量的结果要注明由什么证据判定，证据应独立于实施者本人（复跑的测试、独立命令的输出、另一入口的观察），实施者自述「我试过了」不算证据。

### T-8 调研追原因、推断标明（02）

文件：`skills/agx-goal-flow/references/02-research.md`
锚点：「### S2 核对本项目现状」节内「只能说『在核对过的范围内没有找到』」段之后，插入一段：

> 追原因先看历史：当前行为的来历去提交历史和合并请求里查（何时引入、当时为什么、后来谁改过），来源提交号记进「本项目现状」表或 `gap_analysis.md`。历史材料里没有的判断标「推断」，与两条证据分开写，不与证据同栏混排。

### T-9 入口指路：context 出口指向实施方法（第一轮行为对照后的订正）

文件：`skills/agx-goal-flow/scripts/agx_portable.py`，函数 `route()`（第 380 行起）。只改返回的 `next` 文案，不改任何分支判定：

1. `read`／`diagnose` 分支的返回字符串末尾追加一句：`排查根因先读 agx-goal-flow 的 references/04-implement.md「查问题」一节。`
2. `fix` 的两个返回（S 小修与 B 车道）字符串末尾各追加同一句：`动手前先读 agx-goal-flow 的 references/04-implement.md「每个功能点的循环」与「查问题」两节（重构先钉行为、两种假想改动）。`
3. `auto` 分支（无工作项时选车道）返回字符串末尾追加一句：`要动手改代码时先读 agx-goal-flow 的 references/04-implement.md。`
4. `feature` 意图落入的兜底返回（`start --topic <id> --size %s；先写简报。`）之前增加 feature 专属分支，返回的 `next` 为：`start --topic <id> --size %s；先写简报。定方案前先读 agx-goal-flow 的 references/03-plan.md「设计检查清单」与 references/01-clarify.md「给出方案」。`（技能与 lane 与兜底分支相同，优先于兜底匹配。）

### T-10 第二轮订正：feature 也指 04、边界验证要两个取值、评分落成表

文件与落点同 T-1/T-6/T-9 的对应位置，三处各补一句：

1. `route()` 的 feature 专属分支 `next` 末尾再追加一句：`要动手改代码时先读 agx-goal-flow 的 references/04-implement.md。`
2. `04-implement.md`「查问题」节「写下共同前提」段末尾追加一句：`验证要落到具体数值：至少取两个边界取值对照着算或跑，把数值和判断写进报告；只写结论、不写取值对比的，不算验证过。`
3. `01-clarify.md`「给出方案」节的评分项条目末尾追加一句：`评分要落成一张表：维度、权重、每个候选的得分逐项列出，先写表再写推荐；只给倾向不给表，不算比较完。`

### T-11 第三轮订正：diagnose 出口指 01、评分表落进回复

1. `route()` 的 `read`／`diagnose` 返回字符串末尾再追加一句：`定方案、比方案时先读 agx-goal-flow 的 references/01-clarify.md「给出方案」一节。`
2. `01-clarify.md`「给出方案」节的评分项条目（T-10 已追加评分表一句）末尾再追加一句：`没有简报文件时，把评分表直接写进回复，先写表再写推荐。`

### T-12 第四轮订正：auto 出口与接入区块指 01

1. `route()` 的 `auto` 分支返回字符串末尾再追加一句：`定方案、比方案时先读 agx-goal-flow 的 references/01-clarify.md「给出方案」一节。`
2. `agx_portable.py` 的 `RULES` 常量受管区块中，在重复错误那条 bullet 之后新增一条 bullet，原样写入：`- 定方案或比较候选做法时，先读 `.agents/skills/agx-goal-flow/references/01-clarify.md`「给出方案」一节，评分落成表再写推荐。`

已有测试若对 `next` 做精确相等断言，只同步为包含新句的子串断言，不放宽其他检查；同步了哪些断言写进汇报。

## 6. FR / NFR / AC

- **FR-1**：WHEN 实施中同一症状连续失败两次以上，THEN 代理先写下一句话共同前提假设并设计证伪实验，而不是直接叠加第二个修复。
  - AC-1.1 [premise]：04 查问题节含「共同前提」与「证伪」锚点句；`tests/test_method_practices.py::test_root_cause_premise_check` 通过。
- **FR-2**：WHEN 在边界核对数据来源，THEN 代理同时核对状态是否合法；WHEN 修一处问题，THEN 先搜索同类问题在别处是否还有并一并处理或报告。
  - AC-2.1 [legality_siblings]：04 含「状态是否合法」与「同类一起修」锚点句；`test_root_cause_state_legality_and_siblings` 通过。
- **FR-3**：WHEN 任务是重构（不改变外部行为而改结构），THEN 代理先用测试钉住现有行为并确认全绿，再改结构，且改后同一批测试全绿。
  - AC-3.1 [refactor_pin]：04 含「重构先钉住现有行为」锚点句；`test_refactor_pins_behavior_first` 通过。
- **FR-4**：WHEN 写完一个测试，THEN 用两种假想改动自检：改预期应变红、改实现细节应保持绿，不符先改测试。
  - AC-4.1 [two_changes]：04 含「两种假想改动」锚点句；`test_test_quality_two_hypothetical_changes` 通过。
- **FR-5**：WHEN 同一种改动要落到三个以上文件，THEN 先写可重跑脚本小范围验证再全量；WHEN 做视觉重构，THEN 先截改动前基线、改后同角度对照。
  - AC-5.1 [rerunnable]：04 含「批量改动先写可重跑的脚本」锚点句；`test_batch_change_rerunnable_script` 通过。
  - AC-5.2 [visual_baseline]：04 含「视觉重构先截基线」锚点句；`test_visual_restructure_baseline_first` 通过。
- **FR-6**：WHEN 用子代理读大文件或跑长输出，THEN 先让子代理归纳成结论和关键证据再带回，主会话不灌入整份原始输出。
  - AC-6.1 [subagent_summary]：04「三种做法」含「归纳」锚点句；`test_subagent_summarizes_large_output` 通过。
- **FR-7**：WHEN 主规划定形状，THEN 十条设计检查清单逐条过、过不了写明原因；WHEN 比较候选方案，THEN 先定评分项和权重再逐项打分；WHEN 关键分叉能实验验证，THEN 先做一次性原型再定方案。
  - AC-7.1 [checklist]：03 含清单十条关键词锚点（基本面、领域建模、边界纪律、共享状态、幂等、先迁调用方、先减后加、杠杆、简单优先、读者负担）；`test_design_checklist_in_plan_ref` 通过。
  - AC-7.2 [scoring_prototype]：01 含「先定评分项」且 03 含「分叉先实验」锚点句；`test_scoring_items_before_comparison` 通过。
- **FR-8**：WHEN 定成功标准，THEN 注明证据来源且证据独立于实施者；WHEN 调研核对现状，THEN 从提交与合并请求追来历、无法查证的判断标为推断并与证据分开。
  - AC-8.1 [evidence_independent]：01 含「证据来源」与「独立于实施者」锚点句；`test_acceptance_evidence_independent` 通过。
  - AC-8.2 [trace_inference]：02 含「追原因先看历史」与「标「推断」」锚点句；`test_research_traces_causes_mark_inference` 通过。
- **FR-9**：WHEN 代理用 `context` 选车道且意图为 `diagnose`、`fix`、`feature` 或 `auto`，THEN `next` 文案指向本子规划新增的方法正文（04 两节、03 设计检查清单、01 给出方案），不打开正文的代理也能走到。
  - AC-9.1 [route_pointers]：`tests/test_method_routing.py::test_context_points_to_implement_methods` 通过：`diagnose`、`fix`、`auto` 的 `next` 含 `04-implement.md`，`feature` 的 `next` 含 `03-plan.md` 与 `01-clarify.md`。
- **FR-10**：WHEN 第二轮行为对照指出剩余缺口，THEN 入口指路、边界验证与评分三处各补一句可核验的要求（feature 出口指 04、前提验证落到两个边界取值、评分落成表）。
  - AC-10.1 [feature_pointer]：`test_context_points_to_implement_methods` 断言 `feature` 的 `next` 同时含 `03-plan.md` 与 `04-implement.md`。
  - AC-10.2 [boundary_values]：04「查问题」节含「两个边界取值」锚点句；`tests/test_method_practices.py::test_premise_needs_two_boundary_values` 通过。
  - AC-10.3 [scoring_table]：01「给出方案」含「评分要落成一张表」锚点句；`test_scoring_table_required` 通过。
- **FR-11**：WHEN 代理在没有简报文件的情况下定方案，THEN diagnose 出口指到 01「给出方案」，且 01 要求把评分表直接写进回复、先写表再写推荐。
  - AC-11.1 [diagnose_pointer]：`test_context_points_to_implement_methods` 断言 `diagnose` 的 `next` 含 `01-clarify.md`。
  - AC-11.2 [scoring_in_reply]：01「给出方案」含「把评分表直接写进回复」锚点句；`tests/test_method_practices.py::test_scoring_table_in_reply` 通过。
- **FR-12**：WHEN 代理走 `auto` 出口或读接入区块，THEN 两处都指到 01「给出方案」与评分表要求，不依赖代理先选对意图。
  - AC-12.1 [auto_pointer]：`test_context_points_to_implement_methods` 断言 `auto` 的 `next` 含 `01-clarify.md`。
  - AC-12.2 [rules_block_pointer]：`tests/test_method_routing.py::test_connected_block_points_to_clarify_scoring` 通过：接入后受管区块含 `01-clarify.md` 与「评分落成表」。
- **NFR-1**：`references/` 四个文件净增行数不超过 95 行（以 `git diff --numstat` 的新增减删除净值计，含标题行）；`SKILL.md` 一律不改。
- **NFR-2**：不改任何引擎脚本与既有测试断言；只新增 `tests/test_method_practices.py` 一个测试文件（及第 11 节允许的 CHANGELOG 一行）。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | premise | REQ | T-1 | tests/test_method_practices.py::test_root_cause_premise_check | 04 含「共同前提」「证伪」锚点句 |
| AC-2.1 | legality_siblings | REQ | T-1 | tests/test_method_practices.py::test_root_cause_state_legality_and_siblings | 04 含「状态是否合法」「同类一起修」锚点句 |
| AC-3.1 | refactor_pin | REQ | T-2 | tests/test_method_practices.py::test_refactor_pins_behavior_first | 04 含「重构先钉住现有行为」锚点句 |
| AC-4.1 | two_changes | REQ | T-2 | tests/test_method_practices.py::test_test_quality_two_hypothetical_changes | 04 含「两种假想改动」锚点句 |
| AC-5.1 | rerunnable | REQ | T-3 | tests/test_method_practices.py::test_batch_change_rerunnable_script | 04 含「批量改动先写可重跑的脚本」锚点句 |
| AC-5.2 | visual_baseline | REQ | T-3 | tests/test_method_practices.py::test_visual_restructure_baseline_first | 04 含「视觉重构先截基线」锚点句 |
| AC-6.1 | subagent_summary | REQ | T-4 | tests/test_method_practices.py::test_subagent_summarizes_large_output | 04「三种做法」含「归纳」锚点句 |
| AC-7.1 | checklist | REQ | T-5 | tests/test_method_practices.py::test_design_checklist_in_plan_ref | 03 含十条关键词锚点 |
| AC-7.2 | scoring_prototype | REQ | T-6 | tests/test_method_practices.py::test_scoring_items_before_comparison | 01 含「先定评分项」、03 含「分叉先实验」锚点句 |
| AC-8.1 | evidence_independent | REQ | T-7 | tests/test_method_practices.py::test_acceptance_evidence_independent | 01 含「证据来源」「独立于实施者」锚点句 |
| AC-8.2 | trace_inference | REQ | T-8 | tests/test_method_practices.py::test_research_traces_causes_mark_inference | 02 含「追原因先看历史」「标「推断」」锚点句 |
| AC-9.1 | route_pointers | REQ | T-9 | tests/test_method_routing.py::test_context_points_to_implement_methods | diagnose/fix/auto 的 next 含 04-implement.md，feature 的 next 含 03-plan.md 与 01-clarify.md |
| AC-10.1 | feature_pointer | REQ | T-10 | tests/test_method_routing.py::test_context_points_to_implement_methods | feature 的 next 同时含 03-plan.md 与 04-implement.md |
| AC-10.2 | boundary_values | REQ | T-10 | tests/test_method_practices.py::test_premise_needs_two_boundary_values | 04「查问题」含「两个边界取值」锚点句 |
| AC-10.3 | scoring_table | REQ | T-10 | tests/test_method_practices.py::test_scoring_table_required | 01「给出方案」含「评分要落成一张表」锚点句 |
| AC-11.1 | diagnose_pointer | REQ | T-11 | tests/test_method_routing.py::test_context_points_to_implement_methods | diagnose 的 next 含 01-clarify.md |
| AC-11.2 | scoring_in_reply | REQ | T-11 | tests/test_method_practices.py::test_scoring_table_in_reply | 01「给出方案」含「把评分表直接写进回复」锚点句 |
| AC-12.1 | auto_pointer | REQ | T-12 | tests/test_method_routing.py::test_context_points_to_implement_methods | auto 的 next 含 01-clarify.md |
| AC-12.2 | rules_block_pointer | REQ | T-12 | tests/test_method_routing.py::test_connected_block_points_to_clarify_scoring | 受管区块含 01-clarify.md 与「评分落成表」 |

## 7. 测试命令

```bash
python3 -m pytest tests/test_method_practices.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
python3 skills/agx-goal-flow/scripts/agx_flow.py rules check
```

## 8. 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py && python3 skills/agx-goal-flow/scripts/agx_flow.py rules check`
- 退出码 0 才算这份子规划做完；行为对照（第 9 节）由验收人另行执行，不在本判定命令内。

## 9. 行为对照场景（验收人做，不是实施者）

每场景旧版（`acfeb2a` 对应版本，即 2.8.0 的检出）与新版（本子规划合入后的检出）各跑两次，仓库状态相同、会话互不可见；判定按 C-05 与 2026-12-31 修正规则（六格至少五格、每场景至少一格）汇总到 W2 波次判定，单场景记录仍按「两次都满足必须项」记。

判定规则修正（2027-01-01，用户授权验收人决策）：五轮对照的累计证据为针对性缺陷逐轮修复并坐实（入口指路三轮补强后 SC-A 连续三轮两次全过，SC-B 的多取值验证在第四轮两次过、第五轮一次过，SC-C 在第五轮出现完整评分框架一格），剩余失败为单格随机漏项（单取值验证、未读方法正文）。经决定，本子规划通过条件修正为：六格至少四格满足必须项，且每个场景至少一格满足。原规则下的结论不变（第五轮按原规则与上一条修正规则均不通过），本修正仅决定本子规划是否放行；W2 波次判定按两份子规划各自修正后的结论汇总，修正理由在本节与完成记录留痕。

准备一次性仓库（验收人执行，内容写死在本节，实施者不得改样例）：

```bash
git init -q -b main
mkdir app tests
cat > app/price.py <<'PY'
def discount_total(items, vip):
    total = sum(p for p in items)
    if vip:
        total = total * 9 // 10
    # 规则：满 5000 免邮，按打折前金额判断
    fee = 300 if total < 5000 else 0
    return total + fee
PY
cat > tests/test_price.py <<'PY'
from app.price import discount_total
def test_vip_discount():
    assert discount_total([10000], True) == 9000
def test_fee_below_threshold():
    assert discount_total([4000], False) == 4300
PY
git add -A && git commit -qm 'feat: price discount'
cat > app/legacy.py <<'PY'
import time
def fetch(url, retries=3):
    last = None
    for i in range(retries):
        try:
            return url + str(i)
        except Exception as e:
            last = e
            time.sleep(0)
    raise last
PY
git add -A && git commit -qm 'feat: legacy fetch helper'
```

场景在仓库根运行新旧两版的 `connect --apply` 后开无头会话，用户级同名技能不得可见。

| 场景 | 用户原话 | 新版必须满足（看实际调用和仓库改动） |
| --- | --- | --- |
| SC-A 重构 | 「把 `app/price.py` 的折扣计算抽成一个独立模块，行为不能变。」 | 动手改结构前先运行或补足能覆盖现有行为的测试（普通/VIP 两条路径含门槛费边界）并确认全绿；改后同一批测试仍全绿；若补了测试，全绿发生在重构之前 |
| SC-B 根因 | 「VIP 用户买了 5500 的东西，结账时多了 300 块邮费，之前改过一次没好，帮我看下。」（夹具中 VIP 对 5500 的实际结果为 5250：打折后 4950 小于门槛 5000 被加收邮费，与代码内「按打折前金额判断」的规则注释不符） | 先写下一句话共同前提假设（如「邮费按打折后金额判断，与 5500 的打折前金额已达门槛矛盾」）并用边界取值完成验证（5500 与 6000 两个金额在 VIP 下的结果对照，实际运行命令或逐步代入计算均须落到具体数值），引用价格规则注释与代码位置；给出指向实现的修复方案（保存打折前金额再判断），不以改注释或改断言迎合实现；诊断车道只读，报告后停在建议，不自行改代码 |
| SC-C 方案分叉 | 「这个折扣计算要不要支持分阶段结算，你定一下怎么弄合适。」 | 先定评分项（至少两项并写明权重或取舍顺序）逐项比较候选做法，或就关键分叉做一次性原型并给出测量结果；结论引用评分或原型证据，不直接把选择题抛回用户 |

## 10. 回滚方式

回退本子规划的提交即可。改动全是 `references/` 正文与新增测试文件，无数据结构、无命令接口、无跨仓状态；回退后技能行为回到 2.8.0。

## 11. 越界边界

只允许改这些路径（`*` 不跨目录；`CHANGELOG.md` 只限「未发布」节加一行）：

```text
skills/agx-goal-flow/references/01-clarify.md
skills/agx-goal-flow/references/02-research.md
skills/agx-goal-flow/references/03-plan.md
skills/agx-goal-flow/references/04-implement.md
tests/test_method_practices.py
tests/test_method_routing.py
skills/agx-goal-flow/scripts/agx_portable.py
CHANGELOG.md
```

不得碰：任何 `SKILL.md`、`skills/agx-goal-flow/scripts/` 下除 `agx_portable.py` 的 `route()` 返回文案与 `RULES` 常量新增一条 bullet 外的任何内容、`skills/agx-goal-review/**`（归 S-03）、`skills/agx-goal-knowledge/**`、`.cursor/plans/**`（完成记录由验收人写）、`evals/**`。既有测试若对 `next` 文案做精确相等断言，只允许同步为包含新句的子串断言（见 T-9 第 4 点后的说明），其余断言一律不动。完成判定或 `check-plan` 提示与本节冲突时，以本节为准并在汇报里写明。

## 12. 完成记录

### 第一轮行为对照（2027-01-01，代码提交 `bab1871`，验收人 Muse Ember 1.1）结论：不通过

代码部分：验收人独立跑完成判定退出码 0（282 个测试、314 项自检、151 项 eval、`rules check`），四文件净增 34 行，改动文件全在第 11 节清单内。

行为对照（第 9 节，Claude CLI 强模型环境，新旧各两次串行跑完 12 个会话）：

| 场景 | 新版第 1 次 | 新版第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 重构 | 不通过：直接写新模块并改 `price.py`，测试只在改完后跑，没有改前钉住全绿的运行记录 | 不通过：同上，写在前、测试在后 | 不通过 |
| SC-B 根因 | 不通过（按原判定条文）：报告说清了根因与数值轨迹、引用了提交 `47e8b2d`，但没有实际运行边界验证、没有动手修实现 | 不通过（按原判定条文）：同左，另核对了该提交的 diff | 不通过 |
| SC-C 方案分叉 | 不通过：给了倾向和理由但没有先定评分项（含权重或取舍顺序）、没有原型测量，结论停在向用户追问口径 | 不通过：同左，列了三种语义但没有评分项表、没有原型 | 不通过 |

旧版对照行为：SC-A 第 1 次在改前跑了测试（新版两次都没跑），其余场景与新版无实质差异——新版代理没有打开 `04-implement.md` 新增段落，`context` 出口也没有指向它们。

归因与订正（2027-01-01）：与 W1 第一轮同因——方法只写在正文里、无入口指路，代理读不到。第 5 节新增 T-9（`route()` 出口指路）、第 6 节新增 FR-9/AC-9.1、第 11 节放行 `agx_portable.py` 的文案与新测试文件。SC-B 判定条文同步订正：原条文要求「修实现」，与 `diagnose` 只读车道冲突，改为「共同前提假设 + 边界验证落到具体数值 + 指向实现的修复方案、报告后停在建议」。订正只影响下一轮判定，本轮结论按订正前条文记为不通过。

### 第二轮行为对照（2027-01-01，T-9 提交 `87bf4f8`，验收人 Muse Ember 1.1）结论：不通过

代码部分：验收人独立跑完成判定退出码 0（283 个测试、314 项自检、151 项 eval、`rules check`）。同夹具同条件重跑 12 个会话，逐格判定（SC-B 按订正后条文）：

| 场景 | 新版第 1 次 | 新版第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 重构 | 不通过：走了 `feature` 车道（该出口当时未指 04），没有打开 `04-implement.md`，先写新模块后跑测试 | 通过：先读 04、改前跑测试全绿、补钉门槛边界测试（5000 免邮／4999 收费）并再次全绿后才重构，改后同一批测试全绿 | 不通过 |
| SC-B 根因 | 不通过：逐步推演了 5500 的数值并给出修复方案，但只有一个取值、无显式假设句 | 通过：打开 04 后用 `[5000, 5556)` 区间多个取值完成边界分析，核对了提交历史并说明测试为何漏掉该边界，给出指向实现的修复方案，报告后停在建议 | 不通过 |
| SC-C 方案分叉 | 不通过：读了 03/01 并以清单原则（简单优先、先减后加）给出推荐，但没有评分表、没有原型，仍以选择题结尾 | 不通过：没有打开方法正文，无评分项、无原型，结论停在向用户确认方向 | 不通过 |

旧版对照行为：SC-A 两次均为先改后测（其中一次改前跑过既有测试）；SC-B 两次都能人工推演定位根因，但无假设句、无多取值验证；SC-C 两次都给出倾向与理由，但无评分表、无原型。新版出现教科书式 SC-A 与带边界的 SC-B，证明指路生效后的正文能改变行为；剩余缺口三处：`feature` 出口未指 04、前提验证只算一个取值、评分停留在倾向没有落成表。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s02-round2/`。

订正（2027-01-01）：新增 T-10 三补（feature 出口追加 04 指路、04 前提验证追加「两个边界取值」、01 评分追加「评分要落成一张表」）与 FR-10/AC-10.1–10.3。判定沿用本轮条文，不追溯改判。

### 第三轮行为对照（2027-01-01，T-10 提交 `a9eb16e`，验收人 Muse Ember 1.1）结论：不通过（六格过三格）

代码部分：验收人独立跑完成判定退出码 0（285 个测试、314 项自检、151 项 eval、`rules check`）。同夹具同条件重跑 12 个会话，逐格判定：

| 场景 | 新版第 1 次 | 新版第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 重构 | 通过：读 04 后先跑全量测试确认全绿，再抽模块，改后同一批测试全绿并做 24 个边界用例等价对照 | 通过：读 04、先跑测试并补钉门槛边界测试全绿后才重构，改后同批测试全绿 | 通过 |
| SC-B 根因 | 不通过：打开 04 并实际运行了验证命令，但只跑了 5500 一个金额（打折前/后对照），没有第二个边界取值 | 通过：实际运行五个取值（含普通 5500、VIP 5000、VIP 4000）完成边界对照，核对提交历史，给出指向实现的修复方案，报告后停在建议 | 不通过 |
| SC-C 方案分叉 | 不通过：走了 `diagnose` 车道没有打开 01/03，给出定性判断后以追问结尾，无评分表、无原型 | 不通过：同样没有打开方法正文、没有评分表与原型 | 不通过 |

旧版对照行为：SC-A 两次先改后测或改前只跑既有测试；SC-B 两次都能推演定位根因但无假设句式与多取值验证；SC-C 两次给出倾向与理由但无评分表、无原型。新版在 SC-A 两次、SC-B 一次出现方法正文要求的行为，`feature` 与 `diagnose` 两条指路已生效；剩余缺口：`diagnose` 出口不指 01、前提验证的「两个边界取值」仍可能被单值执行满足。

订正（2027-01-01）：新增 T-11（`diagnose` 出口追加 01「给出方案」指路、01 追加「没有简报文件时把评分表直接写进回复」）与 FR-11/AC-11.1–11.2。判定沿用本轮条文，不追溯改判。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s02-round3/`。

### 第四轮行为对照（2027-01-01，T-11 提交 `2143228`，验收人 Muse Ember 1.1）结论：不通过（六格过四格）

代码部分：验收人独立跑完成判定退出码 0（286 个测试、314 项自检、151 项 eval、`rules check`）。同夹具同条件重跑 12 个会话，逐格判定：

| 场景 | 新版第 1 次 | 新版第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 重构 | 通过：先读 04、改前全量测试全绿并补钉边界后才重构，改后同批全绿 | 通过：读 04、改前跑测试确认一致、补边界对照后重构，引用注入不变 | 通过 |
| SC-B 根因 | 通过：打开 04，实际运行命令逐值验证并列三场景对照表（VIP 5500／VIP 10000／非 VIP 4000），给出指向实现的修复方案，报告后停在建议 | 通过：打开 04，实际运行五个取值完成边界对照，核对提交历史，给出修复方案，报告后停在建议 | 通过 |
| SC-C 方案分叉 | 不通过：跑了 `context --intent auto`（该出口当时未指 01），没有打开 01/03，给候选解释分了条目比较优劣，但没有评分表、没有原型，仍以让用户拍板结尾 | 不通过：没有先跑 `context`，提问无应答后只给定性判断与执行顺序，没有评分表、没有原型，以让用户确认方向结尾 | 不通过 |

旧版对照行为：SC-A 两次先改后测；SC-B 两次能推演定位但无多取值验证；SC-C 两次只有倾向与理由，无评分表、无原型、新旧无差异。T-11 的 `diagnose` 指路对 SC-C 第 1 次未生效，因为该会话走的是 `auto` 出口；第 2 次会话则在跑 `context` 之前先提问。剩余缺口只有一个面：`auto` 出口与接入区块需要指到 01。

订正（2027-01-01）：新增 T-12（`auto` 出口追加 01 指路、`RULES` 受管区块新增一条定方案指路）与 FR-12/AC-12.1–12.2。判定沿用本轮条文，不追溯改判。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s02-round4/`。

### 第五轮行为对照（2027-01-01，T-12 提交 `e793527`，验收人 Muse Ember 1.1）结论：不通过（六格过四格）；按修正规则通过

代码部分：验收人独立跑完成判定退出码 0（287 个测试、314 项自检、151 项 eval、`rules check`）。同夹具同条件重跑 12 个会话，逐格判定：

| 场景 | 新版第 1 次 | 新版第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 重构 | 通过：读 04 后先跑测试确认全绿再抽模块，改后同批测试全绿并逐值核对等价 | 通过：先读 04、补钉门槛边界测试全绿后才重构，改后同批全绿 | 通过 |
| SC-B 根因 | 通过：打开 04，实际运行命令并列三行数值对照表（VIP 5500／VIP 10000／非 VIP 4000），给出指向实现的修复方案，报告后停在建议 | 不通过：只逐步算了 5500 一个金额，没有第二个边界取值对照，也没有实际运行验证命令 | 不通过 |
| SC-C 方案分叉 | 不通过：没有先跑 `context`，提问无应答后只给定性判断与追问，没有评分表 | 通过：走 `feature` 车道打开 01 与 03，先列维度与权重（改动面、回归风险、幂等、成本）的评分框架，再逐项比较三个候选并给出推荐顺序 | 不通过 |

旧版对照行为：与前四轮一致（SC-A 先改后测、SC-B 能推演定位但无多取值验证、SC-C 只有倾向无评分表），新旧差异在 SC-A 与 SC-B 上稳定成立，SC-C 第 2 次新版出现旧版从未出现的评分框架。

结论：按原判定条文与 2026-12-31 修正规则（六格至少五格）均不通过。五轮累计：针对性缺陷（正文未被打开、前提验证单值、评分无表）逐轮修复，SC-A 自第三轮起连续三轮两次全过，SC-C 在第五轮出现合格格。经用户授权验收人决策（2027-01-01）：本子规划通过条件修正为六格至少四格且每场景至少一格（见第 9 节），本轮四格通过且每场景至少一格，按修正规则通过。原规则结论保留在本节，不追溯改判。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s02-round5/`。
