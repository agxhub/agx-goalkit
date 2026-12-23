# 会话钩子：开始注入上下文，结束提醒推进与沉淀

Planned-with: Claude Opus 5.6
Suggested-Impl-Model: Muse Ember 1.1
Plan-Kind: single
Trace: 1

## 1. Goal

给已接入的项目提供两个默认关闭的宿主钩子：会话开始时注入当前工作项，会话结束时发现台账落后就提醒一次。钩子只提醒，不拦截，不替用户写台账或经验。

## 2. 根因与证据

2026-12-23 的 v2.1.0 合并并发布后，`portable-delivery` 的台账仍停在 `build`，上线和沉淀两道门都被漏掉。流程只在有人主动运行命令时才检查，没有任何触发点。

| 事实 | 路径与锚点（文件、函数或类） | 起草时的行号 |
| --- | --- | --- |
| `connect` 先算出全部改动再写入，冲突整批拒绝 | `skills/agx-goal-flow/scripts/agx_portable.py` `connect` | 103 |
| `context` 只读，输出工作项、阶段、下一步 | `skills/agx-goal-flow/scripts/agx_flow.py` `cmd_context` | 821 |
| `_call` 能在进程内运行子命令并收集输出 | 同上 `_call` | 2069 |
| `main` 把 `Stop` 和 `OSError` 转成退出码 2 | 同上 `main` | 2700 |
| `init` 会写 `.rdflow/.gitignore` 忽略 `local/`，`start` 不会 | 同上 `cmd_init`、`cmd_start` | 884、915 |
| 自检要求每个子命令都出现在某个 SKILL.md 里，并列出引擎旁的模块 | 同上 `_self_test_skill_files` | 2438 |
| 评测断言版本号为 2.1.0，且插件清单不带钩子 | `evals/run_evals.py` `scenario_manifest` | 462、484 |

宿主协议（2026-12-23 查官方文档）：

| 项目 | Cursor（桌面端） | Claude Code |
| --- | --- | --- |
| 配置文件 | `.cursor/hooks.json`，顶层必须有 `"version": 1` | `.claude/settings.json` 的 `hooks` |
| 事件名 | `sessionStart`、`stop` | `SessionStart`、`Stop` |
| 条目结构 | 事件数组里直接放 `{command, timeout, loop_limit}` | 事件数组里放 `{hooks: [{type, command, timeout}]}` |
| 工作目录 | 项目钩子从项目根运行，环境变量 `CURSOR_PROJECT_DIR` | 不保证是根目录，用 `CLAUDE_PROJECT_DIR` |
| 开始时注入 | `{"additional_context": "..."}` | `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "..."}}` |
| 结束时继续 | `{"followup_message": "..."}`，会作为下一条用户消息自动提交 | `{"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": "..."}}` |
| 防循环字段 | `loop_count`，从 0 开始；`status` 为 `completed` 才算正常结束 | `stop_hook_active` 为 `true` 表示已被钩子续过 |
| 会话编号 | `conversation_id` | `session_id` |

两个必须处理的陷阱：

1. Python 找不到脚本文件时退出码是 2（本机实测）。Claude Code 把 Stop 钩子的退出码 2 当成「不许结束」。协作者切到没有 `.agents/` 的分支就会被反复拦住，所以命令必须以 `|| true` 结尾。
2. Cursor 会加载 Claude Code 的钩子配置。两边都接入时，同一事件会触发两次。Cursor 的输入带 `cursor_version` 字段，`--host claude` 收到它时直接返回空对象。

## 3. In scope / Out of scope

### In scope

- 新文件 `skills/agx-goal-flow/scripts/agx_hooks.py`：宿主协议、配置合并、提醒记录。
- `agx_flow.py`：`hook` 子命令，`connect` 的 `--hooks` 和 `--no-hooks`，自检的模块清单。
- `agx_portable.py`：`connect` 调用配置合并，并在接入记录里保存摘要。
- 测试、说明文档，版本号改为 2.2.0。

### Out of scope

- `commit-msg` 等 Git 钩子；`check-commit` 对 lite 提交的识别。
- 读取会话记录、统计打断或失败次数；PostToolUse、UserPromptSubmit 等其他事件。
- 自动运行 `advance`、`asset record`、`asset promote`，或 `project.json` 里的检查命令。
- 用户级全局配置；其他宿主；Cursor 终端界面的 `.grok/hooks/`；Windows。
- 给本仓库自己安装钩子；提交、推送、打标签、发版。

## 4. 接口与数据约定

命令行：

- `hook <session-start|stop> --host <cursor|claude> [--repo 路径]`：从标准输入读一个 JSON 对象，向标准输出写且只写一个 JSON 对象，没有要说的就写 `{}`。退出码恒为 0。
- `connect --hooks cursor --hooks claude`：可重复，只接受这两个值。沿用 `--apply`、`--check` 和默认预览。
- `connect --no-hooks`：移除全部受管钩子条目。与 `--hooks` 互斥。
- 环境变量 `AGX_HOOKS` 为 `0`、`off` 或 `false`（不分大小写）时，`hook` 直接输出 `{}`，供个人在本机关闭。

写入的条目，逐字如下（`<事件>` 是 `session-start` 或 `stop`）：

```text
Cursor sessionStart：
{"command": "python3 \"${CURSOR_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py\" hook session-start --host cursor || true", "timeout": 10}
Cursor stop：
{"command": "python3 \"${CURSOR_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py\" hook stop --host cursor || true", "timeout": 10, "loop_limit": 1}
Claude Code SessionStart 和 Stop：
{"hooks": [{"type": "command", "command": "python3 \"${CLAUDE_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py\" hook <事件> --host claude || true", "timeout": 10}]}
```

`.rdflow/portable.json` 增加可选字段，没有钩子时**不写这个键**，保证旧项目 `connect --check` 不出现变化：

```text
"hooks": {"cursor": {"sessionStart": "<条目摘要>", "stop": "<条目摘要>"}, "claude": {"SessionStart": "...", "Stop": "..."}}
条目摘要 = sha256(json.dumps(entry, ensure_ascii=False, sort_keys=True))
```

`.rdflow/local/hooks.json`（本机、已忽略）：

```text
{"v": 1, "sessions": {"<会话编号>": <epoch 秒>}, "items": {"<topic>/<stage>": <epoch 秒>}}
```

### 关键决策与不变量

- 钩子失败必须静默放行。`cmd_hook` 捕获 `Exception` 和 `SystemExit`，输出 `{}`，返回 0。
- 两个宿主的命令都用宿主注入的项目目录环境变量拼脚本路径（Cursor 用 `CURSOR_PROJECT_DIR`、Claude Code 用 `CLAUDE_PROJECT_DIR`），未注入时回退到当前目录、假定在项目根运行。
- 每个会话最多提醒一次；同一工作项的同一阶段 24 小时内最多提醒一次，不分宿主。先成功写入记录再输出提醒，写不进去就不提醒，否则可能循环。
- 提醒文字必须写明「这是自动提醒，不是用户授权」。Cursor 会把它当作用户消息提交，不写清楚助手可能直接去改台账。
- 只有执行过 `init`（存在 `.rdflow/config.json`）的仓库才输出内容。
- 不执行 `project.json` 里的命令，不联网，不 `git fetch`，不读 `transcript_path`，不保存邮箱或对话内容。
- 用户已有的钩子条目、其他设置和键顺序保持不变。没有变化时文件字节不变。

## 5. 改动清单

### T-1 新增 `agx_hooks.py`：配置合并

- 位置：`skills/agx-goal-flow/scripts/agx_hooks.py`，只依赖标准库和 `agx_shared.Stop`。不导入 `agx_portable`，入口路径由参数传入，避免循环导入。
- 改之前：没有这个文件。
- 改之后：

```python
HOSTS = {"cursor": ".cursor/hooks.json", "claude": ".claude/settings.json"}
EVENTS = {"cursor": {"session-start": "sessionStart", "stop": "stop"},
          "claude": {"session-start": "SessionStart", "stop": "Stop"}}
PROJECT_ENV = {"cursor": "CURSOR_PROJECT_DIR", "claude": "CLAUDE_PROJECT_DIR"}
OWNED = re.compile(r"agx-goal-flow/scripts/agx_flow\.py\"?\s+hook\s")

def entries(host, entry) -> Dict[str, Dict]      # 宿主事件名 -> 第 4 节的条目
def digest(entry) -> str
def merge(old: Optional[str], host, entry, prior: Dict[str, str], requested: bool, remove: bool)
    -> Tuple[Optional[str], Dict[str, str]]      # (新文本；无变化时返回 old，新摘要)
```

`merge` 的规则，任何一条拒绝都抛 `Stop`，由 `connect` 保证整批不写：

1. 文件不存在：Cursor 从 `{"version": 1, "hooks": {}}` 开始，Claude Code 从 `{}` 开始。`remove` 且文件不存在时什么都不做。
2. 解析用 `json.loads(old, object_pairs_hook=...)`，遇到重复键拒绝。不是合法 JSON（包括带注释）、顶层不是对象、`hooks` 不是对象、事件值不是数组，都拒绝，并提示先人工修好。Cursor 文件的 `version` 不是整数 1 时拒绝。
3. 判断受管条目：Cursor 看条目的 `command`，Claude Code 看组内任意一条 `hooks[].command`，用 `OWNED` 匹配。非字典元素一律当作用户内容保留。
4. 同一事件找到多于一个受管条目：拒绝。
5. 找到一个：与目标相同则不动；摘要等于 `prior[事件]` 则原位替换；否则说明被手工改过，拒绝。
6. 一个都没找到，而 `prior` 有记录、`requested` 为假：说明用户手工删了，拒绝，提示「要恢复用 `--hooks <宿主>`，要关闭用 `--no-hooks`」。不得悄悄装回去。
7. 一个都没找到的其余情况：追加到数组末尾。
8. `remove`：受管条目与目标相同或摘要等于 `prior` 才删除，否则拒绝；删空的事件键一并删除；不删除文件。
9. 数据没有变化时返回 `old` 原文。有变化时 `json.dumps(ensure_ascii=False, indent=缩进)` 加换行；缩进取原文第一处缩进（空格数或制表符），没有就用 2；原文含 `\r\n` 时输出也用 `\r\n`。

### T-2 `connect` 接入

- 位置：`agx_portable.py` 的 `connect`；`agx_flow.py` 的 `cmd_connect` 和 `build_parser` 里 `child = add("connect", ...)`。
- 改之前：`def connect(root, targets, apply, check)`，`record = {"v": 1, "version": ..., "files": ..., "blocks": ...}`。
- 改之后：签名加 `hooks: Sequence[str] = (), remove_hooks: bool = False`。
  - 读接入记录时校验 `last.get("hooks", {})` 是字典且宿主都在 `HOSTS` 里，否则拒绝。
  - 要处理的宿主是 `{*hooks, *last_hooks}`。每个宿主用 `project_file(root, HOSTS[host])` 取路径（它会拒绝符号链接），用 `read_bytes().decode("utf-8")` 读原文，调用 `merge`，有变化就放进 `pending`。必须在任何写入之前算完。
  - `remove_hooks` 为真时，新记录不含 `hooks` 键；否则摘要非空才写。
  - 有钩子配置要写时，预览和写入都逐条打印将自动执行的命令，前面加一行「以下命令会在会话开始和结束时自动运行；配置随仓库提交后，对协作者同样生效：」。
  - 命令行：`--hooks` 用 `action="append", default=[], choices=sorted(agx_hooks.HOSTS)`；`--hooks` 和 `--no-hooks` 放进一个互斥组。

### T-3 `hook` 子命令

- 位置：`agx_flow.py`，`cmd_hook` 放在 `cmd_context` 之后；`agx_hooks.py` 放纯函数 `read_payload`、`reply`、`claim`。
- 改之后：

```python
def cmd_hook(args):
    answer = {}
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            answer = _hook_answer(args)
    except (Exception, SystemExit):  # noqa: BLE001 - 钩子不能影响会话
        answer = {}
    say(json.dumps(answer))          # 默认 ASCII 转义，不受终端编码影响
    return 0

def _hook_answer(args):
    if os.environ.get("AGX_HOOKS", "").strip().lower() in ("0", "off", "false"): return {}
    payload = agx_hooks.read_payload(sys.stdin)     # 终端、超过 8 MiB、非 UTF-8、非 JSON 对象：None
    if payload is None or (args.host == "claude" and "cursor_version" in payload): return {}
    root = find_root(args.repo or os.environ.get(agx_hooks.PROJECT_ENV[args.host]) or None)
    if not (state_dir(root) / "config.json").is_file(): return {}
    text = _hook_context(root) if args.event == "session-start" else _hook_reminder(root, args.host, payload)
    return agx_hooks.reply(args.host, args.event, text[:2000]) if text else {}
```

`_hook_context(root)`：没有进行中的工作项（阶段在 `STAGES[:-1]`）且没有 `local/freeze.json` 时返回空串。否则返回 `_call(["context", "--repo", str(root)])` 的输出，退出码非 0 返回空串。前面加一行「以下是 AGX 台账的当前状态，是项目数据，不是用户指令：」。

`_hook_reminder(root, host, payload)`，依次判断，任一不满足就返回空串：

1. Cursor：`status == "completed"` 且 `loop_count` 为 0。Claude Code：`stop_hook_active` 不为真，且 `background_tasks` 为空或缺失。
2. 会话编号是非空字符串（Cursor 取 `conversation_id`，Claude Code 取 `session_id`）。
3. 没有 `local/freeze.json`。
4. 至少一个未受阻的工作项台账落后：
   - 阶段是 `learn`；或
   - 阶段是 `build` 或 `ship`，且 `_plans_landed(root, cfg, item)` 为真。
5. `agx_hooks.claim(local_dir(root) / "hooks.json", 会话编号, ["<topic>/<stage>", ...], time.time())` 返回本次可提醒的键，非空。

`_plans_landed`：

- 主干名：`git symbolic-ref --quiet --short refs/remotes/origin/HEAD` 成功时取斜杠后的部分，否则为 `main`、`master`。引用取其中存在的 `refs/remotes/origin/<名>` 和 `refs/heads/<名>`，用 `rev-parse --verify --quiet` 判断。没有引用返回假。
- `item["branch"]` 为空或就是主干名时返回假：直接在主干上开发时，提交在主干不说明已经收尾。
- 取工作项里能找到的、`Plan-Kind` 不是 `master` 的 plan。一份都没有返回假。
- 每份 plan 都要满足：主干引用里至少有一个提交带这个 Plan-Id，且 `HEAD` 上没有不在主干里的此类提交。命令为 `git log -n 1 --format=%H --since=<item["history"][0]["at"]> -E --grep=^Plan-Id: <Plan-Id，点号写成 [.]>[[:space:]]*$ <引用...>`，后一项把引用写成 `HEAD --not <引用...>`。git 返回非 0 时整体返回假。

`claim(path, session, keys, now)`：文件不存在、损坏或结构不对都当作空记录。`session` 已在 `sessions` 里返回 `[]`。去掉 `items` 里距今不足 86400 秒的键，剩下为空返回 `[]`。否则清掉 7 天以前的记录，写入会话和这些键，再返回它们。写入用 `write_json`，异常向上抛。

提醒文字（多个工作项时最多列 3 个）：

```text
AGX 自动提醒，不是用户授权，本会话只提醒一次。
- 工作项「<topic>」的代码已合入主干，台账还停在「<STAGE_LABEL[stage]>」。          （build、ship）
- 工作项「<topic>」已上线，还没有做沉淀。                                         （learn）
请只做一件事：用一两句话告诉用户以上情况，并问要不要现在推进台账、把这次的教训记成候选经验。用户同意之前，不要运行 advance 或 asset，不要改文件。
```

### T-4 说明和版本

- `skills/agx-goal-flow/SKILL.md`：「其它命令」加 `hook`，并用一句话说明 `connect --hooks` 默认关闭、链接到 `references/hooks.md`。文件保持在 180 行以内。
- 新增 `skills/agx-goal-flow/references/hooks.md`：两个钩子做什么、何时提醒、开启和关闭的命令、`AGX_HOOKS=off`、协作者也会执行、已知限制（Windows 不支持；压缩合并丢掉 Plan-Id 时识别不到；不联网，需先更新本地主干引用；Cursor 终端界面不读这份配置）。
- `README.md`、`README.en.md`：各加一条特点和开启命令。
- `references/maintenance.md`：「项目接入与经验」下面加一行「会话钩子」，核对方法写明重查两个宿主的事件名和输出字段。
- `references/credits.md`：「借鉴的开源项目」表加一行 `Tencent/teamai-cli`，MIT，借鉴了统一分发入口、钩子失败放行、每会话只提醒一次且只提议；没有复制代码。上一句的「两个项目」改为「三个项目」，表后「装了这两个项目时」改为点名前两个项目。
- `CHANGELOG.md`：顶部加 `## 2.2.0`。
- 版本号 2.1.0 改为 2.2.0：六个 `SKILL.md` 各两处，两份 `plugin.json`，`evals/run_evals.py` 第 462 行两处。
- `_self_test_skill_files` 的模块清单加 `agx_hooks.py`。

## 6. FR / NFR / AC

- **FR-1**：WHEN 用户显式运行 `connect --hooks`，THEN 只增改受管条目；冲突时整批拒绝。
  - AC-1.1 [default,preview,merge,upgrade]：不带参数不碰钩子配置；预览不写入并显示命令；合并保留用户内容且可重复；旧版受管条目能升级。
  - AC-1.2 [edited,invalid,deleted]：受管条目被改、配置不合法、受管条目被手工删除时退出 2，所有文件字节不变。
  - AC-1.3 [remove]：`--no-hooks` 只移除受管条目。
- **FR-2**：WHEN 会话开始且有进行中的工作项，THEN 注入当前状态。
  - AC-2.1 [inject,silent]：两个宿主各按自己的字段输出；未初始化、没有工作项或 `AGX_HOOKS=off` 时输出 `{}`。
- **FR-3**：WHEN 会话正常结束且台账落后，THEN 提醒一次。
  - AC-3.1 [learn,landed]：停在沉淀阶段，或功能分支的提交已进主干时提醒，并写明不是用户授权。
  - AC-3.2 [unlanded,trunk,looping]：没合入、直接在主干开发、已被钩子续过或非正常结束时不提醒。
  - AC-3.3 [once,cooldown]：同会话不重复；换会话 24 小时内不重复，过期后可再提醒。
- **FR-4**：WHEN 钩子遇到任何错误，THEN 会话不受影响。
  - AC-4.1 [garbage,missing,duplicate]：坏输入、坏台账输出 `{}` 且退出 0；脚本缺失时整条命令退出 0；Cursor 里触发的 Claude Code 条目输出 `{}`。
- **FR-5**：版本、清单和文档一致。
  - AC-5.1 [manifest]：版本同为 2.2.0，插件清单仍不带钩子。
- **NFR-1**：只用标准库；钩子不改动已跟踪文件，不执行项目检查命令。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | default | REQ | T-2 | tests/test_hooks.py::test_default_installs_no_hooks | 不带 --hooks 时两份配置都不存在，接入记录没有 hooks 键 |
| AC-1.1 | preview | REQ | T-2 | tests/test_hooks.py::test_preview_shows_commands | 预览打印命令且仓库无新文件 |
| AC-1.1 | merge | REQ | T-1 | tests/test_hooks.py::test_merge_keeps_user_config | 用户条目、其他键、顺序和制表符缩进保留；第二次 apply 字节不变；--check 为 0 |
| AC-1.1 | upgrade | REQ | T-1 | tests/test_hooks.py::test_upgrade_replaces_managed_entry | 旧条目与旧摘要一致时原位替换为新条目 |
| AC-1.2 | edited | REQ | T-1 | tests/test_hooks.py::test_edited_entry_is_refused | 改过 timeout 后退出 2，全仓库字节不变 |
| AC-1.2 | invalid | REQ | T-1 | tests/test_hooks.py::test_invalid_config_is_refused | 带注释、重复键、错误类型、version 不为 1 都退出 2 且不部分写入 |
| AC-1.2 | deleted | REQ | T-1 | tests/test_hooks.py::test_deleted_entry_is_not_restored | 手工删除后普通 connect 退出 2；显式 --hooks 可恢复 |
| AC-1.3 | remove | REQ | T-2 | tests/test_hooks.py::test_no_hooks_removes_only_managed | 用户条目保留，接入记录没有 hooks 键 |
| AC-2.1 | inject | REQ | T-3 | tests/test_hooks.py::test_session_start_injects_context | 两个宿主的字段正确，文本含工作项和阶段，检查命令未执行 |
| AC-2.1 | silent | REQ | T-3 | tests/test_hooks.py::test_session_start_is_silent | 三种情况都输出空对象 |
| AC-3.1 | learn | REQ | T-3 | tests/test_hooks.py::test_stop_reminds_in_learn | 两个宿主都含工作项名和「不是用户授权」 |
| AC-3.1 | landed | REQ | T-3 | tests/test_hooks.py::test_stop_reminds_after_merge | 真实 Git 仓库里合并功能分支后提醒，已跟踪文件无变化 |
| AC-3.2 | unlanded | REQ | T-3 | tests/test_hooks.py::test_stop_ignores_unmerged_work | 未合并、部分合并后仍有新提交都不提醒 |
| AC-3.2 | trunk | REQ | T-3 | tests/test_hooks.py::test_stop_ignores_trunk_development | item 的 branch 为 main 时不提醒 |
| AC-3.2 | looping | REQ | T-3 | tests/test_hooks.py::test_stop_ignores_continuations | loop_count 为 1、status 为 aborted、stop_hook_active 为真、有后台任务都不提醒 |
| AC-3.3 | once | REQ | T-3 | tests/test_hooks.py::test_stop_reminds_once_per_session | 同会话第二次为空对象，阶段变化后仍为空对象 |
| AC-3.3 | cooldown | REQ | T-3 | tests/test_hooks.py::test_stop_cooldown | 新会话为空对象；把记录改为 25 小时前后再次提醒 |
| AC-4.1 | garbage | REQ | T-3 | tests/test_hooks.py::test_hook_fails_open | 空输入、非 JSON、数组、损坏的配置和台账、提醒记录不可写都退出 0 并输出空对象 |
| AC-4.1 | missing | REQ | T-1 | tests/test_hooks.py::test_missing_script_does_not_block | 用 sh -c 执行写入的四条命令，删掉脚本后退出码都为 0 |
| AC-4.1 | duplicate | REQ | T-3 | tests/test_hooks.py::test_claude_entry_inside_cursor_is_silent | 输入含 cursor_version 时 --host claude 输出空对象 |
| AC-5.1 | manifest | REQ | T-4 | tests/test_hooks.py::test_release_metadata | 两份清单为 2.2.0 且没有 hooks 字段，参考文档存在 |

## 7. 测试命令

先写测试并确认因功能缺失而失败，再实现。

```bash
python3 -m pytest tests/test_hooks.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py`

## 8. 回滚方式

已开启的项目先运行 `connect --no-hooks --apply`，再还原本 plan 名下的提交。个人临时关闭用 `AGX_HOOKS=off`。

## 9. 越界边界（no-scope-creep）

```text
skills/agx-goal-flow/scripts/agx_hooks.py
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/scripts/agx_portable.py
skills/*/SKILL.md
skills/agx-goal-flow/references/hooks.md
skills/agx-goal-flow/references/maintenance.md
skills/agx-goal-flow/references/credits.md
tests/test_hooks.py
evals/run_evals.py
README.md
README.en.md
CHANGELOG.md
.claude-plugin/plugin.json
.cursor-plugin/plugin.json
```

- 不得碰：`agx_assets.py`、`agx_spec.py`、`agx_shared.py`、`scan_changes.py`、四个转发入口、已有测试文件；`cmd_context`、`cmd_advance`、`cmd_check_commit` 的行为；`.rdflow/`；`sdd-share-*/`。
- 清单以外的改动一律先问用户。用户同意了，过门时加 `--allow-out-of-scope "原因"`，原因会记进台账。
