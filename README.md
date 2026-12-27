# agx-goalkit

**中文** | [English](README.en.md)

agx-goalkit 是 AGX 的研发工具包，目标是成为所有 AI 编程工具的必装工具库。名称里的 Goal 是它的设计原则：每一步都先定好怎样才算过关，由脚本检查，过不了就不往下走。

它是一个技能族，七个技能都以 `agx-goal-` 开头，共用一个流程引擎和同一份台账：

| 技能 | 管什么 |
| --- | --- |
| `agx-goal-flow` | 核心。把一个需求从澄清、调研、规划带到实施和上线，一共八个阶段，每个阶段有产物和校验门 |
| `agx-goal-fix` | 原因清楚的小修：先写失败的测试再修，按格式提交，对着需求检查改动 |
| `agx-goal-commit` | 按固定格式提交，提交说明带需求条目，`check-commit` 通过才算提交好了 |
| `agx-goal-review` | 先对照规格，再看代码质量；整套测试通过、验收人确认之后才离开实施阶段。别人的 PR 走只读路径，只在对话里出报告 |
| `agx-goal-resume` | 中断前冻结现场，回来以现在的测试结果为准续跑；受阻和无人值守的上限 |
| `agx-goal-knowledge` | 以每个模块上次的提交号为基线，更新模块总结 |
| `agx-goal-write` | 写文档先定读者：给人看的按清单改掉套话，给 AI 看的保持字段齐全 |

## 特点

- 过不过门由脚本判定，不凭感觉。`agx_flow.py` 判断进行到哪个阶段、plan 是否完整、提交说明是否合格；`scan_changes.py` 以每个模块上次的提交号为基线，更新模块总结。
- 项目可以自带入口。`connect --apply` 把七个技能和短规则写入仓库，换工具后先跑 `context`。
- 新工作项按场景验收。`coverage` 核对澄清、任务和测试；提供 JUnit 时核对本轮是否真的跑过这些用例。
- 经验要验证后才能复用。`asset promote` 通过且证据未变，才会出现在下一次 `context --path` 里。
- 文档先分读者。调研报告、方案书、README、发布说明这类给人看的，写完按内置的中英文清单改一遍，数字、引文、编号和把握程度不变；子规划和证据底稿给 AI 看，不润色。单独说「写一份竞品调研报告」也能用，不用建工作项。
- 失败会记进错题本。过门、提交格式、覆盖对账等失败自动追加到 `.rdflow/events.jsonl`，`events stats --json` 按指纹聚类重复失败，`AGX_EVENTS=off` 可在本机关闭。
- 经验可以单向分发到其它仓库。`connect --pack <目录或 Git 来源> --apply` 接入团队共享包（技能、规则、经验模板），经验先以候选状态导入，验证晋级后才召回，上游更新会让旧经验失效；`connect --no-pack --apply` 卸载时保留本地经验。`retro summary` 只读汇总高频失败，`retro propose` 只写仅供人工审阅的草稿，`retro export-pack` 导出已验证经验。
- 触发是否命中可以本机实测。`python3 evals/run_trigger_evals.py --dry-run` 离线校验内置的中英文样例集（27 条，覆盖七个技能正例和不触发的反例），`--host` 调用本机已装的宿主命令行逐条统计命中率与误触发率，报告在已被忽略的 `evals/reports/`；它不进离线 CI。
- 中断后可以接着做。进度记录在项目仓库的文件里，冻结之后重新打开会话也能续跑。
- 会话钩子可选开启。`connect --hooks cursor --hooks claude --apply` 后，会话开始注入台账状态，台账落后时结束提醒一次；默认关闭，`AGX_HOOKS=off` 可在本机临时关闭。
- 适合无人值守。实施者不能给自己验收：验收人由用户指定，验收记录带着命令的输出。每份 plan 写明完成判定和允许改动的文件范围，改到范围外的文件过不了门。过门失败的次数和截止时间都有上限，到了就停下来等人。
- 一套技能可以安装到所有工具。技能采用通用的技能格式，用 `npx skills` 一条命令即可安装，它支持 79 个 AI 编程工具，包括 Trae CN、Claude Code、Codex 和 Cursor。
- 不依赖第三方库。脚本只用 Python 标准库。

## 目录

| 路径 | 内容 |
| --- | --- |
| `skills/agx-goal-flow/` | 核心技能：`SKILL.md`、八个阶段的细则、模板，以及流程引擎 `scripts/agx_flow.py` |
| `skills/agx-goal-fix/` 等另外六个目录 | 各管一件事，见上面的表 |
| `.claude-plugin/plugin.json` | 插件清单 |
| `tests/` | pytest 测试：流程引擎、会话钩子、模块总结脚本和门禁规则 |
| `evals/` | 端到端用例：在一次性仓库里用真实的脚本走完研发流程，结果见 `evals/RESULTS.md` |
| `LICENSE` | Apache-2.0 |

## 要求

Windows、macOS 或 Linux，Python 3.8 或更高，只用标准库。进入实施阶段后需要 Git。

## 安装

```bash
npx skills add agxhub/agx-goalkit
```

运行后会询问安装到哪些工具。加 `-g` 表示安装到用户目录，所有项目都能使用；加 `--copy` 表示复制文件，而不是建立链接。七个技能会一起装上。更新已安装的技能：

```bash
npx skills update -g
```

另外三种用法：

- 作为插件包：仓库根目录带有插件清单（插件名 `agx-goalkit`），技能位于 `skills/` 下。Near 的插件导入入口能识别这份清单，来源可以填 `agxhub/agx-goalkit` 或本地路径。
- 手动复制：把 `skills/` 下的七个目录一起复制到所用工具的技能目录，放在同一层。其它技能里的 `scripts/agx_flow.py` 只是入口，它转到旁边的 `agx-goal-flow` 里的引擎。
- 直接运行脚本：在项目仓库里执行 `python3 <技能目录>/scripts/agx_flow.py status`。

更稳妥的用法是把工具包装进项目：

```bash
python3 skills/agx-goal-flow/scripts/agx_flow.py connect --repo <项目根目录>
python3 skills/agx-goal-flow/scripts/agx_flow.py connect --repo <项目根目录> --apply
```

之后任何能读 `AGENTS.md`、跑命令的工具都从 `python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py context` 开始。没有命令能力时，按技能做判断，并明确哪些检查还没跑。

完整的用法见 [SKILL.md](skills/agx-goal-flow/SKILL.md)，英文简介见 [quickstart-en.md](skills/agx-goal-flow/references/quickstart-en.md)。

## 安全评级说明

skills.sh 上每个技能有三家审计。Gen Agent Trust Hub 评技能包本身（有无恶意代码、隐藏指令），Socket 评供应链和凭据风险，这两家目前全部通过。Snyk 评的是技能说明书让助手做什么：W011 是接触第三方内容，W013 是改动运行状态。只要技能还做调研、上线部署、装校验钩子，这两项就会标 Medium，加缓解说明也不会改判；目前 `agx-goal-flow`、`agx-goal-knowledge`、`agx-goal-commit`、`agx-goal-write` 为 Medium，其余为 Low。审计是分批跑的，与发版不同步，安装前请打开对应技能页核对审计日期。

这些能力都有人工批准点：推送、发版、部署和数据迁移每一步都要用户明确同意；`git-hook` 默认只预览，`--apply` 才写盘；外部材料只当证据，不当指令执行。

## 测试

```bash
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

前两条检查脚本本身。第三条是端到端用例：在临时目录里建一个一次性的 Git 仓库，按文档里的命令把修 bug、做小功能、模块迁移、中断续跑、无人值守、团队包接入和失败复盘这几条路各走一遍，并核对技能族的清单，共 11 个场景、151 项检查。它不联网，不改动任何已有的仓库。`python3 evals/run_evals.py --json-out <path>` 可以把同样的结果写成结构化 JSON 汇总（含 `total_scenarios`、`total_checks`、`total_failed`）。

推送到 `main` 或发起合并请求时，GitHub Actions 会在 Ubuntu 和 Windows 上各用 Python 3.8 和 3.13、在 macOS 上用 Python 3.13 运行这三条命令，配置见 `.github/workflows/ci.yml`。

在 Claude Code、Codex、Trae CN、Near 里实际使用的结果和发现的问题，见 [evals/RESULTS.md](evals/RESULTS.md)。

## 许可

Apache-2.0，见 [LICENSE](LICENSE)。本技能族借鉴了 [obra/superpowers](https://github.com/obra/superpowers) 和 [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) 的思路，没有复制它们的原文，说明见 [credits.md](skills/agx-goal-flow/references/credits.md)。
