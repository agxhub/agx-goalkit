# 变更记录

## 2.3.0

- 本机 Git `commit-msg` 校验钩子：`git-hook` 管理受管块（预览、`--apply`、`--check`、`--remove`，兼容已有 shell 钩子与 worktree，状态只记 `.rdflow/local/git-hooks.json`）；`check-commit --hook --file` 按提交类型自动判定精简格式，跳过 Git 自动提交与剪刀线后的内容，疑似密钥返回 3，`AGX_HOOKS=off` 或未 `init` 时静默放行。

## 2.2.0

- 可选会话钩子：`connect --hooks cursor|claude` 显式开启后，会话开始注入台账状态，台账落后主干或停在沉淀阶段时结束至多提醒一次；默认关闭，`--no-hooks` 移除受管条目，`AGX_HOOKS=off` 本机临时关闭。

## 2.1.0

- 项目可用 `connect` 携带六技能和短入口，换工具后仍走同一套命令。
- 新工作项按澄清编号和验收场景对账；B 级缺陷使用短规格。
- 项目经验需证据、审核和验证命令，过期后不再注入下一次开发。
- 旧台账和旧 plan 仍可读取。
