---
name: agx-goal-fix
slug: agx-goal-fix
displayName: AGX 目标小修
version: "2.0.0"
summary: 原因清楚、改动在一两个文件以内的小修：一段话的需求，先写失败的测试再修，跑完整套测试，按固定格式提交，最后对着需求检查一遍改动。不写 plan，不建工作项。
license: Apache-2.0
description: Use for a small, well-understood change in a repository - a bug whose cause is already known, a small function or parameter, a config or label change - when the change stays within one or two files and does not change an interface. It is the shortest path, and its gates are a failing test written first, the whole test suite run, a commit message that passes check-commit, and the final diff checked against the requirement. 用户说「帮我修一下这个 bug」「这里报错了，改掉」「帮我加个函数」「加个参数」「补一条测试」「改一行」时启用。原因不清楚、要改接口、要动三个以上的文件、或者一次做多个功能时，用 agx-goal-flow。不用于只解释、不改动仓库文件的问答、写作和翻译。
metadata:
  author: Damon Li
  version: "2.0.0"
---

# AGX 目标小修

小修走最短的路，但每一步都有门：

| 步骤 | 门 |
| --- | --- |
| 写一段话的需求 | 说清现象、期望的结果、这次不做什么 |
| 先写测试 | 新测试先失败，失败的原因是「功能还没有」 |
| 修复 | 新测试通过，整套测试也通过 |
| 提交 | 提交说明通过 `check-commit`；提交之前用户看过提交计划 |
| 对照需求 | 逐条对着需求看完最终的改动，没有多改的地方 |

本技能属于 AGX 目标技能族。`scripts/agx_flow.py` 是入口，它转发到 agx-goal-flow 里的引擎，六个技能用的是同一套命令。

## 先确认这确实是小修

四条都满足才走本技能：

- 原因清楚，不用调查就知道改哪里；
- 改动在一两个文件以内；
- 不改对外的接口：函数签名、返回结构、配置项的含义都不变；
- 只做一件事。

有一条不满足，或者做到一半发现不满足了，就停下：已经写好的测试留着，改用 agx-goal-flow 技能，从澄清开始。

用户明确说「不用走流程，直接改这一行」时照做，但先写测试、提交格式、说完成之前跑过验证这三件事不省。

## 步骤

下面的命令在项目仓库里运行。`scripts/agx_flow.py` 指本技能目录下的脚本；Windows 上把 `python3` 换成 `py -3`。脚本自己打印出来的「下一步」优先照做。

### 1. 写一段话的需求

三四句话，写在对话里：

- 现象：谁、在什么情况下、看到了什么。引用用户的原话。
- 成功标准：能观察或测量的结果。
- 非目标：这次明确不做的至少一件事。

原因不清楚时不要猜。先只读地查清原因，再回来；查清之后发现改动不小，改用 agx-goal-flow。

### 2. 看现在在哪

```bash
python3 scripts/agx_flow.py init      # 每个仓库只做一次，它记下提交末尾的署名
python3 scripts/agx_flow.py status
```

`status` 提示有冻结记录时，先用 agx-goal-resume 技能续跑。

### 3. 先写失败的测试

- 一条测试只验一个行为，名字说清楚验的是什么，对应成功标准里的一条。
- 运行它，确认它失败，并且失败的原因是「功能还没有」。直接通过，或者报的是拼写错误、导入失败，都不算，改测试再跑。

项目没有测试框架，或者这次改动没有可以断言的行为（纯文案、纯配置）时，先问用户怎么验证，并把验证命令写下来：改之前跑一次看到问题，改之后再跑一次看到问题消失。

### 4. 修复

- 只改让这条测试通过的地方。不顺手重构，不改需求没点到的地方。要多改一处，先问用户。
- 运行这条测试，再运行整套测试，都通过才算修好。
- 查问题先找根因。连续三次修复都没有解决，停下来和用户讨论。
- 先写了实现才想起测试的，删掉实现，从测试重来。

### 5. 提交

实施模型由用户告诉你，不猜、不编。用户没说就问一句「这次实施用哪个模型」。不知道的时候不要提交。

```bash
python3 scripts/agx_flow.py commit-msg --type fix --scope <模块> --desc "<英文标题>" \
  --why "<改了什么，为什么>" --fr "<需求>" --ac "<怎么验证>" --impl-model "<用户说的实施模型>"
```

把完整的提交说明和要提交的文件列给用户，他确认后再执行：

```bash
git add <这个功能点的文件>
git commit --cleanup=whitespace -F .rdflow/local/COMMIT_MSG
python3 scripts/agx_flow.py check-commit
```

`check-commit` 的退出码不是 0，提交说明就不合格，按它列出来的问题改好再提交。提交说明的格式、trailer 的规则和例子，见 agx-goal-commit 技能的 [commit.md](../agx-goal-commit/references/commit.md)。

测试没有通过的代码不提交。

### 6. 对照需求检查改动

```bash
git show --stat HEAD
git diff HEAD~1 HEAD
```

逐条对照：成功标准里的每一项都做到了；非目标里的事情没有做；没有改到需求没点到的地方；提交说明里的 FR、AC 和这次改动对得上。有问题就回到第 3 步。

### 7. 汇报

说「修好了」之前，把整套测试再跑一遍，读完输出再汇报。汇报里写：

- 修了什么，对应需求的哪一条；
- 改了哪些文件；
- 测试命令和它的结果；
- 提交的标题。

## 卡住了

终端没有输出、工具反复超时、断网、缺凭据、要换会话：用 agx-goal-resume 技能冻结，记下现场再停。不要把卡住的命令原样重跑。
