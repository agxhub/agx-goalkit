---
name: agx-goal-review
slug: agx-goal-review
displayName: AGX 目标审查
version: "2.0.0"
summary: 先对照规格查「做的是不是要求的」，再看代码质量。默认只出报告不改代码。必须修的问题清零、整套测试通过、验收人确认之后，才用 advance --run 离开实施阶段。
license: Apache-2.0
description: Use when the user asks for a code review in a repository, before a commit, a merge, or a release, or when all work items of a plan are done. It scopes the change with trace --plan, checks every requirement and acceptance criterion first and code quality second, writes a report in the conversation, and only then runs the advance --run gate. 用户说「审一下」「提交前审一下」「帮我 review」「这份 plan 做完了，看看对不对」「收到审查意见，帮我处理」时启用。只需要提交，用 agx-goal-commit；要修的地方很多、要先定方案的，用 agx-goal-flow。不用于只解释、不改动仓库文件的问答、写作和翻译。
metadata:
  author: Damon Li
  version: "2.0.0"
---

# AGX 目标审查

先对照规格查「做的是不是要求的」，再查代码质量。有问题就修，修完重新提交，再审，直到没有必须修的问题。默认只出报告，不改代码；用户说「审完直接修」才动手。

| 门 | 怎么过 |
| --- | --- |
| 对照规格 | 每条 FR、NFR、AC 都有结论：实现了没有，有没有测试 |
| 代码质量 | 没有「高」的问题 |
| 离开实施阶段 | `advance --run "<整套测试的命令>"` 退出码 0，验收人已指定并且不是实施者 |

本技能属于 AGX 目标技能族。`scripts/agx_flow.py` 是入口，它转发到 agx-goal-flow 里的引擎，六个技能用的是同一套命令。下面的命令在项目仓库里运行，`scripts/agx_flow.py` 指本技能目录下的脚本；Windows 上把 `python3` 换成 `py -3`。

## 步骤

### 1. 圈定范围

| 审查对象 | 怎么圈 | 规格用什么 |
| --- | --- | --- |
| 一份 plan 刚做完的代码 | `trace --plan <Plan-Id>` 列出的提交，加上还没提交的改动 | 这份 plan |
| 还没提交的改动 | `git diff`、`git diff --cached` | 对话里定下的需求，或将要写进提交说明的 FR、AC |
| 一个分支 | `git diff <基准>...<分支>` | plan 或提交说明里的 Requirements |
| 某个提交 | `git show <提交>` | 这个提交说明里的 Requirements |

```bash
python3 scripts/agx_flow.py trace --plan <Plan-Id>
```

按 Plan-Id 圈范围时逐个提交取 diff，不要用「从某个提交到 HEAD」的整段区间，中间可能夹着别的工作。没有任何提交带这个 Plan-Id 时，退回到只审未提交的改动，并在报告里写明这一点。两边都没有内容就说没有可审的，不要硬审。

### 2. 对照规格

从规格里提出三张清单，逐条检查：

| 清单 | 查什么 |
| --- | --- |
| 功能性需求 FR | 每条有没有实现，实现方式和意图是否一致（规格说批量，实现却是逐条循环） |
| 非功能性需求 NFR | 性能、安全、容错、一致性的要求，代码里有没有对应的保障 |
| 验收条件 AC | 每条有没有对应的测试，测试断言的是不是 AC 说的那件事 |

另外查两件事：规格隐含的边界情况有没有处理（空输入、超大输入、并发冲突、网络中断）；有没有做规格没要求的东西。

| 发现 | 严重度 |
| --- | --- |
| 功能缺失；实现偏离意图 | 高 |
| 非功能要求没达到；边界遗漏 | 中 |
| 验收条件没有测试；做了没要求的东西 | 低 |

规格这一步没过，先不看代码质量。把缺的补上再往下。

### 3. 代码质量

七个方面都看：正确性、安全性、健壮性、可维护性、性能、测试、规范性。各类型变更的权重表、每种变更类型额外要问的问题，见 [review.md](references/review.md)。

谁来审：

- 工具支持子代理时，派一个新的子代理来审，只给它 diff 和规格，不给它这次对话的历史。
- 想用和实施不同的模型来审时，先问用户用哪个。用户没提这件事，就用当前会话的模型。
- 没有子代理就自己审，但要重新读 diff，不凭实施时的记忆。

### 4. 写报告

报告发在对话里。用户要留档时，存到 `<调研目录>/<工作项>/review-<日期>.md`。报告的格式见 [review.md](references/review.md)，内容包括：基本信息、对照规格的逐条结论、按高中低分级的发现、还缺的测试和验证。编号用 plan 里的编号。

### 5. 修复循环

有「高」或「中」的问题：最小修复 → 重跑测试 → 用 agx-goal-commit 技能按格式提交 → 再审。

- 修复用最小改动，保持原有风格，不借机重构。
- 涉及业务逻辑的问题，先问用户是全部修还是只修健壮性问题。
- 修了就要重新提交，提交了就要重新审。只修不提交，追溯链就断了。

### 6. 离开实施阶段

所有功能点做完、完整审查没有必须修的问题之后，先确认验收人。验收人由用户决定，是用户本人或另一个模型，并且不是实施者。没有指定时问用户，记下来：

```bash
python3 scripts/agx_flow.py models --topic <名称> --verifier "<human | 模型名 | script>"
```

验收人是用户或另一个模型时，运行过门命令之前，先把 diff、`trace --plan` 的结果和测试输出交给验收人，等它给出明确的结论。验收人提出的必须修的问题没有处理完，不要过门。

然后过门：

```bash
python3 scripts/agx_flow.py advance --topic <名称> --run "<整套测试的命令>"
```

脚本会真的执行这条命令，退出码不是 0 就过不了门。它还检查：登记的 plan 都已激活并通过校验；每份子规划或单份规划名下都有格式合格的提交；已跟踪的文件没有未提交的改动（无关的改动用 `--allow-dirty "原因"`）；每份 plan 名下改过的文件都在它的「越界边界」之内（用户同意的例外用 `--allow-out-of-scope "原因"`）；没有和另一个进行中的工作项改到同一批文件。过门之后，验收人、测试命令和它的输出一起记进台账。

审查有没有做、结论是什么，脚本不查。还有「高」的问题没修时不要运行这条命令。

## 收到别人的审查意见时

- 先核实，再动手。意见说的问题在代码里是否真的存在，自己看一遍。
- 意见不清楚就问清楚，不要猜着改。
- 意见在技术上不对，就拿证据说明为什么不改，不要为了显得配合而照做。
- 一条一条处理，每处理一条跑一次测试。
