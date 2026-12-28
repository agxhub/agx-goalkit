# 发布说明阅读骨架优化

Planned-with: Grok 4.7
Suggested-Impl-Model: Muse Ember 1.1
Plan-Kind: single
Trace: 1

**起草时核对过的仓库状态：** `docs/release-notes-format`，基于 `origin/main` 的 `816c379`，版本 2.7.2，2026-12-28。GitHub 上 `v2.7.2` 已发布为 Latest（2026-12-28T06:50:39Z），tag 指向 `816c379`。用户已确认：更新现有 v2.7.2 Release 正文，不移动 tag；`Impl-Model` 记 Muse Ember 1.1。

---

## 1. Goal

公开 Release 页固定为「手写结论 → 升级须知 → 验证记录 → English 对应段 → What's Changed 附录 → Full Changelog」。手写区负责让安装者在 30 秒内决定是否升级；自动清单只作可追溯附录，不替代手写区。

## 2. 根因与证据

| 事实 | 路径与锚点 | 起草时状态 |
| --- | --- | --- |
| 发版步骤只规定按模块写说明、双语，没有页面骨架、附录和与 CHANGELOG 的分工 | `skills/agx-goal-flow/references/07-ship.md`，锚点 `## 发版` 第 2 步 | 52–66 行 |
| 已发布 v2.7.2 正文只有一条中文要点加 English 段 | `gh release view v2.7.2 -R agxhub/agx-goalkit` | 无升级须知、无验证记录、无 PR 清单、无对比链接 |
| 仓库内 `CHANGELOG.md` 的 2.7.2 节与 Release 正文事实一致但版式不同 | `CHANGELOG.md`，锚点 `## 2.7.2` | 仓库记录与公开发布说明双写，易漂移 |
| GitHub 自动说明可按显式上一 tag 预生成 | `POST repos/agxhub/agx-goalkit/releases/generate-notes`，`previous_tag_name=v2.7.1` | 预览仅 PR #9 一行加 Full Changelog 链接，与人工核对一致 |

## 3. 对 Grok 版建议的取舍

采用：混合版式、`What's Changed` 与 `Full Changelog`、Contributors 与源码包由 GitHub 页面自带不手写。

优化后增加：中英手写段都在附录之前，读者先决策后追溯；`CHANGELOG.md` 只写一份事实底稿，Release 手写区以它为底稿，不两处新写；升级须知、已知限制、验证记录有真实内容才写整节；自动附录发布前必须预览并核对上一稳定 tag，没有被无关 PR 混入。

## 4. In scope / Out of scope

### In scope

- `skills/agx-goal-flow/references/07-ship.md`：在 `## 发版` 第 2 步后增加页面骨架、与 `CHANGELOG.md` 的分工、自动附录的生成口径。
- `CHANGELOG.md`：顶部加 `## 未发布` 小节，记录本次版式优化；已发布的 `## 2.7.2` 节不改。
- `tests/test_release_notes_format.py`：断言骨架锚点齐全且顺序正确。
- GitHub 已发布 `v2.7.2`：用新骨架重写正文，事实与 `CHANGELOG.md` 的 2.7.2 节一致；不移动 tag，不改 assets。

### Out of scope

- 不改版本号，仍为 2.7.2；不移动 `v2.7.2` tag；不回填 2.7.1 及更早的 Release。
- 不新增 `.github/release.yml` 的自动分类，不新增发版工作流，不改流程引擎。
- 模板改动合入后尚未进入任何 tag，下一个版本号发布时再写入其 CHANGELOG 本版节；`## 未发布` 小节提前记录待发事实。

## 5. Requirements

- FR-1：公开 Release 页按固定顺序出现：版本结论、升级须知（有才写）、验证记录（有才写）、English 对应段、What's Changed、Full Changelog。
- FR-2：仓库已有 `CHANGELOG.md` 时，Release 手写区以本版 CHANGELOG 节为事实底稿；两处条目事实一致，Release 只许删内部细节，不许另写新说法。
- FR-3：What's Changed 用 GitHub 自动生成口径，以上一稳定 tag 为对比基点，发布前预览核对无无关 PR；条目保持 PR 原标题，不润色、不重排。
- FR-4：标题行用纯版本号，带 `v` 的只用于 tag 名、Release 标题和对比链接。

## 6. Acceptance Criteria

| AC | 验证 |
| --- | --- |
| AC-1 | `tests/test_release_notes_format.py::test_ship_release_notes_skeleton` 断言骨架锚点与顺序 |
| AC-2 | `tests/test_release_notes_format.py::test_changelog_unreleased_above_272` 断言未发布小节在 2.7.2 之前且 2.7.2 节未改 |
| AC-3 | 全量 `pytest`、`self-test`、`evals/run_evals.py` 退出码 0 |
| AC-4 | `gh release view v2.7.2` 回读：含结论、升级须知、验证记录、English、What's Changed、Full Changelog 链接，tag 与 assets 不变 |

## 7. Verification

```bash
python3 -m pytest tests/test_release_notes_format.py tests/test_doc_audience.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
gh release view v2.7.2 -R agxhub/agx-goalkit --json tagName,url,body
```
