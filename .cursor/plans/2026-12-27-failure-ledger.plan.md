# 错题本与失败事件结构化落盘

Planned-with: Gemini Neon
Suggested-Impl-Model: Muse Ember 1.1
Plan-Kind: sub
Parent-Plan: 2026-12-27-solo-team-evolution
Trace: 1

**起草时核对过的仓库状态：** `main`，提交 `d0a79f5`，版本 2.5.0，2026-12-27。下文行号是起草时的行号。实施时目标行已经移动的，以锚点代码为准，不要按旧行号整段替换。

---

## 1. Goal

将 `advance`、`check-plan`、`check-commit`、`coverage` 的失败原因与手工记录的审查偏差脱敏落盘到 `.rdflow/events.jsonl`，并提供只读的 `events list` / `events stats` 与 `events record` 命令，为后续离线复盘与持续自迭代提供可聚类、可核对的原始错题本。

## 2. 根因与证据

对应主规划差距：**G-01**（过门与校验失败原因未结构化落盘，缺少错题本原始数据）。

| 事实 | 路径与锚点（文件、函数或类） | 起草时的行号 |
| --- | --- | --- |
| `cmd_advance` 失败时仅累加 `gate_failures` 并打印 `problems`，过门成功后直接 `item["gate_failures"] = 0` 清零，失败明细丢失 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_advance`，锚点 `if problems:` 与 `item["gate_failures"] = 0` | 2419–2442 |
| `cmd_check_plan` 校验失败时仅把 `errors` 打印到终端并返回 2，无持久化记录 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_check_plan`，锚点 `if errors:` | 1597–1619 |
| `cmd_check_commit` 在普通模式与 `--hook` 模式下失败均只打印 `errors` 并返回 2/3，无持久化记录 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_check_commit`，锚点 `if not errors:` 与 `if errors:` | 1726–1773 |
| `cmd_coverage` 对账失败时只输出问题列表并返回 2，无持久化记录 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_coverage`，锚点 `def cmd_coverage(` | 2136–2210 |
| 自检 `_self_test_skill_files` 校验两件事：所有 CLI 子命令都必须在技能族 `SKILL.md` 中提到；引擎旁 helper 模块列表写死 | `skills/agx-goal-flow/scripts/agx_flow.py`：`_self_test_skill_files`，锚点 `for name in sorted(_subcommands(parser)):` 与 `for helper in (` | 3023–3030 |
| `test_engine_scripts_never_import_network_modules` 禁止 `skills/*/scripts/*.py` 导入任何网络模块 | `tests/test_external_pr_review.py`：`test_engine_scripts_never_import_network_modules` | 123–129 |

## 3. In scope / Out of scope

### In scope

- 新增 `skills/agx-goal-flow/scripts/agx_events.py`：实现事件 schema 校验、指纹归一化、脱敏过滤、追加写入 `.rdflow/events.jsonl`、`list`/`stats`/`record` 逻辑。
- 修改 `skills/agx-goal-flow/scripts/agx_flow.py`：导入 `agx_events`，注册 `events` 子命令（`list` / `stats` / `record`），在 `cmd_advance`、`cmd_check_plan`、`cmd_check_commit`、`cmd_coverage` 失败出口接入 `agx_events.append_auto(...)`，在 `_self_test_skill_files` helper 列表加入 `agx_events.py`。
- 修改 `skills/agx-goal-flow/SKILL.md`：在「其它命令」一行补充 `events`，确保 `_self_test_skill_files` 子命令覆盖检查通过。
- 新增 `tests/test_failure_ledger.py`：覆盖全部 FR/NFR/AC 场景。

### Out of scope

- 不实现 `retro` 复盘聚类提案命令（留待 W2 的 S-03）。
- 不实现团队包同步（属于 S-02）。
- 不修改任何现有门禁的判定条件、错误文案或退出码（`advance`、`check-plan`、`check-commit`、`coverage` 的返回码与 stdout 输出必须保持原样）。
- 不升级技能版本号（统一留待 W2 S-04 发布 2.6.0 时同步）。
- 不导入网络模块，不引入第三方库，不向未 `init` 的仓库创建 `.rdflow/` 目录。

## 4. 契约引用

完整实现主规划 **C-01** 与 **C-05**：

- **事件文件**：`.rdflow/events.jsonl`（UTF-8，每行一条紧凑 JSON，末尾 `\n`）。
- **单条事件字段（`v: 1`）**：
  - `v`: `1`
  - `at`: ISO-8601 本地时间戳（`agx_shared.now_iso()`）
  - `source`: `"advance" | "check-plan" | "check-commit" | "coverage" | "asset-check" | "manual"`
  - `code`: `"gate_failed" | "plan_lint_error" | "commit_format_error" | "coverage_mismatch" | "asset_stale" | "review_finding"`
  - `topic`: `str`（无则 `""`）
  - `stage`: `str`（无则 `""`）
  - `plan`: `str`（无则 `""`）
  - `summary`: `str`（单行，超过 240 字符截断至 240 字符）
  - `details`: `List[str]`（去重保序，最多 10 条，每条单行且不超过 240 字符）
  - `files`: `List[str]`（经 `relative_name` 校验并去重保序，最多 20 条）
  - `fingerprint`: `sha256((source + "|" + code + "|" + stage + "|" + normalized_summary).encode("utf-8")).hexdigest()[:16]`
- **指纹归一化**：将 7–64 位十六进制串 `\b[0-9a-fA-F]{7,64}\b` 替换为 `<sha>`，将 `第 \d+ 行` 替换为 `第 <n> 行`，折叠连续空白为单空格并去首尾空白。
- **自动落盘守卫**：
  - `AGX_EVENTS` 为 `0` / `off` / `false`（去空白不分大小写）时直接跳过；
  - `(root / ".rdflow" / "config.json").is_file()` 为假时直接跳过；
  - `summary` 和每条 `details` 若命中 `scan_secrets()` 替换为 `"[REDACTED:secret]"`，若命中 `banned_words` 替换为 `"[REDACTED:banned]"`；
  - 文件写入抛 `OSError` 时静默吞掉，绝不改变原命令退出码。
- **手工记录守卫（`events record`）**：
  - 仓库未 `init` 时抛 `Stop`（退出码 `2`）；
  - 对载荷文本执行 `check_public(payload, banned)`，命中疑似密钥或禁用词返回退出码 `3`。
- **CLI 子命令**：
  - `events list [--topic <id>] [--source <source>] [--code <code>] [--limit <N>] [--json]`
  - `events stats [--source <source>] [--code <code>] [--limit <N>] [--json]`
  - `events record --code <code> --summary <text> [--topic <id>] [--stage <stage>] [--plan <Plan-Id>] [--detail <text>]... [--file <rel-path>]...`

### 关键决策与不变量

- **INV-1（门禁零干扰）**：自动落盘永远是只追加的旁路记录，任何时候都不得改变 `advance`、`check-plan`、`check-commit`、`coverage` 的退出码、判定逻辑或既有标准输出文案；未 `init` 仓库绝不新建 `.rdflow/`。
- **INV-2（密钥零落盘）**：自动落盘遇到疑似密钥必须替换为 `[REDACTED:secret]`；手工 `events record` 遇到疑似密钥必须以退出码 3 拒绝，且错误提示不回显密钥原文。
- **INV-3（Python 3.8 纯标准库 + 无网络导入）**：`agx_events.py` 仅使用 `hashlib`、`json`、`os`、`re`、`pathlib`、`typing` 与 `agx_shared`。

## 5. 改动清单

### T-1 新增 `skills/agx-goal-flow/scripts/agx_events.py` 核心模块

- 位置：新建文件 `skills/agx-goal-flow/scripts/agx_events.py`。
- 改之前：文件不存在。
- 改之后：实现以下公开常量与函数（严格兼容 Python 3.8+）：
  ```python
  SOURCES = ("advance", "check-plan", "check-commit", "coverage", "asset-check", "manual")
  CODES = (
      "gate_failed", "plan_lint_error", "commit_format_error",
      "coverage_mismatch", "asset_stale", "review_finding",
  )

  def events_disabled() -> bool: ...
  def events_path(root: Path) -> Path: ...  # project_file(root, ".rdflow/events.jsonl")
  def normalize_summary(text: str) -> str: ...
  def make_fingerprint(source: str, code: str, stage: str, summary: str) -> str: ...
  def sanitize_line(text: str, banned: Sequence[str]) -> str: ...
  def build_event(
      source: str, code: str, summary: str,
      *, topic: str = "", stage: str = "", plan: str = "",
      details: Sequence[str] = (), files: Sequence[str] = (),
      banned: Sequence[str] = (), strict_public: bool = False,
  ) -> Dict[str, Any]: ...
  def append_auto(
      root: Path, cfg: Dict[str, Any], source: str, code: str, problems: Sequence[str],
      *, topic: str = "", stage: str = "", plan: str = "", files: Sequence[str] = (),
  ) -> None: ...
  def load_events(root: Path) -> List[Dict[str, Any]]: ...  # 跳过损坏空行，校验 v==1
  def list_events(root: Path, topic: str = "", source: str = "", code: str = "", limit: int = 20, as_json: bool = False) -> int: ...
  def stats_events(root: Path, source: str = "", code: str = "", limit: int = 10, as_json: bool = False) -> int: ...
  def record_event(root: Path, cfg: Dict[str, Any], args: Any) -> int: ...
  ```
  说明：`append_auto` 先检查 `events_disabled()`、`not (root / ".rdflow" / "config.json").is_file()` 以及 `not problems`；三者任一成立立即 `return`。追加写采用 `open(path, "a", encoding="utf-8", newline="\n")` 并在整个块外捕获 `OSError` / `Stop` 静默返回，确保不破坏调用方退出码。

### T-2 接入 `agx_flow.py` 失败出口与注册 `events` 子命令

- 位置 1：`skills/agx-goal-flow/scripts/agx_flow.py` 顶部导入区（锚点 `import agx_spec`，约第 45 行）。
  - 改之前：只导入 `agx_assets`、`agx_hooks`、`agx_portable`、`agx_spec`。
  - 改之后：在 `import agx_assets` 后增加 `import agx_events`。
- 位置 2：`cmd_advance`（锚点 `if problems:`，约第 2419–2439 行）。
  - 改之前：累加 `gate_failures`、打印 `problems`、达到上限时调用 `_block` 后返回 `finish(2, False, problems)`。
  - 改之后：在 `return finish(2, False, problems)` 前调用：
    ```python
    agx_events.append_auto(
        root, cfg, "advance", "gate_failed", problems,
        topic=args.topic, stage=stage, plan=(item.get("plans") or [""])[-1],
    )
    ```
- 位置 3：`cmd_check_plan`（锚点 `if errors:`，约第 1614 行）。
  - 改之前：仅设置 `failed = True` 并打印 `结论：没有通过。`。
  - 改之后：在 `if errors:` 分支调用：
    ```python
    agx_events.append_auto(
        root, cfg, "check-plan", "plan_lint_error", errors, plan=plan_id_of(path),
    )
    ```
- 位置 4：`cmd_check_commit`（锚点 `if not errors:` 约第 1727 行，以及循环内 `if errors:` 约第 1770 行）。
  - 改之前：普通模式与 `--hook` 模式校验失败时只打印 `errors`。
  - 改之后：在 `--hook` 失败返回前调用 `agx_events.append_auto(root, cfg, "check-commit", "commit_format_error", errors)`；在普通模式循环内 `if errors:` 调用 `agx_events.append_auto(root, cfg, "check-commit", "commit_format_error", errors, plan=args.plan or "")`。
- 位置 5：`cmd_coverage`（锚点 `def cmd_coverage(`，约第 2136 行失败返回前）。
  - 改之前：当对账存在 `problems` 时打印并返回 2。
  - 改之后：在失败返回前调用 `agx_events.append_auto(root, cfg, "coverage", "coverage_mismatch", problems, topic=args.topic)`。
- 位置 6：新增 `cmd_events(args: argparse.Namespace) -> int`，并在 `build_parser()`（锚点 `add("self-test",` 之前，约第 3245 行）注册 `events` 子命令及其子动作 `list`、`stats`、`record`（写法参照 `asset` 的 `add_subparsers` 模式，每个子动作附带 `--repo` `default=argparse.SUPPRESS`）。
- 位置 7：`_self_test_skill_files`（锚点 `for helper in ("agx_shared.py",` 约第 3028 行）和 `skills/agx-goal-flow/SKILL.md`（锚点 `## 其它命令` 约第 48 行）。
  - 改之前：helper 元组含 5 个文件；`SKILL.md` 未列出 `events`。
  - 改之后：helper 元组加入 `"agx_events.py"`；`SKILL.md` 的「其它命令」中加入 `` `events` ``。

### T-3 新增离线单元测试 `tests/test_failure_ledger.py`

- 位置：新建文件 `tests/test_failure_ledger.py`。
- 改之前：文件不存在。
- 改之后：覆盖全部 4 条 FR 与 2 条 NFR 对应的测试函数，验证失败落盘、通过后不丢失历史、未 `init` 不建目录、`AGX_EVENTS=off` 禁用、脱敏替换与手工记录退出码 3、指纹聚类统计以及全量无网络模块导入。

## 6. FR / NFR / AC

- **FR-1**：WHEN 已 `init` 的仓库中 `advance`、`check-plan`、`check-commit` 或 `coverage` 失败，THEN 在不改变原退出码与标准输出的前提下，向 `.rdflow/events.jsonl` 追加一条符合 C-01 的事件，且后续过门成功时不清除历史记录。
  - AC-1.1 [advance_retained,check_plan,check_commit,coverage]：`tests/test_failure_ledger.py` 验证四种命令失败均写入合法 C-01 事件，且 `advance` 后续通过后 `.rdflow/events.jsonl` 仍保留原失败记录。
- **FR-2**：WHEN 仓库未 `init` 或设置了 `AGX_EVENTS=off`，THEN 任何失败命令都不自动写入 `.rdflow/events.jsonl`，且未 `init` 仓库不创建 `.rdflow/` 目录。
  - AC-2.1 [uninitialized_no_dir,env_disabled]：`tests/test_failure_ledger.py` 验证未 `init` 仓库执行失败的 `check-plan` 后 `.rdflow/` 不存在，已 `init` 仓库在 `AGX_EVENTS=off` 时不写入事件。
- **FR-3**：WHEN 失败文本包含疑似密钥或配置禁用词，THEN 自动落盘将该条目脱敏为 `[REDACTED:secret]` 或 `[REDACTED:banned]` 且不中断原命令；WHEN 执行 `events record` 提交疑似密钥或禁用词，THEN 拒绝写入并返回退出码 3 且不回显密钥。
  - AC-3.1 [auto_redact,manual_reject_secret]：`tests/test_failure_ledger.py` 验证自动落盘文件内不包含明文凭据且替换为占位符，`events record` 遇到凭据返回 3 且 stderr 不包含原凭据。
- **FR-4**：WHEN 用户运行 `events record`、`events list` 与 `events stats`，THEN 能够手工记录审查偏差、按条件筛选最新事件，并将仅提交号或行号不同的同类失败归入同一 `fingerprint` 并按频次倒序聚合。
  - AC-4.1 [manual_and_list,fingerprint_stats]：`tests/test_failure_ledger.py` 验证 `events record` 写入 `source="manual"`、`events list --json` 按 `--topic`/`--code` 过滤、`events stats --json` 将不同提交号/行号的同类失败聚为一组并按 `count` 倒序返回。
  - AC-4.2 [no_network_and_selftest]：`tests/test_failure_ledger.py` 与 `tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules` 验证 `agx_events.py` 无网络模块导入且 `agx_flow.py self-test` 退出码为 0。
- **NFR-1**：`agx_events.py` 仅使用 Python 3.8+ 标准库，不导入任何网络模块，且既有 `pytest`、`self-test`、`run_evals.py` 全部通过（由 AC-4.2 覆盖）。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | advance_retained | REQ | T-2 | tests/test_failure_ledger.py::test_advance_failure_recorded_and_retained | `advance` 失败返回 2 且写入 `source=advance,code=gate_failed`；随后补齐条件通过 `advance` 后事件文件仍保留该条记录 |
| AC-1.1 | check_plan | REQ | T-2 | tests/test_failure_ledger.py::test_check_plan_failure_recorded | 含占位符的 plan 执行 `check-plan` 返回 2 且写入 `source=check-plan,code=plan_lint_error` 与对应 `plan` |
| AC-1.1 | check_commit | REQ | T-2 | tests/test_failure_ledger.py::test_check_commit_failure_recorded | 不合格草稿执行 `check-commit --file` 与 `--hook --file` 均写入 `source=check-commit,code=commit_format_error` 且退出码不变 |
| AC-1.1 | coverage | REQ | T-2 | tests/test_failure_ledger.py::test_coverage_failure_recorded | 缺测试映射时 `coverage --check` 返回 2 且写入 `source=coverage,code=coverage_mismatch` |
| AC-2.1 | uninitialized_no_dir | REQ | T-1 | tests/test_failure_ledger.py::test_uninitialized_repo_creates_no_state_dir | 未执行 `init` 的仓库运行失败的 `check-plan` 后 `.rdflow` 目录不存在 |
| AC-2.1 | env_disabled | REQ | T-1 | tests/test_failure_ledger.py::test_env_flag_disables_auto_events | 设置 `AGX_EVENTS=off` 时 `advance` 失败返回 2 但不生成或追加 `.rdflow/events.jsonl` |
| AC-3.1 | auto_redact | REQ | T-1 | tests/test_failure_ledger.py::test_auto_event_redacts_secrets_and_banned_words | 含禁用词或凭据模式的失败信息落盘后被替换为 `[REDACTED:banned]` / `[REDACTED:secret]`，文件中不出现明文 |
| AC-3.1 | manual_reject_secret | REQ | T-1 | tests/test_failure_ledger.py::test_manual_record_rejects_secret_with_code_3 | `events record` 传入疑似凭据返回退出码 3、未写入 `.rdflow/events.jsonl`、stderr 不包含输入凭据原文 |
| AC-4.1 | manual_and_list | REQ | T-3 | tests/test_failure_ledger.py::test_manual_record_and_filtered_list | `events record` 写入 `source=manual` 并带 `--file`；`events list --topic --code --json` 精确过滤且按倒序返回 |
| AC-4.1 | fingerprint_stats | REQ | T-3 | tests/test_failure_ledger.py::test_stats_clusters_by_normalized_fingerprint | 两条仅行号与提交号不同的失败被归为同一 `fingerprint`，`events stats --json` 输出 `count==2` 且按频次倒序排列 |
| AC-4.2 | no_network_and_selftest | REQ | T-3 | tests/test_failure_ledger.py::test_events_module_is_offline_and_in_selftest | `agx_events.py` 无网络模块导入，且 `agx_flow.py self-test` 退出码为 0 |

## 7. 测试命令

在仓库根目录运行（全部离线，无需额外依赖）：

```bash
python3 -m pytest tests/test_failure_ledger.py tests/test_external_pr_review.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests/test_failure_ledger.py -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test`

## 8. 回滚方式

- 运行时临时停用：设置环境变量 `AGX_EVENTS=off`。
- 代码回滚：回退本子规划对应的提交（删除 `agx_events.py`、`tests/test_failure_ledger.py` 并还原 `agx_flow.py` 与 `skills/agx-goal-flow/SKILL.md`）。既有 `.rdflow/events.jsonl` 留存不影响旧版脚本。

## 9. 越界边界（no-scope-creep）

```text
skills/agx-goal-flow/scripts/agx_events.py
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/SKILL.md
tests/test_failure_ledger.py
```

- 不得碰的文件或函数：`skills/agx-goal-flow/scripts/agx_portable.py`、`skills/agx-goal-flow/scripts/agx_assets.py`、`skills/agx-goal-flow/scripts/agx_hooks.py`、`skills/agx-goal-flow/scripts/agx_spec.py`、`skills/agx-goal-knowledge/scripts/scan_changes.py`、`.claude-plugin/plugin.json`、`.cursor-plugin/plugin.json`、以及 `agx_flow.py` 内任何门禁的判定条件。
- 清单以外的改动一律先问用户。用户同意了，过门时加 `--allow-out-of-scope "原因"`，原因会记进台账。
