# 个人开发、团队共享与持续自迭代一体交付方案

Planned-with: Gemini Neon
Suggested-Impl-Model: 本文件是主规划，不直接实施
Plan-Kind: master

**文档类型：** 主规划。只定判断、差距、冻结契约、分层职责、子规划清单、波次和验收门。
**不是：** 实施清单。子规划按第 9 节的要求单独成文，先放 `pending/`，校验通过后再移到规划根目录实施。

**依据：** `agx-goalkit` 仓库 `main` 分支提交 `d0a79f5`（版本 2.5.0，2026-12-27）、`docs/roadmap-next.md`、`evals/RESULTS.md` 及 `skills/agx-goal-flow/scripts/` 源码直接核对。当前基线：`pytest` 160 项通过、自检 269 项失败 0 项、端到端评测 9 场景 109 项失败 0 项。

---

## 1. 判断：做不做

### 1.1 已经有的（不得重做）

| 能力 | 已落地位置（路径 + 符号） | 依据 |
| --- | --- | --- |
| 八阶段研发流程与脚本硬门禁 | `skills/agx-goal-flow/scripts/agx_flow.py`（`cmd_start`、`cmd_advance`、`cmd_coverage`、`lint_plan`、`check_message`） | 2.4.0 门禁加固与 `tests/` 全绿 |
| 单仓库零安装项目内接入 | `skills/agx-goal-flow/scripts/agx_portable.py`（`connect`、`route`、`project_profile`） | `connect --apply` 写入 `.agents/skills/`、`AGENTS.md` 受管块与 `.rdflow/portable.json` |
| 项目经验验证与防过期机制 | `skills/agx-goal-flow/scripts/agx_assets.py`（`record_asset`、`promote_asset`、`live_status`、`recall`） | SHA-256 证据核验，变更即标 `stale` 不再召回 |
| 模块级基线总结维护 | `skills/agx-goal-knowledge/scripts/scan_changes.py` | 按模块上次 `checkpoint` 提交号增量扫描 |
| 可选会话钩子与本机 Git 钩子 | `skills/agx-goal-flow/scripts/agx_hooks.py`（`merge`、`claim`、`merge_git_hook`） | 默认关闭、失败放行、`AGX_HOOKS=off` 可关 |
| 外部合并请求只读审查 | `skills/agx-goal-review/SKILL.md` 与 `tests/test_external_pr_review.py` | 2.5.0 已合入，含 `test_engine_scripts_never_import_network_modules` 红线测试 |

### 1.2 仍然缺的

| 编号 | 差距 | 证据（路径、符号、行号或复现方式） | 用户能感知的后果 |
| --- | --- | --- | --- |
| G-01 | 过门与校验失败原因未结构化落盘，缺少错题本原始数据 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_advance`（2419–2442 行）仅累加 `gate_failures` 并在通过后清零，失败列表只打印到终端；`cmd_check_plan`（1597–1619 行）、`cmd_check_commit`（1705–1773 行）同样不落盘 | 每次规格漏项、越界、格式出错或人工审查揪出的偏差随会话结束消失，无法统计高频重复错误，持续自迭代没有事实输入 |
| G-02 | 多项目团队缺少不依赖外部平台的共享资产同步机制 | `skills/agx-goal-flow/scripts/agx_portable.py`：`_distribution`（87–101 行）只分发硬编码的 6 个内置技能；`connect`（104–188 行）不支持挂载外部团队技能、规则与候选经验 | 单项目靠 `connect --apply` 已可全员零安装，但跨多个项目复用团队技能、规范与避坑经验时仍需手工拷贝，容易版本飘移且无法追踪来源提交 |
| G-03 | 缺少从失败记录与过期经验生成改进提案的离线复盘闭环 | `skills/agx-goal-flow/scripts/agx_flow.py`：`build_parser`（3058–3247 行）与 `agx_assets.py` 无失败聚类、过期清单汇总、改进提案起草及团队包导出命令 | 即使记录了错误和经验，仍需人工逐条翻日志总结，无法形成「执行 → 记错题 → 复盘提案 → 回归验证」的持续自迭代闭环 |
| G-04 | 缺少 2.5+ 真实宿主触发对照基线及新能力发布面同步 | `evals/RESULTS.md` 真实工具记录停在 2.0.0（不点名小修 5 次触发 3 次，早于 `connect`）；`evals/run_evals.py` 尚无机器可读报告输出与团队包/复盘端到端场景 | 不知道接入 `AGENTS.md` 和钩子后不点名触发率是否稳定；新命令未同步进技能文档、端到端评测和双插件清单时自检无法过关 |

### 1.3 结论

**做，且严守轻量化边界：不整体复刻重型团队分发平台，而是在现有纯 Python 标准库引擎上补齐「错题本（G-01）+ 团队共享包单向拉取（G-02）+ 离线复盘提案（G-03）+ 触发基线与发布收口（G-04）」四块拼图。**

分两波实施：

- **W1（基础设施波，S-01 + S-02）**：先把错题本事件落盘（S-01）和团队包单向拉取（S-02）落地。两份子规划只依赖本主规划冻结契约，互不依赖对方尚未落地的代码，可以交由 `Muse Ember 1.1` 子代理依次落地并独立验收。
- **W2（闭环与验证波，S-03 + S-04）**：在 W1 合入后，按已落地的真实事件格式与团队包结构起草并落地离线复盘提案（S-03）以及真实宿主触发基线与 2.6.0 发布收口（S-04）。

完成后，用户只需安装 `agx-goalkit` 一套工具即可覆盖个人开发、单仓零安装团队交付、多仓团队资产共享与持续自迭代，无需强迫团队同时安装另一套分发工具。

---

## 2. 参照：借什么、不借什么

| 参照来源 | 借鉴 | 不借鉴 |
| --- | --- | --- |
| 外部 Git 团队资产分发方案的设计机制 | 用普通 Git 仓库承载团队技能/规则/经验；按提交号锁定版本与冲突保护；通过 PR 评审合并团队资产变更；失败数据驱动技能与规则持续改进 | 不复刻其数十万行多工具适配层、不做 20+ 工具差异化注入、不做 `push` 自动提 PR/MR 托管 API 封装、不做 YAML 工作流引擎、不做容器沙箱运行器、不做用量遥测上报与 Web 看板、不做 MCP/环境变量/模型路由下发 |
| `agx-goalkit` 既有设计（`docs/roadmap-next.md`、`agx_assets.py`、`agx_portable.py`） | 纯 Python 3.8+ 标准库、引擎严禁 import 网络模块、整批预检拒绝覆盖本地手改、经验必须经本仓库验证且随证据哈希变化自动标 `stale`、W0 真实触发对照先测后改 | 不新增第三套入口文件（继续只用 `AGENTS.md` + `context`）、不把真实宿主调用并入离线 CI |

---

## 3. 北极星与非目标

### 3.1 一句话

> 只安装 `agx-goalkit` 一套工具，个人可直接按硬门禁交付并从错题本持续迭代，团队可通过普通 Git 仓库单向同步共享技能、规则与待验经验，普通成员拉取业务仓库即可零安装开箱使用。

### 3.2 非目标（全计划有效，不得顺手做）

- **不引入第三方依赖**：全部产品脚本严格保持 Python 3.8+ 标准库，不引入 `pip` 依赖或 Node.js 运行时。
- **不违反无网络模块红线**：`skills/*/scripts/*.py` 严禁 `import` 任何网络模块（`socket`、`ssl`、`urllib`、`http`、`ftplib`、`smtplib`、`requests`、`httpx`、`aiohttp`），`tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules` 必须全程通过。
- **不做团队推送 CLI（`team push`）与托管平台 API 适配**：团队共享资产的贡献与评审走常规 Git 分支 + PR/MR，不在引擎里封装各 Git 托管平台的建 PR 接口。
- **不做重型平台功能**：不做 Web 看板、不做遥测统计上报、不做 YAML 工作流编排引擎、不做容器沙箱执行、不做跨工具会话迁移、不做 MCP/环境变量/模型密钥统一下发。
- **自迭代严禁改写门禁判定**：任何复盘与改进提案只能针对技能说明、模板、规则、经验资产和回归测试；严禁自动修改源码、严禁自动执行项目命令、严禁放宽 `advance`/`coverage`/`check-plan`/`check-commit` 校验标准。
- **不破坏向后兼容**：2.5.0 及更早版本的 `.rdflow/config.json`、`.rdflow/portable.json`、`.rdflow/items/*.json`、`.rdflow/assets/*.json` 和旧 plan 文件必须保持 100% 可读。

---

## 4. 分层职责

| 层 | 负责 | 不负责 |
| --- | --- | --- |
| 技能指令层（`skills/agx-goal-*/SKILL.md` 及 `references/`） | 引导助手调用引擎命令、解读复盘提案、执行人工授权后的修改与贡献 | 不直接判定过门真伪、不替代脚本校验、不越权执行外部写操作 |
| 确定性门禁内核（`agx_flow.py`、`agx_spec.py`、`agx_shared.py`） | 阶段台账、plan/提交/覆盖校验、越界保护、密钥扫描；全程 100% 离线 | 不访问网络、不自动修改用户业务代码、不向自迭代暴露放松规则的开关 |
| 错题本与复盘层（`agx_events.py`、`agx_retro.py`） | 记录结构化失败事件（脱敏防泄密）、聚类高频错题、汇总过期经验、生成只读改进提案与只读团队包导出 | 不改变原门禁退出码、不自动改写技能或规则文件、不自动提交 |
| 项目接入与团队包层（`agx_portable.py`、`agx_pack.py`、`agx_hooks.py`） | 写入六技能与受管入口块、通过本机 `git` 或本地目录单向拉取团队包并锁定摘要、将共享经验降级导入为 `candidate` | 不推送团队仓库、不覆盖本地手改文件、不越权晋级共享经验、不管理全局用户目录 |
| 经验与知识层（`agx_assets.py`、`scan_changes.py`） | 维护本仓库经验状态机（`candidate`/`verified`/`stale`/`retired`）与模块检查点总结 | 不信任未经本仓库验证命令跑通的外部经验 |

---

## 5. 冻结契约

子规划只能实现这些契约，不能改写。字段名、文件名、事件名、状态名、错误码都以本节为准。确实要改，先改这里，并在第 10 节记下原因。

### C-01 错题本事件格式与查询命令（`.rdflow/events.jsonl`）

- **文件位置**：仓库内 `.rdflow/events.jsonl`，UTF-8，每行一条紧凑 JSON 对象（末尾换行），按时间顺序追加。
- **自动落盘前置条件**：
  1. 环境变量 `AGX_EVENTS`（去空白小写）不为 `0`/`off`/`false`；
  2. 仓库已初始化，即 `.rdflow/config.json` 文件存在（未 `init` 的仓库严禁自动创建 `.rdflow/` 目录）；
  3. 仅在失败时落盘；落盘过程发生 `OSError` 时静默跳过，绝不改变原命令退出码和标准输出。
- **事件字段（`v: 1`，固定键名）**：
  ```json
  {
    "v": 1,
    "at": "2026-12-27T16:50:00+08:00",
    "source": "advance | check-plan | check-commit | coverage | asset-check | manual",
    "code": "gate_failed | plan_lint_error | commit_format_error | coverage_mismatch | asset_stale | review_finding",
    "topic": "string",
    "stage": "string",
    "plan": "string",
    "summary": "string (<= 240 chars)",
    "details": ["string (<= 240 chars, max 10 items)"],
    "files": ["relative path (max 20 items)"],
    "fingerprint": "16-char lowercase hex sha256 prefix"
  }
  ```
- **指纹归一化规则**：`fingerprint = sha256((source + "|" + code + "|" + stage + "|" + normalized_summary).encode("utf-8")).hexdigest()[:16]`，其中 `normalized_summary` 将 `summary` 中的 7–64 位十六进制提交号替换为 `<sha>`、将行号 `第 \d+ 行` 替换为 `第 <n> 行`、将连续空白折叠为单个空格并去首尾空白。
- **脱敏规则**：
  - 自动落盘（`source != "manual"`）：对 `summary` 与 `details` 逐条调用 `agx_shared.scan_secrets(text)` 及检查 `cfg["banned_words"]`；若命中疑似密钥则该字符串替换为 `"[REDACTED:secret]"`，若命中禁用词则替换为 `"[REDACTED:banned]"`，绝不把明文敏感值写入文件。
  - 手工记录（`events record`）：走 `agx_shared.check_public(payload, banned)`，命中疑似密钥或禁用词时直接拒绝写入并返回退出码 `3`。
- **CLI 子命令**：
  - `events list [--topic <id>] [--source <source>] [--code <code>] [--limit <N>] [--json]`（默认 `limit=20`，倒序展示最新记录；`--json` 输出 `{"v": 1, "total": N, "events": [...]}`）。
  - `events stats [--source <source>] [--code <code>] [--limit <N>] [--json]`（默认 `limit=10`，按 `(source, code, fingerprint)` 聚合计数、倒序排列；`--json` 输出 `{"v": 1, "total_events": N, "groups": [{"source", "code", "fingerprint", "count", "last_at", "sample_summary", "topics": [...]}]}`）。
  - `events record --code <review_finding|gate_failed|plan_lint_error|commit_format_error|coverage_mismatch|asset_stale> --summary <text> [--topic <id>] [--stage <stage>] [--plan <Plan-Id>] [--detail <text>]... [--file <rel-path>]...`（要求仓库已 `init`；校验通过后以 `source="manual"` 追加落盘）。
- **归属差距**：G-01
- **回滚开关**：本机设置 `AGX_EVENTS=off` 立即停用自动落盘；删除 `.rdflow/events.jsonl` 不影响台账与门禁。

### C-02 团队共享资产包单向同步契约（`pack.json` + `connect --pack`）

- **团队包目录结构**（本地目录或普通 Git 仓库根目录）：
  ```text
  pack.json                  # 必填，团队包清单
  skills/<skill>/SKILL.md    # 可选，技能目录（含 references/*.md、templates/*.md 等常规文本文件）
  rules/<rule>.md            # 可选，规则文件（UTF-8 Markdown，可选 YAML frontmatter 含 scope 列表）
  assets/<id>.json           # 可选，团队经验模板（JSON，字段同 agx_assets 公开字段：id, kind, scope, summary, why, incident）
  ```
- **`pack.json` 固定字段（`v: 1`）**：
  - `v`：整数 `1`（必填）。
  - `name`：字符串，匹配 `SLUG_RE`，不得为 `"agx"` 或内置六技能名（必填）。
  - `version`：字符串，匹配 `^[0-9]+\.[0-9]+\.[0-9]+$`（必填）。
  - `description`：非空单行字符串（必填）。
  - `skills`：字符串数组，元素匹配 `SLUG_RE` 且不得与 `FAMILY` 内置六技能重名（可选，默认 `[]`）。
  - `rules`：字符串数组，元素匹配 `^[a-z0-9][a-z0-9_.\-]*\.md$`（可选，默认 `[]`）。
  - `assets`：字符串数组，元素匹配 `SLUG_RE`（可选，默认 `[]`）。
- **包内安全校验（任一条失败即整批拒绝，不写任何文件）**：
  - 所有声明的技能目录、规则文件、经验模板必须存在且无符号链接（`is_symlink()` 一律拒绝，退出码 `2`）。
  - 技能目录下只复制允许的常规文本文件（`SKILL.md`、`references/*.md`、`templates/*.md`、`scripts/*.py`），忽略隐藏文件，且路径经 `relative_name` 校验防止穿越。
  - 所有要落盘的文件内容与 `pack.json` 经 `agx_shared.scan_secrets()` 校验，命中疑似密钥返回退出码 `3` 且不打印密钥内容。
- **来源解析与无网络库约束**：
  - `--pack <source>` 支持两类值：（a）本地已存在目录路径（若为 Git 仓库则通过 `git rev-parse HEAD` 取 `rev`，否则 `rev="local"`）；（b）Git URL（以 `https://`、`http://`、`ssh://`、`git@`、`file://` 开头或以 `.git` 结尾），通过 `subprocess.run(["git", ...])` 克隆到临时目录（若指定 `--pack-ref <ref>`，先按分支/标签克隆，失败时拉取并检出指定提交号），读取并校验完成后立即删除临时目录。**严禁 import 任何 Python 网络模块。**
- **项目内目标落点**：
  - 团队技能 → `.agents/skills/team/<pack-name>/<skill-name>/...`
  - 团队规则 → `.agents/rules/team/<pack-name>/<rule-name>.md`
  - 团队经验源副本 → `.agents/team-packs/<pack-name>/assets/<id>.json`
  - 项目候选经验导入 → `.rdflow/assets/<id>.json`：
    - 仅当 `.rdflow/assets/<id>.json` 尚不存在时自动创建，强制设置 `"status": "candidate"`、`"topic": ""`、`"evidence": [{"ref": ".agents/team-packs/<pack-name>/assets/<id>.json", "sha256": "<源副本 sha256>"}]`，**严禁携带 `"fingerprint"` 或 `"verification"`**；
    - 若 `.rdflow/assets/<id>.json` 已存在，绝不覆盖本地经验记录，仅在标准输出提示已保留本地版本；
    - 若后续团队包更新了源副本，本地已 `verified` 的经验将因 `agx_assets.live_status()` 检测到证据哈希变化而自动标为 `stale`，要求在本仓库重新验证后方可召回。
  - `AGENTS.md` 受管块：接入团队包后，在受管块末尾追加只读索引段落 `### Team pack / 团队共享包`（列出包名、版本、锁定 `rev`、团队规则路径与团队技能名），受管块摘要保护机制不变。
- **锁定文件 `.rdflow/portable.json` 扩展**：
  - 保持 `"v": 1` 兼容；新增可选顶层键 `"pack"`：
    ```json
    "pack": {
      "name": "<pack-name>",
      "source": "<原始 --pack 参数>",
      "ref": "<--pack-ref 或空串>",
      "rev": "<锁定 commit SHA 或 local>",
      "version": "<pack.json version>",
      "files": { "<仓库相对路径>": "<sha256>" }
    }
    ```
  - 冲突保护与卸载：若受管团队包文件在项目内被手工改动（当前哈希既不等于上次锁定哈希也不等于目标内容），整批拒绝并返回退出码 `2`；执行 `connect --no-pack --apply` 时仅删除未改动的受管团队包文件并移除 `"pack"` 键，保留 `.rdflow/assets/` 下已导入的项目经验记录。
- **`connect` CLI 扩展**：
  - 新增互斥组：`--pack <source>` 与 `--no-pack`；配套 `--pack-ref <ref>`（必须与 `--pack` 同用，单独传 `--pack-ref` 返回退出码 `1`）。
  - 未传 `--pack` 与 `--no-pack` 且 `.rdflow/portable.json` 中已有 `"pack"` 时，`connect --check` 仅做离线受管文件与入口块一致性检查，绝不自动连网拉取远端。
- **`context` CLI 扩展**：
  - `context --json` 在 `"v": 1` 中新增键 `"team_pack"`（未接入时为 `null`；已接入时为 `{"name", "version", "rev", "skills": [...], "rules": [{"name", "path", "scope": [...]}]}`）。
  - 若提供 `--path`，`"team_pack.rules"` 仅返回未声明 `scope` 或 `scope` 匹配 `--path` 的团队规则。
- **归属差距**：G-02
- **回滚开关**：运行 `connect --no-pack --apply` 一键移除受管团队包；不传 `--pack` 时 `connect` 行为与 2.5.0 完全一致。

### C-03 离线复盘与自迭代提案契约（W2 实现）

- **CLI 子命令**：
  - `retro summary [--since <YYYY-MM-DD>] [--json]`：聚合 `.rdflow/events.jsonl` 高频错题、`stale` 经验清单、最近工作项跳过门禁统计。
  - `retro propose [--min-count <N>] [--out <rel-path>]`：针对频次 ≥ `min-count`（默认 2）的重复失败聚类，在 `.rdflow/proposals/YYYY-MM-DD-<slug>.md` 生成只读改进提案草稿（包含失败证据指纹、建议修改的技能/规则范围、推荐新增的回归用例骨架），并显式声明「禁止放宽门禁判定」。
  - `retro export-pack --name <pack-name> --version <semver> --out <dir>`：将当前仓库已 `verified` 的项目经验与指定技能/规则只读导出为符合 C-02 的团队包目录，供人通过常规 Git PR 贡献到团队仓库。
- **归属差距**：G-03
- **回滚开关**：只读/草稿型命令，删除 `.rdflow/proposals/` 无任何副作用。

### C-04 触发对照评测与 2.6.0 发布面契约（W2 实现）

- **独立触发评测脚本**：`evals/run_trigger_evals.py` 仅在人工执行时调用本机已登录宿主（默认 Claude Code），对比「仅装技能」与「`connect --apply`（可选 `--hooks`）」在 ≥ 20 条样本（含 ≥ 5 条负样本）上的触发率、误触发率（目标 0）、引擎命令调用率、耗时与成本，结果写入 `evals/reports/`（不进 CI）。
- **离线评测扩展**：`evals/run_evals.py` 新增 `--json-out <path>` 输出机器可读摘要，新增 `team-pack` 与 `failure-retro` 两个离线场景。
- **发布面版本一致**：六技能 `SKILL.md`、`.claude-plugin/plugin.json`、`.cursor-plugin/plugin.json` 同步升至 `2.6.0`，`README.md`、`README.en.md`、`CHANGELOG.md` 与 `_self_test_skill_files` 全量对齐。
- **归属差距**：G-04
- **回滚开关**：无，靠回退提交。

### C-05 全局不变量与兼容契约

- **退出码**：`0` 成功、`1` 参数用法错误、`2` 门禁/校验/冲突拒绝、`3` 疑似密钥或禁用词拒绝。
- **运行环境**：Python 3.8+ 纯标准库，严禁在 `skills/*/scripts/*.py` 中导入网络模块。
- **离线边界**：除显式执行 `connect --pack <git-url>` 外，所有子命令（`context`、`advance`、`coverage`、`check-plan`、`check-commit`、`asset`、`events`、`retro`、`hook`、`git-hook`）100% 离线运行。
- **归属差距**：G-01、G-02、G-03、G-04
- **回滚开关**：无，靠回退提交。

---

## 6. 关键数据流

```mermaid
flowchart LR
  teamRepo["团队共享包 Git 仓库\n(pack.json + skills + rules + assets)"]
  connect["connect --pack --apply\n(本机 git 单向拉取 + SHA-256 锁定)"]
  project["业务仓库\n.agents/skills/team/ + .agents/rules/team/\n+ .rdflow/assets/(candidate)"]
  verify["asset promote --run\n(本仓库实跑验证)"]
  flow["日常交付\ncontext -> plan -> build -> advance"]
  events[".rdflow/events.jsonl\n(脱敏错题本)"]
  retro["retro summary / propose\n(W2 离线聚类与提案)"]
  human["人工审阅 + 常规流程修改技能/规则\n(严禁改门禁判定)"]

  teamRepo -->|"单向拉取"| connect
  connect --> project
  project -->|"重新验证后才召回"| verify
  verify -->|"context --path"| flow
  flow -->|"过门/校验失败自动追加"| events
  events --> retro
  retro --> human
  human -->|"常规 Git PR 沉淀回团队包"| teamRepo
```

---

## 7. 风险与对策

| 风险 | 对策 |
| --- | --- |
| 引入网络请求破坏 `test_engine_scripts_never_import_network_modules` 红线 | `agx_pack.py` 只通过本机 `git` 子进程克隆或直接读取本地目录，绝不导入任何 Python 网络库；所有单测和离线评测使用本地目录与 `git init --bare` 本地仓库覆盖 |
| 团队共享经验未经本仓库验证直接生效，误导其他项目开发 | C-02 强制规定导入 `.rdflow/assets/` 的团队经验状态一律为 `candidate`、无 `verification` 与 `fingerprint`，且将源副本作为证据文件；必须通过本仓库 `asset promote --run` 才能进入 `context --path`，上游更新后因哈希变化自动标 `stale` |
| 失败日志意外泄露密钥或项目禁用词，或因落盘异常影响门禁退出码 | C-01 规定自动落盘前经 `scan_secrets` 与 `banned_words` 脱敏替换，I/O 异常静默跳过；`events record` 严格走 `check_public` 返回退出码 3；未 `init` 仓库绝不写入 |
| 自迭代修改放宽门禁判定（奖励作弊） | C-03 规定 `retro` 为只读/草稿工具，绝不自动改文件、不触碰门禁代码；提案模板显式禁止改动门禁判定逻辑，一切修改走人工审批与回归测试门 |
| W1 两份子规划同时修改 `agx_flow.py` 引发合并冲突 | 明确合入顺序：先合入 S-01（`failure-ledger`），再同步最新 `agx_flow.py` 合入 S-02（`team-pack-sync`）；各自核心逻辑独立落在 `agx_events.py` 与 `agx_pack.py` 新模块，把对 `agx_flow.py` 的改动压缩到命令注册与极薄调用层 |
| `connect --pack` 覆盖用户手改的团队技能/规则，或误删内置六技能 | 团队包强制隔离在 `.agents/skills/team/<pack-name>/` 与 `.agents/rules/team/<pack-name>/`，`pack.json` 禁止与内置六技能重名；接入前整批核对 `.rdflow/portable.json` 摘要，有任何手改冲突整批拒绝写入 |

---

## 8. 子规划清单

规划模型与实施模型按用户要求配置：主规划及 W1 子规划由 `Gemini Neon` 起草，子规划交由 `Muse Ember 1.1` 作为子代理实施。

| 子规划 | 文件名（先放 `pending/`） | 内容 | 差距 | 波次 | 依赖 | 规划模型（用户指定） | 实施模型（用户指定） | 推荐档位与理由 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S-01 | `2026-12-27-failure-ledger.plan.md` | 新建 `agx_events.py`，实现 `.rdflow/events.jsonl` 脱敏落盘、指纹归一化、`events list/stats/record` 子命令及 `advance`/`check-plan`/`check-commit`/`coverage` 接线 | G-01 | W1 | 无 | Gemini Neon | Muse Ember 1.1 | 代码专精中档（`muse-ember-1.1-medium` 或 `high`）：契约冻结清晰、纯后端 Python 模块与单测 |
| S-02 | `2026-12-27-team-pack-sync.plan.md` | 新建 `agx_pack.py`，实现团队共享包校验、本机 `git`/本地目录单向拉取、`connect --pack/--pack-ref/--no-pack` 锁定与冲突保护、共享经验降级导入及 `context` 团队规则召回 | G-02 | W1 | 无 | Gemini Neon | Muse Ember 1.1 | 代码专精高档（`muse-ember-1.1-high`）：涉及路径安全、摘要防覆盖、临时目录清理与 Git 仓库边界 |
| S-03 | `2026-12-27-retro-self-evolution.plan.md` | 新建 `agx_retro.py`，实现 `retro summary/propose/export-pack` 离线复盘聚类、提案生成与只读团队包导出 | G-03 | W2 | S-01、S-02 | Gemini Neon | Muse Ember 1.1 | 代码专精中档（`muse-ember-1.1-medium`）：基于 W1 实际落地的事件与团队包结构做聚合与导出 |
| S-04 | `2026-12-27-trigger-eval-and-release.plan.md` | 新增 `evals/run_trigger_evals.py` 真实宿主触发基线、`evals/run_evals.py` JSON 输出与 2 个新离线场景，并统一 2.6.0 文档、技能与插件清单 | G-04 | W2 | S-01、S-02、S-03 | Gemini Neon | Muse Ember 1.1 | 代码专精中档（`muse-ember-1.1-medium`）：评测脚本、端到端回归与发布面一致性收口 |

**合入顺序：** W1 内先合入 S-01（`2026-12-27-failure-ledger.plan.md`），再基于合入后的 `agx_flow.py` 同步行号并实施/合入 S-02（`2026-12-27-team-pack-sync.plan.md`）。若并发启动两个子代理开发，S-02 必须在合并前变基到 S-01 提交并复跑全套测试。

**起草节奏：** 本次仅起草 W1 的 S-01 与 S-02 两份子规划。W1 全部合入并通过验收门后，再按实际落地的 `agx_events.py` 与 `agx_pack.py` 接口起草 W2 的 S-03 与 S-04。

### 验收门

每一波的验证人由用户指定，且不得是这一波的实施模型（`Muse Ember 1.1`）。

| 波次 | 进入下一波的条件 | 验证人（用户指定） |
| --- | --- | --- |
| W1 | S-01 与 S-02 的完成判定命令全部退出码 0；全量运行 `python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py` 退出码 0；`tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules` 通过；临时仓库实测「`connect --pack <本地团队包> --apply` → `context` 召回团队规则 → 触发一次 `advance` 失败 → `events stats` 看到聚类」闭环通过 | human（或 Gemini Neon + script，非 Muse Ember 1.1） |
| W2 | S-03 与 S-04 的完成判定命令全部退出码 0；全量 `pytest`、`self-test`、`run_evals.py`（11 场景）在 Python 3.8 与 3.13 均通过；`run_trigger_evals.py` 产出 20+ 样本触发基线 JSON 且负样本误触发为 0；2.6.0 双清单与六技能版本一致 | human（非 Muse Ember 1.1） |

---

## 9. 子规划必须包含的内容

1. 标题，随后五行：`Planned-with`、`Suggested-Impl-Model`、`Plan-Kind: sub`、`Parent-Plan: 2026-12-27-solo-team-evolution`、`Trace: 1`。
2. Goal：一句话。
3. 根因与证据：对应的 G-编号，实际读过的文件路径、符号、行号。
4. In scope / Out of scope：Out of scope 至少包含第 3.2 节里相关的条目。
5. 契约引用：实现哪些 C-编号，字段原样照抄。
6. 改动清单：文件路径、函数或类名、锚点代码、改之前和改之后。
7. FR / NFR / AC：每条 FR 至少一条 `AC-<FR 号>.<序号> [场景,...]`，并配完整 6 列覆盖矩阵。
8. 测试命令：能直接复制运行。
9. 完成判定：一条命令，退出码为 0 就算这份子规划做完了。验证人运行的就是这一条。
10. 回滚方式。
11. 越界边界：不得碰的文件或函数，以及通配符范围代码块。

---

## 10. 变更记录

| 日期 | 变更 | 原因 |
| --- | --- | --- |
| 2026-12-27 | 初稿 | 明确不整体复刻重型团队分发平台，在 `agx-goalkit` 内补齐错题本、团队包单向拉取与持续自迭代闭环，并拆分两波子规划由 `Muse Ember 1.1` 子代理分步实施 |
