# 变更记录

## 2.6.0

- 失败有了错题本：过门、提交格式、覆盖对账等失败会自动记入 `.rdflow/events.jsonl`，`events list` 和 `events stats --json` 按来源、代码与指纹聚类查看重复失败；`AGX_EVENTS=off` 可在本机关闭自动记录。
- 团队经验可以单向分发：本地目录或 Git 仓库组成的团队共享包用 `connect --pack <来源> --apply` 接入，包里的技能、规则和经验模板落盘到受管位置，经验先以 `candidate` 状态导入，验证晋级后才按文件路径召回，上游模板更新会让旧经验失效不再召回；`connect --no-pack --apply` 只卸载受管团队包，保留 `.rdflow/assets/` 里的本地经验。
- 离线复盘闭环：`retro summary --json` 只读汇总窗口内的高频失败聚类，`retro propose` 只生成 `.rdflow/local/` 下仅供人工审阅的提案草稿，不改代码也不放宽门，`retro export-pack` 把已验证经验（和可选规则）导出为团队包，供其它仓库用 `connect --pack` 接入并保持候选状态。
- 新增本机真实宿主触发对照评测入口 `evals/run_trigger_evals.py`：内置 24 条中英文样例（覆盖全部六个技能的正例和不应触发技能的反例），`--dry-run` 离线校验样例结构与覆盖度，`--host` 调用本机已安装的宿主命令行逐条实测命中率与误触发率，报告写入已被忽略的 `evals/reports/`；该脚本不进入离线 CI 和端到端评测。
- 离线端到端评测扩到 11 个场景共 144 项检查：新增 `team-pack`（团队包接入、晋级召回、模板更新失效与卸载保留）和 `failure-retro`（重复失败记账、复盘只读汇总、提案守界与经验跨仓导出）两个场景，`evals/run_evals.py --json-out <path>` 可写出结构化汇总 JSON。

## 2.5.0

- agx-goal-review 新增「外部合并请求」只读路径：给出 PR/MR 链接或编号，或说「看下这个 PR」时，收集元数据和 diff，按「用户当场的要求 > PR 正文 > 提交说明 > 仓库现有行为」对照，在对话里出报告。报告单列能否合并、是否落后基准分支、CI 状态、作者是否首次贡献、声称的测试是否复跑，并把「这个 PR 必须修」和「相邻问题」分开。
- 这条路径不建工作项、不核覆盖证据、不过门，不改对方的分支，没有明确要求不在托管平台上留评论。引擎仍然不联网，取 PR 由助手用宿主已有的工具完成。
- `context --intent review` 的提示和 `connect` 写入的短规则同步说明外部 PR。接入过的项目重新运行 `connect --apply` 后生效。审自己的 plan、未提交改动、分支、提交的步骤没有变，门的判定没有变。
- 自己的工作项受阻或冻结时，`context --intent review` 仍指向 `agx-goal-review`，并写明审别人的 PR 不用转去 resume、不要解除受阻。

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
