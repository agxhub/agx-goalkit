# 变更记录

## 2.4.0

- 台账完整性：`advance` 拒绝阶段和履历对不上的台账，并指出是第几条履历（`--abandon` 不受影响）；上线门要求台账里有实施门留下的验收记录，沉淀门要求有上线记录，2.0.0 之前的旧台账用 `--allow-missing-evidence "原因"` 越过并留痕。
- 越界检查覆盖全部提交：进入实施时记下基线提交，之后在这个分支上直接提交的每个提交都要检查。带本工作项 `Plan-Id` 的按各自的 plan 检查，其余的按全部 plan 边界的并集检查越界，并按精简格式检查提交说明；从主干合并进来的提交不检查，变基到主干之后主干自己的提交也不检查。计划范围内有未提交的新文件时不能过门。没有基线提交的旧台账保持原来的检查方式。
- 密钥扫描新增七条规则：GitHub 细粒度令牌、GitLab 令牌、Slack Webhook、Stripe 密钥、Google API 密钥、JWT，以及关键字后跟 8 位以上字面量的赋值（带引号，或不带引号但含有数字；`password: required` 这样的文字不算）。命中时只报告行号和规则名称。
- 覆盖矩阵的一行 `file::test` 可以对应一组参数化实例，全部实例通过才算这一行通过。
- 过门命令超时后，它启动的进程全部结束；超时前产生的输出保留在台账里。
- 修复 `scan_changes.py` 在 Python 3.8 上的报错（`str.removeprefix` 是 3.9 才有的方法）。
- 修复 Windows 上的两处问题：`git-hook --check` 不再因为文件没有可执行位而误报钩子不可执行；`evals/run_evals.py` 输出中文结果时不再报编码错误。这两处由新增的 CI 发现。
- 新增 GitHub Actions 工作流 `.github/workflows/ci.yml`：推送到 `main` 或发起合并请求时，在 Ubuntu、Windows 和 macOS 上各用 Python 3.8 和 3.13 运行三套检查。
- 文档：改正 README 里过期的描述和评测场景数，英文 README 补上缺的三条特点和项目入口的用法；`start --size` 的取值统一为 `B|M|L`；过门的说明和实际行为一致。

## 2.3.0

- 本机 Git `commit-msg` 校验钩子：`git-hook` 管理受管块（预览、`--apply`、`--check`、`--remove`，兼容已有 shell 钩子与 worktree，状态只记 `.rdflow/local/git-hooks.json`）；`check-commit --hook --file` 按提交类型自动判定精简格式，跳过 Git 自动提交与剪刀线后的内容，疑似密钥返回 3，`AGX_HOOKS=off` 或未 `init` 时静默放行。

## 2.2.0

- 可选会话钩子：`connect --hooks cursor|claude` 显式开启后，会话开始注入台账状态，台账落后主干或停在沉淀阶段时结束至多提醒一次；默认关闭，`--no-hooks` 移除受管条目，`AGX_HOOKS=off` 本机临时关闭。

## 2.1.0

- 项目可用 `connect` 携带六技能和短入口，换工具后仍走同一套命令。
- 新工作项按澄清编号和验收场景对账；B 级缺陷使用短规格。
- 项目经验需证据、审核和验证命令，过期后不再注入下一次开发。
- 旧台账和旧 plan 仍可读取。
