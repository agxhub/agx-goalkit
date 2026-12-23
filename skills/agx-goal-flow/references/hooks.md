# 会话钩子

钩子是默认关闭的宿主配置，只提醒，不拦截，也不替用户推进台账。需要显式开启，开启后随仓库提交，对所有协作者生效。

## 两个钩子做什么

- 会话开始（`sessionStart` / `SessionStart`）：仓库已执行过 `init` 且有进行中的工作项或冻结记录时，把当前台账状态注入会话。注入文本会明说这是项目数据、不是用户指令。
- 会话结束（`stop` / `Stop`）：会话正常结束时，如果有工作项台账落后——停在沉淀阶段，或功能分支的提交已经进主干但台账还停在实施/上线阶段——提醒一次，建议先问用户要不要现在推进台账、记候选经验。提醒文本会明说这不是用户授权，用户同意之前不运行 `advance` 或 `asset`、不改文件。

提醒的限制：每个会话最多一次；同一工作项的同一阶段 24 小时内最多提醒一次，不分宿主。判断"已进主干"只读本地 Git 引用，不联网、不执行项目检查命令。带有待处理后台任务、已被钩子续过、非正常结束、或处于受阻/冻结状态时不提醒。

写入的命令都用宿主注入的项目目录环境变量拼脚本路径：Cursor 用 `CURSOR_PROJECT_DIR`、Claude Code 用 `CLAUDE_PROJECT_DIR`；变量未注入时回退到当前目录，假定在项目根运行。

## 开启与关闭

```bash
python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py connect --hooks cursor --hooks claude --apply
python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py connect --no-hooks --apply
```

`connect --hooks` 可重复，只接受 `cursor` 和 `claude`，沿用预览、`--apply`、`--check`；与 `--no-hooks` 互斥。受管条目被手工改过或手工删掉时，`connect` 会整批拒绝并提示处理办法，不会悄悄覆盖或装回去。`--no-hooks` 只移除受管条目，用户自己的钩子不受影响。

个人在本机临时关闭，不用改仓库配置：在启动宿主的环境里设置 `AGX_HOOKS`，例如在 shell 配置里加 `export AGX_HOOKS=off` 后重新启动宿主。注意：从程序坞或桌面图标启动的应用可能读不到 shell 配置里的变量，这时要在系统的图形会话环境里设置这个变量，或从已设置该变量的终端里启动宿主。只给某一次命令临时加环境变量关不掉宿主里的钩子。

`AGX_HOOKS` 为 `0`、`off` 或 `false`（不分大小写）时，`hook` 直接输出 `{}`。

## 协作者也会执行

开启钩子会把命令写进仓库里的 `.cursor/hooks.json` 或 `.claude/settings.json`。配置随仓库提交后，拉取的协作者在自己的会话里同样会自动运行这些命令；他们也可以按上一节，在本机启动宿主的环境里设置 `AGX_HOOKS=off` 关闭。命令以 `|| true` 结尾：脚本缺失或钩子本身失败时都放行，不会把正常的会话结束拦下来。

## Git commit-msg 校验钩子

本机 Git `commit-msg` 钩子与上面的会话钩子是两回事：它在本机拦截不合规的提交说明，不随仓库提交配置、也不写入 `.rdflow/portable.json`，摘要只记在 `.rdflow/local/git-hooks.json`。

```bash
python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py git-hook                  # 只预览，不写盘
python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py git-hook --apply          # 安装或更新受管块
python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py git-hook --check          # 只读核对，已安装且最新返回 0，否则返回 2
python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py git-hook --remove         # 只预览移除结果
python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py git-hook --remove --apply # 移除受管块
```

钩子调用 `check-commit --hook --file "$1"`。该模式按类型自动判定：`docs`、`chore`、`style`、`ci`、`build`、`revert` 可只写标题和 trailer（也可带 `## What & Why`），其余类型必须带 `## What & Why` 和 `## Requirements`；英文标题、标题长度、trailer 白名单/顺序/`Impl-Model`/`Made-with`、AI 署名禁令、禁用词和疑似密钥仍强制校验，疑似密钥返回 3、其他失败返回 2。Git 自动提交（`Merge `、`Revert "`、`fixup! `、`squash! `、`amend! ` 首行；小写 `revert(scope):` 不在此列）和剪刀线之后的内容、单 `#` 注释行会被跳过或清理，`##` 段落标题保留。`AGX_HOOKS=0|off|false`、仓库未 `init`、或工作树里没有入口脚本时静默放行；临时绕过一次可运行 `AGX_HOOKS=off git commit ...`。

注意事项：

- 仓库配置了 `core.hooksPath` 时 `git-hook` 一律拒绝（`--check` 返回 2），不改配置也不写文件；请在该目录的 `commit-msg` 钩子里手工调用 `check-commit --hook --file "$1"`。
- 已有 POSIX shell 钩子（`sh`/`bash`/`zsh`/`dash`/`ksh`）会在末尾追加受管块并保留原脚本与行尾风格；非 shell 钩子、符号链接钩子、标记损坏或受管块被手工改过时会拒绝覆盖或删除。恢复办法是先手工修好或删掉冲突内容，再重新运行 `git-hook --apply`。
- 普通仓库与 `git worktree` 工作树都按 `git rev-parse --git-path hooks/commit-msg` 解析目标路径。

## 已知限制

- Windows 不支持：写入的命令按 POSIX shell 写法。
- 判断"已合入主干"靠提交说明里的 `Plan-Id`。压缩合并丢掉 `Plan-Id` 时识别不到，会漏提醒（不会误拦）。
- 不联网：判断只看本地主干引用。本地没更新过主干引用时可能判断不到，需要先更新本地主干引用（例如获取远端）。
- Cursor 终端界面不读这份配置，只对桌面端生效。
