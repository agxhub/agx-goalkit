# agx-goalkit

agx-goalkit 是 AGX 的研发工具包，目标是成为所有 AI 编程工具的必装工具库。名称里的 Goal 是它的设计原则：每一步都先定好怎样才算过关，由脚本检查，过不了就不往下走。

目前包含一个技能 rd-full-cycle（研发全链路）：把一个需求从澄清、调研、规划、实施、提交、审查带到上线和知识沉淀，一共八个阶段，每个阶段有产物和校验门。

## 特点

- 过不过门由脚本判定，不凭感觉。`rd_flow.py` 判断进行到哪个阶段、plan 是否完整、提交说明是否合格；`scan_changes.py` 以每个模块上次的提交号为基线，更新模块总结。
- 中断后可以接着做。进度记录在项目仓库的文件里，冻结之后重新打开会话也能续跑。
- 适合无人值守。实施者不能给自己验收：验收人由用户指定，验收记录带着命令的输出。每份 plan 写明完成判定和允许改动的文件范围，改到范围外的文件过不了门。过门失败的次数和截止时间都有上限，到了就停下来等人。
- 一套技能可以安装到所有工具。技能采用通用的技能格式，用 `npx skills` 一条命令即可安装，它支持 79 个 AI 编程工具，包括 Trae CN、Claude Code、Codex 和 Cursor。
- 不依赖第三方库。脚本只用 Python 标准库。

## 目录

| 路径 | 内容 |
| --- | --- |
| `skills/rd-full-cycle/` | 技能本体：`SKILL.md`、八个阶段的细则、模板和脚本 |
| `.claude-plugin/plugin.json` | 插件清单 |
| `tests/` | `scan_changes.py` 的测试 |
| `evals/` | 端到端用例：在一次性仓库里用真实的脚本走完研发流程，结果见 `evals/RESULTS.md` |
| `LICENSE` | Apache-2.0 |

## 要求

Windows、macOS 或 Linux，Python 3.8 或更高，只用标准库。进入实施阶段后需要 Git。

## 安装

```bash
npx skills add agxhub/agx-goalkit
```

运行后会询问安装到哪些工具。加 `-g` 表示安装到用户目录，所有项目都能使用；加 `--copy` 表示复制文件，而不是建立链接。更新已安装的技能：

```bash
npx skills update -g
```

另外三种用法：

- 作为插件包：仓库根目录带有插件清单（插件名 `agx-goalkit`），技能位于 `skills/rd-full-cycle`。Near 的插件导入入口能识别这份清单，来源可以填 `agxhub/agx-goalkit` 或本地路径。
- 手动复制：把 `skills/rd-full-cycle` 整个目录复制到所用工具的技能目录。
- 直接运行脚本：在项目仓库里执行 `python3 <技能目录>/scripts/rd_flow.py status`。

装好之后会不会自动用上，由各工具的模型决定，实测并不稳定：同一种说法有的会触发，有的不会。要让它每次都生效，在项目的智能体规则文件（例如 `CLAUDE.md`、`AGENTS.md`）里写一句：「修改代码或提交之前，先用 rd-full-cycle 技能。」

完整的用法见 [SKILL.md](skills/rd-full-cycle/SKILL.md)，英文简介见 [quickstart-en.md](skills/rd-full-cycle/references/quickstart-en.md)。

## 测试

```bash
python3 -m pytest tests -q
python3 skills/rd-full-cycle/scripts/rd_flow.py self-test
python3 evals/run_evals.py
```

前两条检查脚本本身。第三条是端到端用例：在临时目录里建一个一次性的 Git 仓库，按文档里的命令把修 bug、做小功能、模块迁移、中断续跑、无人值守这几条路各走一遍，共 8 个场景。它不联网，不改动任何已有的仓库。

在 Claude Code、Codex、Trae CN 里实际使用的结果和发现的问题，见 [evals/RESULTS.md](evals/RESULTS.md)。

## 许可

Apache-2.0，见 [LICENSE](LICENSE)。本技能借鉴了 [obra/superpowers](https://github.com/obra/superpowers) 和 [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) 的思路，没有复制它们的原文，说明见 [credits.md](skills/rd-full-cycle/references/credits.md)。
