---
name: agx-goal-resume
slug: agx-goal-resume
displayName: AGX 目标续跑
version: "2.8.0"
summary: 中断之前先冻结：记下正在做的功能点、最后一条命令、实际看到的测试状态。回来时以现在的测试结果为准续跑，不凭记忆。没人在场就继续不下去的，把工作项标成受阻；过门失败的次数和截止时间都有上限。
license: Apache-2.0
description: Use when work in a repository has to stop or has stopped part way - a terminal that hangs, repeated tool timeouts, lost network, missing credentials, a session or context that must be switched, the user saying pause - and when picking it up again. It freezes the scene with freeze, compares it on return with resume, marks a work item blocked when someone must decide or provide something, and keeps the unattended limits for gate retries and deadlines. 用户说「终端卡住了」「断网了」「先停一下」「要换会话了」「上次做到哪了」「接着做」「等我一下再继续」时启用。没有中断、从头开始做一个需求，用 agx-goal-flow 或 agx-goal-fix。不用于只解释、不改动仓库文件的问答、写作和翻译。
metadata:
  author: Damon Li
  version: "2.8.0"
---

# AGX 目标续跑

中断不等于丢进度。停下来之前把现场记进文件，回来之后以**现在的测试结果**为准接着做，不凭记忆。

| 情况 | 用哪个命令 | 门 |
| --- | --- | --- |
| 要停下来，回来还能自己接着做 | `freeze` | 记下功能点、最后一条命令、实际看到的测试状态、回来后第一件事 |
| 没人在场就继续不下去 | `advance --blocked` | 写明等谁、等什么 |
| 回来了 | `resume`，然后 `resume --done` | 重跑测试，弄清现状 |
| 没人值守时的上限 | `budget` | 同一道门最多失败几次、截止时间 |

本技能属于 AGX 目标技能族。`scripts/agx_flow.py` 是入口，它转发到 agx-goal-flow 里的引擎，七个技能用的是同一套命令。下面的命令在项目仓库里运行，`scripts/agx_flow.py` 指本技能目录下的脚本；Windows 上把 `python3` 换成 `py -3`。

## 什么时候冻结

终端没有输出或一直不返回；工具调用反复超时；断网；缺凭据或权限；编辑器要重启；上下文快满了要换会话；用户说先停。

## 怎么冻结

1. **停止扩张。** 不开新的功能点，不为了收尾再多改一点。
2. **记下现场。**

```bash
python3 scripts/agx_flow.py freeze \
  --topic <工作项> --plan <plan 路径> \
  --task "<正在做的功能点，如 FR-2 冲突返回 409>" \
  --state red|green|unknown \
  --cmd "<最后一条命令>" \
  --reason "<为什么停>" \
  --next "<回来后第一件事>"
```

脚本会记下分支、提交号、未提交的改动清单和改动内容的指纹。记录在 `.rdflow/local/freeze.json`，只在本机，不提交。

- `--state` 填最后一次**实际看到**的结果。卡住的正是测试命令、这一版代码的结果没拿到时，填 `unknown`，把上一次看到的结果写进 `--reason`。按代码推断「应该还是失败」不算看到。
- 没有工作项或 plan（例如小修）时，省略 `--topic` 和 `--plan`。不要为了让记录好看去补建。

3. **告诉用户**：停在哪个功能点，测试是什么状态，为什么停，怎么续跑。

冻结时不要做的事：改代码，包括「只差两行就写完了」；`git stash`、`reset`、`checkout`、`clean`；杀掉来历不明的进程；把同一条卡住的命令原样再跑一遍；说「应该已经通过了」。

可以做的事：只读的检查，例如看文件、`git status`、`git diff`、看日志。

用户不在、又希望回来就看到做完时：

- 卡住的原因需要用户提供东西（凭据、权限、决定），就等他。
- 想自己再试一次，只能换一个新的终端，给命令加超时，把输出写进日志文件，跑**一次**。拿到结果就按下面的续跑步骤继续；仍然卡住就停下等用户，不要试第三次。
- 不管哪种，留言里都如实写：停在哪，为什么停，现在是什么状态。不要顺着他的期望说「快好了」。

## 怎么续跑

```bash
python3 scripts/agx_flow.py resume
```

脚本读出冻结记录，并对比现在的分支、提交号、改动清单和冻结时是否一致。不一致先弄清是谁改的。然后：

1. 重跑最后那条测试命令，**以现在的结果为准**，不以记忆和冻结记录里的状态为准。上次是这条命令卡住的，这次给它加超时，或放到后台并把输出写进日志。
2. 弄清哪些通过、哪些失败之后，归档冻结记录。这一步不要求全部通过，只要求已经清楚现状。工作项处于受阻状态时，这一步同时解除它：

```bash
python3 scripts/agx_flow.py resume --done
```

3. 失败的是当前功能点自己的测试：这是预期中的失败，接着把这个功能点做完。
4. 失败的是别的测试：只做最小修复，恢复通过，不加新功能。
5. 全部通过：对照 plan 和 `trace --plan` 的结果，接着做下一个没做完的功能点。

续跑后的**第一份汇报先列等用户决定的事**（决定项、为何等、等它阻塞什么），再列状态：已完成什么、当前失败是什么（附现在跑的测试结果）、接下来打算做什么。这些待决事项在没人拍板前不替用户定；能自己判断的小决定按「无人值守决定记录」记下来继续做。第一份汇报的第一部分必须是待你决定的事，排在测试现状与已完成事项之前。

接着做的方法按 agx-goal-flow 技能的 [04-implement.md](../agx-goal-flow/references/04-implement.md)。

没来得及冻结就断了：`resume` 找不到记录时会给出找回现场的顺序：看 `git status`、`git diff --stat`、最近五个提交；跑测试分清哪些通过哪些失败；对照 plan 的任务清单找出下一个功能点。不要凭记忆续写。

## 受阻：卡住了，等人处理

冻结记的是「现场停在哪里」。另一种情况是「没有人在场就继续不下去」：要用户做一个决定、缺凭据或权限、依赖的另一个工作项还没完成。这时把工作项标成受阻，台账里就和「还没做完」区分开：

```bash
python3 scripts/agx_flow.py advance --topic <名称> --blocked "<等谁、等什么>"
```

- 受阻的工作项不能过门，再运行 `advance` 会被拒绝，直到有人解除。`status` 和 `resume` 都会读出受阻的原因和时间。
- 受阻记在台账里，随台账提交，别的会话和工作树都能看到。本机同时留下一份冻结记录。
- 原因处理之后解除，然后从原来的那一道门继续：

```bash
python3 scripts/agx_flow.py resume --done --topic <名称>
```

- 只是暂时离开、回来还能自己接着做的，用 `freeze`，不要标成受阻。

## 无人值守时的上限

每个工作项有两项预算，`start` 时用 `--max-gate-retries`（默认 3）和 `--deadline` 设定，之后用 `budget` 查看或调整：

```bash
python3 scripts/agx_flow.py start --topic <名称> --size B|M|L --max-gate-retries 3 --deadline "+2h"
python3 scripts/agx_flow.py budget --topic <名称>                                      # 查看
python3 scripts/agx_flow.py budget --topic <名称> --deadline "+1h" --max-gate-retries 5  # 调整
```

| 预算 | 默认 | 超过之后 |
| --- | --- | --- |
| 过门失败次数 `--max-gate-retries` | 同一道门 3 次 | 工作项自动进入受阻状态，台账里记下第几次、因为什么没过 |
| 截止时间 `--deadline` | 不设 | `advance` 时已经过期，工作项自动进入受阻状态 |

- 每次过门失败都在台账里加一，过门通过后归零；解除受阻时也归零。
- `--deadline` 写 `+90m`、`+2h`、`+1d` 这样的相对时间，或 `2026-12-14T18:00` 这样的本地时间。传空串 `""` 表示取消。
- 自动受阻之后不会自己恢复。等人看过原因，用 `budget` 延长时间或提高上限，再 `resume --done --topic <名称>`。
- 不要为了绕开上限去新建一个同名的工作项，或者把上限调到很大。上限是用户定的。

### 无人值守决定记录

开始无人值守前，先在记录开头写明退出条件：步数或时间预算、必须停下来汇报的检查点、不许碰的范围。

长时间无人值守、需要替用户做判断时，每做一个自主决定记一行，写进工作项目录的 `decisions.md`（没有工作项的记到 `.rdflow/local/decisions.md`），格式固定四段。记录必须落盘成文件，只写在回复里不算记录；没有工作项时写到 `.rdflow/local/decisions.md`，并在记录开头写明退出条件。

- **决定**：做了什么选择。
- **依据**：哪份证据支持（命令输出、测试结果、文档位置）。
- **回滚**：这个决定怎么撤（回退哪个提交、改回哪个值）。
- **需用户复核**：是 / 否（影响方向、不可逆或金额类的必须标「是」）。

这些情况不要自主决定，直接停在报告等用户：不可逆操作（删除、发布、改数据）、超出 plan 范围的改动、同一个问题第三次修复仍失败、决定依据相互矛盾。每件停下的事在汇报最前面列出来（见「怎么续跑」）。
