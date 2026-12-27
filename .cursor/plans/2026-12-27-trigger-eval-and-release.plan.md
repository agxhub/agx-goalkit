# 子规划 S-04：真实宿主触发对照评测、离线端到端场景扩展与 2.6.0 发布收口

Planned-with: Gemini Neon
Suggested-Impl-Model: Muse Ember 1.1
Plan-Kind: sub
Parent-Plan: 2026-12-27-solo-team-evolution
Trace: 1

**起草时核对过的仓库状态：** `feat/solo-team-evolution`，提交 `095a990`（S-01 `8600818`、S-02 `a82bc72`、S-03 `095a990` 均已落地），2026-12-27。下文行号是起草时的行号；实施时若行号微移，以代码锚点为准。

## 1. Goal

补齐真实宿主触发对照评测入口（`evals/run_trigger_evals.py`）、扩展离线端到端评测场景（`evals/run_evals.py` 新增 `team-pack` 与 `failure-retro` 及 `--json-out`），并将全仓版本号、插件清单、六个技能说明、FAQ、中英文 README、变更记录及版本元数据测试统一收口至 **2.6.0**。

## 2. 根因与证据

- **问题根因**：
  1. S-01（错题本 `events`）、S-02（单向团队共享包 `connect --pack`）、S-03（离线复盘与团队包导出 `retro`）已全部落地，但 `evals/run_evals.py` 仍只有 9 个旧场景且不支持 `--json-out`，尚未在端到端评测中覆盖团队包和复盘闭环。
  2. `evals/RESULTS.md` 记录了真实工具不点名时技能触发率不稳定的问题，需要一个独立于离线 CI 的本机触发对照评测脚本（含正例与反例样例集及 JSON 报告输出），便于持续测量不同宿主的触发准确率与误触发率。
  3. 当前六份 `skills/*/SKILL.md`、两份 `plugin.json`、四份既有测试（`tests/test_hooks.py`、`tests/test_git_hooks.py`、`tests/test_gate_hardening.py`、`tests/test_external_pr_review.py`）和 `evals/run_evals.py` 仍停留在 `2.5.0`，且 `README.md`、`README.en.md`、`CHANGELOG.md`、`faq.md` 尚未说明 2.6.0 的新能力与新场景数。
- **源码证据**：
  - `evals/run_evals.py` 第 462 行检查两份清单版本同为 `"2.5.0"`；第 550-559 行定义 `SCENARIOS` 共 9 个场景。
  - `tests/test_external_pr_review.py` 第 203 行检查 `README.en.md` 中的场景/检查计数，第 207-211 行检查 6 份 `SKILL.md` 与 2 份 `plugin.json` 版本号与 `CHANGELOG.md` 顺序。
  - `tests/test_hooks.py`（747、750 行）、`tests/test_git_hooks.py`（515、520 行）、`tests/test_gate_hardening.py`（369、371 行）均按历史发布惯例断言当前最新版本号。

## 3. In scope / Out of scope

### In scope
- 新建 `evals/run_trigger_evals.py`：独立本机真实宿主触发对照评测脚本（纯 Python 3.8+ 标准库，不进入 `evals/run_evals.py` 和 CI；内置 ≥20 条中英文触发样例，覆盖全部 6 个技能且含 ≥5 条反例；支持 `--list`、`--dry-run`、`--json-out` 与 `--host <claude|codex|cursor>`）。
- 修改 `.gitignore`：忽略 `evals/reports/`，避免本机运行触发评测报告污染工作区。
- 修改 `evals/run_evals.py`：新增 `--json-out <path>` 参数；新增 `team-pack` 与 `failure-retro` 两个离线端到端场景（合计 11 个场景）；将 `scenario_manifest` 中的版本号断言升为 `"2.6.0"`。
- 修改 6 份 `skills/agx-goal-*/SKILL.md` 与 `.claude-plugin/plugin.json`、`.cursor-plugin/plugin.json`：版本号统一升至 `"2.6.0"`（共 12 处 SKILL.md + 2 处 plugin.json）；`skills/agx-goal-knowledge/SKILL.md` 补充 `retro export-pack` 跨仓共享提示（不破坏 YAML 头部与 `self-test`）。
- 修改 `README.md`、`README.en.md`、`CHANGELOG.md`、`skills/agx-goal-flow/references/faq.md`：记录 2.6.0 新能力（错题本 `events`、单向团队包 `connect --pack`、离线复盘 `retro`、触发对照评测入口）并同步场景/检查数（注意中英文文案严格中性，严禁出现客户信息或第三方/竞品品牌名）。
- 修改 `tests/test_hooks.py`、`tests/test_git_hooks.py`、`tests/test_gate_hardening.py`、`tests/test_external_pr_review.py`：同步版本号断言到 `2.6.0`，并同步 `test_external_pr_review.py` 中 `README.en.md` 的场景数断言。
- 新建 `tests/test_release_2_6_0.py`：覆盖 2.6.0 版本元数据、`CHANGELOG.md` 顺序、`evals/run_evals.py --json-out` 与两个新场景、`evals/run_trigger_evals.py --dry-run` 样例集约束及无网络模块导入。

### Out of scope
- 不修改 `skills/agx-goal-flow/scripts/` 下的任何引擎脚本（S-01..S-03 已完成并锁定）。
- 不修改 `.github/workflows/ci.yml`（`run_trigger_evals.py` 明确不进入在线 CI）。
- 不修改历史已提交的 plan 文件或既有工作项台账（`external-pr-review.json` 等）。
- 不在 commit、plan 或文档中出现任何客户信息或第三方品牌对标表述。

## 4. 契约引用

实现主规划 `2026-12-27-solo-team-evolution` 的 **G-04** 与 **C-04**：
- **触发对照评测契约（C-04）**：
  - 独立脚本 `evals/run_trigger_evals.py`，Python 3.8+ 纯标准库，默认输出目录为 `evals/reports/`（已 `.gitignore`）。
  - 内置样例集 `CASES` 至少 20 条，覆盖全部 6 个 `agx-goal-*` 技能，且包含至少 5 条预期不触发任何技能的反例（`expected_skill: None`）。
  - 支持 `--list`、`--dry-run [--json-out <path>]`（纯离线校验样例结构、覆盖度并输出结构化 JSON 报告，返回 0）与 `--host <claude|codex|cursor> [--only <case-id>] [--json-out <path>]`（调用本机 CLI 进行对照实测，CLI 缺失时给出清晰中文提示并非零退出，不崩溃）。
- **离线评测扩展契约**：
  - `evals/run_evals.py` 新增 `--json-out <path>`，写出 `{"v": 1, "scenarios": [...], "total_scenarios": int, "total_checks": int, "total_failed": int}`。
  - 新增 `team-pack` 与 `failure-retro` 两个端到端离线场景，全部 11 个场景离线可重复通过，失败 0 项。
- **2.6.0 发布元数据契约**：
  - 6 份 `SKILL.md`（每份 2 处）与 2 份 `plugin.json` 版本号严格一致为 `"2.6.0"`。
  - `CHANGELOG.md` 中 `## 2.6.0` 位于 `## 2.5.0` 之前。

## 5. 改动清单

### T-1 新建 `evals/run_trigger_evals.py` 与更新 `.gitignore`
- 新建 `evals/run_trigger_evals.py`（纯 Python 3.8+ 标准库，不导入任何网络模块）：
  - 定义 `FAMILY = ("agx-goal-flow", "agx-goal-fix", "agx-goal-commit", "agx-goal-review", "agx-goal-resume", "agx-goal-knowledge")`。
  - 定义 `CASES`：至少 22 条具代表性的中英文用户请求样例（每个技能 2-3 条正例 + 至少 6 条反例，例如纯概念问答、天气/日常问题、外部工具查询等不应触发技能树的请求）；每条包含 `id`、`prompt`、`expected_skill`（技能名或 `None`）、`lang`（`zh`/`en`）、`kind`（`positive`/`negative`）。
  - 提供 CLI：`--list`、`--dry-run`、`--host`（`choices=("claude", "codex", "cursor")`）、`--only`、`--json-out`（默认 `evals/reports/trigger-eval-<host|dry-run>.json`）。
  - `--dry-run` 校验样例总数 ≥20、覆盖全部 6 个技能、反例 ≥5、无重复 id，统计各技能正反例分布并写出 JSON 报告，返回 0。
  - `--host` 使用 `shutil.which` 定位本机 CLI，找不到时打印清晰提示并返回 2；找到时在临时工作区逐条运行并统计命中率、误触发率与 JSON 报告。
- 在 `.gitignore` 末尾追加 `/evals/reports/`。

### T-2 扩展 `evals/run_evals.py`（`--json-out`、两个新场景、2.6.0 断言）
- `scenario_manifest` 第 462 行：将 `"2.5.0"` 更新为 `"2.6.0"`。
- 新增 `scenario_team_pack(t: Checks)`（场景名 `team-pack`）：
  - 构造本地团队包（含 `pack.json`、1 个自定义团队技能、2 条规则含 1 条限定 `scope: ["src/api/**"]`、1 条经验模板）；
  - 验证 `connect --pack <dir> --apply` 落盘、`context --path src/api/a.py --json` 召回匹配规则且不召回未晋级经验；
  - 验证 `asset promote --run` 后召回、上游更新经验模板后重跑 `connect --pack` 导致旧经验 `stale` 不再召回；
  - 验证 `connect --no-pack --apply` 卸载受管团队包同时保留 `.rdflow/assets/`。
- 新增 `scenario_failure_retro(t: Checks)`（场景名 `failure-retro`）：
  - 在临时仓库重复触发 2 次相同失败（如 `check-commit` 格式错误或 `advance` 缺证据失败），验证 `.rdflow/events.jsonl` 自动追加且 `events stats --json` 聚类 `count >= 2`；
  - 验证 `retro summary --json` 输出该高频聚类且只读；
  - 验证 `retro propose` 生成 `.rdflow/local/retro-proposal.md` 且拒绝写入 `skills/`；
  - 验证在仓库 A 晋级一条经验后执行 `retro export-pack`，在仓库 B 执行 `connect --pack <out> --apply` 成功接入并保持 `candidate` 状态。
- `SCENARIOS` 列表追加 `("team-pack", ...)` 与 `("failure-retro", ...)`（合计 11 个场景）。
- `main()` 新增 `--json-out` 参数，传入时写入结构化汇总 JSON。

### T-3 同步 2.6.0 版本号、技能说明、FAQ、中英文 README 与 CHANGELOG
- 将 6 份 `skills/agx-goal-*/SKILL.md`（每份第 5、11 行）与 `.claude-plugin/plugin.json`、`.cursor-plugin/plugin.json` 中的 `"2.5.0"` 改为 `"2.6.0"`。
- `skills/agx-goal-knowledge/SKILL.md`：在合适位置补充一句话，提示已验证经验可通过 `retro export-pack` 导出供其它仓库 `connect --pack` 复用。
- `skills/agx-goal-flow/references/faq.md`：补充 2 条常见问题（如何用团队共享包跨仓库分发规则/技能/经验；离线复盘 `retro` 会不会自动改代码或放宽门）。
- `README.md` 与 `README.en.md`：补充错题本（`events`）、单向团队共享包（`connect --pack`）、离线复盘（`retro`）与本机触发对照评测脚本说明，并把离线评测场景数与检查数更新为实际运行的准确值（11 个场景与实际检查总数）。
- `CHANGELOG.md`：顶部新增 `## 2.6.0` 节，简明清晰记录错题本、单向团队包、离线复盘与触发评测工具（严格中性，不出现任何客户名或第三方品牌名）。

### T-4 同步既有版本测试并新建 `tests/test_release_2_6_0.py`
- 更新 `tests/test_hooks.py`（747、750 行）、`tests/test_git_hooks.py`（515、520 行）、`tests/test_gate_hardening.py`（369、371 行）、`tests/test_external_pr_review.py`（203 行场景计数与 207-211 行版本/变更记录检查）到 `2.6.0` 与最新 11 场景检查数。
- 新建 `tests/test_release_2_6_0.py`，完整实现覆盖矩阵中的测试函数。

## 6. FR / NFR / AC

- **FR-1**：WHEN 用户在本地离线执行 `python3 evals/run_trigger_evals.py --dry-run --json-out <path>`，THEN 校验内置样例集不少于 20 条、覆盖全部 6 个 `agx-goal-*` 技能且包含至少 5 条反例，输出结构化 JSON 报告并返回 0。
  - AC-1.1 [trigger_eval_dry_run]：`tests/test_release_2_6_0.py::test_trigger_eval_dry_run_dataset_and_report` 验证 `--dry-run --json-out` 返回 0、报告含 ≥20 条样例、覆盖全部 6 技能且反例 ≥5。
- **FR-2**：WHEN 执行 `python3 evals/run_evals.py --only team-pack`、`--only failure-retro` 及全量 `evals/run_evals.py --json-out <path>`，THEN 两个新场景和全部 11 个场景均离线通过且写出包含 `total_scenarios == 11` 与 `total_failed == 0` 的 JSON 报告。
  - AC-2.1 [evals_new_scenarios_and_json]：`tests/test_release_2_6_0.py::test_run_evals_new_scenarios_and_json_out` 验证 `team-pack`、`failure-retro` 单独运行通过且 `--json-out` 写出有效结构化 JSON。
- **FR-3**：WHEN 检查全仓 2.6.0 发布元数据与文档，THEN 6 份 `SKILL.md`（各 2 处）与 2 份 `plugin.json` 版本号均为 `"2.6.0"`，`CHANGELOG.md` 中 `## 2.6.0` 位于 `## 2.5.0` 之前，`README.md`、`README.en.md`、`faq.md` 同步说明 2.6.0 新能力与 11 个场景。
  - AC-3.1 [release_metadata_2_6_0,docs_sync_2_6_0]：`tests/test_release_2_6_0.py` 验证版本一致性、变更记录顺序、中英文文档与 FAQ 同步，以及 `agx_flow.py self-test` 0 失败。
- **NFR-1**：`evals/run_trigger_evals.py` 与 `evals/run_evals.py` 仅使用 Python 3.8+ 标准库，无网络模块导入，既有全量测试与红线测试 100% 通过。
  - AC-3.2 [offline_redline_2_6_0]：`tests/test_release_2_6_0.py::test_eval_scripts_use_stdlib_only_no_network` 与 `tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules` 均通过。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | trigger_eval_dry_run | REQ | T-1 | tests/test_release_2_6_0.py::test_trigger_eval_dry_run_dataset_and_report | `--dry-run --json-out` 返回 0，样例 ≥20、覆盖 6 技能、反例 ≥5 |
| AC-2.1 | evals_new_scenarios_and_json | REQ | T-2 | tests/test_release_2_6_0.py::test_run_evals_new_scenarios_and_json_out | `team-pack` 与 `failure-retro` 场景通过且 `--json-out` 输出合法汇总 JSON |
| AC-3.1 | release_metadata_2_6_0 | REQ | T-3 | tests/test_release_2_6_0.py::test_release_metadata_and_changelog_2_6_0 | 6 份 SKILL.md 与 2 份 plugin.json 均为 `2.6.0`，`## 2.6.0` 在 `## 2.5.0` 之前 |
| AC-3.1 | docs_sync_2_6_0 | REQ | T-3 | tests/test_release_2_6_0.py::test_docs_sync_for_2_6_0 | `README.md`、`README.en.md`、`faq.md` 均同步 `events`、`connect --pack`、`retro` 与 11 场景说明 |
| AC-3.2 | offline_redline_2_6_0 | REQ | T-4 | tests/test_release_2_6_0.py::test_eval_scripts_use_stdlib_only_no_network | 评测脚本与引擎脚本零网络模块导入，`self-test` 与全量 pytest 0 失败 |

## 7. 测试命令

在仓库根目录运行（全部离线）：

```bash
python3 -m pytest tests/test_release_2_6_0.py tests/test_external_pr_review.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
python3 evals/run_trigger_evals.py --dry-run
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py && python3 evals/run_trigger_evals.py --dry-run`

### 7.2 验收门

| 检查项 | 命令 | 验证人 | 通过标准 |
| --- | --- | --- | --- |
| 2.6.0 发布与触发评测单测 | `python3 -m pytest tests/test_release_2_6_0.py tests/test_external_pr_review.py -q` | Gemini Neon | 0 失败 |
| 全量 pytest 回归 | `python3 -m pytest tests -q` | Gemini Neon | 0 失败 |
| 引擎离线自检 | `python3 skills/agx-goal-flow/scripts/agx_flow.py self-test` | Gemini Neon | 失败 0 项 |
| 端到端离线评测（11 场景） | `python3 evals/run_evals.py` | Gemini Neon | 11 场景全部通过，失败 0 项 |
| 触发对照评测离线干跑 | `python3 evals/run_trigger_evals.py --dry-run` | Gemini Neon | 退出码 0 |

## 8. 回滚方式

- `evals/run_trigger_evals.py` 为完全独立脚本，不参与主引擎与 CI；回滚时可直接 `git revert` 本次提交，将版本号、文档和评测脚本恢复到 2.5.0（不影响 S-01..S-03 引擎功能）。

## 9. 越界边界（no-scope-creep）

本次仅允许改动以下范围的文件：

```
evals/run_trigger_evals.py
evals/run_evals.py
.gitignore
.claude-plugin/plugin.json
.cursor-plugin/plugin.json
skills/agx-goal-flow/SKILL.md
skills/agx-goal-fix/SKILL.md
skills/agx-goal-commit/SKILL.md
skills/agx-goal-review/SKILL.md
skills/agx-goal-resume/SKILL.md
skills/agx-goal-knowledge/SKILL.md
skills/agx-goal-flow/references/faq.md
README.md
README.en.md
CHANGELOG.md
tests/test_hooks.py
tests/test_git_hooks.py
tests/test_gate_hardening.py
tests/test_external_pr_review.py
tests/test_release_2_6_0.py
.cursor/plans/2026-12-27-trigger-eval-and-release.plan.md
```

严禁改动上述范围以外的任何引擎脚本（`skills/agx-goal-flow/scripts/*.py`）、CI 工作流或既有工作项台账。
