# 阶段 8：沉淀

代码上线之后，把「现在系统是什么样」写回模块总结，把 plan 归档，把以后还会遇到的教训记下来。下一次调研的 S2「核对本项目现状」就从这里读起。

三件事：更新模块总结、归档 plan、记下教训。

## 一、更新模块总结

模块总结的做法在 agx-goal-knowledge 技能里（[SKILL.md](../../agx-goal-knowledge/SKILL.md)）。进入这一步时加载它，按它的步骤先 `plan`，再写，核对之后才 `checkpoint`。每个模块以自己上次更新时的提交号为基线。

项目第一次用到这一阶段、还没有模块总结时，问用户要不要现在建。不要替他决定建或不建。

判断这次改了哪些模块：列出这份 plan 名下的提交和文件。

```bash
python3 scripts/agx_flow.py trace --plan <Plan-Id>
```

## 二、归档 plan

- 子规划做完：在主规划的子规划清单和变更记录里记下完成日期、实际的实施模型、和原计划的偏离。
- 一波做完：对着主规划的验收门逐条记结果，然后才起草下一波的子规划。
- 调研方案书的「下一步」一节，按实际落地情况更新。
- 单份 plan（没有主规划）：在 plan 末尾加一节「完成记录」，写完成日期、实际的实施模型、和原计划的偏离。
- 做完的 plan 留在规划根目录，不要删。提交里的 `Plan-File` 还指着它。
- 项目用 OpenSpec 的：归档这次变更，把增量合进长期规格。

## 三、记下教训

值得记的只有以后还会遇到的事：

- 某个文件或模块特别容易被误改，改它之前要做什么检查；
- 某条验证必须做，否则看起来通过实际没通过；
- 某类问题第一步应该先查什么。

先 `asset list` 查重，再 `asset record` 记下候选。规则要有 3 条独立证据或一次事故；`asset promote --reviewer ... --run ...` 通过后才能被 `context --path` 召回。证据变了会变成 stale，不再注入。写进项目规则文件之前先给用户看。一次性经过和通用常识不记。详见 agx-goal-knowledge 的 [assets.md](../../agx-goal-knowledge/references/assets.md)。

另外回看本次对话：用户纠正过什么，哪一步本该跑却没跑。能用脚本或检查拦住的，按 [enforce.md](../../agx-goal-knowledge/references/enforce.md) 提给用户，不要只记成经验。

## 过门

```bash
python3 scripts/agx_flow.py advance --topic <名称> \
  --note "<更新了哪些模块总结，归档了哪些 plan>"
```

`--skip "原因"` 用在不更新模块总结的时候：改动没有影响任何模块的行为，或者项目还没有模块总结、用户这次也不打算建。归档 plan 和记教训照常做，做了什么用 `--note` 一并写上：

```bash
python3 scripts/agx_flow.py advance --topic <名称> \
  --skip "项目还没有模块总结，用户决定这次不建" --note "已在 plan 末尾写了完成记录"
```

小修没建工作项，就没有这道门。在汇报里说一句「没有需要更新的模块总结」即可。

工作项走完后，`.rdflow/items/` 下的台账有更新，单独用一个 `chore` 提交。
