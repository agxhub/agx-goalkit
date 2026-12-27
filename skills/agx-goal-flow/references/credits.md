# 来源与许可

AGX 目标技能族以 Apache-2.0 许可发布，作者 Damon Li。

## 自己的积累

下列内容来自作者在实际项目里长期使用的指令和技能，这里做了泛化，去掉了对特定项目的依赖：

- 开源仓库深度调研流程（锁定版本、证据编号、差距优先级推出结论）；
- 按方案书逐个功能点实施，以及中断后恢复现场的做法；
- 带需求条目和 `Plan-Id` 的提交格式，规划模型与实施模型的标注；
- 对照规格的代码审查；
- 以每个模块的提交号为基线的模块总结维护，包括 agx-goal-knowledge 技能里的 `scripts/scan_changes.py`。

## 借鉴的开源项目

下面四个项目的思路被改写后融入了本技能族。没有复制它们的原文。

| 项目 | 许可 | 借鉴了什么 |
| --- | --- | --- |
| [obra/superpowers](https://github.com/obra/superpowers) | MIT，Copyright (c) 2025 Jesse Vincent | 实施前先发散再收敛、一次只问一个问题；先写失败的测试；先找根因再修；每个任务一个子代理并分两步审查；说完成之前先验证；收尾时给出固定的合并选项 |
| [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | MIT | 规格驱动：需求写成带场景的条目，先有规格变更再有代码，完成后归档进长期规格；以及和它的变更目录的对应关系 |
| [Tencent/teamai-cli](https://github.com/Tencent/teamai-cli) | MIT | 统一分发入口、钩子失败放行、每会话只提醒一次且只提议；没有复制代码 |
| [blader/humanizer](https://github.com/blader/humanizer) | MIT，Copyright (c) 2025 Siqi Chen | 先保护事实再改句子、按毛病类型逐段检查的做法；中文部分和全部例句是自己写的 |

环境里装了 obra/superpowers 或 Fission-AI/OpenSpec 时，可以在对应阶段直接使用它们，见 `SKILL.md` 的「和其他技能一起用」。
