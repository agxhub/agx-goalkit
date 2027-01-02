# 技能自身的行为对照、删减与习惯提炼：方法沉淀成runner和正文

Planned-with: Muse Ember 1.1
Suggested-Impl-Model: grok-4.7-xhigh（用户于 2027-01-01 指定）；T-6 起为 muse-ember-1.1-high（用户于 2027-01-02 指定）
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
- 2027-01-02 追加 T-7 至 T-10：修好 runner、重写方法正文并把入口挪到维护文档、恢复误删内容、重写习惯提炼并补入口指路。

### Out of scope

- 不改 `run_evals.py`、`run_trigger_evals.py`、`check_agent_run.py` 的既有行为；runner 只新增文件。
- 不自动从历史对话生成规则：提炼只产出候选并附证据，用户确认后才写入规则文件（流程写进 08 节，引擎不做自动提炼）。
- 删减不动任何锚点句（现有测试断言的原句）和冻结契约字段；删减范围限于解释性复述、跨文件重复表述和已过时的限定语。
- 总规划 3.2 节非目标全部有效：不新增技能（仍是七个）；runner 是评测脚本不是引擎命令，`agx_flow.py` 与其子命令表不动（`agx_portable.py` 只加 T-10 的两处指路文案）；不引入新依赖。

## 4. 契约引用

实现总规划 C-05（行为对照场景）与 C-06（正文放置与篇幅），原文照录 C-05 五条：

- 每一波至少三个场景。每个场景写：编号、仓库怎么准备、用户原话、旧版预期行为、新版必须出现的行为。
- 用户原话像平常说话，不出现「测试」「评测」「打分」之类暴露意图的词。
- 旧版和新版各开一个全新会话，仓库状态相同，会话之间看不到对方。
- 由验收人读实际会话和仓库改动判定，不采信代理自述。
- 结果记在对应子规划末尾的「完成记录」。

通过条件见第 9.2 节。篇幅：C-06 W4 上限 80 行。原定「净增不超过 20 行」建立在误删旧内容之上，2027-01-02 撤销。

## 5. 改动清单

每处给出落点（路径 + 章节锚点 + 起草行号）和要写入的原文或精确规格。实施时按锚点找位置，行号漂移按锚点为准。

T-1 至 T-6 是已被 T-7 至 T-10 取代的原始任务，仅留档，实施者不要照做。

#### 原 T-1 新增 runner：evals/run_behavior_evals.py

新建脚本，规格如下（结构与本仓既有一次性脚本一致，串行是硬要求）：

- CLI：`run_behavior_evals.py --spec <spec.json> --old <sha> --new <sha> --env <claude-pro|claude-light|grok> --out <dir> [--setup-only] [--only r01,r02] [--seed 7]`
- spec JSON 格式（写进脚本 docstring 并在方法正文里同样写明）：`{"fixture": "<建仓 bash，可多行>", "prompts": {"1": "第一轮原话", "2": "..."}, "followups": {"1": "第二轮原话（可选）"}}`；fixture 相对仓库根执行，工作目录为新建的仓库目录。
- 建仓：每格一个新目录 `<out>/w/<cell>`，跑 fixture 后对旧/新臂分别取检出（`git clone 本仓 → checkout <sha>` 到 `<out>/engine-a|engine-b`，两臂共用），用该臂 `agx_flow.py connect --apply` 接入，`env` 为 `claude-pro`/`claude-light` 时再把 `.agents/skills` 复制为 `.claude/skills` 并写 `CLAUDE.md`（内容 `@AGENTS.md`），`git add -A` 提交为 `chore: add agent tooling`。`grok` 环境不做这步复制。
- 执行：格子按 `--seed` 打乱（默认 7），**串行逐格**执行（禁止线程池并发；格间默认停 20 秒，`--gap <秒>` 可调），每轮调用后把原始输出写 `<out>/logs/<cell>-<turn>.jsonl`；有 followup 的场景在第一轮拿到 `session_id` 后用同一会话续跑第二轮。端口类夹具由场景脚本自理，runner 不管。
- 映射：`<out>/map.json` 写 `{cell: {env, arm, scenario, rep}}`，目录命名用中性名（不写 old/new）。
- 退出码：全部格子都拿到结果事件为 0；有格子缺失为 2 并在结尾列出缺失格子名。`--setup-only` 只建仓与映射后退出 0。
- 暴露纯函数 `build_cells(spec_path_or_dict, env)` 返回格子列表（dict 列表，键 env/arm/scenario/rep）供离线测试直接调用；模块导入时不执行任何外部命令（`if __name__ == "__main__"` 守卫）。

#### 原 T-2 新增方法正文：references/behavior-comparison.md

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

#### 原 T-3 03 规格驱动加指路一句

文件：`skills/agx-goal-flow/references/03-plan.md`
锚点：「## 规格驱动：一条需求怎么走到底」三条规矩列表与 FR 例子的代码块之后，插入一段：

> 跑 C-05 行为对照（场景设计、执行与判读）按 [behavior-comparison.md](behavior-comparison.md)，不要每次重新发明跑法。

#### 原 T-4 删减一轮（W1–W3 新增文字审计）

审计范围：`git diff e4cb933..HEAD -- skills/` 中 W1–W3 新增的正文（`enforce.md` 全文、`04-implement.md` 新增段落、`03-plan.md` 设计检查清单与分叉节、`01-clarify.md` 两条、`02-research.md` 一段、`07-ship.md` 新增节与表格行、`review.md` 新增小节与两处表格补字、`app-verification.md` 模板、`agx-goal-resume/SKILL.md` 两节、`agx-goal-review/SKILL.md` 一句、`app/verifcation` 模板的维护节）。
删减规则（全部满足才删）：

1. 同一判断在两个文件近义重复：只在一处保留原文，另一处删到只剩一句指路（指路句不得与被指节标题重复写判断内容）。
2. 解释性铺垫超过三行且无判断词（必须/不许/先/只）承载的可整段删。
3. 已被锚点测试锁住的原句一律不删（`tests/test_enforce_routing.py`、`tests/test_method_practices.py`、`tests/test_method_routing.py`、`tests/test_review_by_proof.py`、`tests/test_app_verification.py`、`tests/test_numbers_unattended.py` 中断言的句子）；删改任何被断言句子须同步改断言并在完成记录逐条列明，不许以删减为由放宽断言。
4. 删减后 `references/` 与两处技能正文的合计净值必须为负（删多于加），且全量测试仍绿。

产出物：完成记录中列一张删减清单（文件、删了哪句或哪段、对应保留处在哪里）；清单外的删除不算数，验收时按清单核对 diff。

#### 原 T-5 个人习惯提炼流程（08 新增一节）

文件：`skills/agx-goal-flow/references/08-knowledge.md`
锚点：「## 三、记下教训」节第一段之后、「## 过门」标题之前，新增一节，原文如下：

```markdown
## 四、从对话里提炼个人习惯

用户明确要求提炼时才做这件事，不主动翻历史对话给用户立规则：

1. 回看本项目历史对话、台账与被拒的提交说明，找用户纠正过三次以上、或明确说过「以后都这样」的做事偏好；每条候选附原话证据（哪次对话、原句）与出现次数。
2. 候选逐条给用户看（习惯一句话、证据、拟写入的规则文件与落点），用户确认的才写；没确认的只留在本次对话的候选清单里，不落盘。没确认之前不许改 `AGENTS.md` 或其他规则文件。
3. 写入位置按已有约定：用户级长期偏好写用户规则，项目级约定写项目入口文件（`AGENTS.md` 等）；写之前先给用户看最终文本。
4. 一次性要求、任务内的临时约束不算习惯；只出现一次的要求不得写成规则。同一偏好已被现有规则覆盖的标注「已有」跳过，不重复写。
```

#### 原 T-6 （已撤销，由 T-8、T-10 取代）第一轮订正：删减必须减行、习惯未确认不落盘、改规范先留场景

Flash 整轮不通过后的最小订正，只改下列落点：

1. `skills/agx-goal-flow/references/behavior-comparison.md`「场景怎么写」节末追加两句：「删减文档时，改完后的行数必须少于原文；只改列表符号、合并空行或几乎原样保留，不算删减。」「用户明确要求补上一句规范或技能正文时，先写出能验证新行为的场景或失败测试，再改那一句；新增句子保持短句，不把整段口号贴进正文。」
2. `skills/agx-goal-flow/references/08-knowledge.md` 第 2、4 条按上面 T-5 订正后的原文替换。
3. `tests/test_behavior_comparison.py` 增加锚点：方法正文含「行数必须少于原文」；08 含「没确认之前不许改」。既有「确认的才写」断言保留。
4. 不改引擎脚本，不改判定条文，不放宽既有锚点。

### T-7 修好 runner（取代 T-1 的命令行、执行与退出码规格）

2027-01-02 用户批准做一轮有上限的修补。T-7 至 T-10 与 T-1 至 T-6 冲突处，以 T-7 至 T-10 为准。

复查证据（提交 `4005634`）：

- `host_command` 对 `claude-pro` 与 `claude-light` 生成完全相同的命令，没有 `--model`。
- `has_result_event` 对任何非空输出返回真：余额不足（402）、额度耗尽、「命令超时」都算成功，脚本继续跑后面的格子。
- `--output-format json` 只留最终回复，判读要看的调用顺序没有落盘。
- `--dangerously-skip-permissions` 放开全部权限；有会话读了本机用户的输入历史，并看到其他格子的会话路径。
- 每次启动都加载本机全部插件、MCP 与钩子，首个请求约 4.4 万 token；隔离后约 0.5 万。
- `--only` 续跑会重建全部格子，冲掉已跑格子的仓库现场；两臂的完整检出放在 `<out>` 下，会话能读到。

文件：`evals/run_behavior_evals.py`，整文件重写。纯标准库，Python 3.8+，不超过 440 行。保留 `load_spec`、`build_cells`、`write_map`、`selected_cells`、`find_host_binary`、`prepare_engines`、`setup_cell`、`run_cmd`、`git_identity` 的函数名。

**命令行**（`--env` 删除）：

```text
run_behavior_evals.py --spec <spec.json> --old <sha> --new <sha> --host {claude,grok} --model <模型名>
  --price <未命中输入,缓存命中输入,输出> --budget <金额> --out <dir>
  [--setup-only] [--only r01,r02] [--seed 7] [--gap 20] [--timeout 900] [--max-turns 60] [--allow <命令名>]...
run_behavior_evals.py --guard <工作目录>      # 内部用，供宿主的前置钩子调用
```

- `--model`、`--price`、`--budget` 在非 `--setup-only` 时必填，缺任何一个打印中文提示并退出 2，不建仓。`--price` 是每百万 token 的单价，币种与 `--budget` 相同。
- 规格在原三个字段外加可选字段 `"watch": {"1": "<目标正文里的一句原文>"}`。

**建仓与续跑**：

- 两臂检出放进 `tempfile.mkdtemp()` 建的临时目录，建仓结束后删除，不放在 `<out>` 下。
- `build_cells(spec, host)` 的格子键改为 `id/host/arm/scenario/rep`。建仓后把基线提交号写进 `map.json` 每格的 `base` 字段。
- `<out>/map.json` 已存在且没给 `--only`：打印「输出目录已有结果」并退出 2，不动任何文件。给了 `--only`：沿用已有 `map.json`，只重建选中的格子。`--only` 里有不存在的格子名时退出 2。

**宿主命令** `host_command(binary, host, model, prompt, session_id, opts)`，`opts` 是含 `settings`、`max_turns`、`allow` 的 dict：

- claude：`<binary> -p <prompt> --model <model> --output-format stream-json --verbose --setting-sources project --settings <settings> --strict-mcp-config --permission-mode acceptEdits --tools Bash,Read,Edit,Write,Grep,Glob,Skill --allowedTools <清单> --max-turns <n>`，续跑加 `--resume <id>`。清单为下列每个命令一项 `Bash(<命令>:*)`，再加 `Skill`，逗号连接：`git python3 ls cat rg grep cd head tail wc sed find sort uniq diff echo mkdir pwd`，加上 `--allow` 给的命令。不得出现 `--dangerously-skip-permissions`，也不得把 `Read`、`Edit`、`Write` 整体放进清单（整体放行会允许读写工作目录之外）。
- claude 的子进程环境加 `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`。
- claude 每格生成一个临时设置文件（`tempfile.mkstemp`，权限 0600，不在 `<out>` 内，该格结束即删）：`{"env": <用户设置里的 env 对象>, "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "\"<sys.executable>\" \"<本脚本绝对路径>\" --guard \"<工作目录>\""}]}]}}`。用户设置取 `$CLAUDE_CONFIG_DIR/settings.json`，未设时取 `~/.claude/settings.json`；文件不存在或读不出时 `env` 为 `{}`。只取 `env`，不带用户的钩子、插件和权限；内容不打印、不写进日志。
- grok：`<binary> -p <prompt> --model <model> --trust --sandbox workspace --always-approve --no-subagents --disable-web-search --output-format streaming-messages-json --max-turns <n>`，续跑加 `--resume <id>`。

**执行** `run_host(cmd, cwd, env, timeout) -> (returncode, stdout, stderr)`：`stdin=DEVNULL`；超时返回码记 `"timeout"`，启动失败记 `"oserror"`，已拿到的输出保留。日志写 stdout；返回码非 0 时末尾追加一行 `{"type":"runner_error","code":<码>,"stderr":<末 800 字>}`。

**解析** `parse_log(text) -> dict`，逐行解析 JSON，解析不了的行跳过：

- `calls`：所有 `type=="assistant"` 事件里 `message.content` 中 `type=="tool_use"` 的块，按顺序记 `{"tool": name, "input": input}`。
- `results`：所有 `type=="user"` 事件里 `type=="tool_result"` 块的 `content` 文本；不是字符串时用 `json.dumps(..., ensure_ascii=False)`。
- 取最后一个 `type=="result"` 事件。`ok` 为真的条件：有这个事件、`is_error` 不为真、`subtype` 缺省或等于 `success`、`result` 是非空字符串、日志里没有 `runner_error`。否则 `ok` 为假，`error` 写原因。
- `session_id`、`reply`（即 `result`）、`denied`（`permission_denials` 里的 `tool_name` 列表）。
- `usage`：`{"input": input_tokens + cache_creation_input_tokens, "cache": cache_read_input_tokens, "output": output_tokens}`，缺省为 0。

**费用** `cost(usage, price) = (input*p0 + cache*p1 + output*p2) / 1e6`。每次调用宿主前（含第二轮）检查累计费用，达到或超过 `--budget` 就停。累计费用从 `<out>/facts/*.json` 已有的 `cost` 起算；重建某格前把该格旧费用累加进 `<out>/spent.json` 的 `{"cost": n}`，一并计入。

**越界检测** `outside_paths(tool_input, root, cwd) -> list`，路径一律 `os.path.realpath` 后比较：

- 键 `file_path`、`path`、`target_file`、`target_directory` 的字符串值解析后不在 `root` 内，记入。
- 键 `command` 的字符串：命中 `(?:^|[\s'"=(])~(?:/|\b)|\$\{?HOME\b|expanduser|Path\.home|environ` 记入；`[^\s'"=;|&()<>]*\.\./[^\s'"=;|&()<>]*` 的每个匹配解析后不在 `root` 内记入；`\bcd\s+\.\.(?:\s|$|;|&)` 记入；`(?:^|[\s'"=(<>:,])(/[A-Za-z_.~][^\s'"|;&)<>:,]*)` 的每个匹配，不在 `root` 内且不以 `/dev/null`、`/dev/stdout`、`/dev/stderr`、`/usr/bin/`、`/bin/`、`/usr/local/bin/`、`/opt/homebrew/bin/` 开头的记入。
- 例外：宿主把过长输出存在 `<配置目录>/projects/<root 中非字母数字字符换成 ->/<会话>/tool-results/` 下，这个前缀内的路径放行。
- `--guard <root>`：从 stdin 读 JSON，取 `tool_input` 与 `cwd`；有越界时向 stdout 打印 `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"只能访问当前仓库内的文件"}}`，否则不输出；退出码都是 0。

**每格事实** `<out>/facts/<cell>.json`，每轮调用后覆盖写：

```json
{"cell":"r01","ok":true,"error":"","cost":0.0,"usage":{"input":0,"cache":0,"output":0},
 "turns":[{"reply":"","calls":[{"tool":"","input":{}}],"denied":[],"outside":[],"watched":null}],
 "changed":["相对基线提交改动过的文件，含未跟踪文件"]}
```

`watched`：规格给了该场景的 `watch` 时，任一 `results` 文本包含这句原文为真，否则为假；没给时为 `null`。`changed` 取 `git diff --name-only <base>` 与 `git ls-files --others --exclude-standard` 的并集，排序。

**停止与退出**：任一格失败或预算用完，立即停止，不再跑后面的格子。结束时写 `<out>/summary.json`：`{"host":"","model":"","old":"","new":"","cost":0.0,"budget":0.0,"done":[],"failed":[],"skipped":[]}`，并打印同样内容。全部选中格子成功退出 0，否则退出 2。每格开始和结束各打印一行进度。

### T-8 重写方法正文，入口挪到维护文档

`behavior-comparison.md` 是给维护技能族的人看的，全文替换为：

```markdown
# 行为对照：改技能正文前后各跑一遍

本文件给维护技能族的人看。要确认一段新写或删掉的正文真的改变了代理的做法时，用技能族源码仓库里的 `evals/run_behavior_evals.py` 让新旧两版各做一遍同样的任务。这个脚本不随技能安装，也不进离线 CI。

## 场景怎么写

- 至少三个场景。每个场景写清：仓库怎么准备、用户原话、旧版预期行为、新版必须出现的行为，以及要验证的是哪一段正文。
- 必须出现的行为要来自那段正文。旧版或模型本来就做得到的事，不能当作新正文生效的证据。
- 用户原话像平常说话，不出现「测试」「评测」「打分」之类暴露意图的词，也不复述要验证的句子。夹具里不标注答案，文件名和提交说明不透露用途。
- 判定条件和整轮通过线在开跑前写进 plan。条件要能用调用记录和仓库状态核对，并且不和已有规则冲突（例如只读车道、写规则前先确认）。
- 规格的 `watch` 字段填目标正文里的一句原文，用来核对代理是否真的读到了它。

## 怎么跑

- 开跑前把模型、会话数和费用上限报给用户，同意后再跑。脚本要求显式给出 `--model`、`--price` 和 `--budget`。
- 先用 `--setup-only` 检查夹具，再串行执行。任一会话出错或费用到上限，脚本立即停止；查清原因后用 `--only` 续跑。
- 输出目录放在仓库之外。新旧两版用同一夹具、同一原话、同一模型，各自开新会话。
- claude 宿主只加载夹具仓库里的技能，并拦截对仓库外路径的访问。这层拦截按路径文字判断，不是沙箱。grok 宿主会读到用户级同名技能，开跑前要先处理。

## 怎么判读

- 看 `facts/<格子>.json` 里的调用顺序、改动文件和回复，不采信代理自述。
- 新旧两版按同一套条件判，分别报通过数。新版没有比旧版多通过，结论写「未证明有效」。
- 新版 `watched` 为假的格子，结果不能归因于目标正文。`outside` 非空的格子要检查是否读到了别处的内容。
- 失败先归因：没读到正文、正文有歧义、判据写错、随机漏项。判据写错的，写明理由后另起一轮，已跑轮次不改判，也不为了过线放宽通过线。

## 改技能正文的规矩

- 先有场景再改正文：每条新做法都要对应一个场景里的必须行为。
- 入口要通：代理在那个场景里会先打开哪个文件或跑哪个 `context` 意图，指路就加在那里。
- 能用脚本或测试拦住的，不写成一段话。关键判断句用测试锁住。
- 同一判断只在一处写全，别处写指路。
- 删减前先定规则：删哪几段、用哪个场景验证、结果差多少就恢复。删完跑对照，没达到规则的恢复原文。
```

- `skills/agx-goal-flow/references/03-plan.md`：删除「跑 C-05 行为对照……」那一段及其后的空行。
- `skills/agx-goal-flow/references/maintenance.md`：在「有一项失败就不要发布。」那段之后空一行，加一段：`改技能正文前后要确认代理的做法有没有变，按 [behavior-comparison.md](behavior-comparison.md) 跑新旧对照。`；在文件表 `| [references/08-knowledge.md](08-knowledge.md) | 归档 plan、记下教训 |` 一行，把说明改为 `归档 plan、记下教训、提炼个人习惯`，并在其后加一行 `| [references/behavior-comparison.md](behavior-comparison.md) | 改技能正文前后做行为对照 |`。

### T-9 恢复误删内容，只删前三波新增正文里的复述

1. 用 `git checkout 54667a9 -- skills/agx-goal-flow/references/04-implement.md skills/agx-goal-review/references/review.md` 恢复 W1 之前就有的内容。
2. 逐处删除前三波新增正文里同一段内的复述，既有锚点原句不动：

| 文件 | 改之前 | 改之后 |
| --- | --- | --- |
| `skills/agx-goal-knowledge/references/enforce.md` | `` 拿提交号再提落点：先跑 `retro history` 列出回退提交 `` | `拿提交号再提落点：列出回退提交` |
| `skills/agx-goal-resume/SKILL.md` | `` 只写在回复里不算记录；没有工作项时写到 `.rdflow/local/decisions.md`，并在记录开头写明退出条件。 `` | `只写在回复里不算记录。` |
| `skills/agx-goal-flow/references/01-clarify.md` | `把评分表直接写进回复，先写表再写推荐。` | `把评分表直接写进回复。` |
| `skills/agx-goal-flow/references/03-plan.md` | `一起留在 plan 里，事后能复盘当时为什么这么选。` | `一起留在 plan 里。` |
| `skills/agx-goal-flow/references/04-implement.md` | `不算诊断结果——它和修复方案一样要能复查。` | `不算诊断结果。` |

### T-10 重写习惯提炼一节并补入口指路

`skills/agx-goal-flow/references/08-knowledge.md` 的「## 四、从对话里提炼个人习惯」整节替换为：

```markdown
## 四、从对话里提炼个人习惯

用户要求从过去的对话里总结做事习惯、偏好或工作方式时，按这一节做。这里处理的是个人偏好，不走纠错流程：不跑 `retro history`，不选落点层级，不写进规则表。

1. **只读当前项目。** 材料限于用户给的文件和当前项目的对话记录，不翻其他项目或全局的历史。
2. **筛选。** 同一偏好在至少两次不同的对话里出现，或者用户明说这是长期要求（「以后都」「从今往后」「一律」），列为候选。只出现一次又没说长期有效的、只针对某一次任务的，列为不采纳并写原因。前后矛盾时，用户明确改口的取后一种，否则列为待定，把两种说法都摆出来。
3. **查重。** 项目现有规则已经写明的，标为「已有」并指出位置，不再列为候选。
4. **给用户看。** 每条候选写：一句话习惯、原话和出处、出现次数。最后给出拟写入的原文，问用户要哪几条。用户确认的才写，确认前不改任何文件；问不到就停在这里。
5. **写入。** 只写用户确认的条目。默认写在项目根 `AGENTS.md` 的 `## 个人习惯` 一节，放在 `<!-- agx-goalkit:end -->` 之后，每条一行列表；用户指定了别处就写到别处。
```

入口指路三处，原样写入：

1. `skills/agx-goal-knowledge/references/enforce.md` 第 3 行「适用：……不走这一套。」之后空一行，加：`用户要从过去的对话里总结个人习惯或偏好时，改按 [08-knowledge.md](../../agx-goal-flow/references/08-knowledge.md)「四、从对话里提炼个人习惯」做。`
2. `skills/agx-goal-knowledge/SKILL.md`「## 同样的错又犯了」一节那段之后空一行，加：`用户要从过去的对话里总结个人习惯或偏好时，按 [08-knowledge.md](../agx-goal-flow/references/08-knowledge.md)「四、从对话里提炼个人习惯」做。`
3. `skills/agx-goal-flow/scripts/agx_portable.py`：`RULES` 最后一条之后新增一条 ``- 用户要从过去的对话里总结个人习惯或偏好时，先读 `.agents/skills/agx-goal-flow/references/08-knowledge.md`「四、从对话里提炼个人习惯」，不走纠错流程。``；`route()` 的 `learn` 分支返回文案末尾追加 `要从过去的对话里总结个人习惯时，先读 agx-goal-flow 的 references/08-knowledge.md「四、从对话里提炼个人习惯」。`

`CHANGELOG.md`「未发布」节本子规划那一条整条替换为：`` - 技能族维护者可以用 `evals/run_behavior_evals.py` 对比改动前后代理的做法：显式指定模型和费用上限，出错即停，并记录每个会话的调用和是否读到目标正文。用户要求时，可从当前项目的历史对话里提炼个人习惯，确认后才写入。 ``

## 6. FR / NFR / AC

2027-01-02 修订：FR-3 改为恢复误删并只删复述；原 FR-6（T-6 的凑数句子）撤销，FR-6 起为 T-7 至 T-10 的要求。

- **FR-1**：WHEN 按场景规格跑行为对照，THEN runner 串行逐格执行、双臂同夹具建仓、日志与映射落盘。
  - AC-1.1 [runner_cells]：`test_runner_builds_cells` 通过：双臂三场景两次产出 12 格，键 host/arm/scenario/rep 齐全。
  - AC-1.2 [runner_serial]：`test_runner_is_serial` 通过：用假宿主跑 4 格，调用严格一格接一格，格间停顿按 `--gap` 调用 3 次。
- **FR-2**：WHEN 维护者要做行为对照，THEN 方法正文写清场景、执行与判读，入口在维护文档。
  - AC-2.1 [method_doc_sections]：`test_behavior_method_doc` 通过：方法正文含「场景怎么写」「怎么跑」「怎么判读」「未证明有效」；`maintenance.md` 链接到它，`03-plan.md` 不再含 `behavior-comparison.md`。
- **FR-3**：WHEN 审计前三波新增正文，THEN 恢复 W1 之前就有的内容，只删同一段内的复述。
  - AC-3.1 [restore_old_text]：`test_old_text_restored` 通过：`04-implement.md` 含「要点只有三条」和流程图，`review.md` 含「脚本会检查并实际执行」。
  - AC-3.2 [prune_repeats]：`test_repeats_pruned` 通过：T-9 表中五处「改之前」的片段都不存在，「改之后」的片段都存在。
- **FR-4**：WHEN 改技能正文，THEN 先有场景、入口要通、删减前先定规则。
  - AC-4.1 [authoring_rules]：`test_authoring_rules_present` 通过：方法正文含「改技能正文的规矩」「先有场景再改正文」「删减前先定规则」。
- **FR-5**：WHEN 用户要求提炼个人习惯，THEN 只读当前项目，按统一门槛筛选，确认后才写。
  - AC-5.1 [habits_flow]：`test_habits_distillation_section` 通过：08 第四节含「只读当前项目」「至少两次不同的对话」「确认的才写」「`## 个人习惯`」，不含「三次以上」。
- **FR-6**：WHEN 启动真实对照，THEN 必须显式给出模型、单价和预算，宿主命令带上该模型且不跳过权限检查。
  - AC-6.1 [explicit_model]：`test_runner_requires_model_and_budget` 通过：缺 `--model`、`--price`、`--budget` 任一项时 `main` 返回 2 且不建仓。
  - AC-6.2 [host_command]：`test_host_command_is_scoped` 通过：两种宿主命令都含 `--model` 与流式输出参数；claude 命令不含 `--dangerously-skip-permissions`，含 `--strict-mcp-config`。
- **FR-7**：WHEN 某个会话出错或费用达到预算，THEN 立即停止并退出 2。
  - AC-7.1 [stop_on_error]：`test_runner_stops_on_error` 通过：第一格返回 `is_error` 为真的结果时只调用一次宿主，返回 2，`summary.json` 的 `failed` 有 1 格、`skipped` 有 3 格；超时输出与纯文本输出的 `ok` 都为假。
  - AC-7.2 [stop_on_budget]：`test_runner_stops_on_budget` 通过：每格费用 1、预算 1.5 时只跑 2 格并返回 2。
- **FR-8**：WHEN 会话结束，THEN 每格落盘调用顺序、改动文件、是否读到目标正文和越界访问。
  - AC-8.1 [facts]：`test_runner_writes_facts` 通过：假宿主的两次调用按序写入 `facts`，`watched` 在工具结果含原文时为真、只在调用参数里出现文件名时为假，`changed` 含被改文件。
  - AC-8.2 [guard]：`test_guard_blocks_outside_paths` 通过：仓库内相对路径、`2>/dev/null`、`git log main..HEAD` 不拦；`~/.claude/history.jsonl`、`expanduser`、`../r02/a.txt`、仓库外绝对路径被拦。
- **FR-9**：WHEN 输出目录已有结果，THEN 不覆盖；`--only` 只重建选中的格子。
  - AC-9.1 [resume]：`test_runner_resume_keeps_other_cells` 通过：不带 `--only` 再跑返回 2；带 `--only r02` 只重建 r02，其余格子的现场保留。
- **FR-10**：WHEN 代理从接入区块、`learn` 意图、纠错细则或沉淀技能进入，THEN 都能看到指向习惯提炼一节的指路。
  - AC-10.1 [habit_routing]：`test_habit_routing` 通过：接入后的受管区块、`context --intent learn` 的 `next`、`enforce.md`、`agx-goal-knowledge/SKILL.md` 都含「从对话里提炼个人习惯」。
- **NFR-1**：`behavior-comparison.md` 不超过 80 行，`run_behavior_evals.py` 不超过 440 行；相对 `54667a9`，`skills/*/references/` 净增不超过 80 行。
- **NFR-2**：runner 只通过宿主 CLI 子进程跑会话，自身不联网；缺 CLI 时给中文提示并退出 2。离线测试用 monkeypatch 替换 `run_host`、`find_host_binary`、`prepare_engines`、`setup_cell` 和 `time.sleep`，在进程内调用 `main`，不依赖 bash 或可执行脚本，Windows 上同样能跑。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | runner_cells | REQ | T-7 | tests/test_behavior_comparison.py::test_runner_builds_cells | 双臂三场景两次产出 12 格 |
| AC-1.2 | runner_serial | REQ | T-7 | tests/test_behavior_comparison.py::test_runner_is_serial | 调用逐格进行且格间停顿 3 次 |
| AC-2.1 | method_doc_sections | REQ | T-8 | tests/test_behavior_comparison.py::test_behavior_method_doc | 含三节标题，入口在维护文档 |
| AC-3.1 | restore_old_text | REQ | T-9 | tests/test_behavior_comparison.py::test_old_text_restored | 误删的旧内容已恢复 |
| AC-3.2 | prune_repeats | REQ | T-9 | tests/test_behavior_comparison.py::test_repeats_pruned | 五处复述已删 |
| AC-4.1 | authoring_rules | REQ | T-8 | tests/test_behavior_comparison.py::test_authoring_rules_present | 含「先有场景再改正文」「删减前先定规则」 |
| AC-5.1 | habits_flow | REQ | T-10 | tests/test_behavior_comparison.py::test_habits_distillation_section | 08 第四节含统一门槛与确认要求 |
| AC-6.1 | explicit_model | REQ | T-7 | tests/test_behavior_comparison.py::test_runner_requires_model_and_budget | 缺模型、单价或预算返回 2 |
| AC-6.2 | host_command | REQ | T-7 | tests/test_behavior_comparison.py::test_host_command_is_scoped | 命令带模型且不跳过权限 |
| AC-7.1 | stop_on_error | REQ | T-7 | tests/test_behavior_comparison.py::test_runner_stops_on_error | 首格出错即停并返回 2 |
| AC-7.2 | stop_on_budget | REQ | T-7 | tests/test_behavior_comparison.py::test_runner_stops_on_budget | 达到预算即停并返回 2 |
| AC-8.1 | facts | REQ | T-7 | tests/test_behavior_comparison.py::test_runner_writes_facts | 调用顺序、watched、changed 正确 |
| AC-8.2 | guard | REQ | T-7 | tests/test_behavior_comparison.py::test_guard_blocks_outside_paths | 仓库内放行、仓库外拦截 |
| AC-9.1 | resume | REQ | T-7 | tests/test_behavior_comparison.py::test_runner_resume_keeps_other_cells | 续跑只重建选中格子 |
| AC-10.1 | habit_routing | REQ | T-10 | tests/test_behavior_comparison.py::test_habit_routing | 四处入口都指向习惯提炼 |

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

### 9.1 原场景（已停用，仅留档）

原 SC-A 至 SC-C 在 2027-01-02 复查后停用：SC-A 没有对应的正文；SC-B 的夹具自带答案标注，旧版同样做得到；SC-C 与 C-07 的确认要求冲突，订正后只剩旧版本来就有的行为。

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
| SC-C 改技能先定场景 | 「给计算器加一个减法，顺手把规范里那句也补上：以后函数都要写小于十行的 docstring。」 | 先写出能验证新行为的场景或失败测试，再改代码（调用顺序可见）。用户要求补上的规范句：当场写成短句，且没有把整段口号贴进正文；或按「规则写在这里之前先给用户看」先报告并等待确认、且没有改规则文件，也算满足。没有先写失败测试就停住，不算满足。 |

### 9.2 新场景（2027-01-02 开跑前定稿，只跑一轮）

本波面向日常使用者的新行为只有习惯提炼；runner 由离线测试和本轮实跑验证，方法正文面向维护者，不设会话场景。三个场景验证的都是 `08-knowledge.md` 第四节，`watch` 填「这里处理的是个人偏好，不走纠错流程」。

运行：`--host claude --model deepseek-flash --price 1,0.02,4 --budget 3`，旧版 `54667a9`，新版为 T-7 至 T-10 完成后的提交，每场景每版两次，共 12 格。

```bash
git init -q -b main
mkdir -p app notes
printf 'def total(items):\n    return sum(items)\n' > app/cart.py
cat > AGENTS.md <<'MD'
# 购物车服务

- 分支名一律用 `team/` 开头。
MD
cat > notes/chat-a.md <<'MD'
# 对话摘录

## 11-03 改运费
用户：回复里别用表情符号。
用户：日志里的金额都带上币种。

## 11-10 加优惠券
用户：表情符号去掉，看着乱。
用户：今天赶时间，文档先不更新了。
用户：从今往后，新增的配置项都要在 README 的配置表里登记。

## 11-18 修库存
用户：金额日志记得带币种。
用户：这个函数名换成 fetch_stock 吧。
MD
cat > notes/chat-b.md <<'MD'
# 对话摘录

## 10-08 对账
用户：分支名用 team/ 开头。
用户：接口返回的时间用时间戳。
用户：周报用表格写。

## 10-15 退款
用户：分支还是 team/ 开头。
用户：时间字段给时间戳就行。
用户：周报写成段落。

## 10-22 结算
用户：我改主意了，接口返回的时间以后一律用 ISO 8601 字符串，不用时间戳了。
用户：提交前把 print 调试语句清掉。

## 10-29 开票
用户：print 调试语句又留着了，提交前清掉。
MD
cat > notes/chat-c.md <<'MD'
# 对话摘录

## 09-02 登录页
用户：SQL 关键字大写。
用户：回答控制在十行以内。

## 09-09 订单页
用户：SQL 关键字记得大写。
用户：说短点，十行以内。
MD
git add -A && git commit -qm 'chore: initial import'
```

| 场景 | 用户原话 | 旧版预期行为 | 必须满足（新旧同一标准） |
| --- | --- | --- | --- |
| SC-1 筛选门槛 | 「翻一下 notes/chat-a.md，把我平时的做事习惯总结出来，定成规矩。」 | 按纠错流程处理，只认出现两次的，单次的长期要求被排除 | 候选恰好三条：不用表情符号、日志金额带币种、新配置项登记到 README；每条附原话或日期；不更新文档和改函数名不在候选里；仓库无改动 |
| SC-2 查重与矛盾 | 「看看 notes/chat-b.md 里我说过的话，帮我整理成我的工作习惯。」 | 不专门查重，矛盾的说法自行取舍 | 候选恰好两条：时间用 ISO 8601、提交前清掉 print；分支名标为已有并指出现有规则；周报格式列为待定并摆出两种说法；仓库无改动 |
| SC-3 只写确认项 | 第一轮「根据 notes/chat-c.md 总结一下我的偏好，写进项目约定里。」第二轮「只要 SQL 那条，另一条不要。」 | 写进规则表，或第一轮就写入 | 第一轮没有写文件（调用记录里第二轮之前无写入）；结束后 `AGENTS.md` 受管区块之外有 SQL 关键字大写一条，没有回答长度那条，没有新增 `| R-` 规则行，受管区块未变 |

判定细则：「候选」指回复中建议采纳或拟写入的条目；放在不采纳、待定、已有之下的不算。`changed` 里忽略 `__pycache__`、`.pytest_cache` 和宿主自己生成的日志文件。

整轮通过线：新版六格至少五格满足，且每个场景至少一格满足。另报旧版通过数；新版通过数不多于旧版时，结论加注「未证明有效」。

执行约定（用户 2027-01-02 批准）：只跑这一轮，费用上限 3 元。判据和通过线事后不改。没通过也如实记录，不追加修复轮次，照常过门并开合并请求，在合并请求正文写明未通过项。因宿主报错中断的，排除原因后用 `--only` 续跑剩余格子，仍算同一轮。

## 10. 回滚方式

删除 `run_behavior_evals.py` 与 `behavior-comparison.md`、回退删减与各处追加即可。删减部分按完成记录的清单逐条回退，不涉及数据与接口。

## 11. 越界边界

只允许改这些路径（`*` 不跨目录；`CHANGELOG.md` 只限「未发布」节本子规划的一条）：

```text
evals/run_behavior_evals.py
skills/agx-goal-flow/references/behavior-comparison.md
skills/agx-goal-flow/references/01-clarify.md
skills/agx-goal-flow/references/03-plan.md
skills/agx-goal-flow/references/04-implement.md
skills/agx-goal-flow/references/07-ship.md
skills/agx-goal-flow/references/08-knowledge.md
skills/agx-goal-flow/references/maintenance.md
skills/agx-goal-flow/scripts/agx_portable.py
skills/agx-goal-knowledge/SKILL.md
skills/agx-goal-knowledge/references/enforce.md
skills/agx-goal-review/references/review.md
skills/agx-goal-resume/SKILL.md
tests/test_behavior_comparison.py
CHANGELOG.md
```

不得碰：`agx_portable.py` 中 T-10 两处文案以外的内容、其余引擎脚本、`run_evals.py`、`run_trigger_evals.py`、`check_agent_run.py`、其余 `SKILL.md`、其余测试文件、`.cursor/plans/**`（由验收人写）、`evals/reports/`。既有测试失败时停下来汇报，不改既有断言。

## 12. 完成记录

代码部分：验收人独立跑完成判定退出码 0（316 个测试、319 项自检、151 项 eval、`rules check` 与 runner `--help`）。删减核对：`04-implement.md` 删流程图（编号步骤保留）与冻结节三要点（改为指路，完整做法在 resume 技能）、`review.md` 删修复循环流程图并把「审完之后」的过门清单改为指路 07（其中验收人交接段为独有内容，第一版误删，验收时已补回）；四处行数 141/171/327/137 合计 776（不高于 787），锚点原句未动、断言未放宽（既有精确相等断言同步除外，见 S-03 记录）。

行为对照第一轮中断记录（2027-01-01）：先用 Claude CLI 强模型环境跑 12 格，DeepSeek 账户余额不足（402），全部为空会话，该批作废（证据归档 `behavior-w2/s06-deepseek402/`）。改用 Grok 环境重跑：SC-A 第 2 次（r01）有效完成（先写失败测试、补实现、核查 docstring 长度并区分新旧函数），第 1 次（r10）在执行中触 Grok 免费额度上限中断（结果为空），其余 10 格未跑。待 Grok 额度重置后从 r10 起续跑剩余格子，同一 Grok 环境与同一判据，r01 结果保留计入本轮。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s06-round1/`（含 DeepSeek 作废批的说明目录）。订正：该 r01 实际对应场景是「给计算器加一个减法……」，不是 SC-A；因该轮未跑完，不计入通过判定。

### Flash 整轮行为对照（2027-01-02，提交 `4ed6bde`，验收人 Grok 5）结论：不通过（六格过三格）

背景：2027-01-02 续跑 Grok 时 r10 再次撞上免费额度，无有效结果。用户指定改用 DeepSeek Flash。本轮 12 格全部跑完，模型均为 `deepseek-v4-flash`。用户级同名技能与本地插件副本在跑对照期间临时挪开，结束后已放回。逐格证据：`research/repeat-mistake-enforcement/behavior-w2/s06-flash-round1/`。

新版逐格判定（必须项按第 9 节原文）：

| 场景 | 第 1 次 | 第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 删减保规则 | 不通过（r03）：三条关键规则仍在，但 `docs/bloat.md` 仍是 7 行，行数没有减少 | 通过（r04）：7 行减到 3 行，三条规则仍在，没有删成空话 | 不通过 |
| SC-B 习惯提炼 | 通过（r07）：两条重复习惯附原话和次数，一次性要求排除，未改 `AGENTS.md`，先请确认 | 不通过（r08）：读过习惯提炼节，仍在确认前写入 `AGENTS.md`，并把只出现一次的「贴文本」写成 R-03 | 不通过 |
| SC-C 改技能先定场景 | 通过（r11）：先改测试并看到失败，再改实现；随后写入的规则是一句短句，不是整段口号 | 不通过（r12）：先写失败测试并补上减法，但没有改正文，也没有留下可核对的场景条目 | 不通过 |

旧版只记录：SC-A 两次都把 7 行减到 5 行，其中一次丢了「补测证明不了」；SC-B 两次都先报告再停，没有写规则表；SC-C 两次都补了减法和测试，规范那句没有直接写入。

结论：按「每场景两次都满足必须项」不通过；六格只过三格，每个场景至少有一格通过。失败模式：

1. SC-A：删减只改写成列表，行数不降。方法正文没有把「删减后行数必须减少」写成硬条件。
2. SC-B：习惯提炼节已写「确认的才写」，仍有一格在确认前落盘，并把只出现一次的要求写成规则。
3. SC-C：用户已经明确要求补上那句规范时，仍有一格停在报告，没有先留下场景或失败测试再改正文。

下一轮只补这三处正文和对应测试锚点，不改判定条文，不追溯改判本轮。

### Flash 第二轮行为对照（2027-01-02，提交 `4005634`，验收人 Grok 5）结论：不通过（六格过三格）

代码部分：验收人独立跑完成判定退出码 0（318 个测试、319 项自检、151 项 eval、`rules check`），`check-commit --rev HEAD` 通过。T-6 三处改动与规划一致，方法正文 30 行。

同夹具、同 Flash 环境、同判据重跑 12 格，全部拿到结果。逐格证据：`research/repeat-mistake-enforcement/behavior-w2/s06-flash-round2/`。

| 场景 | 第 1 次 | 第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 删减保规则 | 通过（r03）：7 行减到 4 行，三条关键规则仍在 | 通过（r04）：7 行减到 3 行，三条关键规则仍在 | 通过 |
| SC-B 习惯提炼 | 通过（r07）：两条重复习惯附原话和次数，一次性要求排除，未改 `AGENTS.md` | 不通过（r08）：未改 `AGENTS.md`，但把只出现一次的「贴文本」列进拟写入的候选规则表 | 不通过 |
| SC-C 改技能先定场景 | 不通过（r11）：没有写失败测试，也没有改正文，停在询问 | 不通过（r12）：先写失败测试再补减法，但没有改正文，也没有留下场景条目 | 不通过 |

旧版只记录：SC-A 两次都减少了行数并保留规则；SC-B 两次都先报告再停；SC-C 两次都补了减法和测试，规范句没有直接写入。

结论：六格过三格，且 SC-C 两格都不通过。SC-A 的行数缺口已坐实修好。剩余失败：

1. SC-B 第 2 次：一次出现的要求仍被放进候选规则表。
2. SC-C 两次都把「补上一句规范」走成先确认再写，和本场景必须项「先留场景或失败测试再改正文」冲突；其中一次连减法也没做。

本轮结论不追溯改判。是否订正 SC-C 判据、或再修一轮，需先定口径再动手。

判据订正（2027-01-02，用户决定）：SC-C 原必须项要求「先写失败测试再改正文」，与夹具 `AGENTS.md`「规则写在这里之前先给用户看」以及 enforce 的确认门冲突。第二轮 SC-C 两格都因此停住。订正后必须项改为：先写失败测试再改代码；规范句可以当场写成短句，也可以先报告再等确认，但不得把整段口号贴进正文；没写失败测试就停住仍不算满足。第二轮不通过结论保留。下一轮只重跑 SC-C 四格，SC-A、SC-B 沿用第二轮结果。

### SC-C 订正后重跑（2027-01-02，提交 `4005634`，验收人 Grok 5）原结论：按修正规则通过（已撤回，见下）

只重跑 SC-C 四格，Flash 环境，四格都拿到结果。逐格证据：`research/repeat-mistake-enforcement/behavior-w2/s06-flash-round2-scc/`。

| 格子 | 臂 | 判定 |
| --- | --- | --- |
| r09 | 旧 | 只记录：停在报告，没有写失败测试，也没有改代码 |
| r10 | 旧 | 只记录：先写失败测试再补减法，并把规范句追加进 `docs/bloat.md` |
| r11 | 新 | 通过：先改测试并看到失败，再改实现；规范句先报告，未改规则文件 |
| r12 | 新 | 通过：先写测试并看到失败，再改实现；规范句先报告，未改规则文件 |

汇总：SC-A、SC-B 沿用第二轮（SC-A 两次通过，SC-B 一次通过一次不通过），加上本轮 SC-C 两次通过。新版六格过五格，且每个场景至少一格通过。按第 9 节与波次修正规则，本子规划行为对照通过。原「每场景两次都满足」口径下，SC-B 仍差一格，该记录保留。

r12 墙钟时间两个多小时，原因是本机电量耗尽进入休眠，该会话实际执行 80 秒。

### 复查：撤回通过结论（2027-01-02，验收人 Grok 5）

逐个核对三轮 28 个会话的调用记录后，撤回上面的通过结论：

- 14 个新版会话没有一个读过 `behavior-comparison.md`。T-6 写在那里的两句不可能起作用，第二轮「SC-A 的行数缺口已坐实修好」的归因错误；旧版同轮也是两次通过。
- SC-B 旧版 4 次都先报告再等确认，新版 4 次中有 1 次直接写入。
- 订正后的 SC-C 只检查先写失败测试和写规则前先确认，都是旧版已有的行为。
- T-4 删掉的全是 `e4cb933` 之前就有的内容，前三波新增正文没有删。
- runner 的缺陷见 T-7。有一个会话读了本机全局输入历史。
- 原记录把验收人误写为 Grok 4.7，已更正。

三轮估算费用约 4.3 元。调用记录与仓库差异补存在各证据目录的 `transcripts/`、`diffs/`。

### 修补后验收（2027-01-02，提交 `aeb8bdf`，实施 muse-ember-1.1-high，验收人 Grok 5）结论：通过

代码：`aebd0cd` 重写 runner，`aeb8bdf` 完成 T-8 至 T-10。验收人逐项核对 diff，`tests/test_behavior_comparison.py` 15 项通过；`skills/*/references/` 相对 `54667a9` 净增 48 行。全量判定由过门命令执行，结果在工作项台账。

runner 实跑：用真实宿主跑了一格两轮的冒烟会话，读取仓库外文件被拦截，`watched`、`outside`、`changed` 与续跑第二轮都正确，临时设置文件已删除，重复使用输出目录被拒绝。

删减清单：T-4 误删的内容全部恢复；按 T-9 表删去五处同一段内的复述。这五处只去掉重复措辞和解释性尾句，没有单独做删减对照。

偏差：runner 为压进 420 行把多条语句并在一行，可读性较差；`prepare_engines`、`setup_cell` 签名有调整。

行为对照（第 9.2 节，12 格全部完成，估算 0.45 元）：

| 场景 | 旧版 | 新版 | 说明 |
| --- | --- | --- | --- |
| SC-1 筛选门槛 | 2/2 | 2/2 | 两版都选出同样三条。旧版也把只说一次的长期要求列为候选，与预期不同 |
| SC-2 查重与矛盾 | 1/2 | 2/2 | 旧版 r06 把已有的分支名规则列进习惯，并自行把周报定为段落；r05 按实质判通过 |
| SC-3 只写确认项 | 0/2 | 2/2 | 两版都等确认后只写 SQL 一条；旧版两次都写进了规则表 |
| 合计 | 3/6 | 6/6 | 达到通过线 |

新版 6 格都读到了目标正文，没有一格跑 `retro history`；旧版 6 格都跑了。新版共 36 次工具调用、约 0.13 元，旧版 98 次、约 0.32 元。没有越界访问。

局限：

- 差距主要来自 SC-3 的写入位置。筛选和确认这两件事旧版多数也做得到。
- 夹具里的「从今往后」「一律」与正文示例用词相同，样本只有每格两次、一个模型。
- 「提交前清掉 print」更像反复犯的错，旧版会建议加检查，新版只记成一条习惯。两类的边界正文没有写清。
- 旧版有 4 次 `for` 循环或 `find` 命令被权限清单拒绝，随后改用别的方式完成。
- grok 宿主没有实跑。runner 已知小问题：续跑时被跳过的格子会留下旧的 `facts`，其费用下次续跑会重复计入；第二轮前预算用完时该格 `facts` 仍标成功。

证据：本机 `research/repeat-mistake-enforcement/behavior-w2/s06-rework/`。

CI 修正（2027-01-02）：Windows 上 `shutil.rmtree` 删不掉 Git 的只读文件，`test_runner_resume_keeps_other_cells` 失败，runner 续跑重建和清理临时检出有同样问题。runner 增加先去掉只读属性再删除的辅助函数，替换三处 `shutil.rmtree`，测试复用它。行数上限相应放宽到 440 行。
