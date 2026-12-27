# 团队共享资产包单向拉取与本地验证导入

Planned-with: Gemini Neon
Suggested-Impl-Model: Muse Ember 1.1
Plan-Kind: sub
Parent-Plan: 2026-12-27-solo-team-evolution
Trace: 1

**起草时核对过的仓库状态：** `main`，提交 `d0a79f5`，版本 2.5.0，2026-12-27。下文行号是起草时的行号。实施时目标行已经移动的，以锚点代码为准，不要按旧行号整段替换。

---

## 1. Goal

扩展 `connect` 支持通过 `--pack` 从本地目录或普通 Git 仓库单向拉取团队共享技能、规则与经验模板，在项目仓库内受管落盘、锁定 SHA-256 与来源提交号、冲突整批拒绝，并将共享经验以 `candidate` 状态导入且通过 `context` 按路径召回团队规则，使多项目团队只装 `agx-goalkit` 即可零安装共享资产。

## 2. 根因与证据

对应主规划差距：**G-02**（多项目团队缺少不依赖外部平台的共享资产同步机制）。

| 事实 | 路径与锚点（文件、函数或类） | 起草时的行号 |
| --- | --- | --- |
| `_distribution()` 仅遍历硬编码的 `FAMILY` 六个内置技能，无法携带团队扩展技能与规则 | `skills/agx-goal-flow/scripts/agx_portable.py`：`_distribution`，锚点 `for name in FAMILY:` | 87–101 |
| `connect()` 与 `.rdflow/portable.json` 仅有 `files`/`blocks`/`hooks`，没有团队包锁定记录、卸载参数与团队规则受管索引 | `skills/agx-goal-flow/scripts/agx_portable.py`：`connect`，锚点 `def connect(` 与 `_block(` | 57–64；104–188 |
| `cmd_connect` 与 `build_parser()` 尚无 `--pack`、`--pack-ref`、`--no-pack` 参数 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_connect`（990–995 行）、`build_parser`（3071–3080 行） | 990–995；3071–3080 |
| `cmd_context` 返回的 JSON 与文本只含内置 `entrypoints`/`checks`/`summaries`/`assets`，无团队包信息与团队规则按路径匹配结果 | `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_context`，锚点 `data = {` | 1012–1040 |
| `agx_assets.py` 的 `_load()` 与 `live_status()` 天然支持以仓库内相对文件作为证据并检测 SHA-256 变化，团队经验源副本落盘后可直接复用该防过期机制 | `skills/agx-goal-flow/scripts/agx_assets.py`：`_load`（95–107 行）、`live_status`（120–130 行） | 95–130 |
| `test_engine_scripts_never_import_network_modules` 严格禁止在 `skills/*/scripts/*.py` 导入网络模块，因此 Git 拉取只能通过本机 `git` 子进程实现 | `tests/test_external_pr_review.py`：`test_engine_scripts_never_import_network_modules` | 123–129 |

## 3. In scope / Out of scope

### In scope

- 新增 `skills/agx-goal-flow/scripts/agx_pack.py`：实现 `pack.json` 解析与严格校验、本地目录/本机 `git` 临时克隆读取、防符号链接/防路径穿越/密钥扫描、团队技能/规则/经验源副本文件集合生成、团队规则 frontmatter `scope` 解析与按 `--path` 过滤、以及本地 `.rdflow/assets/<id>.json` 降级导入为 `candidate`。
- 修改 `skills/agx-goal-flow/scripts/agx_portable.py`：`connect` 增加 `pack_source`、`pack_ref`、`remove_pack` 参数，整合受管文件预检、冲突整批拒绝、`.rdflow/portable.json` 的 `"pack"` 键读写、`--no-pack` 安全卸载、以及 `AGENTS.md` 受管块追加团队包只读索引。
- 修改 `skills/agx-goal-flow/scripts/agx_flow.py`：`cmd_connect` 与 `build_parser()` 接入 `--pack`、`--pack-ref`、`--no-pack`；`cmd_context` 输出 `"team_pack"` 字段与匹配的团队规则；`_self_test_skill_files` helper 元组增加 `"agx_pack.py"`。
- 新增 `tests/test_team_pack.py`：用本地目录与 `tmp_path` 内的裸 Git 仓库（`git init --bare`）全离线覆盖全部 FR/NFR/AC。

### Out of scope

- 不实现 `team push`、不调用任何 Git 托管平台 API、不自动建分支或提 PR/MR。
- 不同步 MCP 配置、环境变量、模型密钥、外部钩子或 Web 看板。
- 不修改 `agx_assets.py` 的验证晋级规则（团队经验导入后必须按既有 `asset promote --reviewer ... --run ...` 晋级）。
- 不升级技能版本号（留待 W2 S-04 发布 2.6.0 时统一同步）。
- 不导入任何 Python 网络模块。

## 4. 契约引用

完整实现主规划 **C-02** 与 **C-05**：

- **`pack.json` 结构（`v: 1`）**：
  - `v`: `1`
  - `name`: 匹配 `SLUG_RE`，不得为 `"agx"` 或内置六技能名（`FAMILY`）
  - `version`: 匹配 `^[0-9]+\.[0-9]+\.[0-9]+$`
  - `description`: 非空单行字符串
  - `skills`: `List[str]`（默认 `[]`，每项匹配 `SLUG_RE` 且不得在 `FAMILY` 中）
  - `rules`: `List[str]`（默认 `[]`，每项匹配 `^[a-z0-9][a-z0-9_.\-]*\.md$`）
  - `assets`: `List[str]`（默认 `[]`，每项匹配 `SLUG_RE`）
- **团队包落点**：
  - 技能：`.agents/skills/team/<pack-name>/<skill>/...`（只收 `SKILL.md`、`references/*.md`、`templates/*.md`、`scripts/*.py`，忽略点文件）
  - 规则：`.agents/rules/team/<pack-name>/<rule>.md`
  - 经验源副本：`.agents/team-packs/<pack-name>/assets/<id>.json`
  - 项目经验候选导入：`.rdflow/assets/<id>.json`（仅当目标不存在时创建；强制 `"status": "candidate"`、`"topic": ""`、无 `"fingerprint"`、无 `"verification"`、`"evidence": [{"ref": ".agents/team-packs/<pack-name>/assets/<id>.json", "sha256": "<源副本 sha256>"}]`）
- **安全与错误码**：
  - 符号链接、路径穿越、重名技能、缺失声明文件、手改受管文件冲突 → 退出码 `2` 且整批不写盘；
  - 包内任意文件命中 `agx_shared.scan_secrets()` → 退出码 `3` 且不回显密钥、整批不写盘；
  - `--pack` 与 `--no-pack` 同时传入，或未传 `--pack` 单独传 `--pack-ref` → 退出码 `1`。
- **`.rdflow/portable.json` 扩展**：新增可选顶层键 `"pack": {"name", "source", "ref", "rev", "version", "files": {relpath: sha256}}`。
- **`context --json` 扩展**：新增顶层键 `"team_pack"`（未接入为 `None`；已接入为 `{"name", "version", "rev", "skills": [...], "rules": [{"name", "path", "scope": [...]}]}`）。

### 关键决策与不变量

- **INV-1（离线不偷连）**：未显式传入 `--pack` 时，`connect` 与 `connect --check` 绝不触发 `git clone`/`git fetch`；已接入团队包时只离线校验已落盘的受管文件摘要与入口块。
- **INV-2（共享经验零自动信任）**：从团队包导入的经验永远以 `candidate` 落盘，永远不会未经本仓库 `asset promote --run` 就出现在 `context --path` 的 `assets` 列表里；上游团队包更新经验源副本后，本仓库已 `verified` 的同条经验因证据文件哈希改变而自动变为 `stale`。
- **INV-3（整批原子预检）**：内置六技能、团队包文件、入口受管块、宿主钩子与 `.rdflow/portable.json` 在任何写盘前完成全部冲突检查，任意一处冲突即拒绝整批写入。

## 5. 改动清单

### T-1 新增 `skills/agx-goal-flow/scripts/agx_pack.py` 团队包解析与同步模块

- 位置：新建文件 `skills/agx-goal-flow/scripts/agx_pack.py`。
- 改之前：文件不存在。
- 改之后：实现以下公开函数（严格 Python 3.8+ 纯标准库，仅使用 `hashlib`、`json`、`re`、`subprocess`、`tempfile`、`pathlib`、`typing`、`agx_shared`、`agx_assets`）：
  ```python
  SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
  RULE_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9_.\-]*\.md$")
  GIT_URL_PREFIXES = ("https://", "http://", "ssh://", "git@", "file://")

  def is_git_source(source: str) -> bool: ...
  def load_pack(source: str, ref: str, builtin_skills: Sequence[str]) -> Dict[str, Any]:
      """返回 {name, version, description, source, ref, rev, skills, rules, assets, files: {dest_rel: text}, asset_templates: {id: dict}}。
      若 source 为 Git URL，使用 subprocess.run(['git', ...]) 克隆到 TemporaryDirectory，校验并读取全部文本后立即清理。"""
  def validate_asset_template(asset_id: str, data: Any) -> Dict[str, Any]:
      """校验 kind in agx_assets.KINDS, checked_scope(scope), 非空 summary/why, bool(incident)。"""
  def build_candidate_asset(asset_id: str, template: Dict[str, Any], source_copy_rel: str, source_copy_text: str) -> Dict[str, Any]:
      """生成 status='candidate' 且 evidence 指向源副本及其 sha256 的 .rdflow/assets/<id>.json 载荷。"""
  def parse_rule_scope(text: str) -> List[str]:
      """从规则 Markdown 顶部 YAML frontmatter 读取可选 scope 列表（支持行内 JSON 数组与 - 列表项）；无声明返回 []。"""
  def team_pack_summary(root: Path, paths: Sequence[str]) -> Optional[Dict[str, Any]]:
      """只读解析 .rdflow/portable.json 中的 pack 记录，返回 context 所需的 team_pack 对象；未接入返回 None。"""
  def render_pack_block(pack_meta: Dict[str, Any]) -> str:
      """生成附加在 AGENTS.md 受管块内的只读团队包索引段落（包名、版本、rev、技能与规则路径）。"""
  ```
  细节要求：
  - `load_pack` 对本地目录直接检查目录存在且非符号链接，若为 Git 仓库则用 `git -C <dir> rev-parse HEAD` 取 `rev`（若传 `--pack-ref` 则先用 `git clone` 本地路径到临时目录再检出 `--pack-ref`，避免改动源目录工作区！）。
  - `load_pack` 克隆 Git URL 到临时目录时，若未传 `ref` 执行 `git clone --depth 1 <source> <tmp>`；若传了 `ref`，先尝试 `git clone --depth 1 --branch <ref> <source> <tmp>`，失败时回退为 `git clone <source> <tmp>` + `git -C <tmp> checkout --detach <ref>`，保证分支、标签与完整 commit SHA 三种 `ref` 都可用。
  - 包内每个文件读取前逐级检查无符号链接，读取后立即对全文执行 `agx_shared.scan_secrets(text)`，命中任意规则抛 `Stop("团队包内发现疑似密钥，拒绝接入。", code=3)`。

### T-2 扩展 `skills/agx-goal-flow/scripts/agx_portable.py` 整合团队包接入、锁定与卸载

- 位置 1：`skills/agx-goal-flow/scripts/agx_portable.py` 顶部导入与 `_block` / `_merge`（锚点 `def _block(target: str) -> str:`，约第 57–85 行）。
  - 改之前：`_block(target)` 只生成固定 `RULES`。
  - 改之后：导入 `agx_pack`；`_block(target, pack_meta=None)` 在 `target == "agents"` 且 `pack_meta` 非空时，将 `agx_pack.render_pack_block(pack_meta)` 拼在 `RULES` 之后；`_merge(old, target, prior, pack_meta=None)` 透传 `pack_meta`。
- 位置 2：`connect()` 函数签名与逻辑（锚点 `def connect(root: Path, targets: Sequence[str], apply: bool, check: bool,` 约第 104–188 行）。
  - 改之前：只处理内置六技能、受管块、`.rdflow/project.json` 与宿主钩子。
  - 改之后：
    - 扩展签名：`connect(root, targets, apply, check, hooks=(), remove_hooks=False, pack_source=None, pack_ref="", remove_pack=False)`。
    - 校验 `.rdflow/portable.json` 中已有可选 `"pack"` 结构的合法性。
    - 三分支处理：
      1. `remove_pack=True`：核对上次 `"pack.files"` 中已存在的每个文件哈希与锁定哈希一致（手改则抛 `Stop` 整批拒绝，退出码 2），记入 `deletions` 列表（仅 `--apply` 时删除，并清理空目录），新 `record` 移除 `"pack"`，重算 `AGENTS.md` 受管块（不含团队包段落）。
      2. `pack_source` 非空：调用 `agx_pack.load_pack(pack_source, pack_ref, FAMILY)`；逐个比对上次 `"pack.files"` 与目标文件，防止覆盖手改文件；旧包里有但新包里删掉且未被手改的受管文件记入 `deletions`；对每条 `asset_templates`，若 `.rdflow/assets/<id>.json` 不存在则加入 `pending` 写入 `candidate` 载荷，已存在则不覆盖并记一条保留提示；写入 `"pack"` 元数据到 `record` 并带入 `_merge`。
      3. 两者均未传：若 `last` 已有 `"pack"`，保留 `"pack"` 元数据不联网拉取，只离线校验 `last["pack"]["files"]` 是否缺失或被外部修改（在 `--check` 时若受管文件缺失/漂移返回 2）。
    - 在 `apply` 分支执行原子写入 `pending` 并删除 `deletions`（清理 `.agents/skills/team/<old>/` 等空目录）；预览模式一并列出待新增/更新与待移除的团队包文件。

### T-3 扩展 `skills/agx-goal-flow/scripts/agx_flow.py` 的 `connect`、`context` 与自检

- 位置 1：`cmd_connect`（锚点 `def cmd_connect(`，约第 990–995 行）与 `build_parser()` 的 `connect` 注册（约第 3071–3080 行）。
  - 改之前：`connect` 只接受 `--target`、`--apply`/`--check`、`--hooks`/`--no-hooks`。
  - 改之后：在 `build_parser()` 给 `connect` 新增互斥组 `--pack` / `--no-pack` 及 `--pack-ref`；`cmd_connect` 校验单独传 `--pack-ref` 时抛 `Stop("--pack-ref 必须与 --pack 一起使用。", code=1)`，再透传给 `agx_portable.connect(...)`。
- 位置 2：`cmd_context`（锚点 `data = {` 约第 1012–1040 行）。
  - 改之前：`data` 无 `team_pack` 键。
  - 改之后：调用 `team_pack = agx_pack.team_pack_summary(root, paths)`，在 `data` 中写入 `"team_pack": team_pack`；在人类可读输出中，若 `team_pack` 非空则打印 `团队包：%s@%s（%s）` 及每条匹配规则 `团队规则 %s：%s`。
- 位置 3：`_self_test_skill_files`（锚点 `for helper in (` 约第 3028 行）。
  - 改之前：helper 元组不含 `agx_pack.py`。
  - 改之后：在 helper 元组加入 `"agx_pack.py"`。

### T-4 新增离线单元测试 `tests/test_team_pack.py`

- 位置：新建文件 `tests/test_team_pack.py`。
- 改之前：文件不存在。
- 改之后：使用 `tmp_path` 构造标准团队包（含本地目录与本地裸 Git 仓库 `git init --bare`），覆盖全部 5 条 FR 与 1 条 NFR 断言。

## 6. FR / NFR / AC

- **FR-1**：WHEN 用户执行 `connect --pack <本地目录或 Git 仓库> [--pack-ref <ref>] --apply`，THEN 将团队技能、规则与经验源副本写入受管目录，在 `.rdflow/portable.json` 锁定名称、版本、提交号与文件哈希，并在 `AGENTS.md` 受管块追加团队包只读索引；不传 `--apply` 时仅预览不写盘。
  - AC-1.1 [local_preview_apply,git_ref_pin]：`tests/test_team_pack.py` 验证本地目录预览不写盘、`--apply` 落盘并锁定摘要，以及通过本地裸 Git 仓库 + `--pack-ref <tag/commit>` 精确锁定指定版本。
- **FR-2**：WHEN 团队包内包含经验模板 `assets/<id>.json`，THEN 导入 `.rdflow/assets/<id>.json` 时强制为 `candidate` 状态且不被 `context --path` 召回；在本仓库通过 `asset promote --run` 晋级后才被召回；当上游团队包更新该经验模板后重新 `connect --pack --apply`，已晋级经验因证据文件哈希变化自动变为 `stale` 不再召回，且已有本地经验不会被覆盖。
  - AC-2.1 [candidate_until_promote,upstream_update_stales,keep_existing_local]：`tests/test_team_pack.py` 完整验证导入降级、本仓库晋级召回、上游变更自动 `stale`、以及本地已有同名经验不被覆盖四项行为。
- **FR-3**：WHEN 团队包存在与内置六技能重名的技能、符号链接、路径穿越、或疑似密钥，THEN 整批拒绝接入不写任何文件（结构/安全拒绝返回 2，疑似密钥返回 3）；WHEN 已接入的受管团队包文件在项目内被手工修改，THEN 再次更新或 `--no-pack` 时整批拒绝并返回 2。
  - AC-3.1 [reject_builtin_collision,reject_symlink_and_secret,conflict_on_local_edit]：`tests/test_team_pack.py` 验证重名技能/符号链接返回 2、疑似密钥返回 3、本地手改团队规则后拒绝覆盖或卸载并返回 2。
- **FR-4**：WHEN 已接入团队包的仓库执行 `context [--path <file>] [--json]`，THEN 返回 `team_pack` 元数据并仅列出未限范围或 `scope` 匹配 `--path` 的团队规则；WHEN 执行 `connect --no-pack --apply`，THEN 移除未改动的受管团队包文件并清除 `AGENTS.md` 团队段落，保留 `.rdflow/assets/` 中的项目经验。
  - AC-4.1 [context_scoped_rules,remove_pack_keeps_assets]：`tests/test_team_pack.py` 验证按路径过滤团队规则与 `--no-pack --apply` 干净卸载且保留本地经验。
- **FR-5**：WHEN 已接入团队包的仓库执行不带 `--pack` 的 `connect --check`，THEN 纯离线核对已落盘的受管文件摘要与受管块，不访问远端源。
  - AC-5.1 [offline_check]：`tests/test_team_pack.py` 删除远端裸仓库后执行 `connect --check` 仍返回 0，篡改团队规则文件后返回 2。
  - AC-5.2 [no_network_and_selftest]：`tests/test_team_pack.py` 与 `tests/test_external_pr_review.py::test_engine_scripts_never_import_network_modules` 验证 `agx_pack.py` 无网络模块导入且 `agx_flow.py self-test` 退出码为 0。
- **NFR-1**：`agx_pack.py` 仅使用 Python 3.8+ 标准库且不导入任何网络模块，全部既有测试与 `self-test` 通过（由 AC-5.2 覆盖）。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | local_preview_apply | REQ | T-2 | tests/test_team_pack.py::test_local_pack_preview_and_apply | 预览不创建团队文件；`--apply` 落盘技能/规则/源副本并在 `.rdflow/portable.json` 与 `AGENTS.md` 写入锁定信息 |
| AC-1.1 | git_ref_pin | REQ | T-1 | tests/test_team_pack.py::test_git_bare_pack_pins_tag_and_commit | 从本地 `file://` 裸仓库按 tag 与 commit SHA 拉取，锁定 `rev` 与对应版本文件内容一致，临时目录已清理 |
| AC-2.1 | candidate_until_promote | REQ | T-1 | tests/test_team_pack.py::test_pack_asset_imports_as_candidate_until_promoted | 导入经验为 `candidate` 且 `context --path` 不返回；执行 `asset promote --run` 后进入 `verified` 并被召回 |
| AC-2.1 | upstream_update_stales | REQ | T-2 | tests/test_team_pack.py::test_pack_asset_update_marks_verified_asset_stale | 上游修改经验模板后重跑 `connect --pack --apply`，源副本更新且本仓库已晋级经验经 `asset check` 报 `stale` 不再召回 |
| AC-2.1 | keep_existing_local | REQ | T-2 | tests/test_team_pack.py::test_existing_local_asset_is_not_overwritten | 本地已有同名 `.rdflow/assets/<id>.json` 时拉取团队包不覆盖本地内容 |
| AC-3.1 | reject_builtin_collision | REQ | T-1 | tests/test_team_pack.py::test_reject_builtin_skill_name_collision | 团队包声明 `agx-goal-flow` 时返回 2 且不写入任何文件 |
| AC-3.1 | reject_symlink_and_secret | REQ | T-1 | tests/test_team_pack.py::test_reject_symlink_and_secret_in_pack | 含符号链接返回 2；规则含疑似凭据返回 3 且输出不回显凭据、未写盘 |
| AC-3.1 | conflict_on_local_edit | REQ | T-2 | tests/test_team_pack.py::test_local_edit_blocks_pack_update_and_removal | 手改已接入的团队规则后，重拉或 `--no-pack --apply` 均返回 2 且保留用户改动 |
| AC-4.1 | context_scoped_rules | REQ | T-3 | tests/test_team_pack.py::test_context_filters_team_rules_by_path | `context --path src/api/a.py --json` 仅返回全局规则与 `src/api/**` 规则，排除不匹配规则 |
| AC-4.1 | remove_pack_keeps_assets | REQ | T-3 | tests/test_team_pack.py::test_no_pack_removes_managed_files_and_keeps_assets | `connect --no-pack --apply` 删除受管团队技能/规则与 `AGENTS.md` 团队段，保留 `.rdflow/assets/` 文件 |
| AC-5.1 | offline_check | REQ | T-4 | tests/test_team_pack.py::test_connect_check_works_offline_after_source_removed | 移除原裸仓库目录后 `connect --check` 返回 0；修改团队规则后返回 2 |
| AC-5.2 | no_network_and_selftest | REQ | T-4 | tests/test_team_pack.py::test_pack_module_is_offline_and_in_selftest | `agx_pack.py` 无网络模块导入，且 `agx_flow.py self-test` 退出码为 0 |

## 7. 测试命令

在仓库根目录运行（全部离线）：

```bash
python3 -m pytest tests/test_team_pack.py tests/test_portable.py tests/test_external_pr_review.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests/test_team_pack.py tests/test_portable.py -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test`

## 8. 回滚方式

- 项目级回滚：运行 `connect --no-pack --apply` 移除受管团队包。
- 代码回滚：回退本子规划对应的提交（删除 `agx_pack.py`、`tests/test_team_pack.py` 并还原 `agx_portable.py`、`agx_flow.py`）。

## 9. 越界边界（no-scope-creep）

```text
skills/agx-goal-flow/scripts/agx_pack.py
skills/agx-goal-flow/scripts/agx_portable.py
skills/agx-goal-flow/scripts/agx_flow.py
tests/test_team_pack.py
```

- 不得碰的文件或函数：`skills/agx-goal-flow/scripts/agx_assets.py`、`skills/agx-goal-flow/scripts/agx_hooks.py`、`skills/agx-goal-flow/scripts/agx_spec.py`、`skills/agx-goal-flow/scripts/agx_events.py`、`skills/agx-goal-knowledge/scripts/scan_changes.py`、`.claude-plugin/plugin.json`、`.cursor-plugin/plugin.json`。
- 清单以外的改动一律先问用户。用户同意了，过门时加 `--allow-out-of-scope "原因"`，原因会记进台账。
