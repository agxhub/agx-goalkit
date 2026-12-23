# Git commit-msg 提交说明校验钩子

Planned-with: Gemini Neon
Suggested-Impl-Model: Muse Ember 1.1
Plan-Kind: single
Trace: 1

**起草时核对过的仓库状态：** `feat/commit-msg-hook`（基于 `main` 提交 `b3cea6d`），2026-12-23。下文行号是起草时的行号。实施时目标行已经移动的，以锚点代码为准，不要按旧行号整段替换。

---

## 1. Goal

为 `agx_flow.py` 增加 `check-commit --hook --file <path>` 实时提交说明校验模式和 `git-hook` 本机 Git `commit-msg` 钩子管理命令，使不合规的 `git commit` 在入口即被拦截，同时兼容精简提交、Git 自动生成提交、已有 shell 钩子与 worktree，且不污染随仓库提交的 `.rdflow/portable.json`。

## 2. 根因与证据

对应需求简报：`research/commit-msg-hook/brief.md`（已确认 `Q-1`、`Q-2`）。

| 事实 | 路径与锚点（文件、函数或类） | 起草时的行号 |
| --- | --- | --- |
| `check_message` 已有标题、正文两段、trailer 白名单/顺序/模型、AI 署名、密钥扫描与禁用词校验，但未处理 Git 剪刀线、单 `#` 注释行、Merge/fixup 等自动提交与按类型自动放宽 | `skills/agx-goal-flow/scripts/agx_flow.py`：`NO_AC_TYPES`、`check_message` | 150–160, 499–553 |
| `cmd_check_commit` 支持 `--file`/`--plan`/`--range`/`--rev`/`--lite`，未 `init` 时 `load_config` 会直接抛 `Stop` | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_check_commit` | 1417–1458 |
| `cmd_hook` 已约定 `AGX_HOOKS` 环境变量取 `0`/`off`/`false`（不分大小写）时跳过钩子 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_hook` | 871–890 |
| `agx_hooks.py` 已有 `digest`、`merge` 等受管配置与冲突检测逻辑，可复用其风格放置 Git `commit-msg` 钩子的受管块合并/移除/校验函数 | `skills/agx-goal-flow/scripts/agx_hooks.py`：`digest`、`merge` | 25–176 |
| `self-test` 校验每个 `build_parser()` 子命令必须出现在技能族某份 `SKILL.md` 中，且六份 `SKILL.md` 与两份 `plugin.json` 版本号一致 | `skills/agx-goal-flow/scripts/agx_flow.py`：`_self_test_skill_files`、`build_parser` | 2600–2795 |
| `evals/run_evals.py` 与 `tests/test_hooks.py` 断言双插件清单和六份 `SKILL.md` 的当前版本号，且清单不含 `hooks` 字段 | `evals/run_evals.py`、`tests/test_hooks.py`：`test_release_metadata` | 462, 745–755 |

## 3. In scope / Out of scope

### In scope

- `skills/agx-goal-flow/scripts/agx_hooks.py`：新增本机 Git `commit-msg` 受管块生成、解析、合并、移除与校验函数，以及 `.rdflow/local/git-hooks.json` 读写辅助。
- `skills/agx-goal-flow/scripts/agx_flow.py`：
  - 新增 `clean_commit_hook_message` 与 `GIT_AUTO_COMMIT_RE` / `SCISSOR_RE`；
  - `check-commit` 增加 `--hook` 选项，在钩子模式下支持 `AGX_HOOKS=off` 放行、未 `init` 放行、剪刀线与单 `#` 注释清理、Git 自动提交放行、`NO_AC_TYPES` 自动精简校验、疑似密钥退出码 3；
  - 新增 `git-hook` 子命令（默认预览、`--apply`、`--check`、`--remove`）；
  - `_self_test` 不破坏现有断言，并覆盖所有子命令。
- `skills/agx-goal-flow/references/hooks.md`、`skills/agx-goal-flow/SKILL.md`、`skills/agx-goal-commit/SKILL.md`、`skills/agx-goal-commit/references/commit.md`：补充 `git-hook` 与 `check-commit --hook` 说明（注意 `agx-goal-flow/SKILL.md` 保持 < 180 行）。
- 版本号从 `2.2.0` 升级至 `2.3.0`：六份 `skills/*/SKILL.md`（每份 2 处）、`.cursor-plugin/plugin.json`、`.claude-plugin/plugin.json`、`evals/run_evals.py`、`tests/test_hooks.py`、`CHANGELOG.md`（顶部增加 `## 2.3.0`）。
- `tests/test_git_hooks.py`：新增端到端与边界单元测试覆盖全部 FR/NFR/AC。

### Out of scope

- 不改动 `.rdflow/portable.json` 结构，不改动 `connect` 命令行为。
- 不设置、不修改、不覆盖 `core.hooksPath`。
- 不实现 `pre-push` 或除 `commit-msg` 以外的其它 Git 钩子。
- 不改动 `.cursor-plugin/plugin.json` 和 `.claude-plugin/plugin.json` 中除 `version` 以外的字段（继续保持无 `hooks`、无 `mcp`）。
- 不改动未传 `--hook` 时 `check-commit` 的既有行为与输出格式。

## 4. 接口与数据约定

### C-1：`check-commit --hook` 运行时契约

- CLI 形态：`python3 <entry> check-commit [--repo <dir>] --hook --file <msg_file>`
- 参数约束：
  - `--hook` 必须搭配 `--file`；未传 `--file` 或与 `--lite` / `--plan` / `--range` / `--rev` 同时使用时，抛 `Stop`（退出码 1）。
- 放行规则（静默，无输出，退出码 0）：
  1. 环境变量 `AGX_HOOKS`（`.strip().lower()`）为 `"0"`、`"off"` 或 `"false"`。
  2. `state_dir(root) / "config.json"` 不存在（仓库未执行过 `init`）。
  3. 经 `clean_commit_hook_message` 清理后，首行匹配 `GIT_AUTO_COMMIT_RE = re.compile(r'^(?:Merge |Revert "|fixup! |squash! |amend! )')`。
- 清理规则（`clean_commit_hook_message(raw: str) -> str`）：
  1. 将 `\r\n` 规范化为 `\n`。
  2. 遇到 Git 剪刀线 `SCISSOR_RE = re.compile(r"^# -+ >8 -+\s*$")` 时，丢弃该行及其后全部内容（避免 `git commit -v` 的 diff 干扰正文检查或密钥扫描）。
  3. 忽略单 `#` 注释行（`line.startswith("#") and not line.startswith("##")`），完整保留 `## What & Why`、`## Requirements` 等 `##` 段落标题。
  4. 去除每行尾空白及首尾空行。
- 精简类型识别（对应 `Q-1`）：
  - 用 `TITLE_RE.match(title)` 提取 `commit_type`。
  - `auto_lite = commit_type in NO_AC_TYPES`（即 `docs`、`chore`、`style`、`ci`、`build`、`revert`）。
  - 调用 `check_message(cleaned, cfg, lite=auto_lite)`：
    - `NO_AC_TYPES` 允许省略 `## What & Why` 和 `## Requirements`（写或不写 `## What & Why` 均允许），但仍强制校验英文标题、标题长度、标题下空行、trailer 白名单/顺序/`Impl-Model`/`Made-with`、AI 署名禁令、疑似密钥、禁用词。
    - 其余类型（`feat`、`fix`、`refactor`、`perf`、`test` 及无效/缺失类型）要求完整格式。
- 退出码与输出：
  - 通过：无输出，退出码 `0`。
  - 命中疑似密钥（任一错误以 `"疑似密钥"` 开头）：打印问题清单，退出码 `3`。
  - 其它校验失败：打印问题清单，退出码 `2`。

### C-2：`git-hook` 本机钩子管理契约（对应 `Q-2`）

- CLI 形态：`python3 <entry> git-hook [--repo <dir>] [--apply | --check] [--remove]`
  - 默认（无 `--apply`/`--check`/`--remove`）：只读预览安装结果，不写文件，退出码 `0`。
  - `--apply`：安装或原地更新受管块，并确保钩子文件具备可执行位，退出码 `0`。
  - `--remove`：只读预览移除结果，不写文件，退出码 `0`。
  - `--remove --apply`：移除受管块；若删除后只剩空内容或仅有 `#!/bin/sh` 声明行与空白，则删除钩子文件；否则保留用户原有脚本与权限，退出码 `0`。
  - `--check`：只读核对（不能与 `--remove` 同时使用，冲突抛 `Stop`）。已安装、具备可执行权限且受管块与当前版本一致返回 `0`；未安装、无执行权限、版本过期或存在冲突/受 `core.hooksPath` 阻止返回 `2`。
- 目标路径解析：
  - 必须先 `require_git(root)`。
  - 先检查 `git(root, "config", "--get", "core.hooksPath")`：若返回码为 0 且输出非空，一律拒绝（提示用户手工在该目录的 `commit-msg` 钩子中调用 `check-commit --hook --file "$1"`；预览/`--apply`/`--remove` 抛 `Stop` 退出 1，`--check` 输出原因并返回 `2`）。
  - 使用 `git(root, "rev-parse", "--git-path", "hooks/commit-msg")` 解析钩子文件路径（相对路径以 `root` 为基准解析），天然兼容普通仓库与 Git worktree。
  - 若目标路径是符号链接（`hook_path.is_symlink()`），拒绝读写并抛 `Stop`。
- 入口脚本前置检查：
  - 安装（默认预览、`--apply`）前，要求仓库内存在 `.agents/skills/agx-goal-flow/scripts/agx_flow.py` 或 `skills/agx-goal-flow/scripts/agx_flow.py` 之一；两者皆不存在时抛 `Stop` 提示先运行 `connect --apply`。
- 受管块内容与标记：
  - 开始标记：`# agx-goalkit:commit-msg:start`
  - 结束标记：`# agx-goalkit:commit-msg:end`
  - 块内容（POSIX `/bin/sh`，无用户本机绝对路径）：
    ```sh
    # agx-goalkit:commit-msg:start
    _agx_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
    _agx_entry="$_agx_root/.agents/skills/agx-goal-flow/scripts/agx_flow.py"
    if [ ! -f "$_agx_entry" ] && [ -f "$_agx_root/skills/agx-goal-flow/scripts/agx_flow.py" ]; then
      _agx_entry="$_agx_root/skills/agx-goal-flow/scripts/agx_flow.py"
    fi
    if [ -f "$_agx_entry" ]; then
      python3 "$_agx_entry" check-commit --repo "$_agx_root" --hook --file "$1" || exit $?
    fi
    # agx-goalkit:commit-msg:end
    ```
- 已有钩子兼容性与冲突保护：
  - 若已有钩子非空且首行以 `#!` 开头，但不是 POSIX shell 解释器（匹配 `^#!\s*(?:/usr/bin/env\s+(?:sh|bash|zsh|dash|ksh)|/(?:usr/)?bin/(?:sh|bash|zsh|dash|ksh))(?:\s|$)`），拒绝自动合并并抛 `Stop`。
  - 标记成对性校验：缺失其中一个、顺序颠倒或出现多次时抛 `Stop`。
  - 本机摘要文件：`.rdflow/local/git-hooks.json`，格式 `{"v": 1, "hooks": {"commit-msg": "<sha256>"}}`（位于 `.rdflow/local/`，不写入 `.rdflow/portable.json`）。
  - 若已存在受管块，其 SHA-256 既不等于当前块也不等于 `git-hooks.json` 记录的旧摘要，则判定为手工修改，安装更新与移除均抛 `Stop` 拒绝覆盖/删除。
  - 若已有非空 shell 钩子且无受管块：在末尾追加受管块（保留原行尾风格 `\r\n` 或 `\n`），保留原权限并确保属主可执行位（`mode | stat.S_IXUSR`）；新建文件时加 `#!/bin/sh\n` 并设权限 `0o755`。

### 关键决策与不变量

- **不写入 `.rdflow/portable.json`**：`git-hook` 只修改 `.git/hooks/commit-msg`（或 worktree 对应 git-path）与 `.rdflow/local/git-hooks.json`，绝不影响协作者的 `connect --check`（关联 AC-3.1, AC-4.3）。
- **脚本缺失不阻断老分支提交**：受管块用 `[ -f "$_agx_entry" ]` 保护，切到尚未接入本技能的历史分支时自动放行（关联 AC-2.4）。
- **默认 `check-commit` 零回归**：未传 `--hook` 时，原有 `--file`/`--rev`/`--range`/`--plan`/`--lite` 逻辑与退出码保持完全不变（关联 AC-1.6）。

## 5. 改动清单

### T-1 `skills/agx-goal-flow/scripts/agx_hooks.py`：Git `commit-msg` 受管块合并、移除与本机摘要读写

- 位置：文件末尾 `claim` 函数（约第 276 行）之后新增常量与函数；文件顶部导入 `stat` 和 `agx_shared.write_text_atomic`。
- 改之前：`agx_hooks.py` 仅处理 Cursor / Claude Code 宿主 JSON 会话钩子（`merge`、`read_payload`、`reply`、`claim`）。
- 改之后：新增以下公开常量与函数：
  - `GIT_HOOK_NAME = "commit-msg"`
  - `GIT_HOOK_START = "# agx-goalkit:commit-msg:start"`
  - `GIT_HOOK_END = "# agx-goalkit:commit-msg:end"`
  - `SHELL_SHEBANG_RE = re.compile(r"^#!\s*(?:/usr/bin/env\s+(?:sh|bash|zsh|dash|ksh)|/(?:usr/)?bin/(?:sh|bash|zsh|dash|ksh))(?:\s|$)")`
  - `git_hook_block() -> str`：返回 C-2 约定的受管块文本（以 `\n` 分隔，无尾部额外空行）。
  - `git_hook_digest(block: str) -> str`：对 `\r\n` 规范化后的 `block` 计算 SHA-256。
  - `load_git_hook_state(path: Path) -> Dict[str, str]` / `save_git_hook_state(path: Path, hooks: Dict[str, str]) -> None`：读写 `.rdflow/local/git-hooks.json`；当 `hooks` 为空且文件存在时删除该本地记录文件。
  - `merge_git_hook(old: Optional[str], prior_digest: Optional[str], remove: bool = False) -> Tuple[Optional[str], Optional[str], str]`：
    - 返回 `(new_text, new_digest, action)`；`new_text is None` 表示应删除钩子文件（仅在 `remove=True` 且移除后只剩空白或 `#!/bin/sh` 时）；`action` 取 `"create"` / `"update"` / `"unchanged"` / `"remove"` / `"delete"`。
    - 执行全部安全校验：非 shell shebang 拒绝、非法/重复/倒置标记拒绝、手工改动受管块拒绝、保留已有 shell 脚本与行尾风格。
  - `check_git_hook(old: Optional[str], is_executable: bool) -> Tuple[bool, str]`：检查文件存在、可执行、含合法受管块且内容等于 `git_hook_block()`。

### T-2 `skills/agx-goal-flow/scripts/agx_flow.py`：`check-commit --hook` 与 `git-hook` 子命令

- 位置：
  1. `check_message` 附近（约第 495–555 行）：新增 `SCISSOR_RE`、`GIT_AUTO_COMMIT_RE`、`clean_commit_hook_message(raw: str) -> str`。
  2. `cmd_check_commit`（约第 1417–1458 行）：增加 `args.hook` 分支处理 C-1 契约；未传 `--hook` 时保持原逻辑完全不变。
  3. `cmd_hook` 附近（约第 880 行）：抽取 `_hooks_disabled() -> bool` 供 `cmd_hook` 与 `cmd_check_commit --hook` 共用，新增 `cmd_git_hook(args: argparse.Namespace) -> int`。
  4. `build_parser`（约第 2690 行 `hook` 后、第 2780 行 `check-commit` 处）：
     - 给 `check-commit` 添加 `--hook` 参数；
     - 注册 `git-hook` 子命令（`--apply` / `--check` 互斥组 + `--remove`）。
- 改之前：`cmd_check_commit` 总是调用 `load_config(root)` 且只支持 `--lite` 手动开关；没有 `git-hook` 命令。
- 改之后：
  - `cmd_check_commit` 当 `args.hook` 为 True 时：
    - 校验必须传 `--file`，且不能同时传 `--lite` / `--plan` / `--range` / `--rev`；
    - `_hooks_disabled()` 或 `(state_dir(root) / "config.json")` 不存在时直接返回 `0`；
    - 读取文件（UTF-8，`errors="replace"`），调用 `clean_commit_hook_message`；
    - 若首行匹配 `GIT_AUTO_COMMIT_RE` 返回 `0`；
    - 用 `TITLE_RE.match(title)` 判断 `auto_lite = commit_type in NO_AC_TYPES`，调用 `check_message(cleaned, cfg, lite=auto_lite)`；
    - 若 `errors` 为空返回 `0`（静默）；否则打印每条 `必须改` / `建议改`，含 `"疑似密钥"` 返回 `3`，其余返回 `2`。
  - `cmd_git_hook`：
    - `require_git(root)`；
    - 若 `args.remove and args.check` 抛 `Stop("不能同时使用 --remove 和 --check。")`；
    - 检查 `git(root, "config", "--get", "core.hooksPath")`；有值时 `--check` 打印原因返回 `2`，其余抛 `Stop`；
    - 通过 `git(root, "rev-parse", "--git-path", "hooks/commit-msg")` 得到目标路径；若是符号链接抛 `Stop`；
    - `--check`：调用 `agx_hooks.check_git_hook`，通过打印状态返回 `0`，否则打印具体原因返回 `2`；
    - 安装模式（`not args.remove`）：检查仓库内 `.agents/skills/agx-goal-flow/scripts/agx_flow.py` 或 `skills/agx-goal-flow/scripts/agx_flow.py` 存在，不存在抛 `Stop`；
    - 调用 `agx_hooks.merge_git_hook`，未带 `--apply` 只打印预览动作与目标路径不写盘；带 `--apply` 时用 `write_text_atomic` 写入并设置执行权限（新建 `0o755`，更新已有文件 `old_mode | stat.S_IXUSR`），或删除空壳文件，并更新 `.rdflow/local/git-hooks.json`；若尚未 `init`，附加一行提示说明钩子将在 `init` 后生效。

### T-3 文档、技能说明与版本升至 2.3.0

- 位置：
  - `skills/agx-goal-flow/references/hooks.md`：新增「Git commit-msg 校验钩子」小节，说明 `git-hook` 预览/`--apply`/`--check`/`--remove`、`NO_AC_TYPES` 自动精简规则、跳过 Merge/fixup、`AGX_HOOKS=off`、`core.hooksPath` 与已有 shell 钩子注意事项。
  - `skills/agx-goal-flow/SKILL.md`：「其它命令」行补充 `git-hook`（保持文件行数 < 180）。
  - `skills/agx-goal-commit/SKILL.md` 与 `skills/agx-goal-commit/references/commit.md`：补充可选本机 `git-hook` 安装与 `check-commit --hook` 说明。
  - 六份 `skills/*/SKILL.md`、`.cursor-plugin/plugin.json`、`.claude-plugin/plugin.json`、`evals/run_evals.py`（第 462 行）、`tests/test_hooks.py`（第 747、750 行）：版本号由 `2.2.0` 改为 `2.3.0`。
  - `CHANGELOG.md`：顶部新增 `## 2.3.0` 变更说明（不出现客户信息或第三方产品名）。

### T-4 `tests/test_git_hooks.py`：完整单元与端到端测试

- 位置：新建 `tests/test_git_hooks.py`。
- 改之前：无 Git `commit-msg` 钩子测试文件。
- 改之后：覆盖下表全部 AC 场景，包括真实 `git commit` 拦截/放行、worktree 安装与触发、`core.hooksPath` 拒绝、已有 shell/python 钩子合并与拒绝、手工修改受管块拒绝、`git commit -v` 剪刀线与 diff 密钥隔离、脚本缺失老分支放行、`.rdflow/portable.json` 未变更与版本元数据检查。

## 6. FR / NFR / AC

- **FR-1**：WHEN 通过 `check-commit --hook --file <path>` 校验提交说明，THEN 按类型自动判定精简格式（`NO_AC_TYPES` 允许省略正文两段，其余类型要求完整格式），并强制校验英文标题、trailer 规范、AI 署名禁令、禁用词与疑似密钥。
  - AC-1.1 [normal]：`feat`/`fix`/`refactor`/`perf`/`test` 缺 `## What & Why` 或 `## Requirements` 返回 2，完整格式返回 0 且无输出。
  - AC-1.2 [auto_lite]：`chore`/`docs`/`style`/`ci`/`build`/`revert` 只带标题+trailer 或带标题+`## What & Why`+trailer 返回 0；但缺 `Impl-Model`、非英文标题、trailer 乱序或含禁用词仍返回 2。
  - AC-1.3 [secret]：提交说明含疑似密钥（含 `chore` 类型）返回 3。
  - AC-1.4 [git_cleanup]：含 `#` 注释行与 `# ------------------------ >8 ------------------------` 剪刀线及 diff 尾部（含 diff 里的伪密钥与 `## ` 行）时，正确保留正文 `## What & Why` / `## Requirements` 并忽略剪刀线后 diff。
  - AC-1.5 [auto_skip]：`Merge `、`Revert "`、`fixup! `、`squash! `、`amend! ` 首行直接返回 0；小写的 `revert(scope): ...` 仍按 `NO_AC_TYPES` 校验。
  - AC-1.6 [compat]：未传 `--hook` 时 `check-commit` 保持原有默认行为不变；`--hook` 与 `--lite`/`--rev` 混用或缺 `--file` 拒绝并返回 1。
- **FR-2**：WHEN 钩子运行环境满足跳过条件（`AGX_HOOKS=0/off/false`、仓库未 `init` 或老分支缺少引擎脚本），THEN 静默放行并返回 0，不阻断正常 `git commit`。
  - AC-2.1 [env_off]：`AGX_HOOKS` 为 `off`/`0`/`false`/`OFF` 时，非法提交说明在 `--hook` 模式下返回 0。
  - AC-2.2 [uninit]：未运行 `init`（无 `.rdflow/config.json`）的仓库中，`check-commit --hook` 返回 0。
  - AC-2.3 [real_git_commit]：安装钩子后执行真实 `git commit`：非法 `feat` 提交被 Git 中止，合规 `chore` 与合规 `feat`（含 `--cleanup=whitespace`）成功落库；设 `AGX_HOOKS=off` 时绕过拦截。
  - AC-2.4 [missing_script]：已安装钩子但切到不含 `.agents/skills/.../agx_flow.py` 与 `skills/.../agx_flow.py` 的分支时，真实 `git commit` 自动放行。
- **FR-3**：WHEN 使用 `git-hook` 管理本机 `commit-msg` 钩子，THEN 默认只预览不写盘，`--apply` 幂等安装/更新受管块并加执行位，`--check` 只读核对状态，`--remove --apply` 精准移除受管块，且兼容普通仓库与 Git worktree。
  - AC-3.1 [preview_apply_check]：默认 `git-hook` 不创建钩子文件；`--apply` 后钩子可执行、`--check` 返回 0、再次 `--apply` 幂等且不修改 `.rdflow/portable.json`；移除可执行位后 `--check` 返回 2。
  - AC-3.2 [remove_clean]：无用户代码的钩子执行 `git-hook --remove` 只预览、`--remove --apply` 删除钩子文件并清理 `.rdflow/local/git-hooks.json`，之后 `--check` 返回 2。
  - AC-3.3 [worktree]：在 `git worktree add` 建出的工作树里执行 `git-hook --apply` 与真实 `git commit`，钩子写入 `git rev-parse --git-path hooks/commit-msg` 并正确生效。
- **FR-4**：WHEN 目标环境存在冲突或用户已有脚本，THEN 保留用户 shell 脚本内容，对不支持或被手工修改的情形整批拒绝且不破坏原文件。
  - AC-4.1 [preserve_shell]：已有 `#!/bin/sh` 或 `#!/usr/bin/env bash` 钩子时，`--apply` 在末尾追加受管块并保留用户脚本；真实提交时用户逻辑与校验都执行；`--remove --apply` 只移除受管块并完整保留用户脚本。
  - AC-4.2 [reject_non_shell_and_symlink]：已有 `#!/usr/bin/env python3` 钩子或符号链接钩子时拒绝写入且原文件不变。
  - AC-4.3 [reject_hookspath]：仓库配置了 `core.hooksPath` 时，`git-hook` / `--apply` / `--remove` 拒绝（退出 1），`--check` 返回 2，不改动配置或任何文件。
  - AC-4.4 [reject_hand_edit]：受管块被手工修改或标记损坏时，`--apply` 与 `--remove --apply` 均拒绝并保留原文件；旧版受管块在摘要匹配 `.rdflow/local/git-hooks.json` 时可原地升级。
- **FR-5**：WHEN 完成本功能与文档更新，THEN 全仓库版本元数据与文档、自检、既有测试和评测保持一致且零回归。
  - AC-5.1 [metadata_and_suite]：六份 `SKILL.md` 与两份 `plugin.json` 版本号同为 `2.3.0`，插件清单仍无 `hooks` 字段，`agx-goal-flow/SKILL.md` 行数 < 180，`CHANGELOG.md` 含 `## 2.3.0`。
- **NFR-1**：只使用 Python 3.9+ 标准库和 POSIX `/bin/sh`；不修改 `.rdflow/portable.json`、不修改全局 Git 配置、不引入外部依赖。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | normal | REQ | T-2 | tests/test_git_hooks.py::test_hook_full_types_require_sections | `feat`/`fix`/`refactor`/`perf`/`test` 缺两段返回 2；完整提交返回 0 且 stdout 为空 |
| AC-1.2 | auto_lite | Q-1 | T-2 | tests/test_git_hooks.py::test_hook_no_ac_types_auto_lite | `NO_AC_TYPES` 六类省略正文或只写 What & Why 返回 0；缺 `Impl-Model`/中文标题/乱序 trailer/禁用词返回 2 |
| AC-1.3 | secret | REQ | T-2 | tests/test_git_hooks.py::test_hook_secret_returns_3 | `chore` 与 `feat` 提交说明含疑似密钥均返回 3 并含「疑似密钥」 |
| AC-1.4 | git_cleanup | REQ | T-2 | tests/test_git_hooks.py::test_hook_strips_comments_and_scissor_diff | 带单 `#` 注释与剪刀线+含伪密钥/`##` 的 diff 时保留正文标题并返回 0 |
| AC-1.5 | auto_skip | REQ | T-2 | tests/test_git_hooks.py::test_hook_skips_git_auto_commits | `Merge `、`Revert "`、`fixup! `、`squash! `、`amend! ` 返回 0；`revert(x): msg` 缺 trailer 返回 2 |
| AC-1.6 | compat | REQ | T-2 | tests/test_git_hooks.py::test_check_commit_default_compat_and_flag_guards | 无 `--hook` 时 `chore` 缺正文仍返回 2；`--hook` 缺 `--file` 或混用 `--lite`/`--rev` 返回 1 |
| AC-2.1 | env_off | REQ | T-2 | tests/test_git_hooks.py::test_hook_disabled_by_env | `AGX_HOOKS` 取 `0`/`off`/`false`/`OFF` 时非法说明返回 0 |
| AC-2.2 | uninit | REQ | T-2 | tests/test_git_hooks.py::test_hook_uninitialized_repo_passes | 无 `.rdflow/config.json` 时非法说明在 `--hook` 下返回 0 |
| AC-2.3 | real_git_commit | Q-1,Q-2 | T-4 | tests/test_git_hooks.py::test_real_git_commit_blocks_and_allows | 真实 `git commit` 拦截非法 `feat`，放行合规 `chore` 与 `feat`，`AGX_HOOKS=off` 可绕过 |
| AC-2.4 | missing_script | Q-2 | T-1 | tests/test_git_hooks.py::test_missing_entry_script_fails_open | 删除/切换缺少 `agx_flow.py` 的工作树后，真实 `git commit` 退出 0 |
| AC-3.1 | preview_apply_check | Q-2 | T-2 | tests/test_git_hooks.py::test_git_hook_preview_apply_check_and_no_portable_touch | 预览不写盘；`--apply` 后可执行、`--check` 返回 0、幂等、`.rdflow/portable.json` 字节不变；去掉执行位后 `--check` 返回 2 |
| AC-3.2 | remove_clean | Q-2 | T-1 | tests/test_git_hooks.py::test_git_hook_remove_cleans_empty_hook_and_state | `--remove` 预览不删；`--remove --apply` 删除仅含受管块的钩子与 `git-hooks.json`，`--check` 返回 2 |
| AC-3.3 | worktree | Q-2 | T-2 | tests/test_git_hooks.py::test_git_hook_works_in_git_worktree | `git worktree add` 工作树中 `git-hook --apply` 安装到 `--git-path` 且真实提交校验生效 |
| AC-4.1 | preserve_shell | Q-2 | T-1 | tests/test_git_hooks.py::test_git_hook_preserves_existing_shell_hook | 已有 `#!/bin/sh` 钩子保留原脚本并叠加校验；`--remove --apply` 精准恢复原脚本 |
| AC-4.2 | reject_non_shell_and_symlink | Q-2 | T-1 | tests/test_git_hooks.py::test_git_hook_rejects_non_shell_and_symlink | `#!/usr/bin/env python3` 钩子和符号链接钩子被拒绝且文件未被改写 |
| AC-4.3 | reject_hookspath | Q-2 | T-2 | tests/test_git_hooks.py::test_git_hook_rejects_core_hooks_path | 设置 `core.hooksPath` 后预览/`--apply`/`--remove` 返回 1，`--check` 返回 2，无文件写入 |
| AC-4.4 | reject_hand_edit | Q-2 | T-1 | tests/test_git_hooks.py::test_git_hook_rejects_hand_edit_and_upgrades_prior | 手工改坏受管块拒绝覆盖与删除；旧摘要匹配 `.rdflow/local/git-hooks.json` 时原地升级成功 |
| AC-5.1 | metadata_and_suite | REQ | T-3 | tests/test_git_hooks.py::test_release_metadata_2_3_0 | 六份 `SKILL.md` 与两份 `plugin.json` 均为 `2.3.0`、无 `hooks` 字段、`agx-goal-flow/SKILL.md` < 180 行、`CHANGELOG.md` 含 `## 2.3.0` |

## 7. 测试命令

```bash
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py`

## 8. 回滚方式

- 个人本机立刻停用：执行 `python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py git-hook --remove --apply`，或单次提交加 `AGX_HOOKS=off git commit ...`。
- 仓库代码回滚：回退本分支 `feat/commit-msg-hook` 上对应的提交。

## 9. 越界边界（no-scope-creep）

允许改动的文件范围，写成通配符，一行一个，放在代码块里。`advance` 在离开实施阶段时，会把这份 plan 名下改过的文件逐个对照，不在范围里的过不了门。plan 文件自己、`.rdflow/` 下的台账、这个工作项的调研目录不用列。

```text
skills/agx-goal-flow/scripts/agx_hooks.py
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/references/hooks.md
skills/agx-goal-flow/SKILL.md
skills/agx-goal-commit/SKILL.md
skills/agx-goal-commit/references/commit.md
skills/agx-goal-fix/SKILL.md
skills/agx-goal-review/SKILL.md
skills/agx-goal-resume/SKILL.md
skills/agx-goal-knowledge/SKILL.md
.cursor-plugin/plugin.json
.claude-plugin/plugin.json
evals/run_evals.py
tests/test_hooks.py
tests/test_git_hooks.py
CHANGELOG.md
```

- 不得碰的文件或函数：`skills/agx-goal-flow/scripts/agx_portable.py`、`skills/agx-goal-flow/scripts/agx_spec.py`、`skills/agx-goal-flow/scripts/agx_assets.py`、`skills/agx-goal-flow/scripts/agx_shared.py`，以及 `agx_flow.py` 中 `cmd_connect`、`cmd_advance`、`cmd_commit_msg` 与未传 `--hook` 时的 `check_message` 规则。
- 清单以外的改动一律先问用户。用户同意了，过门时加 `--allow-out-of-scope "原因"`，原因会记进台账。
