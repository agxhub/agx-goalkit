# 子规划 S-03：离线复盘与自迭代提案（retro）

Planned-with: Gemini Neon
Suggested-Impl-Model: Muse Ember 1.1
Plan-Kind: sub
Parent-Plan: 2026-12-27-solo-team-evolution
Trace: 1

**起草时核对过的仓库状态：** `feat/solo-team-evolution`，提交 `a82bc72`（W1 S-01 `8600818` 与 S-02 `a82bc72` 已落地），2026-12-27。下文行号是起草时的行号；实施时若行号微移，以代码锚点为准。

## 1. Goal

在 `agx-goalkit` 引擎中实现只读离线复盘与自迭代闭环（`retro summary` / `retro propose` / `retro export-pack`），把错题本失败聚类、工作项台账与已验证项目经验转化为可审阅的提案草稿和可直接接入的团队共享包（`pack.json`），同时严守“不自动改写源码/技能/门逻辑、不自动晋级经验、不导出未验证或含敏感信息内容”红线。

## 2. 根因与证据

- **问题根因**：W1 已完成结构化失败事件记录（`skills/agx-goal-flow/scripts/agx_events.py`）和单向团队共享包同步（`skills/agx-goal-flow/scripts/agx_pack.py`），但缺少把本地错题本与已验证经验向上聚合、生成审阅提案草稿并一键导出为团队共享包的工具入口。
- **源码证据（核对自提交 `a82bc72`）**：
  - `skills/agx-goal-flow/scripts/agx_events.py` 已暴露 `load_events(root)`、`SOURCES`、`CODES`、`make_fingerprint`，事件字段固定为 `v/at/source/code/topic/stage/plan/summary/details/files/fingerprint`。
  - `skills/agx-goal-flow/scripts/agx_assets.py` 已暴露 `KINDS`、`STATUSES`、`assets_dir(root)`、`record_asset`；`_blocked_ref` 明确禁止 `.rdflow/local/` 作为经验证据，因此 `retro propose --as-asset` 默认应以非 local 的 `--out` 或 `.rdflow/events.jsonl` 作为证据。
  - `skills/agx-goal-flow/scripts/agx_pack.py` 第 131-281 行已定义团队包契约：清单文件名为 `pack.json`（含 `v: 1`、`name`、`version`、`description`、`skills`、`rules`、`assets` 列表），规则位于 `rules/<file>.md`（匹配 `RULE_FILE_RE`），经验模板位于 `assets/<id>.json`（由 `validate_asset_template` 校验）。
  - `tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules` 禁止 `skills/*/scripts/*.py` 导入任何网络模块，因此 `agx_retro.py` 必须纯 Python 3.8+ 标准库实现。

## 3. In scope / Out of scope

### In scope
- 新建 `skills/agx-goal-flow/scripts/agx_retro.py`，实现 `summary_retro`、`propose_retro`、`export_pack`。
- 修改 `skills/agx-goal-flow/scripts/agx_flow.py`，接线 `cmd_retro`、`build_parser()` 中的 `retro` 子命令，以及 `_self_test_skill_files` 中的 `"agx_retro.py"`。
- 修改 `skills/agx-goal-flow/SKILL.md`，补充 `retro` 子命令用法与只读红线说明。
- 新建 `tests/test_retro.py`，完整覆盖 FR/NFR/AC 与覆盖矩阵。

### Out of scope
- 不修改 `agx_events.py`、`agx_pack.py`、`agx_portable.py`、`agx_assets.py`、`agx_shared.py`、`agx_spec.py`、`agx_hooks.py`。
- 不修改其它五个技能目录的 `SKILL.md`、`.claude-plugin/plugin.json`、`.cursor-plugin/plugin.json`（留给 S-04）。
- 不修改 `evals/`、`README.md`、`README.en.md`、`CHANGELOG.md`（留给 S-04）。
- 不实现自动改写技能正文、自动放宽过门规则、自动推送远端或调用任何 LLM/网络接口。

## 4. 契约引用

实现主规划 `2026-12-27-solo-team-evolution` 的 **G-03** 与 **C-03**，并与 **C-01**（错题本）及 **C-02**（团队包）无缝衔接：
- **命令契约（C-03）**：
  - `retro summary [--window <days>] [--min-count <n>] [--json]`
  - `retro propose [--window <days>] [--min-count <n>] [--out <path>] [--as-asset <id>] [--evidence <ref>]`
  - `retro export-pack --out <dir> --name <slug> --version <semver> [--description <text>] [--include-rules <glob>] [--assets-only]`
- **只读与安全红线**：
  - `retro summary` 绝对只读，不修改 `.rdflow/` 下任何文件。
  - `retro propose` 默认输出 `.rdflow/local/retro-proposal.md`；拒绝写入 `.git/`、`skills/`、`.rdflow/config.json`、`.rdflow/items/`、`.rdflow/assets/` 或仓库外路径；`--as-asset <id>` 写入的经验状态恒为 `"candidate"`。
  - `retro export-pack` 仅导出状态为 `"verified"` 且证据未过期的资产；写出前对导出资产与规则执行 `scan_secrets` 与 `check_public`（含 `banned_words`），命中即返回退出码 3 且不写 `pack.json`。
  - 与 `agx_pack.load_pack` 完全兼容：导出目录包含 `pack.json`、`assets/<id>.json`、`rules/<file>.md`，可直接供第二仓库执行 `connect --pack <out_dir> --apply`。

## 5. 改动清单

### T-1 新建 `skills/agx-goal-flow/scripts/agx_retro.py`（summary 聚合）与核心只读辅助
纯 Python 3.8+ 标准库（不用 `str.removeprefix` 或运行时 `X | Y` 类型语法），零网络模块导入：
1. `summary_retro(root: Path, window_days: int = 30, min_count: int = 2, as_json: bool = False) -> int`
   - 校验 `window_days >= 0`、`min_count >= 1`。
   - 调用 `agx_events.load_events(root)`，按 `window_days` 过滤最近 N 天事件（`window_days == 0` 表示全部；ISO 时间兼容 `Z` 与 `+08:00` 偏移，解析失败保守保留）。
   - 按 `(source, code, fingerprint)` 聚类，收集 `count`、`last_at`、`sample_summary`、`topics`、`stages`、`files`（去重保序，最多 10 个）；过滤 `count >= min_count` 后按 `(count, last_at, fingerprint)` 降序排列。
   - 只读遍历 `.rdflow/items/*.json` 统计 `{"total", "done", "blocked", "gate_failures"}`。
   - 只读检查 `.rdflow/assets/*.json`（复用 `agx_assets` 只读逻辑，绝不写盘；对已验证但证据哈希失效的资产计入 `stale`）统计 `{"total", "verified", "candidate", "stale", "retired"}`。
   - `--json` 输出单行 JSON：`{"v": 1, "window_days": window_days, "min_count": min_count, "events_total": len(filtered), "clusters": clusters, "items": items_stat, "assets": assets_stat}`。

### T-2 在 `skills/agx-goal-flow/scripts/agx_retro.py` 中实现 `propose_retro`
2. `propose_retro(root: Path, cfg: Dict[str, Any], window_days: int = 30, min_count: int = 2, out_path: str = "", as_asset: str = "", evidence: Sequence[str] = ()) -> int`
   - 默认输出路径 `.rdflow/local/retro-proposal.md`；若指定 `--out`，通过 `project_file(root, out_path)` 校验位于仓库内且不含符号链接，禁止指向 `.git/`、`skills/`、`.rdflow/config.json`、`.rdflow/items/`、`.rdflow/assets/`（命中抛出 `Stop`）。
   - 写出中文 Markdown 提案草稿：显式声明「仅供人工审阅，未自动修改源码、技能正文或流程门校验逻辑；任何改写均不得弱化过门校验」，列出高频聚类表、按 `code` 分类的改进建议草稿、以及建议执行的 `asset record` / `asset promote` 命令。
   - 若指定 `--as-asset <id>`：要求至少有 1 条命中聚类；证据优先取 `--evidence`，其次非 `.rdflow/local/` 的 `--out`，否则 `.rdflow/events.jsonl`（需存在）；调用 `agx_assets.record_asset` 写入 `candidate` 经验（`kind="rule"`, `incident=True`），输出提示人工审核后运行 `asset promote`。

### T-3 在 `skills/agx-goal-flow/scripts/agx_retro.py` 中实现 `export_pack`
3. `export_pack(root: Path, cfg: Dict[str, Any], out_dir: str, name: str, version: str, description: str = "", include_rules: Sequence[str] = (), assets_only: bool = False) -> int`
   - 校验 `name` 匹配 `SLUG_RE` 且非 `"agx"` 且不与内置技能重名、`version` 匹配 `agx_pack.SEMVER_RE`；`description` 默认 `"Shared team pack exported by agx-goalkit"`（非空单行）。
   - 校验 `out_dir` 解析后不指向仓库自身 `.git/` 或 `skills/`，且目标路径及已存在内容无符号链接。
   - 只收集状态为 `"verified"` 且证据全部仍然有效的资产（跳过 `candidate`/`stale`/`retired` 及证据已变更的资产）。
   - 若未传 `--assets-only` 且提供 `--include-rules <glob>`，在仓库内匹配 `.md` 文件（排除 `.git/`、`.rdflow/local/`、`.agents/` 与符号链接），校验文件名符合 `agx_pack.RULE_FILE_RE` 且无重名冲突。
   - 资产与规则均为空时抛出 `Stop`。
   - 写出前对所有导出资产的 `summary`/`why`/`scope` 及全部规则文本执行 `scan_secrets` 与 `check_public(text, cfg.get("banned_words") or [])`，命中即 `raise Stop(..., code=3)` 且不写出 `pack.json`。
   - 写出 `<out_dir>/pack.json`（`v: 1`, `name`, `version`, `description`, `skills: []`, `rules: ["<file>.md"]`, `assets: ["<id>"]`）、`<out_dir>/assets/<id>.json`（由 `agx_pack.validate_asset_template` 校验通过的模板结构）及 `<out_dir>/rules/<file>.md`。

### T-4 CLI 接线、文档同步与离线测试
- 修改 `skills/agx-goal-flow/scripts/agx_flow.py`：顶部 `import agx_events` 后添加 `import agx_retro`；在 `cmd_events` 后新增 `cmd_retro`；在 `build_parser()` 注册 `retro summary/propose/export-pack`；在 `_self_test_skill_files` 的辅助脚本元组中加入 `"agx_retro.py"`。
- 修改 `skills/agx-goal-flow/SKILL.md`：在命令速查或自迭代章节补充 `retro summary`、`retro propose`、`retro export-pack` 的命令与只读/人工审阅红线说明。
- 新建 `tests/test_retro.py`：实现覆盖矩阵中列出的全部测试函数。

## 6. FR / NFR / AC

- **FR-1**：WHEN 用户执行 `retro summary [--window <days>] [--min-count <n>] [--json]`，THEN 只读聚合窗口内的失败事件聚类、工作项台账统计与经验资产健康度，不修改 `.rdflow/` 下任何文件。
  - AC-1.1 [retro_summary,retro_window]：`tests/test_retro.py` 验证重复过门失败后 `retro summary --json` 输出正确的高频指纹聚类、`items` 与 `assets` 统计、只读不变性，以及 `--window` 和 `--min-count` 过滤准确。
- **FR-2**：WHEN 用户执行 `retro propose [--window <days>] [--min-count <n>] [--out <path>] [--as-asset <id>] [--evidence <ref>]`，THEN 仅生成可审阅的 Markdown 提案草稿且拒绝写入受保护路径；当提供 `--as-asset <id>` 时，仅写入 `candidate` 状态候选经验，绝不自动晋级为 `verified`。
  - AC-2.1 [retro_propose_readonly,retro_propose_asset]：`tests/test_retro.py` 验证默认写出 `.rdflow/local/retro-proposal.md`、拒绝写入 `skills/` 与 `.rdflow/config.json`，以及 `--as-asset` 生成的经验恒为 `candidate` 状态。
- **FR-3**：WHEN 用户执行 `retro export-pack --out <dir> --name <slug> --version <semver> [--description <text>] [--include-rules <glob>] [--assets-only]`，THEN 仅导出已验证且证据未过期的经验与可选规则，写出前拦截疑似密钥与禁词，并生成可被第二仓库 `connect --pack <dir> --apply` 直接接入的 `pack.json` 团队包。
  - AC-3.1 [retro_export_verified_only,retro_export_roundtrip,retro_export_security]：`tests/test_retro.py` 验证只导出 `verified` 资产、导出包在第二仓库通过 `connect --pack --apply` 无损接入且经验为 `candidate`、以及命中疑似密钥或禁词时返回退出码 3 且不写 `pack.json`。
  - AC-3.2 [retro_offline_redline]：`tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules` 与 `agx_flow.py self-test` 全部通过。
- **NFR-1**：`agx_retro.py` 仅使用 Python 3.8+ 标准库且零网络模块导入，通过既有红线测试与全量 `self-test`（由 AC-3.2 覆盖）。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | retro_summary | REQ | T-1 | tests/test_retro.py::test_retro_summary_clusters_and_counts | `clusters` 包含高频指纹，工作项与资产统计准确且 `.rdflow/` 文件内容只读不变 |
| AC-1.1 | retro_window | REQ | T-1 | tests/test_retro.py::test_retro_summary_window_and_min_count | `--window` 与 `--min-count` 过滤结果严格准确 |
| AC-2.1 | retro_propose_readonly | REQ | T-2 | tests/test_retro.py::test_retro_propose_draft_and_rejects_protected_paths | 默认写入 `.rdflow/local/retro-proposal.md`，拒绝写入 `skills/` 与 `.rdflow/config.json` |
| AC-2.1 | retro_propose_asset | REQ | T-2 | tests/test_retro.py::test_retro_propose_as_asset_stays_candidate | `--as-asset` 写入 `.rdflow/assets/<id>.json` 且 `status == "candidate"` |
| AC-3.1 | retro_export_verified_only | REQ | T-3 | tests/test_retro.py::test_retro_export_pack_only_verified_assets | 仅导出 `verified` 资产，跳过 `candidate`、`stale`、`retired` |
| AC-3.1 | retro_export_roundtrip | REQ | T-3 | tests/test_retro.py::test_retro_export_pack_roundtrip_into_second_repo | 第二仓库 `connect --pack <dir> --apply` 成功接入，经验为 `candidate`，规则在 `context` 召回 |
| AC-3.1 | retro_export_security | REQ | T-3 | tests/test_retro.py::test_retro_export_pack_blocks_secrets_and_banned_words | 命中疑似密钥或禁词返回退出码 3 且不写 `pack.json` |
| AC-3.2 | retro_offline_redline | REQ | T-4 | tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules | 全引擎脚本零网络模块导入，`agx_flow.py self-test` 0 失败 |

## 7. 测试命令

在仓库根目录运行（全部离线）：

```bash
python3 -m pytest tests/test_retro.py tests/test_failure_ledger.py tests/test_team_pack.py tests/test_external_pr_review.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests/test_retro.py tests/test_external_pr_review.py -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test`

### 7.2 验收门

| 检查项 | 命令 | 验证人 | 通过标准 |
| --- | --- | --- | --- |
| S-03 单元测试与红线 | `python3 -m pytest tests/test_retro.py tests/test_external_pr_review.py -q` | Gemini Neon | 0 失败 |
| 全量 pytest 回归 | `python3 -m pytest tests -q` | Gemini Neon | 0 失败 |
| 引擎离线自检 | `python3 skills/agx-goal-flow/scripts/agx_flow.py self-test` | Gemini Neon | 失败 0 项 |
| 端到端离线评测 | `python3 evals/run_evals.py` | Gemini Neon | 失败 0 项 |

## 8. 回滚方式

- `retro` 为完全可选的独立子命令，不侵入已有过门判定路径；回滚时只需 `git revert` 本子规划对应提交，或直接删除 `skills/agx-goal-flow/scripts/agx_retro.py` 与 `tests/test_retro.py` 并还原 `agx_flow.py` / `skills/agx-goal-flow/SKILL.md` 中的接线。
- 已生成的 `.rdflow/local/retro-proposal.md` 位于本地忽略目录，可直接删除，不影响仓库状态。

## 9. 越界边界（no-scope-creep）

本次仅允许改动以下范围的文件：

```
skills/agx-goal-flow/scripts/agx_retro.py
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/SKILL.md
tests/test_retro.py
.cursor/plans/2026-12-27-retro-self-evolution.plan.md
```

严禁改动上述范围以外的任何源码、配置、技能文档、评测脚本或既有工作项台账。
