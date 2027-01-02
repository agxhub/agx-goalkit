---
name: agx-goal-commit
slug: agx-goal-commit
displayName: AGX 目标提交
version: "2.9.0"
summary: 按固定的格式提交：一个提交只装一个功能点，提交说明带需求条目和模型 trailer，check-commit 通过才算提交好了。脚本只生成和校验提交说明，提交之前先把计划给用户看。
license: Apache-2.0
description: Use when the user asks to commit changes or to check commit messages in a repository. It groups the changes by work item, drafts a commit message with requirement entries and model trailers, shows the commit plan to the user, commits after confirmation, and verifies the result with check-commit. 用户说「帮我提交」「提交一下」「把改动提交了」「检查一下提交说明」「这几个改动分开提交」时启用。提交之前要先审查代码，用 agx-goal-review；原因清楚的小修连修复带提交一起做，用 agx-goal-fix；需要先定方案和写 plan 的需求，用 agx-goal-flow。不用于只解释、不改动仓库文件的问答、写作和翻译。
metadata:
  author: Damon Li
  version: "2.9.0"
---

先运行 context。

# AGX 目标提交

提交的节奏不固定，提交说明的格式固定。每条提交说明都带着这个功能点的需求和验收条件，审查和模块总结都从这里取输入。

| 门 | 怎么过 |
| --- | --- |
| 提交计划经过用户确认 | 用户确认之后才执行 `git commit`。他明确说过「直接提交」「不用确认」才不用再问 |
| 一个提交只装一个功能点 | 实现和它的测试在一起。攒了几个功能点就拆成几个提交 |
| 提交说明合格 | `check-commit` 退出码 0 |
| 没有未通过的测试 | 测试没通过的代码不提交 |

本技能属于 AGX 目标技能族。`scripts/agx_flow.py` 是入口，它转发到 agx-goal-flow 里的引擎，七个技能用的是同一套命令。下面的命令在项目仓库里运行，`scripts/agx_flow.py` 指本技能目录下的脚本；Windows 上把 `python3` 换成 `py -3`。

## 步骤

### 1. 只看这次的文件

用路径过滤，不用关键字搜文件名：

```bash
git status --porcelain -- <路径 1> <路径 2>
git diff --name-only -- <路径 1> <路径 2>
```

属于某个工作项的，先看它在哪个阶段。plan 文件要和代码一起提交：

```bash
python3 scripts/agx_flow.py status --topic <名称>
```

### 2. 按功能点分组

依据是文件属于哪个模块、实现和测试的对应关系、有 plan 时按 plan 的功能点编号。功能点指 plan 里的一条 FR 连同它的 AC；几条 FR 分不开时可以合成一个功能点、一个提交。

### 3. 确认提交人

```bash
git config user.name
git config user.email
```

任何一个为空，就请用户先配置好，不要替他填。

### 4. 生成并校验提交说明

```bash
python3 scripts/agx_flow.py commit-msg --type feat --scope <模块> --desc "<英文标题>" \
  --why "<改了什么，为什么>" --fr "<需求>" --ac "<怎么验证>" \
  --plan <Plan-Id 或 plan 路径> --impl-model "<用户说的实施模型>"
```

脚本校验整条说明，写到 `.rdflow/local/COMMIT_MSG`。它不执行提交。没带 `--impl-model` 时它只打印预览，以退出码 2 结束：把预览和「这次实施用的是哪个模型」一起发给用户，等他回答，不提交。

### 5. 把提交计划给用户看，确认后再提交

提交计划里有：提交人、每个提交的文件、完整的提交说明。用户确认之后逐个执行：

```bash
git add <这个功能点的文件>
git commit --cleanup=whitespace -F .rdflow/local/COMMIT_MSG
```

只 `git add` 这个功能点直接改动的文件，工作区里别的已修改文件不要带进来。带上 `--cleanup=whitespace`，并且不要加 `-e`，否则 Git 会把 `##` 开头的两行当注释删掉。

### 6. 检查结果

```bash
python3 scripts/agx_flow.py check-commit                      # 最近一个提交
python3 scripts/agx_flow.py check-commit --range main..HEAD   # 一段提交
python3 scripts/agx_flow.py check-commit --plan <Plan-Id>     # 某份 plan 名下的全部提交
python3 scripts/agx_flow.py trace --plan <Plan-Id>            # 提交、需求条目和文件
```

退出码不是 0，就按列出来的问题改正。提交已经做出去的，用 `git commit --amend --cleanup=whitespace -F .rdflow/local/COMMIT_MSG` 重写，仅限还没有推送的提交。

可选、且只在用户明确要求时：在本机装 Git `commit-msg` 校验钩子，之后每次 `git commit` 都会自动按 `check-commit --hook` 校验（`docs`/`chore` 等精简类型自动放宽正文两段，其余类型仍要求完整格式）。安装、核对和移除：

```bash
python3 scripts/agx_flow.py git-hook --apply
python3 scripts/agx_flow.py git-hook --check
python3 scripts/agx_flow.py git-hook --remove --apply
```

不加参数只预览、不写盘。细节见 agx-goal-flow 的 [hooks.md](../agx-goal-flow/references/hooks.md)。

## 什么时候读细则

提交说明的格式、五种 trailer 各自的取值、不能出现的内容、完整的例子，都在 [commit.md](references/commit.md)。第一次用本技能，或者 `commit-msg`、`check-commit` 报了看不懂的错误时，把它读完。

## 几条不例外的规矩

- 实施模型由用户告诉，不编造，不留空，不写「待定」。代码是手写的、没用模型，写 `human`。
- 不把 AI 工具写成署名者或共同作者。模型只记在 `Plan-Model` 和 `Impl-Model` 里。
- 本技能到提交为止。推送、建合并请求是另外的动作，每一步都要用户明确同意。
- `.rdflow/config.json`、`.rdflow/.gitignore`、`.rdflow/items/` 要提交时，单独用一个 `chore` 提交，不和功能代码混在一起。
