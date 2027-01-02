# 应用验证说明

本仓库交付的是技能和命令行引擎。发版前在一个一次性仓库里，按使用者的路径把下面几条走一遍。

## 启动

- 启动命令：在本仓库根执行 `SRC=$PWD; flow() { python3 "$SRC/skills/agx-goal-flow/scripts/agx_flow.py" "$@"; }; TMP=$(mktemp -d) && cd "$TMP" && git init -q -b main && git -c user.name=dev -c user.email=dev@example.com commit -q --allow-empty -m init`
- 前置：Git、Python 3.8 或更高、bash 或 zsh。
- 就绪判据：`flow --help` 退出码 0。

## 主流程清单

按顺序在同一个临时仓库里执行。

| 编号 | 入口操作 | 预期可见结果 | 证据留存 |
| --- | --- | --- | --- |
| V-1 | `flow connect --apply`，再 `flow connect --check` | 生成 `AGENTS.md` 和 `.agents/skills/` 下七个技能；检查输出「0 个文件有变化」 | 命令输出 |
| V-2 | `python3 .agents/skills/agx-goal-review/scripts/agx_flow.py context --intent review` | 输出含 `agx-goal-review`，退出码 0 | 命令输出 |
| V-3 | `flow init --signer dev`，`flow start --topic demo --size M`，`flow advance --topic demo` | 生成 `research/demo/brief.md`；`advance` 退出码 2 并提示需求简报没写完 | 命令输出 |
| V-4 | `flow commit-msg --type fix --scope demo --desc "fix demo" --why "demo" --fr "demo" --ac "demo" --impl-model human`，再 `flow check-commit --file .rdflow/local/COMMIT_MSG` | 输出「0 条没有通过」 | 命令输出 |
| V-5 | `flow freeze --task demo --reason demo --next demo`，再 `flow resume`，再 `flow resume --done` | `resume` 输出「现场和冻结时一致」，三条命令退出码都是 0 | 命令输出 |
| V-6 | `flow retro history` | 输出「扫描提交：1 个」 | 命令输出 |
| V-7 | 回到 `$SRC` 执行 `flow rules check` | 输出含「执行物都在」，退出码 0 | 命令输出 |

## 数据准备

- 初始数据从哪来：启动命令新建的临时仓库。
- 跑完还原靠什么：回到 `$SRC` 后执行 `rm -rf "${TMP:?}"` 删除临时仓库。

## 证据留存

- 把每条的命令和输出存到本仓库 `evals/reports/app-verification-<日期>.txt`。该目录不提交，发版说明里引用结论。

## 未覆盖

- 通过安装器或插件市场安装：依赖外部服务和网络。
- 宿主里技能是否被自动触发：需要真实模型会话，另用 `evals/run_trigger_evals.py`。
- Windows 原生 shell：上面的命令按 bash 和 zsh 写，Windows 由 CI 覆盖。

## 维护

- 命令、参数或输出文案变化的同一次改动里，同步更新对应行。
- 发现不一致时，按 `skills/agx-goal-flow/references/app-verification.md`「维护」一节分清是说明过时还是产品回归。
