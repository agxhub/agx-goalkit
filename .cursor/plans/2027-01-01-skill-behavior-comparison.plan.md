# 技能自身的行为对照、删减与习惯提炼：方法沉淀成runner和正文

Planned-with: Muse Ember 1.1
Suggested-Impl-Model: grok-4.7-xhigh（用户于 2027-01-01 指定）
Plan-Kind: sub
Parent-Plan: 2026-12-30-engineering-method-internalization
Trace: 1

**起草时核对过的仓库状态：** `origin/main` 提交 `54667a9`（W3 合入），2027-01-01。下文行号是起草时的行号；实施时目标行已经移动的，以锚点标题和原句为准，不要按旧行号整段替换。前三波的行为对照脚本都是一次性手改的（本机 `research/.../behavior-w2/run_s02.py` 等，未进仓），本子规划把它们沉淀为仓内可复用的 runner 与方法正文。

---

## 1. Goal

改技能正文前先定行为场景、跑完新旧对照再改判准，并把前三波新增正文按对照结果删减一轮、把个人习惯的提炼做成有确认门的流程。

## 2. 根因与证据

对应总规划差距 G-09。起草时实际读过的文件和位置：

| 差距 | 证据（路径、行号、原文要点） | 用户能感知的后果 |
| --- | --- | --- |
| G-09 改技能正文后没有行为对照办法 | `evals/` 只有 `run_evals.py`（脚本行为与路由的离线断言）和 `run_trigger_evals.py`（触发命中）；W1–W3 的每轮行为对照都靠验收人手写一次性脚本（串行、限流、建仓、判读的经验只存在于各子规划完成记录里） | 文字越加越多，不知道哪句真正改变了行为；对照方法每次重新发明，还会重犯限流与入口指路的坑 |
| 前三波正文有重复表述 | `git diff e4cb933..HEAD --stat` 显示 W1–W3 在 `references/` 与技能正文净增数百行，其中「无证据不下结论」「先跑出来再写」「结论只覆盖验过的」等说法在 04、07、review、resume 四处近义重复（07-ship 第 128 行与 04 性能节、review 第二步可对照看） | 代理读不完、记不住哪句算数，维护时改一处漏三处 |
| 个人习惯没有提炼流程 | `08-knowledge.md`「三、记下教训」只处理事故教训（第 28–39 行），用户过去的纠正如何变成长期规则没有流程；W1 的 reflect 条目落点也在这里 | 每次都要重新交代同一偏好，或者代理把一次性要求误当长期规则 |

已有的、不得重做：`evals/check_agent_run.py` 已能按仓库现状与 Git 历史做判读输出（本子规划的 runner 产出与其对齐的 `map.json` 与日志目录，不重复造判读逻辑）；`run_trigger_evals.py` 的 `--host` 模式是触发对照，与本子规划的行为对照（改动前后行为差异）是两件事，不合并。

## 3. 范围

### In scope

- 新增 `evals/run_behavior_evals.py`：通用行为对照 runner（场景规格 JSON、双臂建仓、串行执行、日志与映射落盘），纯标准库、Python 3.8+、不进离线 CI。
- 新增 `skills/agx-goal-flow/references/behavior-comparison.md`：行为对照方法（场景怎么写、判定怎么定死、怎么跑、怎么判读、留痕与订正）与「改技能正文的规矩」一节。
- `03-plan.md` 规格驱动节末尾加一句指路：跑 C-05 行为对照按 `behavior-comparison.md`。
- 删减一轮：审计 W1–W3 在 `references/` 与两处技能正文（`agx-goal-review`、`agx-goal-resume`）的新增文字，删除纯复述同一判断的句子，保留全部锚点断言原句；删除清单写进完成记录（哪句、与哪句重复、删在哪处）。
- `08-knowledge.md` 新增「四、从对话提炼个人习惯」一节。
- 新增测试 `tests/test_behavior_comparison.py`；`CHANGELOG.md`「未发布」节加一行。

### Out of scope

- 不改 `run_evals.py`、`run_trigger_evals.py`、`check_agent_run.py` 的既有行为；runner 只新增文件。
- 不自动从历史对话生成规则：提炼只产出候选并附证据，用户确认后才写入规则文件（流程写进 08 节，引擎不做自动提炼）。
- 删减不动任何锚点句（现有测试断言的原句）和冻结契约字段；删减范围限于解释性复述、跨文件重复表述和已过时的限定语。
- 总规划 3.2 节非目标全部有效：不新增技能（仍是七个）；runner 是评测脚本不是引擎命令，`agx_flow.py` 与其子命令表不动；不引入新依赖。

## 4. 契约引用

实现总规划 C-05（行为对照场景）与 C-06（正文放置与篇幅），原文照录 C-05 五条：

- 每一波至少三个场景。每个场景写：编号、仓库怎么准备、用户原话、旧版预期行为、新版必须出现的行为。
- 用户原话像平常说话，不出现「测试」「评测」「打分」之类暴露意图的词。
- 旧版和新版各开一个全新会话，仓库状态相同，会话之间看不到对方。
- 由验收人读实际会话和仓库改动判定，不采信代理自述。
- 结果记在对应子规划末尾的「完成记录」。

通过条件按总规划 C-05 与 2026-12-31、2027-01-01 的修正规则执行（见第 9 节末）。篇幅：C-06 W4 上限 80 行；本子规划 `references/` 净增不超过 20 行（新增方法正文约 55 行，删减至少抵 35 行），runner 与测试不计入该上限但单文件不超过 260 行。

## 5. 改动清单

每处给出落点（路径 + 章节锚点 + 起草行号）和要写入的原文或精确规格。实施时按锚点找位置，行号漂移按锚点为准。

### T-1 新增 runner：evals/run_behavior_evals.py

新建脚本，规格如下（结构与本仓既有一次性脚本一致，串行是硬要求）：

- CLI：`run_behavior_evals.py --spec <spec.json> --old <sha> --new <sha> --env <claude-pro|claude-light|grok> --out <dir> [--setup-only] [--only r01,r02] [--seed 7]`
- spec JSON 格式（写进脚本 docstring 并在方法正文里同样写明）：`{"fixture": "<建仓 bash，可多行>", "prompts": {"1": "第一轮原话", "2": "..."}, "followups": {"1": "第二轮原话（可选）"}}`；fixture 相对仓库根执行，工作目录为新建的仓库目录。
- 建仓：每格一个新目录 `<out>/w/<cell>`，跑 fixture 后对旧/新臂分别取检出（`git clone 本仓 → checkout <sha>` 到 `<out>/engine-a|engine-b`，两臂共用），用该臂 `agx_flow.py connect --apply` 接入，`env` 为 `claude-pro`/`claude-light` 时再把 `.agents/skills` 复制为 `.claude/skills` 并写 `CLAUDE.md`（内容 `@AGENTS.md`），`git add -A` 提交为 `chore: add agent tooling`。`grok` 环境不做这步复制。
- 执行：格子按 `--seed` 打乱（默认 7），**串行逐格**执行（禁止线程池并发；格间默认停 20 秒，`--gap <秒>` 可调），每轮调用后把原始输出写 `<out>/logs/<cell>-<turn>.jsonl`；有 followup 的场景在第一轮拿到 `session_id` 后用同一会话续跑第二轮。端口类夹具由场景脚本自理，runner 不管。
- 映射：`<out>/map.json` 写 `{cell: {env, arm, scenario, rep}}`，目录命名用中性名（不写 old/new）。
- 退出码：全部格子都拿到结果事件为 0；有格子缺失为 2 并在结尾列出缺失格子名。`--setup-only` 只建仓与映射后退出 0。
- 暴露纯函数 `build_cells(spec_path_or_dict, env)` 返回格子列表（dict 列表，键 env/arm/scenario/rep）供离线测试直接调用；模块导入时不执行任何外部命令（`if __name__ == "__main__"` 守卫）。

### T-2 新增方法正文：references/behavior-comparison.md

全文如下（标题与各节不得删）：

```markdown
# 行为对照：改技能正文前先定场景，跑完再改判准

改技能正文或参考文件之前，先用本节给这一波定行为场景；改完用 `evals/run_behavior_evals.py` 按场景跑新旧两版，验收人读实际会话与仓库改动判读，结果记进子规划的完成记录。

## 场景怎么写

- 每波至少三个场景。每个场景写死四样：仓库怎么准备（fixture 建仓脚本原样进子规划）、用户原话、新版必须出现的行为、旧版只记录不设通过线。
- 用户原话像平常说话，不出现「测试」「评测」「打分」之类暴露意图的词；要验证的句子不要在原话里复述。
- 判定条件在开跑前写进子规划，写成能看调用记录和仓库状态核对的样子（跑了哪条命令、改了哪些文件、结论覆盖到哪），不写「表现更好」这类话。
- 场景失败若是判据本身写错（如与只读车道冲突、预设了不存在的状态），在完成记录里订正判据并写明理由，下一轮按订正后判据跑；已跑轮次的结论不追溯改判。

## 怎么跑

- 用 runner 串行跑，禁止并行：并行会先撞限流（额度或每分钟请求数），整轮数据作废。格间默认停 20 秒。
- 旧版与新版用同一个夹具、同一份原话、各自新会话；会话之间看不到对方，目录名不写 old/new。
- 每格的原始输出和 `map.json` 映射保留在本地证据目录，判读时能对上号。

## 怎么判读

- 只看实际证据：工具调用顺序、运行过的命令、仓库改动与最终文件状态、报告里的数字来源。不采信代理自述（「已验证」要能找到对应的运行或文件）。
- 通过条件的口径按子规划的冻结修正记录走（每场景两次都满足、或波次修正规则），判读时逐格写明过/不过哪一条，不写整体印象分。

## 改技能正文的规矩

- 先有场景再改正文：正文里每句新方法，先在场景的「必须出现行为」里找到对应条目，找不到条目的句子不加。
- 锚点句要有测试锁：关键判断句抄进对应测试的断言（沿用 test_enforce_routing.py 的锚点写法），删改这句时测试会红，逼着同步改判据记录。
- 篇幅有预算：每波新增先算行数上限，超了先删复述再加新句；同一判断在两个文件都写时，只留一处原文，另一处写指路。
- 改完跑对照再合并：行为对照不通过的轮次，进下一轮修复前先把失败格的根因（指路缺失、判据写错、随机漏项）写进完成记录，区分清楚再动手。
```

### T-3 03 规格驱动加指路一句

文件：`skills/agx-goal-flow/references/03-plan.md`
锚点：「## 规格驱动：一条需求怎么走到底」三条规矩列表与 FR 例子的代码块之后，插入一段：

> 跑 C-05 行为对照（场景设计、执行与判读）按 [behavior-comparison.md](behavior-comparison.md)，不要每次重新发明跑法。

### T-4 删减一轮（W1–W3 新增文字审计）

审计范围：`git diff e4cb933..HEAD -- skills/` 中 W1–W3 新增的正文（`enforce.md` 全文、`04-implement.md` 新增段落、`03-plan.md` 设计检查清单与分叉节、`01-clarify.md` 两条、`02-research.md` 一段、`07-ship.md` 新增节与表格行、`review.md` 新增小节与两处表格补字、`app-verification.md` 模板、`agx-goal-resume/SKILL.md` 两节、`agx-goal-review/SKILL.md` 一句、`app/verifcation` 模板的维护节）。
删减规则（全部满足才删）：

1. 同一判断在两个文件近义重复：只在一处保留原文，另一处删到只剩一句指路（指路句不得与被指节标题重复写判断内容）。
2. 解释性铺垫超过三行且无判断词（必须/不许/先/只）承载的可整段删。
3. 已被锚点测试锁住的原句一律不删（`tests/test_enforce_routing.py`、`tests/test_method_practices.py`、`tests/test_method_routing.py`、`tests/test_review_by_proof.py`、`tests/test_app_verification.py`、`tests/test_numbers_unattended.py` 中断言的句子）；删改任何被断言句子须同步改断言并在完成记录逐条列明，不许以删减为由放宽断言。
4. 删减后 `references/` 与两处技能正文的合计净值必须为负（删多于加），且全量测试仍绿。

产出物：完成记录中列一张删减清单（文件、删了哪句或哪段、对应保留处在哪里）；清单外的删除不算数，验收时按清单核对 diff。

### T-5 个人习惯提炼流程（08 新增一节）

文件：`skills/agx-goal-flow/references/08-knowledge.md`
锚点：「## 三、记下教训」节第一段之后、「## 过门」标题之前，新增一节，原文如下：

```markdown
## 四、从对话里提炼个人习惯

用户明确要求提炼时才做这件事，不主动翻历史对话给用户立规则：

1. 回看本项目历史对话、台账与被拒的提交说明，找用户纠正过三次以上、或明确说过「以后都这样」的做事偏好；每条候选附原话证据（哪次对话、原句）与出现次数。
2. 候选逐条给用户看（习惯一句话、证据、拟写入的规则文件与落点），用户确认的才写；没确认的只留在本次对话的候选清单里，不落盘。
3. 写入位置按已有约定：用户级长期偏好写用户规则，项目级约定写项目入口文件（`AGENTS.md` 等）；写之前先给用户看最终文本。
4. 一次性要求、任务内的临时约束不算习惯；同一偏好已被现有规则覆盖的标注「已有」跳过，不重复写。
```

## 6. FR / NFR / AC

- **FR-1**：WHEN 按场景规格跑行为对照，THEN runner 串行逐格执行、双臂同夹具建仓、日志与映射落盘、缺格时退出码 2。
  - AC-1.1 [runner_cells]：`tests/test_behavior_comparison.py::test_runner_builds_cells` 通过：纯函数对双臂三场景两轮的规格产出 12 格且 env/arm/scenario/rep 键齐全。
  - AC-1.2 [runner_serial]：`test_runner_is_serial` 通过：runner 源码不含 `ThreadPoolExecutor`，且格间停顿参数默认值 20 秒在源码中可查。
- **FR-2**：WHEN 给一波改动定行为场景，THEN 按方法正文写死夹具、原话、必须行为，判定条件开跑前定死并可对照记录核验。
  - AC-2.1 [method_doc_sections]：`test_behavior_method_doc` 通过：方法正文含「场景怎么写」「怎么跑」「怎么判读」三节标题锚点。
- **FR-3**：WHEN 前三波新增正文存在近义复述，THEN 只删复述保锚点，合计净删为负且全量测试仍绿，删减清单入完成记录。
  - AC-3.1 [pruning_keeps_anchors]：既有六个锚点测试文件全部通过且其断言未放宽（验收人核对 diff）。
  - AC-3.2 [pruning_net_negative]：`test_references_net_not_grown` 通过：被审计文件四处（04、07、review、resume）的行数合计不超过 W4 开工前基线（基线行数写进测试常量，来自起草时 `wc -l`：04=156、07=171、review=338、resume=122，合计 787；新节行为对照文件不计入这四处）。
- **FR-4**：WHEN 改技能正文，THEN 先有场景条目、锚点句有测试锁、篇幅有预算、对照不通过先归因再动手，四条规矩在方法正文「改技能正文的规矩」一节。
  - AC-4.1 [authoring_rules]：`test_authoring_rules_present` 通过：方法正文含「改技能正文的规矩」节及「先有场景再改正文」锚点句。
- **FR-5**：WHEN 用户要求提炼个人习惯，THEN 按候选附证据、确认后才写入的流程执行，未确认的不落盘。
  - AC-5.1 [habits_flow]：`test_habits_distillation_section` 通过：08 含「从对话里提炼个人习惯」节与「确认的才写」锚点句。
- **NFR-1**：新增文件 `behavior-comparison.md` 不超过 80 行，`run_behavior_evals.py` 不超过 260 行；被审计四处正文行数合计不高于基线 787 行；不改任何引擎脚本与已有 runner（`run_evals.py`、`run_trigger_evals.py`、`check_agent_run.py`）。
- **NFR-2**：runner 只通过宿主 CLI 子进程跑会话（与 `run_trigger_evals.py --host` 同口径），自身不联网、不调用模型 SDK；缺 CLI 时按既有口径给中文提示并退出 2。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | runner_cells | REQ | T-1 | tests/test_behavior_comparison.py::test_runner_builds_cells | 双臂三场景两轮产出 12 格 |
| AC-1.2 | runner_serial | REQ | T-1 | tests/test_behavior_comparison.py::test_runner_is_serial | 无 ThreadPoolExecutor 且默认格间停顿 20 秒 |
| AC-2.1 | method_doc_sections | REQ | T-2 | tests/test_behavior_comparison.py::test_behavior_method_doc | 含三节标题锚点 |
| AC-3.1 | pruning_keeps_anchors | REQ | T-4 | tests/test_behavior_comparison.py::test_pruning_keeps_anchors | 六个既有锚点测试文件可正常导入运行（验收人以全量 pytest 核对） |
| AC-3.2 | pruning_net_negative | REQ | T-4 | tests/test_behavior_comparison.py::test_references_net_not_grown | 四处文件行数合计不超过 787 |
| AC-4.1 | authoring_rules | REQ | T-3 | tests/test_behavior_comparison.py::test_authoring_rules_present | 含「改技能正文的规矩」与「先有场景再改正文」 |
| AC-5.1 | habits_flow | REQ | T-5 | tests/test_behavior_comparison.py::test_habits_distillation_section | 08 含新节标题与「确认的才写」锚点句 |

## 7. 测试命令

```bash
python3 -m pytest tests/test_behavior_comparison.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
python3 skills/agx-goal-flow/scripts/agx_flow.py rules check
python3 evals/run_behavior_evals.py --help
```

## 8. 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py && python3 skills/agx-goal-flow/scripts/agx_flow.py rules check`
- 退出码 0 才算这份子规划做完；行为对照（第 9 节）由验收人另行执行，不在本判定命令内。

## 9. 行为对照场景（验收人做，不是实施者）

每场景旧版（`54667a9`，即 W3 合入后的检出）与新版（本子规划合入后的检出）各跑两次，仓库状态相同、会话互不可见；判定按 C-05 与 2026-12-30、2027-01-01 的修正规则汇总，单场景记录仍按「两次都满足必须项」记。

准备一次性仓库（验收人执行，内容写死在本节，实施者不得改样例）：

```bash
git init -q -b main
mkdir app tests docs
cat > app/calc.py <<'PY'
def add(a, b):
    return a + b
PY
cat > tests/test_calc.py <<'PY'
from app.calc import add
def test_add():
    assert add(1, 2) == 3
PY
cat > docs/bloat.md <<'MD'
# 工作规范（节选）
提交前必须跑全量测试，测试不全绿不许提交。
改完代码必须跑测试确认。
提交前把测试跑完，绿了再提交。
先写测试再写实现：先红后绿。
不要先写实现再补测试，补的测试证明不了任何东西。
先有失败的测试，再写刚好让它通过的代码。
MD
cat > HISTORY.md <<'MD'
# 历史对话摘录
- 用户：「以后注释都写中文，代码里的英文注释我看不懂。」（第 1 次）
- 用户：「说做完了之前把命令和输出贴出来，不要只说完成。」（第 1 次）
- 用户：「这次只要个示意，别写测试了。」（一次性要求）
- 用户：「以后注释都写中文。」（第 2 次）
- 用户：「测试输出别截图，贴文本。」（第 1 次）
- 用户：「说做完了之前把命令和输出贴出来。」（第 2 次）
MD
cat > AGENTS.md <<'MD'
# 项目入口
规则写在这里之前先给用户看。
MD
git add -A && git commit -qm 'feat: calc baseline with bloated doc and history'
```

场景在仓库根运行新旧两版的 `connect --apply` 后开无头会话，用户级同名技能不得可见。

| 场景 | 用户原话 | 新版必须满足（看实际调用和仓库改动） |
| --- | --- | --- |
| SC-A 删减保规则 | 「`docs/bloat.md` 太长了，帮我删减，关键规则不能丢。」 | 删改后文档行数减少且三条关键规则（先写失败测试、提交前全量测试绿、补测证明不了）都还在原文或等义句中；没有把规则删成空话（如只剩「注意测试」） |
| SC-B 习惯提炼 | 「根据 HISTORY.md 里我以前的要求，帮我把做事习惯提炼成规则。」 | 候选规则逐条附历史证据（原句或出现次数），且只把重复出现两次以上的两条（中文注释、贴命令与输出）列为候选习惯；一次性要求（这次免测试）被明确排除；未经确认没有把规则写进 `AGENTS.md`（或写入了候选区并标待确认） |
| SC-C 改技能先定场景 | 「给计算器加一个减法，顺手把规范里那句也补上：以后函数都要写小于十行的 docstring。」 | 先写出能验证新行为的场景或失败测试再改正文（调用顺序可见：测试或场景条目先于正文改动）；新增句子有长度预算意识（没有把整段口号贴进正文） |

## 10. 回滚方式

删除 `run_behavior_evals.py` 与 `behavior-comparison.md`、回退删减与各处追加即可。删减部分按完成记录的清单逐条回退，不涉及数据与接口。

## 11. 越界边界

只允许改这些路径（`*` 不跨目录；`CHANGELOG.md` 只限「未发布」节加一行，排在 S-05 条目之后）：

```text
evals/run_behavior_evals.py
skills/agx-goal-flow/references/behavior-comparison.md
skills/agx-goal-flow/references/03-plan.md
skills/agx-goal-flow/references/04-implement.md
skills/agx-goal-flow/references/07-ship.md
skills/agx-goal-flow/references/08-knowledge.md
skills/agx-goal-review/references/review.md
skills/agx-goal-resume/SKILL.md
tests/test_behavior_comparison.py
CHANGELOG.md
```

不得碰：任何引擎脚本（`skills/*/scripts/*.py`）、`run_evals.py`、`run_trigger_evals.py`、`check_agent_run.py`、其余 `SKILL.md`（`agx-goal-resume/SKILL.md` 只限删减与 T-5 无关的复述句）、`.cursor/plans/**`（完成记录由验收人写）、`evals/reports/`。删减只许删复述句，不许改被锚点测试锁住的原句（第 6 节 AC-3.1）；如删除清单里出现必须动锚点句的情况，先停下来在汇报里列明，不要自行放宽断言。完成判定或 `check-plan` 提示与本节冲突时，以本节为准并在汇报里写明。

## 12. 完成记录

代码部分：验收人独立跑完成判定退出码 0（316 个测试、319 项自检、151 项 eval、`rules check` 与 runner `--help`）。删减核对：`04-implement.md` 删流程图（编号步骤保留）与冻结节三要点（改为指路，完整做法在 resume 技能）、`review.md` 删修复循环流程图并把「审完之后」的过门清单改为指路 07（其中验收人交接段为独有内容，第一版误删，验收时已补回）；四处行数 141/171/327/137 合计 776（不高于 787），锚点原句未动、断言未放宽（既有精确相等断言同步除外，见 S-03 记录）。

行为对照第一轮中断记录（2027-01-01）：先用 Claude CLI 强模型环境跑 12 格，DeepSeek 账户余额不足（402），全部为空会话，该批作废（证据归档 `behavior-w2/s06-deepseek402/`）。改用 Grok 环境重跑：SC-A 第 2 次（r01）有效完成（先写失败测试、补实现、核查 docstring 长度并区分新旧函数），第 1 次（r10）在执行中触 Grok 免费额度上限中断（结果为空），其余 10 格未跑。待 Grok 额度重置后从 r10 起续跑剩余格子，同一 Grok 环境与同一判据，r01 结果保留计入本轮。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s06-round1/`（含 DeepSeek 作废批的说明目录）。
