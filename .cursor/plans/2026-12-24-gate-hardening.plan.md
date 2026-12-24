# 门禁加固：台账完整性、基线范围、密钥规则、JUnit 实例、超时收尾与 CI

Planned-with: GLM 5.4
Suggested-Impl-Model: GLM 5.4
Plan-Kind: single
Trace: 1

**起草时核对过的仓库状态：** `feat/gate-hardening`（基于 `main` 提交 `4649cd1`），2026-12-24。下文行号是起草时的行号。实施时目标行已经移动的，以锚点代码为准，不要按旧行号整段替换。

**起草后的修订（2026-12-24，未经用户逐条确认）：** 新增的工作流第一次运行后暴露了三个环境问题，记为 C-8、T-9、FR-8：`ubuntu-latest` 上装不到 Python 3.8；Windows 上 `git-hook --check` 误报钩子没有可执行权限；`tests/test_portable.py` 读文件时没有指定编码。

**合并前审查的修订（2026-12-25）：** 审查复现了两处误拦，都已修复。分支变基到主干之后，主干的提交被当成这个工作项的提交（C-3 第 1 步、AC-2.6、AC-2.7）；`password: required` 这样的文字被报成疑似密钥（C-4、AC-3.3、AC-3.4）。

---

## 1. Goal

让 `advance` 的判定不再依赖执行者自己的声明：台账的阶段必须和履历对得上，越界检查覆盖进入实施以来的每一个提交，密钥规则在 plan 校验、提交说明校验和对外输出三处一致，JUnit 的每一行可以对应一组参数化实例，过门命令超时后不留下残余进程，并且这套引擎在它声称支持的 Python 3.8 上由 CI 持续验证。

## 2. 根因与证据

对应需求简报：`research/gate-hardening/brief.md`。七条结论都来自对 `4649cd1` 源码的直接核对。

| 事实 | 路径与锚点（文件、函数或类） | 起草时的行号 |
| --- | --- | --- |
| `load_item` 只检查 `stage` 的取值在 `STAGE_LABEL` 里，不对照 `history`。手改 `stage` 之后 `advance` 照常推进 | `skills/agx-goal-flow/scripts/agx_flow.py`：`load_item`，锚点 `data.get("stage") not in STAGE_LABEL` | 310–320 |
| 上线门发现没有 `evidence["acceptance"]` 时只用 `say` 提醒；沉淀门不检查 `evidence["ship"]` | `agx_flow.py`：`cmd_advance` 的 `stage == "ship"` 分支，锚点 `提醒：台账里没有验收记录` | 2211–2221 |
| `_block` 往 `history` 追加 `X → blocked`，`_resume_done` 追加 `blocked → X`。受阻和解除受阻是履历的一部分 | `agx_flow.py`：`_block`、`_resume_done` | 1735–1832 |
| 进入实施时只记下 `branch`，没有记下基线提交 | `agx_flow.py`：`cmd_advance`，锚点 `item["branch"] = branch.strip()` | 2257–2259 |
| 实施门的越界检查只看 `plan_commits` 的结果，也就是带 `Plan-Id` 的提交；`tracked_dirty` 只看已跟踪文件 | `agx_flow.py`：`cmd_advance` 的 `stage == "build"` 分支，锚点 `shas = plan_commits(root, plan_id)` 和 `not line.startswith("??")` | 2166–2201 |
| `scan_secrets` 只有 6 条规则；宽松的口令正则只写在 `check_public` 里 | `skills/agx-goal-flow/scripts/agx_shared.py`：`SECRET_PATTERNS`、`scan_secrets`、`check_public` | 17–25, 67–82 |
| `check_junit` 用完全相同的名字查用例，找不到就报「缺失或重名」 | `skills/agx-goal-flow/scripts/agx_spec.py`：`check_junit`，锚点 `named = cases.get(parts[-1], [])` | 266–282 |
| `_run_gate_command` 用 `subprocess.run(shell=True)`；超时后 `TimeoutExpired.stdout` 是字节串，被当成空字符串丢掉 | `agx_flow.py`：`_run_gate_command` | 2013–2041 |
| `scan_changes.py` 用了 3.9 才有的 `str.removeprefix`，而 README 写的是 Python 3.8。在 Python 3.8.20 上实测：`pytest` 30 项失败、87 项通过，失败全部指向这一行 | `skills/agx-goal-knowledge/scripts/scan_changes.py`：`normalize_repo_path` | 84 |
| 仓库没有 `.github/workflows/`，三套检查只靠人工运行 | 仓库根目录 | — |
| 文档与代码不一致：`README.md` 第 37 行把 `tests/` 说成只是 `scan_changes.py` 的测试，第 82 行写「共 8 个场景」（实际 9 个）；`README.en.md` 缺少覆盖与 JUnit、经验库的两条要点和 `connect` 一段；`quickstart-en.md` 第 56 行写 `--size S\|M\|L`；`01-clarify.md` 第 69 行写 `--size M\|L`；`evals/RESULTS.md` 只有 2.0.0 和 1.1.0 两节 | `README.md`、`README.en.md`、`skills/agx-goal-flow/references/quickstart-en.md`、`skills/agx-goal-flow/references/01-clarify.md`、`evals/RESULTS.md` | 37, 82 / 36, 74 / 56 / 69 |
| `_next_text` 里有 `size == "S"` 的分支，而 `cmd_start` 一开始就拒绝 S 级，这个分支走不到 | `agx_flow.py`：`_next_text` | 2277–2278 |

## 3. In scope / Out of scope

### In scope

- `skills/agx-goal-flow/scripts/agx_flow.py`：新增 `ledger_problems`、`_missing_evidence`、`branch_commits`、`_unlinked_problems`、`_untracked_in_scope`、`_kill_tree`；修改 `cmd_advance`、`_run_gate_command`、`_next_text`、`build_parser` 里 `advance` 的参数。
- `skills/agx-goal-flow/scripts/agx_shared.py`：扩充 `SECRET_PATTERNS`。
- `skills/agx-goal-flow/scripts/agx_spec.py`：修改 `check_junit`。
- `skills/agx-goal-knowledge/scripts/scan_changes.py`：`normalize_repo_path` 去掉 `removeprefix`。
- `.github/workflows/ci.yml`：新增。
- `tests/test_gate_hardening.py`：新增，覆盖本 plan 的全部 AC。
- `skills/agx-goal-flow/scripts/agx_flow.py` 的 `_self_test_repo`：它用 `git commit -m` 直接提交台账，并且手改过兄弟工作项的 `stage`，两处都要改成和新规则一致的写法。
- 版本号从 `2.3.0` 升到 `2.4.0`：六份 `skills/*/SKILL.md`（每份 2 处）、`.cursor-plugin/plugin.json`、`.claude-plugin/plugin.json`、`evals/run_evals.py`、`tests/test_hooks.py`、`tests/test_git_hooks.py`、`CHANGELOG.md`。
- `skills/agx-goal-flow/scripts/agx_flow.py` 的 `cmd_git_hook`：只改判断钩子是否可执行的那一行（C-8）。
- `tests/test_portable.py`：`read_text()` 加上 `encoding="utf-8"`（C-8）。
- 行为变化处对应的文档：`skills/agx-goal-flow/SKILL.md`、`skills/agx-goal-flow/references/07-ship.md`、`skills/agx-goal-review/SKILL.md`、`skills/agx-goal-review/references/review.md`、`README.md`、`README.en.md`、`skills/agx-goal-flow/references/quickstart-en.md`、`skills/agx-goal-flow/references/01-clarify.md`、`evals/RESULTS.md`。

### Out of scope

- 不做暂存区 diff 的提交前密钥扫描，不新增 pre-commit 钩子。
- 不给台账加哈希链或签名。同时手改 `stage` 和 `history` 仍然可以伪造。
- 不改 `--allow-dirty` 和 `--allow-out-of-scope` 的语义。
- 不改 agx-goal-fix 的 S 级和 B 级路径，不改 `cmd_start`、`cmd_hook`、`cmd_check_commit`、`cmd_connect`。`cmd_git_hook` 只改 C-8 说到的那一行。
- 不动 `agx_hooks.py`、`agx_portable.py`、`agx_assets.py` 和四个转发入口。
- 不引入第三方依赖，不做台账格式迁移。

## 4. 接口与数据约定

### C-1 台账一致性（`ledger_problems(item) -> List[str]`）

输入是台账字典，返回问题列表，空列表表示一致。规则：

1. 第一条履历必须是 `{"from": "", "to": "clarify"}`，B 级工作项是 `{"from": "", "to": "plan"}`。
2. 之后每一条的 `from` 等于上一条的 `to`。
3. 除受阻往返以外，阶段只能按 `STAGES` 的顺序前进一格：`clarify → research → plan → build → ship → learn → done`。`B` 级从 `plan` 开始。
4. 受阻往返：`X → blocked` 之后只能是 `blocked → X`，`X` 是受阻前的阶段。
5. `abandoned` 只能作为最后一条，它的 `from` 是当时的阶段。
6. 最后一条是 `→ blocked` 当且仅当台账里有 `blocked` 字段。
7. `item["stage"]` 等于履历里最后一个不是 `blocked` 的阶段。

`cmd_advance` 在处理完 `--abandon` 之后调用它：有问题就 `raise Stop(...)`，退出码 2，不写台账，不计入过门失败次数，也不写运行记录。`--abandon` 不受这个检查限制，用来清理坏掉的台账。

### C-2 证据门

- 离开 `ship` 时要求 `evidence.acceptance` 存在；离开 `learn` 时要求 `evidence.ship` 存在。
- 缺少时列出问题。`advance --allow-missing-evidence "原因"` 可以越过，原因写进 `evidence.allow_missing_evidence`。它只用于 2.0.0 之前留下的旧台账。
- 新参数 `--allow-missing-evidence` 只在 `stage` 是 `ship` 或 `learn` 时生效。

### C-3 基线与范围检查

- 进入实施时，除了 `branch`，再记下 `item["base"]`，取值是 `git rev-parse HEAD`；仓库还没有任何提交时记空字符串。
- 实施门在原有检查之后增加下面几步。`base` 为空、当前分支和进入实施时记下的分支不同、或者 `base` 指向的提交在仓库里找不到时，这三步不执行，并各打印一行「提醒」说明原因。
  1. `branch_commits(root, base, branch)`：`git log --first-parent --no-merges --cherry-pick --right-only --reverse --format=%H base...HEAD --not <主干引用>`，返回这个分支上直接提交的每一个非合并提交。从主干合并进来的提交、变基之后主干自己的提交、基线之前的提交在变基后的副本，都不在其中。主干引用由 `_trunk_refs` 给出，和 `_plans_landed` 共用；当前分支就是主干时不排除任何提交。
  2. 对其中的每一个提交，读取提交说明里第一个 `Plan-Id:` trailer。它指向本工作项登记的某份 plan 时，由原有的按 plan 检查负责；否则这个提交算作「未关联提交」。
  3. 未关联提交改动的文件，对照本工作项全部非主规划 plan 的「越界边界」的并集；`.rdflow/` 下的状态文件、plan 文件和本工作项的调研目录仍然不算越界。越界时列为问题，`--allow-out-of-scope "原因"` 的处理方式不变。
  4. 未关联提交的提交说明按 `check_message(message, cfg, lite=True)` 校验：英文标题、trailer 白名单和顺序、`Impl-Model`、`Made-with`、疑似密钥。不通过时列为问题，没有越过参数。
  5. 未关联提交改动的文件并入 `changed`，参与「多个工作项不能改到同一批文件」的检查。
- 未跟踪文件：`git status --porcelain --untracked-files=all` 里以 `??` 开头、路径落在上述并集之内、并且不是 `.rdflow/` 下的文件或 plan 文件的，列为问题「计划范围内有未提交的新文件」。这一步不依赖 `base`。

### C-4 密钥规则

`SECRET_PATTERNS` 在原有 6 条之后增加：

| 名称 | 规则 |
| --- | --- |
| GitHub 细粒度令牌 | `github_pat_` 后接至少 20 个字母、数字或下划线 |
| GitLab 令牌 | `glpat-` 后接至少 20 个字母、数字、下划线或横线 |
| Slack Webhook | `https://hooks.slack.com/services/` 开头的地址 |
| Stripe 密钥 | `sk_live_`、`sk_test_`、`rk_live_`、`rk_test_` 后接至少 16 个字母数字。可公开的 `pk_` 前缀不在内 |
| Google API 密钥 | `AIza` 加 35 个字母、数字、下划线或横线 |
| JWT | 以 `eyJ` 开头的三段 base64url，中间用点分隔，每段至少 8 个字符 |
| 字面量的口令或令牌 | `password`、`passwd`、pwd、`api_key`、secret、token、authorization 这些关键字（外面可以带引号），后跟冒号或等号，再跟一个 8 位以上的字面量。字面量只含字母、数字、下划线、横线、斜杠、加号和等号，并且要么两边都有引号，要么含有至少一个数字，到空白、引号或行尾为止。不带引号的纯字母取值不报，它和说明文字、变量名分不开 |

- `scan_secrets` 的返回值仍然只有「第 N 行：名称」，不回显命中的内容。
- plan 校验和提交说明校验继续调用 `scan_secrets`，因此自动获得新规则。
- `check_public` 保留原有那条更宽松的正则，和 `scan_secrets` 一起使用。
- 实测：在 `4649cd1` 的 63 个受跟踪文本文件和 26 条提交说明上运行新规则，「字面量的口令或令牌」只命中 `tests/test_git_hooks.py` 第 18 行一个故意写成的假密钥，其余 6 条新规则命中 0 次。

### C-5 JUnit 实例匹配（`check_junit`）

- 覆盖矩阵的一行写 `file::test`，报告里有名字完全相同的用例时，沿用原规则：必须恰好一个，并且通过。
- 没有完全相同的名字时，取所有名字以 `test[` 开头的用例作为候选，它们必须都属于声明的文件。至少匹配到一个，并且每一个都没有 `failure`、`error`、`skipped` 子节点，这一行才算通过；否则报「JUnit 中失败或跳过」。一个也没有匹配到时报「JUnit 中缺失或重名」。

### C-6 过门命令的执行（`_run_gate_command`）

- 用 `subprocess.Popen(shell=True)` 启动命令，POSIX 上加 `start_new_session=True`，让命令和它的后代进程成为一组。stdout 和 stderr 合并后由一个线程逐行读取。
- 等待 `timeout` 秒。到期后调用 `_kill_tree(process)`：Windows 上执行 `taskkill /F /T /PID`，其他系统上对进程组发送 `SIGKILL`，最后再对直接子进程调用 `kill()` 兜底。
- 超时的退出码仍然是 124，输出在末尾加一行 `[超过 N 秒，已终止]`。超时前已经产生的输出保留在 `tail` 里。
- 函数的参数和返回的字段不变：`command`、`exit_code`、`seconds`、`tail`、`at`。

### C-7 CI（`.github/workflows/ci.yml`）

- 触发：推送到 `main`，以及任何 `pull_request`。
- 矩阵：`ubuntu-24.04`、`windows-latest`、`macos-latest`，各配 Python `3.8` 和 `3.13`。Ubuntu 固定为 24.04，因为 `ubuntu-latest` 已经是 26.04，`actions/setup-python` 在它上面没有 3.8 的构建。
- 每个组合依次运行：`python -m pip install pytest`、`python -m pytest tests -q`、`python skills/agx-goal-flow/scripts/agx_flow.py self-test`、`python evals/run_evals.py`。

### C-8 CI 在 Windows 上暴露的两个既有问题

工作流第一次在 Windows 上运行时，`pytest` 有 6 项失败，130 项通过。失败都不在这次新增的代码里，是 2.3.0 就有的问题：

1. `git-hook --check` 报「Git commit-msg 钩子缺少可执行权限」。`cmd_git_hook` 用 `st_mode & stat.S_IXUSR` 判断钩子能不能执行，Windows 上的文件没有这组权限位，所以刚用 `--apply` 装好的钩子立刻被判为不可执行。Git for Windows 不靠权限位判断钩子能不能运行。改法：Windows 上跳过这一项判断，其余平台不变。
2. `tests/test_portable.py` 有 3 项测试用 `read_text()` 和 `write_text()` 读写引擎写出的 UTF-8 文件，没有指定编码。Windows 的默认编码不是 UTF-8，读到中文内容时抛 `UnicodeDecodeError`，写入时抛 `UnicodeEncodeError`。引擎读写文件时已经指定了 UTF-8，问题只在测试代码里。改法：这些调用都加上 `encoding="utf-8"`。
3. 第二次运行后还剩 1 项：`tests/test_git_hooks.py` 有一处断言去掉钩子的可执行位之后 `--check` 应当失败。Windows 上没有可执行位，这条断言只在非 Windows 的系统上执行。
4. 第三次运行后 `pytest` 和 `self-test` 在 Windows 上通过，`evals/run_evals.py` 在打印第一行中文结果时抛 `UnicodeEncodeError`。它输出到管道时用的是系统默认编码，而引擎自己会先把标准输出设为 UTF-8。改法：`run_evals.py` 的 `main()` 开头同样把标准输出和标准错误设为 UTF-8。

这四处在本机无法复现，修复是否有效以工作流在 Windows 上的运行结果为准。

### 关键决策与不变量

- **检查放在 `advance`，不放在 `load_item`。** `status`、`hook`、`freeze`、`resume` 都要能读一份坏掉的台账，否则用户看不到它坏在哪里。只有过门这个动作拒绝它（关联 AC-1.1）。
- **旧工作项不中断。** 没有 `base` 的台账保持原来的检查方式，并说明原因（关联 AC-2.5）。
- **从主干合并进来的提交不检查。** 用 `--first-parent` 取这个分支上直接做的提交。代价是经合并带进来的别的分支上的提交不在检查之内（关联 AC-2.3）。
- **输出里不出现密钥本身。** 新规则命中时只报告行号和规则名称（关联 AC-3.1、AC-3.2）。
- **对已有台账不误报。** 仓库里现存的四份台账（含本工作项）用 `ledger_problems` 检查，结果都是空列表。

## 5. 改动清单

测试写在新建的 `tests/test_gate_hardening.py` 里：每个功能点先写覆盖矩阵里对应的失败测试，再改实现。`ready` 夹具建一个带种子提交的仓库，工作项 `gates` 走到实施阶段，plan 的越界边界是 `tests/*.py`。

### T-1 `agx_flow.py`：台账一致性

- 位置：`save_item` 之后新增 `ledger_problems`；`cmd_advance` 里 `if args.abandon:` 分支之后。
- 改之前：`load_item` 只看 `stage` 的取值；`cmd_advance` 拿到 `item` 后直接按 `stage` 分派。
- 改之后：

```python
def ledger_problems(item):
    # 按 C-1 的 7 条规则逐条核对 history，返回「第 N 条履历 …」这样的说明
```

```python
    broken = ledger_problems(item)
    if broken:
        raise Stop(
            "工作项「%s」的台账和履历对不上：%s" % (args.topic, "；".join(broken)),
            "stage 只能由 advance 改写。把 .rdflow/items/%s.json 的 stage 改回履历停下的那一步，或删掉这个文件后重新 start。" % args.topic,
        )
```

`_self_test_repo` 用 `sibling.update({"stage": "build", "plans": [...]})` 手改兄弟工作项的 `stage`，与 T-1 的规则冲突。改成同时把 `history` 补成走到 `build` 的完整链。

### T-2 `agx_flow.py`：证据门与 `--allow-missing-evidence`

- 位置：`_verifier_problems` 之后新增 `_missing_evidence`；`cmd_advance` 的 `stage == "ship"` 和 `stage == "learn"` 分支；`build_parser` 里 `advance` 的参数列表，在 `--allow-out-of-scope` 之后。
- 改之前：`stage == "ship"` 分支里是 `say("提醒：台账里没有验收记录（这份台账可能来自旧版本）。")`；`stage == "learn"` 分支不检查证据。
- 改之后：两个分支都加上

```python
        missing = _missing_evidence(item, stage)
        if missing and args.allow_missing_evidence:
            item["evidence"]["allow_missing_evidence"] = args.allow_missing_evidence
        else:
            problems.extend(missing)
```

并把原来那行 `say("提醒：台账里没有验收记录…")` 删掉。新参数的定义是 `child.add_argument("--allow-missing-evidence", help="旧版台账没有验收或上线记录时写明原因")`。

### T-3 `agx_flow.py`：基线与未关联提交

- 位置：`plan_commits` 之后新增 `branch_commits`、`_unlinked_problems`、`_untracked_in_scope`；`cmd_advance` 里 `next_stage == "build"` 的分支，以及 `stage == "build"` 分支里 `problems += _overlap_problems(root, item, changed)` 之前。
- 改之前：进入实施时只有 `item["branch"] = branch.strip()`；实施门只按 `plan_commits` 的结果检查文件。
- 改之后：

```python
    if next_stage == "build":
        _, branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
        item["branch"] = branch.strip()
        code, head = git(root, "rev-parse", "HEAD")
        item["base"] = head.strip() if code == 0 else ""
```

```python
        extra, untracked = _unlinked_problems(root, cfg, item, args, branch_now.strip())
        problems += extra + untracked
        changed |= ...   # 未关联提交改动的文件
```

`_unlinked_problems` 按 C-3 的 5 步实现，返回 `(problems, untracked, files)` 三项；需要用户同意的越界照旧写 `item["evidence"]["allow_out_of_scope"]`。

`_self_test_repo` 用 `git(root, "commit", "-q", "-m", "chore: track rdflow config and ledger")` 提交台账，这个提交在进入实施之后，说明不符合精简格式，会被新规则拦下。改成用 `commit-msg --type chore --scope rdflow --desc "track rdflow config and ledger" --lite --impl-model "Model I"` 生成说明后提交。

### T-4 `agx_shared.py`：密钥规则

- 位置：`SECRET_PATTERNS` 列表末尾。
- 改之前：6 条规则，最后一条是 Slack 令牌。
- 改之后：按 C-4 的表格追加 7 条，顺序和表格一致。`scan_secrets` 和 `check_public` 的函数体不改。

### T-5 `agx_spec.py`：JUnit 实例匹配

- 位置：`check_junit` 的 `for row in rows:` 循环。
- 改之前：`named = cases.get(parts[-1], [])`。
- 改之后：

```python
        declared = parts[-1]
        exact = cases.get(declared, [])
        candidates = exact or [case for name, group in cases.items() if name.startswith(declared + "[") for case in group]
        matches = [case for case in candidates if _junit_belongs(case, file_path, parts[:-1], True)]
        if not matches:
            matches = [case for case in candidates if _junit_belongs(case, file_path, parts[:-1], False)]
        if not matches or (exact and len(matches) != 1):
            errors.append("JUnit 中缺失或重名：%s" % location)
        elif any(child.tag in ("failure", "error", "skipped") for case in matches for child in case):
            errors.append("JUnit 中失败或跳过：%s" % location)
        else:
            row["result"] = "passed"
```

### T-6 `agx_flow.py`：过门命令超时

- 位置：`_run_gate_command` 整个函数；文件顶部导入 `signal`、`threading`。
- 改之前：`subprocess.run(..., timeout=timeout)` 加 `except subprocess.TimeoutExpired`，超时后的输出取自字节串。
- 改之后：按 C-6 改成 `Popen` 加读取线程加 `_kill_tree`。

### T-7 `scan_changes.py` 与 CI

- 位置：`normalize_repo_path` 的最后一行；新增 `.github/workflows/ci.yml`。
- 改之前：`return "." if normalized in {"", "."} else normalized.removeprefix("./")`
- 改之后：`return "." if normalized in {"", "."} else normalized[2:] if normalized.startswith("./") else normalized`。工作流按 C-7 写。

### T-8 文档与版本
- 版本号：C-7 之外列出的 9 处出现位置全部改成 `2.4.0`，`CHANGELOG.md` 顶部新增 `## 2.4.0`，`evals/RESULTS.md` 新增 2.4.0 一节并写明「只运行了脚本级用例，没有用真实工具跑」。
- 过门描述：`skills/agx-goal-flow/SKILL.md`、`07-ship.md`、`agx-goal-review/SKILL.md`、`review.md` 里描述实施门的地方，补上「进入实施以来的每个提交」「计划范围内没有未提交的新文件」，以及上线门和沉淀门对证据的要求。
- 过期内容：`README.md` 第 37、82 行，`README.en.md` 第 36、74 行并补上缺的要点和段落，`quickstart-en.md` 第 56 行，`01-clarify.md` 第 69 行。
- `_next_text`：删掉 `size == "S"` 那个走不到的分支（两行）。

### T-9 CI 在 Windows 上暴露的两个既有问题

- 位置：`agx_flow.py` 的 `cmd_git_hook`，锚点 `is_executable = bool(old_mode is not None and old_mode & stat.S_IXUSR)`；`tests/test_portable.py` 里全部不带编码的 `read_text()`；`.github/workflows/ci.yml` 的 `os` 列表。
- 改之前：`ubuntu-latest`；`old_mode & stat.S_IXUSR` 在所有平台上都要求成立；`read_text()` 不带参数。
- 改之后：

```python
    is_executable = bool(old_mode is not None and (os.name == "nt" or old_mode & stat.S_IXUSR))
```

`read_text(encoding="utf-8")`。工作流的 `os` 列表是 `[ubuntu-24.04, windows-latest, macos-latest]`。

## 6. FR / NFR / AC

- **FR-1**：WHEN 台账的 `stage`、`blocked` 或 `history` 和 C-1 的规则不一致，THEN `advance` 拒绝过门，退出码 2，指出是第几条履历对不上，台账和运行记录都不被改写；`advance --abandon` 不受影响。WHEN 受阻后用 `resume --done` 解除，THEN 台账仍然一致。
  - AC-1.1 [hand_edit]：把 `stage` 从 `build` 手改成 `ship`，或删掉中间一条履历，`advance` 返回 2 且输出含「履历」；改回去之后可以正常过门；`--abandon` 在不一致时返回 0。
  - AC-1.2 [blocked_resume]：`advance --blocked` 再 `resume --done` 之后，`ledger_problems` 返回空列表，`advance` 不报台账问题。
  - AC-1.3 [missing_evidence]：删掉 `evidence.acceptance` 后上线门返回 2 且输出含「验收记录」；删掉 `evidence.ship` 后沉淀门返回 2 且输出含「上线记录」；加 `--allow-missing-evidence` 后过门，原因写进 `evidence.allow_missing_evidence`。
- **FR-2**：WHEN 工作项带着基线提交处于实施阶段，THEN 实施门检查进入实施以来这个分支上直接提交的每一个非合并提交和计划范围内的未跟踪文件。
  - AC-2.1 [unlinked_scope]：一个不带本工作项 `Plan-Id` 的提交改了边界之外的文件，实施门返回 2，输出含该提交的短哈希和文件名；加 `--allow-out-of-scope` 后过门并记下原因。
  - AC-2.2 [untracked_in_scope]：计划范围内有未跟踪的新文件时实施门返回 2 且输出含文件名；提交之后过门；范围之外的未跟踪文件不拦。
  - AC-2.3 [trunk_merge]：把主干的新提交合并进来，实施门不把它们算作越界。
  - AC-2.4 [unlinked_format]：一个不带 `Plan-Id`、说明只有一行标题的提交，使实施门返回 2，输出含「提交说明格式不对」和短哈希。
  - AC-2.5 [legacy_without_base]：删掉台账里的 `base` 后实施门照旧过门，并输出含「没有记下基线提交」的提醒。
  - AC-2.6 [rebase]：基线之后主干有新提交，分支变基到主干，实施门不检查主干的提交和基线之前的提交的副本，仍然检查这个分支自己的提交。
  - AC-2.7 [on_trunk]：直接在主干上工作时，不排除任何提交，越界提交仍然使实施门返回 2。
- **FR-3**：WHEN 文本命中 C-4 列出的任一规则，THEN `scan_secrets` 报告行号和规则名称，plan 校验和提交说明校验据此拒绝，输出不含命中的内容。
  - AC-3.1 [prefixes]：7 种新规则各用一个构造出来的样例，`scan_secrets` 各报一次，返回的文字里有规则名称、没有样例本身。
  - AC-3.2 [literal_assignment]：提交说明里有一行给 `password` 赋 12 位字面量的内容时，`check_message` 返回含「疑似密钥」的错误；plan 里出现同一行时 `check-plan` 返回 2；两处输出都没有那个字面量。
  - AC-3.3 [prose_not_flagged]：说明性的文字（只写关键字后面跟不足 8 个字符、从环境变量或函数调用取值的写法，不带引号的单词或变量名）不触发任何规则。
  - AC-3.4 [literals_still_reported]：带引号的字面量，以及不带引号但含有数字的字面量，仍然各报一次。
- **FR-4**：WHEN 覆盖矩阵的一行是 `file::test`，报告里只有 `test[参数]` 形式的实例，THEN 全部实例通过时这一行算通过，任一实例失败或跳过时报告失败。
  - AC-4.1 [parametrized]：两个参数化实例都通过时 `check_junit` 返回空列表，这一行的结果是 `passed`；名字完全相同的用例仍然要求恰好一个。
  - AC-4.2 [failing_instance]：其中一个实例带 `failure` 或 `skipped` 时，`check_junit` 返回含「失败或跳过」的错误。
- **FR-5**：WHEN 过门命令超过时限，THEN 它启动的进程全部结束，超时前的输出保留在记录里。
  - AC-5.1 [timeout]：命令派生一个持续写心跳文件的孙进程，时限 2 秒；调用后退出码是 124，`tail` 含命令在派生之前打印的一行和「已终止」，返回之后心跳文件不再增长。
  - AC-5.2 [normal]：命令正常结束时，退出码、输出行和耗时照旧写进返回值。
- **FR-6**：WHEN 在 Python 3.8 上运行，或推送、发起合并请求，THEN 三套检查被实际执行。
  - AC-6.1 [py38]：对受跟踪的全部 `.py` 文件，用 `ast.parse(..., feature_version=(3, 8))` 解析成功，并且源码里没有 `removeprefix` 或 `removesuffix` 调用。
  - AC-6.2 [ci]：`.github/workflows/ci.yml` 存在，在 `push` 到 `main` 和 `pull_request` 时触发，矩阵包含三个系统各配 Python 3.8 和 3.13，并依次运行三条检查命令。
- **FR-7**：WHEN 2.4.0 发布，THEN 版本号、变更记录和文档和实际行为一致。
  - AC-7.1 [metadata]：六份 `SKILL.md`、两份 `plugin.json` 的版本号同为 `2.4.0`，`CHANGELOG.md` 含 `## 2.4.0`，`evals/RESULTS.md` 含 2.4.0 一节。
  - AC-7.2 [docs]：`README.md` 不再出现「共 8 个场景」；`quickstart-en.md` 和 `01-clarify.md` 里 `start` 命令的规模取值是 `B|M|L`；`agx_flow.py` 里不再有 `size == "S"` 的分支。
- **FR-8**：WHEN 工作流在 Ubuntu 24.04、Windows 和 macOS 上各用 Python 3.8 和 3.13 运行，THEN 三套检查全部通过。
  - AC-8.1 [windows_hook_check]：Windows 上 `git-hook --apply` 之后 `git-hook --check` 返回 0。
  - AC-8.2 [windows_utf8_read]：`tests/test_portable.py` 的 3 项测试在 Windows 上通过。
  - AC-8.3 [ci_matrix]：工作流使用 `ubuntu-24.04`，`actions/setup-python` 能为六个组合都装上对应的 Python。
  - AC-8.4 [windows_evals_output]：`evals/run_evals.py` 的 `main()` 在打印任何结果之前，把标准输出和标准错误设为 UTF-8。Windows 上的实际结果以 CI 为准，记在 `evals/RESULTS.md`。
- **NFR-1**：只使用 Python 3.8 标准库；`advance` 在一致台账上的输出，除新增的提醒行外保持不变。

### 覆盖矩阵

<!-- 每个场景一行。REQ 表示直接需求，有澄清时改成 Q-1 或 Q-1,Q-2。验证位置写 文件::测试名 或 manual:证据文件。 -->
| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | hand_edit | REQ | T-1 | tests/test_gate_hardening.py::test_hand_edited_ledger_is_refused | 手改 `stage` 或删履历后返回 2 且含「履历」；恢复后过门；不一致时 `--abandon` 返回 0 |
| AC-1.2 | blocked_resume | REQ | T-1 | tests/test_gate_hardening.py::test_blocked_round_trip_stays_consistent | 受阻再解除后 `ledger_problems` 为空，`advance` 不报台账问题 |
| AC-1.3 | missing_evidence | REQ | T-2 | tests/test_gate_hardening.py::test_ship_and_learn_gates_require_evidence | 缺验收记录或缺上线记录时返回 2；带原因越过后原因在 `evidence` 里 |
| AC-2.1 | unlinked_scope | REQ | T-3 | tests/test_gate_hardening.py::test_unlinked_commit_outside_scope_blocks | 返回 2，输出含短哈希和文件名；带 `--allow-out-of-scope` 过门 |
| AC-2.2 | untracked_in_scope | REQ | T-3 | tests/test_gate_hardening.py::test_untracked_file_inside_scope_blocks | 范围内的未跟踪文件使门返回 2 并列出文件名；范围之外的不拦 |
| AC-2.3 | trunk_merge | REQ | T-3 | tests/test_gate_hardening.py::test_merged_trunk_commits_are_not_checked | 合并主干上改了范围外文件的提交后，门照旧通过 |
| AC-2.4 | unlinked_format | REQ | T-3 | tests/test_gate_hardening.py::test_unlinked_commit_with_bad_message_blocks | 返回 2，输出含「提交说明格式不对」和短哈希 |
| AC-2.5 | legacy_without_base | REQ | T-3 | tests/test_gate_hardening.py::test_item_without_base_keeps_legacy_check | 删掉 `base` 后门通过，输出含「没有记下基线提交」 |
| AC-2.6 | rebase | REQ | T-3 | tests/test_gate_hardening.py::test_rebase_onto_trunk_checks_only_own_commits | 变基后只报这个分支自己的越界提交，去掉它之后过门 |
| AC-2.7 | on_trunk | REQ | T-3 | tests/test_gate_hardening.py::test_work_on_trunk_itself_is_still_checked | 在主干上直接工作时，越界提交仍然使门返回 2 |
| AC-3.1 | prefixes | REQ | T-4 | tests/test_gate_hardening.py::test_secret_scan_covers_common_prefixes | 7 种规则各报一次，名称在结果里，样例不在 |
| AC-3.2 | literal_assignment | REQ | T-4 | tests/test_gate_hardening.py::test_literal_assignment_rejected_in_plan_and_commit | `check_message` 和 `check-plan` 都拒绝，输出不含字面量 |
| AC-3.3 | prose_not_flagged | REQ | T-4 | tests/test_gate_hardening.py::test_secret_scan_ignores_prose_and_indirection | 9 行说明性文字的扫描结果都是空列表 |
| AC-3.4 | literals_still_reported | REQ | T-4 | tests/test_gate_hardening.py::test_secret_scan_still_reports_literals | 4 行字面量各报一次「字面量的口令或令牌」 |
| AC-4.1 | parametrized | REQ | T-5 | tests/test_gate_hardening.py::test_junit_row_matches_parametrized_instances | 两个实例通过时无错误且结果为 `passed`；同名两个仍然报错 |
| AC-4.2 | failing_instance | REQ | T-5 | tests/test_gate_hardening.py::test_junit_parametrized_instance_failure_blocks | 一个实例失败或跳过时返回含「失败或跳过」的错误 |
| AC-5.1 | timeout | REQ | T-6 | tests/test_gate_hardening.py::test_gate_timeout_kills_process_tree_and_keeps_output | 退出码 124，`tail` 含派生前的输出和「已终止」，心跳文件停止增长 |
| AC-5.2 | normal | REQ | T-6 | tests/test_gate_hardening.py::test_gate_command_records_exit_code_and_output | 退出码 3，`tail` 含命令打印的一行 |
| AC-6.1 | py38 | REQ | T-7 | tests/test_gate_hardening.py::test_scripts_stay_compatible_with_python_38 | 全部 `.py` 按 3.8 语法解析成功，没有 `removeprefix` 调用 |
| AC-6.2 | ci | REQ | T-7 | tests/test_gate_hardening.py::test_ci_workflow_runs_three_suites_on_three_systems | 工作流含两个触发事件、三个系统、两个 Python 版本和三条命令 |
| AC-7.1 | metadata | REQ | T-8 | tests/test_gate_hardening.py::test_release_metadata_2_4_0 | 版本号同为 `2.4.0`，变更记录和结果记录各有 2.4.0 一节 |
| AC-7.2 | docs | REQ | T-8 | tests/test_gate_hardening.py::test_docs_match_current_behaviour | 过期写法消失，规模取值是 `B\|M\|L`，`size == "S"` 分支已删除 |
| AC-8.1 | windows_hook_check | REQ | T-9 | tests/test_git_hooks.py::test_git_hook_preview_apply_check_and_no_portable_touch | `--apply` 之后 `--check` 返回 0，在 Windows 上同样成立（由 CI 验证） |
| AC-8.2 | windows_utf8_read | REQ | T-9 | tests/test_portable.py::test_move | 引擎写出的 UTF-8 文件在 Windows 上也能读回（由 CI 验证） |
| AC-8.3 | ci_matrix | REQ | T-9 | tests/test_gate_hardening.py::test_ci_workflow_runs_three_suites_on_three_systems | 工作流用 `ubuntu-24.04`，含三个系统、两个 Python 版本和三条命令 |
| AC-8.4 | windows_evals_output | REQ | T-9 | tests/test_gate_hardening.py::test_evals_script_forces_utf8_output | `main()` 在解析参数之前把两个流都设为 UTF-8；六个组合的实际结果记在 `evals/RESULTS.md` |

## 7. 测试命令

运行前不需要准备。`pytest` 是唯一的第三方依赖。

```bash
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

### 7.1 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py`

## 8. 回滚方式

- 没有配置开关。回滚就是在 `feat/gate-hardening` 分支上回退本 plan 名下的提交。
- 回退之后，已经带着 `base` 和 `allow_missing_evidence` 字段的台账仍然能被旧版本读取，旧版本会忽略这两个字段。

## 9. 越界边界（no-scope-creep）

允许改动的文件范围，写成通配符，一行一个，放在代码块里。`advance` 在离开实施阶段时，会把这份 plan 名下改过的文件逐个对照，不在范围里的过不了门。plan 文件自己、`.rdflow/` 下的台账、这个工作项的调研目录不用列。

```text
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/scripts/agx_shared.py
skills/agx-goal-flow/scripts/agx_spec.py
skills/agx-goal-knowledge/scripts/scan_changes.py
skills/agx-goal-flow/SKILL.md
skills/agx-goal-flow/references/*.md
skills/agx-goal-review/SKILL.md
skills/agx-goal-review/references/review.md
skills/agx-goal-commit/SKILL.md
skills/agx-goal-fix/SKILL.md
skills/agx-goal-knowledge/SKILL.md
skills/agx-goal-resume/SKILL.md
.cursor-plugin/plugin.json
.claude-plugin/plugin.json
.github/workflows/ci.yml
README.md
README.en.md
CHANGELOG.md
evals/run_evals.py
evals/RESULTS.md
tests/*.py
```

- 不得碰的文件或函数：`skills/agx-goal-flow/scripts/agx_hooks.py`、`agx_portable.py`、`agx_assets.py`，四个转发入口 `skills/agx-goal-{commit,fix,resume,review}/scripts/agx_flow.py`；`agx_flow.py` 中的 `cmd_start`、`cmd_hook`、`cmd_check_commit`、`cmd_connect`、`check_message`、`lint_plan` 的函数体，以及 `cmd_git_hook` 里除 C-8 那一行以外的部分。
- 清单以外的改动一律先问用户。用户同意了，过门时加 `--allow-out-of-scope "原因"`，原因会记进台账。
