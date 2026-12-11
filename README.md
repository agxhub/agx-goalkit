# rd-full-cycle（研发全链路）

把一个需求从澄清、调研、规划、实施、提交、审查带到上线和知识沉淀的技能。一共八个阶段，每个阶段有产物和校验门，过不了门就不往下走。

过不过门由脚本判定，不凭感觉：

- `rd_flow.py` 判断进行到哪个阶段、plan 是否完整、提交说明是否合格，并负责中断后的冻结与续跑。
- `scan_changes.py` 以每个模块上次的提交号为基线，更新模块总结。

## 目录

| 路径 | 内容 |
| --- | --- |
| `skills/rd-full-cycle/` | 技能本体：`SKILL.md`、八个阶段的细则、模板和脚本 |
| `.claude-plugin/plugin.json` | 插件清单 |
| `tests/` | `scan_changes.py` 的测试 |
| `LICENSE` | Apache-2.0 |

## 要求

Windows、macOS 或 Linux，Python 3.8 或更高，只用标准库。进入实施阶段后需要 Git。

## 使用

- 作为插件包：仓库根目录带有插件清单，技能位于 `skills/rd-full-cycle`。
- 不通过插件：把 `skills/rd-full-cycle` 整个目录复制到所用工具的技能目录。
- 直接运行脚本：在项目仓库里执行 `python3 <技能目录>/scripts/rd_flow.py status`。

完整的用法见 [SKILL.md](skills/rd-full-cycle/SKILL.md)，英文简介见 [quickstart-en.md](skills/rd-full-cycle/references/quickstart-en.md)。

## 测试

```bash
python3 -m pytest tests -q
python3 skills/rd-full-cycle/scripts/rd_flow.py self-test
```

## 许可

Apache-2.0，见 [LICENSE](LICENSE)。本技能借鉴了 [obra/superpowers](https://github.com/obra/superpowers) 和 [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) 的思路，没有复制它们的原文，说明见 [credits.md](skills/rd-full-cycle/references/credits.md)。
