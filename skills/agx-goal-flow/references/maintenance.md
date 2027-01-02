# 维护 AGX 目标技能族

本文件给维护技能族的人看。助手日常执行流程时不需要读它。

发布或接手之前先运行：

```bash
python3 scripts/agx_flow.py self-test
```

自检不联网、不提交。它在临时仓库里把八个阶段的门走一遍，检查提交格式的十几种错误都能被拦住，并检查技能族本身：七个技能的名称和目录名一致，版本号都相同，文档里的链接都存在，每个子命令都写进了本族的某个 SKILL.md，五个技能里的入口脚本内容相同并且都能转到引擎。有一项失败就不要发布。

改技能正文前后要确认代理的做法有没有变，按 [behavior-comparison.md](behavior-comparison.md) 跑新旧对照。

会过时的内容集中在这里：

| 内容 | 写在哪 | 怎么核对 |
| --- | --- | --- |
| 提交类型和 trailer 白名单 | `scripts/agx_flow.py` 的 `COMMIT_TYPES`、`TRAILER_ORDER`，以及 agx-goal-commit 技能的 [commit.md](../../agx-goal-commit/references/commit.md) | 两处一致；`self-test` 通过 |
| plan 必备章节 | `scripts/agx_flow.py` 的 `MASTER_SECTIONS`、`WORK_SECTIONS`，以及 `templates/` 下两份 plan 模板 | 模板写完后能通过 `check-plan`（自检会验） |
| 模块总结脚本 | agx-goal-knowledge 技能的 `scripts/scan_changes.py` 和 [module-summaries-reference.md](../../agx-goal-knowledge/references/module-summaries-reference.md) | 脚本原样打包，不在这里改 |
| OpenSpec 的目录对应 | [03-plan.md](03-plan.md) 最后一节 | 对照 OpenSpec 当前版本的目录结构 |
| 项目接入与经验 | `agx_portable.py`、`agx_assets.py`、[assets.md](../../agx-goal-knowledge/references/assets.md) | `connect --check`、`asset check`、双清单版本 |
| 会话钩子 | `agx_hooks.py`、`.cursor/hooks.json`、`.claude/settings.json`、[hooks.md](hooks.md) | 重查两个宿主的事件名和输出字段；`connect --check` |
| 各类文档归哪一种读者 | agx-goal-write 技能的 [SKILL.md](../../agx-goal-write/SKILL.md)，写法清单在 [human-writing.md](../../agx-goal-write/references/human-writing.md) | 新增一种产出时补进读者表；其它技能只引用，不重复写规则 |

上次核对：2026-12-27。

## agx-goal-flow 里的文件

| 文件 | 什么时候打开 |
| --- | --- |
| `scripts/agx_flow.py` | 看进度、过门、起草和校验 plan、生成和校验提交说明、冻结和续跑、受阻、预算、越界检查、自检 |
| `templates/` | `brief.md`、`research-meta.md`、`master.plan.md`、`sub.plan.md` |
| [references/01-clarify.md](01-clarify.md) | 进入澄清 |
| [references/02-research.md](02-research.md) | 进入调研 |
| [references/03-plan.md](03-plan.md) | 进入规划；用户让你推荐模型 |
| [references/04-implement.md](04-implement.md) | 进入实施；查问题 |
| [references/07-ship.md](07-ship.md) | 要合并、发版、部署 |
| [references/08-knowledge.md](08-knowledge.md) | 归档 plan、记下教训、提炼个人习惯 |
| [references/behavior-comparison.md](behavior-comparison.md) | 改技能正文前后做行为对照 |
| [references/examples.md](examples.md) | 想对照一个完整的例子 |
| [references/faq.md](faq.md) | 用户问「为什么要这样」 |
| [references/quickstart-en.md](quickstart-en.md) | English quick start |
| [references/credits.md](credits.md) | 来源与许可 |

同族技能的细则：提交在 [commit.md](../../agx-goal-commit/references/commit.md)，审查在 [review.md](../../agx-goal-review/references/review.md)，模块总结在 [module-summaries-reference.md](../../agx-goal-knowledge/references/module-summaries-reference.md)，给人看的写法在 [human-writing.md](../../agx-goal-write/references/human-writing.md)，纠错在 [enforce.md](../../agx-goal-knowledge/references/enforce.md)。
