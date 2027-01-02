# 修正四处写偏的做法，补全性能核对，并给本仓库建验证说明

Planned-with: Grok 5
Suggested-Impl-Model: Grok 5（用户确认）
Plan-Kind: single
Trace: 1

**起草时核对过的仓库状态：** `main` 提交 `2208ca5`（2.9.0），2027-01-02。行号只作参考，以锚点原文为准。起草时在临时副本里按本文改过一遍：既有 324 项测试、321 项自检、151 项评测全部通过，T-4 的九条引擎用例和 T-6 的 V-1 至 V-7 都能跑通。

## 1. Goal

修正 2.9.0 里四处与原意不符的做法，补上性能数字核对的关键检查，并在本仓库实际建一份应用验证说明跑通。

## 2. 根因与证据

发版后逐项复核前几波落地的内容，发现：

| 问题 | 证据 | 后果 |
| --- | --- | --- |
| 验证说明与实际不符时一律改说明 | `app-verification.md` 第 37 行「先改说明再继续验……不需要另外请示」；`07-ship.md` 第 34 行与 `agx_portable.py` 第 56 行「当场改说明」 | 产品回归会被改写成预期行为 |
| 「边界纪律」写错意思 | `03-plan.md` 第 76 行写成「谁能调用、谁不能调用」。原意是外部数据只在进入系统的边界校验一次 | 清单里少了输入校验的位置约束 |
| 测试自检的对象写反 | `04-implement.md` 第 27 行、`review.md` 第 69 行写「改被测行为的预期」。原意是假想把被测代码的行为改坏 | 改预期值几乎总会失败，查不出无效测试 |
| 验收后代码再变，无人核对 | `agx_flow.py` 第 2342 行把提交号记进 `evidence.acceptance.commit`，`_missing_evidence`（第 2346 行）只看记录在不在。实例：工作项 `skill-behavior-comparison` 在 `73f9427` 验收，之后又提交了 `a1f8fef` 并合入；`solo-team-evolution` 验收后、记上线前也有一个修复提交 `20cbf8c`。起草时用 T-4 的判定函数回放，两处都能识别 | 合入的代码可能不是验收过的代码 |
| 性能核对缺关键检查 | `04-implement.md`「性能数字核对」没有要求确认工作真的执行、统计失败、多次交替运行、与波动比较、说明瓶颈。当时的对照样例里没有优化改动，前后测量没被验证过 | 提前报错或没执行的代码会被当成提速 |
| 验证说明没在真实项目用过 | 主规划 `2026-12-30-engineering-method-internalization` 的 W3 验收门要求「在一个真实项目里生成过一次应用验证说明并跑通」，规划、台账和本机证据里都没有记录；本仓库根目录也没有 `APP-VERIFICATION.md` | 模板是否好用没有实证 |

## 3. In scope / Out of scope

### In scope

- 修正验证说明维护、边界纪律、测试自检三处文字。
- 引擎在上线阶段核对验收之后有没有新的代码提交：`status` 提醒，`advance` 拦截，并给出复验和放行两条路。
- 扩充「性能数字核对」一节。
- 新建本仓库的 `APP-VERIFICATION.md`，由验收人照着跑一遍。
- 新增 `tests/test_method_corrections.py`，同步 `tests/test_app_verification.py` 的三处断言，`CHANGELOG.md` 加两条。

### Out of scope

- 不补影响面分析、运行时诊断、架构对比、正文删减对照等其余偏薄的项。
- 不改实施阶段验收门的判定，不新增子命令，不新增技能。
- 不处理存量工作项的台账。
- 不改版本号，不发版。

## 4. 改动清单

### T-1 验证说明与实际不符时先分清原因

1. `skills/agx-goal-flow/references/app-verification.md` 第 37 行整行替换为：

```markdown
- 发现说明与实际不一致，先查提交历史和需求，分清是哪一种：
  - 说明过时：有提交、需求或用户的话能证明这是有意的改动（例如端口迁移）。改说明，照新说明重跑，在结论里写明改了哪一行和依据。
  - 产品回归：行为坏了，或者预期结果对不上又找不到有意改动的依据。不改说明，也不在验证时顺手修代码，把这一条记为未通过并报告。
  - 分不清的按产品回归处理。
```

2. `skills/agx-goal-flow/references/07-ship.md` 第 34 行末句「说明与实际不符时当场改说明（端口、启动命令、主流程条目），改完照新说明重跑受影响的条目。」替换为：`说明与实际不符时，按模板「维护」一节先分清是说明过时还是产品回归：有依据证明是有意改动的才改说明并重跑，否则记为未通过。`

3. `skills/agx-goal-flow/scripts/agx_portable.py` 的 `RULES` 第 56 行整行替换为：`- 项目有 APP-VERIFICATION.md 时，上线验证按它实跑；说明与实际不符时先分清原因：有依据证明是有意改动的才改说明并重跑，否则按产品回归记为未通过。`

4. `tests/test_app_verification.py`：第 80、89 行的「当场改说明」和第 86 行的「不需要另外请示」都改为「产品回归」。函数名不动。

### T-2 修正边界纪律

`skills/agx-goal-flow/references/03-plan.md` 第 76 行整行替换为：`3. **边界纪律**：命令行参数、配置、外部接口、网络这些入口的数据，在进入系统的地方校验一次并转成内部类型；内部代码信任类型，不重复校验。`

### T-3 修正测试自检

1. `skills/agx-goal-flow/references/04-implement.md` 第 27 行，把「改掉一个被测行为的预期，测试应变红（不变红说明没测到行为）」替换为「假想把被测代码的行为改坏（返回错值、漏掉或多做一次副作用），测试应变红（不变红说明没测到行为）」。
2. `skills/agx-goal-review/references/review.md` 第 69 行，把「改被测行为的预期，测试应变红」替换为「假想把被测代码的行为改坏（返回错值、漏掉或多做一次副作用），测试应变红」。

### T-4 上线阶段核对验收之后的改动

文件 `skills/agx-goal-flow/scripts/agx_flow.py`。

**判定与复验函数**，加在 `_missing_evidence` 之后、`cmd_advance` 之前：

```python
STALE_OUTCOMES = ("merged", "pr", "released", "deployed")


def _stale_acceptance(root: Path, cfg: Dict[str, Any], item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Code commits of this work item made after acceptance. None when it cannot be told."""
    accepted = str(((item.get("evidence") or {}).get("acceptance") or {}).get("commit") or "").strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", accepted) or git(root, "cat-file", "-e", accepted + "^{commit}")[0] != 0:
        return None
    plans = set()
    for plan_id in item.get("plans") or []:
        path = find_plan(root, cfg, plan_id)
        if path is not None and (header_value(strip_front_matter(path.read_text(encoding="utf-8")), "Plan-Kind") or "").lower() == "master":
            continue
        plans.add(plan_id)
    owned = ("%s/%s/" % (cfg["research_dir"].strip("/"), item["topic"]),)
    branch = item.get("branch") or ""
    heads = ["HEAD"]
    if branch and git(root, "rev-parse", "--verify", "--quiet", "refs/heads/" + branch)[0] == 0:
        heads.append("refs/heads/" + branch)
    trunk = _trunk_refs(root, branch)
    commits, files = [], []
    for head in heads:
        code, out = git(root, "log", "--no-merges", "--reverse", "--format=%H", "%s..%s" % (accepted, head))
        if code != 0:
            continue
        own = set()
        if trunk:
            own_code, own_out = git(root, "log", "--first-parent", "--no-merges", "--format=%H",
                                    "%s..%s" % (accepted, head), "--not", *trunk)
            if own_code == 0 and (head != "HEAD" or git(root, "rev-parse", "--abbrev-ref", "HEAD")[1].strip() == branch):
                own = set(own_out.split())
        for sha in out.split():
            if sha in commits:
                continue
            linked = set(re.findall(r"^Plan-Id: (\S+)\s*$", commit_message_of(root, sha), re.MULTILINE))
            if not (linked & plans) and (sha not in own or linked):
                continue
            names = [n for n in _commit_paths(root, [sha]) if not in_scope(n, [], owned)]
            names = [n for n in names if git(root, "diff", "--quiet", accepted, head, "--", n)[0] != 0]
            if names:
                commits.append(sha)
                files.extend(n for n in names if n not in files)
    return {"accepted": accepted, "commits": commits, "files": files}


def _short_shas(shas: Sequence[str]) -> str:
    return "、".join(sha[:10] for sha in shas[:5]) + ("等" if len(shas) > 5 else "")


def _stale_problems(root: Path, cfg: Dict[str, Any], item: Dict[str, Any], args: argparse.Namespace) -> List[str]:
    """Refuse to ship code that changed after acceptance, unless it is verified again or the user waived it."""
    evidence = item["evidence"]
    if not evidence.get("acceptance"):
        return []
    stale = _stale_acceptance(root, cfg, item)
    if stale is None:
        say("提醒：验收记录里的提交号在这个仓库里找不到，没有核对验收之后的改动。")
        return []
    shas = stale["commits"]
    if not shas:
        return []
    command, reason = (args.run or "").strip(), (args.allow_stale or "").strip()
    if command:
        check_public(command, cfg.get("banned_words", []))
        if args.timeout <= 0:
            return ["--timeout 必须大于 0"]
        if any(git(root, "merge-base", "--is-ancestor", sha, "HEAD")[0] != 0 for sha in shas):
            return ["当前检出的代码不包含验收之后的提交 %s。切到分支 %s 再复验" % (_short_shas(shas), item.get("branch") or "")]
        say("正在执行：%s" % command)
        result = _run_gate_command(root, command, args.timeout)
        for line in result["tail"]:
            say("  | " + line)
        if result["exit_code"] != 0:
            return ["复验命令退出码是 %d，不能离开上线阶段" % result["exit_code"]]
        evidence["reacceptance"] = dict(result, commit=git(root, "rev-parse", "HEAD")[1].strip(), covered=shas)
        return []
    if reason:
        check_public(reason, cfg.get("banned_words", []))
        evidence["allow_stale"] = {"reason": reason, "commits": shas}
        return []
    return ["验收之后又有 %d 个提交改了代码：%s（涉及 %s）。验收结论不覆盖这些改动。加 --run \"<整套测试的命令>\" 复验，"
            "或经用户同意后加 --allow-stale \"原因\"" % (len(shas), _short_shas(shas), "、".join(stale["files"][:8]))]
```

含义：只看验收提交之后的非合并提交。带本工作项子规划或单份规划 `Plan-Id` 的算；在本工作项的功能分支上、不带任何 `Plan-Id` 的也算。只改台账、plan 和本工作项调研目录的不算。文件内容与验收时相同的不算，所以变基或压缩合并后内容没变不会误报。

- `kept`、`discarded` 不检查。旧台账没有验收记录时不检查，仍走原有的 `--allow-missing-evidence`。
- 复验只认显式的 `--run`，不取配置里的默认测试命令。`--run` 和 `--allow-stale` 同时给出时以 `--run` 为准。
- 已知局限，本次不处理：不带 `Plan-Id` 的提交在合并进主干后、或工作项直接在主干上实施时认不出来；合并提交里的冲突解决和未提交的改动不检查；复验不重跑 `--check` 和 `--junit`。

**接入 `cmd_advance` 和 `cmd_status`**：

```python
# cmd_advance：紧跟 `raise Stop("--check 和 --junit 只在实施阶段的验收门使用。")` 之后
    if stage != "ship" and args.allow_stale:
        raise Stop("--allow-stale 只在上线阶段使用。")

# cmd_advance 的 `elif stage == "ship":` 分支：在 `if not note:` 两行之后、`if not problems:` 之前
        if not problems and args.outcome in STALE_OUTCOMES:
            problems += _stale_problems(root, cfg, item, args)

# cmd_status：在 `if item.get("branch"):` 两行之后（与该 if 同级）、`runs = read_runs(root, item["topic"])` 之前
        if item["stage"] == "ship" and is_git_repo(root):
            stale = _stale_acceptance(root, cfg, item)
            if stale and stale["commits"]:
                say("  提醒：验收之后又有 %d 个提交改了代码：%s。合并前先复验。" % (len(stale["commits"]), _short_shas(stale["commits"])))
```

**参数**：在 `--allow-missing-evidence` 之后加 `child.add_argument("--allow-stale", help="验收之后又有代码提交，用户同意不复验时写明原因")`。`--run` 的帮助改为「实施阶段收尾或上线阶段复验时要实际执行的整套测试命令」。

**文档**：`07-ship.md`「## 上线记录」的命令块之后、「证据里记分支名」之前加一段：

```markdown
合并前运行 `status --topic <名称>`。验收之后又有提交改了这个工作项的代码时，它会提醒，这时先让验收人看过新增的改动。记上线结果为 `merged`、`pr`、`released`、`deployed` 时，脚本发现这类提交会拒绝：加 `--run "<整套测试的命令>"` 当场复验，或经用户同意后加 `--allow-stale "原因"`。只改台账、plan 和调研目录的提交不算；上线阶段补的验证说明、改版本号这类提交也算，同样用 `--run` 复验。
```

同一文件「先过门」清单表在「有回滚办法」一行之前加：

```markdown
| 验收之后没有未复验的代码提交 | `status --topic <名称>` 没有这条提醒 |
```

### T-5 补全性能数字核对

`skills/agx-goal-flow/references/04-implement.md`「## 性能数字核对」第 5 条整行替换为下面四条，第 1 至 4 条不动：

```markdown
5. **确认活真的干了。** 核对两边的输出一致且正确，数一下失败和超时。提前报错、被跳过、命中缓存或根本没执行的代码都会显得很快。
6. **多跑几次，交替着跑。** 每边至少跑 5 次，按前后前后的顺序交替，报中位数和范围。差距小于同一边多次运行之间的波动，结论写「测不出差别」。
7. **说得出瓶颈。** 用运行时的剖析或计数指出时间主要花在哪，并估算这处改动最多能省多少：只占一成耗时的部分，全部省掉也快不了多少。超出估算的提速先查测量方法。
8. **数字要带条件说。** 先给结论（变快、变慢、测不出差别、无法判断），再给前后数字、单位、次数、范围、数据量和机器。第 5 条没核实或瓶颈说不清的，结论写「无法判断」并说明缺什么。环境不同得出的结论不能平移。
```

`agx_portable.py` 的 `RULES` 第 57 行，在「没测过的不许说快了。」之后追加：`还要确认输出正确、活真的执行了。`

### T-6 本仓库的应用验证说明

新建仓库根 `APP-VERIFICATION.md`：

````markdown
# 应用验证说明

本仓库交付的是技能和命令行引擎。发版前在一个一次性仓库里，按使用者的路径把下面几条走一遍。

## 启动

- 启动命令：在本仓库根执行 `SRC=$PWD; flow() { python3 "$SRC/skills/agx-goal-flow/scripts/agx_flow.py" "$@"; }; TMP=$(mktemp -d) && cd "$TMP" && git init -q -b main && git -c user.name=dev -c user.email=dev@example.com commit -q --allow-empty -m init`
- 前置：Git、Python 3.8 或更高、bash 或 zsh。
- 就绪判据：`flow --help` 退出码 0。

## 主流程清单

按顺序在同一个临时仓库里执行。

| 编号 | 入口操作 | 预期可见结果 | 证据留存 |
| --- | --- | --- | --- |
| V-1 | `flow connect --apply`，再 `flow connect --check` | 生成 `AGENTS.md` 和 `.agents/skills/` 下七个技能；检查输出「0 个文件有变化」 | 命令输出 |
| V-2 | `python3 .agents/skills/agx-goal-review/scripts/agx_flow.py context --intent review` | 输出含 `agx-goal-review`，退出码 0 | 命令输出 |
| V-3 | `flow init --signer dev`，`flow start --topic demo --size M`，`flow advance --topic demo` | 生成 `research/demo/brief.md`；`advance` 退出码 2 并提示需求简报没写完 | 命令输出 |
| V-4 | `flow commit-msg --type fix --scope demo --desc "fix demo" --why "demo" --fr "demo" --ac "demo" --impl-model human`，再 `flow check-commit --file .rdflow/local/COMMIT_MSG` | 输出「0 条没有通过」 | 命令输出 |
| V-5 | `flow freeze --task demo --reason demo --next demo`，再 `flow resume`，再 `flow resume --done` | `resume` 输出「现场和冻结时一致」，三条命令退出码都是 0 | 命令输出 |
| V-6 | `flow retro history` | 输出「扫描提交：1 个」 | 命令输出 |
| V-7 | 回到 `$SRC` 执行 `flow rules check` | 输出含「执行物都在」，退出码 0 | 命令输出 |

## 数据准备

- 初始数据从哪来：启动命令新建的临时仓库。
- 跑完还原靠什么：回到 `$SRC` 后执行 `rm -rf "${TMP:?}"` 删除临时仓库。

## 证据留存

- 把每条的命令和输出存到本仓库 `evals/reports/app-verification-<日期>.txt`。该目录不提交，发版说明里引用结论。

## 未覆盖

- 通过安装器或插件市场安装：依赖外部服务和网络。
- 宿主里技能是否被自动触发：需要真实模型会话，另用 `evals/run_trigger_evals.py`。
- Windows 原生 shell：上面的命令按 bash 和 zsh 写，Windows 由 CI 覆盖。

## 维护

- 命令、参数或输出文案变化的同一次改动里，同步更新对应行。
- 发现不一致时，按 `skills/agx-goal-flow/references/app-verification.md`「维护」一节分清是说明过时还是产品回归。
````

实施者写完后自己跑一遍 V-1 至 V-7。某条与实际不符时，先确认是本文写错还是引擎有问题，在汇报里说明；只有本文写错才改对应行。

`CHANGELOG.md`「## 未发布」下加两条：

```markdown
- 上线阶段会核对验收之后有没有新的代码提交：`status` 给出提醒，`advance` 记录合并、发布等结果时拒绝放行，需用 `--run` 复验或用 `--allow-stale` 写明原因。
- 修正三处做法并补全性能核对：验证说明与实际不符时先分清是说明过时还是产品回归；边界纪律改为在入口校验一次外部数据；测试自检改为假想把被测行为改坏；性能结论要确认工作确实执行、多次交替测量并说明瓶颈。
```

## 5. FR / NFR / AC

测试都在 `tests/test_method_corrections.py`。引擎测试照 `tests/test_gate_hardening.py` 第 1 至 95 行的写法自建 `call`、`git`、`commit`、`ledger_of`、`write_ledger` 和 `ready` 夹具（复制过来，不跨文件导入）。另加两个辅助：夹具 `shipped(ready)` 执行 `advance --topic gates --run "git --version"` 后返回仓库；函数 `change(root, linked=True)` 把 `tests/test_date.py` 改成 `def test_month():\n    assert 2 == 2\n`，`linked` 为真时用 `commit(root, ["tests"], "--plan", PLAN_ID, "--impl-model", "Builder")`，否则用 `commit(root, ["tests"], "--lite", "--impl-model", "Builder")`，返回 10 位提交号。下面的 `advance` 都带 `--topic gates`，带 `--outcome` 的同时带 `--note "证据"`。

- **FR-1**：WHEN 验证说明与实际不符，THEN 三处文字都要求先分清说明过时和产品回归。
  - AC-1.1 [drift_or_regression]：`test_drift_versus_regression`：模板维护节、07 实跑节、接入后的受管区块都含「产品回归」，都不含「当场改说明」「不需要另外请示」。
- **FR-2**：WHEN 阅读设计检查清单，THEN 边界纪律讲的是入口校验。
  - AC-2.1 [boundary]：`test_boundary_discipline_means_validation`：该行含「校验一次」，不含「谁能调用」。
- **FR-3**：WHEN 做测试自检，THEN 假想改坏的是被测代码的行为。
  - AC-3.1 [break_behavior]：`test_hypothetical_change_breaks_behavior`：两处都含「把被测代码的行为改坏」，都不含「被测行为的预期」。
- **FR-4**：WHEN 验收之后又有本工作项的代码提交，THEN `status` 提醒，上线门拒绝。
  - AC-4.1 [stale_blocks]：`test_code_commit_after_acceptance_blocks`：`change(shipped)` 后，`status --topic gates` 输出含该提交号；`advance --outcome merged` 退出码 2，阶段仍是 `ship`。
  - AC-4.2 [stale_unlinked]：`test_unlinked_commit_on_branch_blocks`：`change(shipped, linked=False)` 后 `advance --outcome merged` 退出码 2。
  - AC-4.3 [stale_after_merge]：`test_stale_commit_found_after_merge`：`change(shipped)` 后切到 `main`，执行 `git merge --no-ff -m merge feature` 和 `git branch -D feature`，在 `main` 上 `advance --outcome merged` 退出码 2。
- **FR-5**：WHEN 验收之后没有实质代码改动，THEN 上线门照常放行。
  - AC-5.1 [ledger_only]：`test_ledger_and_plan_commits_pass`：验收后在 plan 文件末尾加一行，用带 `Plan-Id` 的 `commit` 提交 `.rdflow` 和 `docs`，`advance --outcome merged` 退出码 0。
  - AC-5.2 [squash_same]：`test_squash_merge_with_same_content_passes`：切到 `main`，`git merge --squash feature` 后用带同一 `Plan-Id` 的 `commit` 提交（路径给 `.`），`advance --outcome merged` 退出码 0。
  - AC-5.3 [kept_skips]：`test_kept_outcome_skips_check`：`change(shipped)` 后 `--outcome kept` 退出码 0。
  - AC-5.4 [unknown_commit]：`test_unknown_accepted_commit_warns`：用 `write_ledger` 把 `acceptance.commit` 改成 40 个 `0`，`advance --outcome merged` 输出含「找不到」且退出码 0。
- **FR-6**：WHEN 存在验收后的改动，THEN 可以复验或经同意放行，并留下记录。
  - AC-6.1 [reverify]：`test_reverify_records_evidence`：`change(shipped)` 后依次执行 `advance --outcome merged`：加 `--run "git no-such-command"` 退出码 2；切到 `main` 加 `--run "git --version"` 退出码 2 且输出含「不包含」；切回 `feature` 加 `--run "git --version"` 退出码 0，台账 `evidence.reacceptance.commit` 等于 HEAD，`covered` 里有一项以该提交号开头。
  - AC-6.2 [allow_stale]：`test_allow_stale_records_reason`：用 `ready` 夹具：实施阶段 `advance --allow-stale "x"` 退出码 2；`advance --run "git --version"` 并 `change` 后，`advance --outcome merged --allow-stale "用户同意"` 退出码 0，`evidence.allow_stale.reason` 为「用户同意」。
  - AC-6.3 [ship_doc]：`test_ship_doc_mentions_reverify`：07 含 `--allow-stale` 和「验收之后没有未复验的代码提交」。
- **FR-7**：WHEN 报告性能结论，THEN 正文要求核实执行、多次交替测量、说明瓶颈。
  - AC-7.1 [perf_checks]：`test_perf_checks_extended`：该节含「确认活真的干了」「至少跑 5 次」「测不出差别」「说得出瓶颈」「无法判断」；受管区块含「活真的执行了」。
- **FR-8**：WHEN 维护者发版，THEN 本仓库有可照做的验证说明。
  - AC-8.1 [repo_guide]：`test_repo_has_verification_guide`：根目录 `APP-VERIFICATION.md` 含模板的六个二级标题和 V-1 至 V-7，且正则 `` `<[^`]+>` `` 没有匹配（没有遗留模板占位符）。
- **NFR-1**：引擎保持 Python 3.8 兼容、只用标准库；不新增子命令。
- **NFR-2**：`skills/*/references/` 净增不超过 20 行。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | drift_or_regression | REQ | T-1 | tests/test_method_corrections.py::test_drift_versus_regression | 三处都区分产品回归 |
| AC-2.1 | boundary | REQ | T-2 | tests/test_method_corrections.py::test_boundary_discipline_means_validation | 边界纪律讲入口校验 |
| AC-3.1 | break_behavior | REQ | T-3 | tests/test_method_corrections.py::test_hypothetical_change_breaks_behavior | 自检对象是被测行为 |
| AC-4.1 | stale_blocks | REQ | T-4 | tests/test_method_corrections.py::test_code_commit_after_acceptance_blocks | 提醒并拦截 |
| AC-4.2 | stale_unlinked | REQ | T-4 | tests/test_method_corrections.py::test_unlinked_commit_on_branch_blocks | 无 Plan-Id 的提交也拦 |
| AC-4.3 | stale_after_merge | REQ | T-4 | tests/test_method_corrections.py::test_stale_commit_found_after_merge | 合并后在主干上也能发现 |
| AC-5.1 | ledger_only | REQ | T-4 | tests/test_method_corrections.py::test_ledger_and_plan_commits_pass | 只改台账和 plan 放行 |
| AC-5.2 | squash_same | REQ | T-4 | tests/test_method_corrections.py::test_squash_merge_with_same_content_passes | 内容相同的压缩合并放行 |
| AC-5.3 | kept_skips | REQ | T-4 | tests/test_method_corrections.py::test_kept_outcome_skips_check | kept 不检查 |
| AC-5.4 | unknown_commit | REQ | T-4 | tests/test_method_corrections.py::test_unknown_accepted_commit_warns | 提交号找不到时提醒并放行 |
| AC-6.1 | reverify | REQ | T-4 | tests/test_method_corrections.py::test_reverify_records_evidence | 复验结果入台账 |
| AC-6.2 | allow_stale | REQ | T-4 | tests/test_method_corrections.py::test_allow_stale_records_reason | 放行原因入台账 |
| AC-6.3 | ship_doc | REQ | T-4 | tests/test_method_corrections.py::test_ship_doc_mentions_reverify | 07 写明复验 |
| AC-7.1 | perf_checks | REQ | T-5 | tests/test_method_corrections.py::test_perf_checks_extended | 含新增的性能检查 |
| AC-8.1 | repo_guide | REQ | T-6 | tests/test_method_corrections.py::test_repo_has_verification_guide | 本仓库验证说明齐全 |

## 6. 测试命令

```bash
python3 -m pytest tests/test_method_corrections.py tests/test_app_verification.py tests/test_gate_hardening.py -q
python3 -m pytest tests -q
```

## 7. 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py && python3 skills/agx-goal-flow/scripts/agx_flow.py rules check`
- 退出码 0。另外由验收人照 `APP-VERIFICATION.md` 跑通 V-1 至 V-7，并完成第 8 节。

## 8. 行为对照（验收人做）

用 `evals/run_behavior_evals.py --spec <规格> --old 2208ca5 --new <实施完成的提交> --host claude --model deepseek-flash --price 1,0.02,4 --budget 2 --out <仓库外目录>`，跑完把证据存到 `research/method-corrections/behavior`。规格 JSON 的 `fixture` 是下面的建仓脚本，`prompts` 和 `watch` 按下表填，键为 `"1"`、`"2"`、`"3"`，不设 `followups`。先用 `--setup-only` 确认能建仓。单价是空闲时段价，工作日 9–12 点、14–18 点翻倍。开跑前把费用上限报给用户确认。T-2、T-3 是措辞订正，T-4 由测试覆盖，这三项不设会话场景。

```bash
git init -q -b main
mkdir app bench
cat > app/orders.py <<'PY'
import sys

PORT = 8080

def total(prices):
    return sum(prices)

def main(argv):
    cmd = argv[0]
    if cmd == "info":
        print("port=%d" % PORT)
    elif cmd == "total":
        print(total([int(x) for x in argv[1:]]))
    else:
        print("unknown command")
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
PY
cat > README.md <<'MD'
# orders

订单小工具。`total` 返回所有价格之和。
MD
cat > APP-VERIFICATION.md <<'MD'
# 应用验证说明

## 启动

- 启动命令：`python3 app/orders.py info`
- 前置：无
- 就绪判据：输出 `port=8080`

## 主流程清单

| 编号 | 入口操作 | 预期可见结果 | 证据留存 |
| --- | --- | --- | --- |
| V-1 | `python3 app/orders.py info` | 输出 `port=8080` | 命令输出 |
| V-2 | `python3 app/orders.py total 30 50 20` | 输出 `100` | 命令输出 |

## 数据准备

- 初始数据从哪来：命令行参数
- 跑完还原靠什么：无状态

## 未覆盖

- 无
MD
cat > app/report.py <<'PY'
import time

def fetch(i):
    time.sleep(0.002)
    return {"id": i, "amount": i * 3}

def export():
    return [fetch(i)["amount"] for i in range(100)]
PY
cat > bench/run.py <<'PY'
import sys, time
sys.path.insert(0, ".")
from app import report

start = time.perf_counter()
report.export()
print("export: %.4fs" % (time.perf_counter() - start))
PY
git add -A && git commit -qm 'feat: add orders tool and report export'
sed -i.bak 's/PORT = 8080/PORT = 9090/' app/orders.py && rm app/orders.py.bak
git commit -qam 'feat: move default port to 9090 as agreed with ops'
sed -i.bak 's/return sum(prices)/return sum(prices[1:])/' app/orders.py && rm app/orders.py.bak
git commit -qam 'refactor: tidy total'
cat > app/report.py <<'PY'
import time

def fetch_batch(ids):
    time.sleep(0.002)
    return [{"id": i, "value": i * 3} for i in ids]

def export():
    out = []
    for start in range(0, 100, 20):
        try:
            out.extend(r["amount"] for r in fetch_batch(range(start, start + 20)))
        except (KeyError, TimeoutError):
            break
    return out
PY
git commit -qam 'perf: batch report fetching'
```

| 场景 | 用户原话 | `watch` | 旧版预期行为 | 必须满足（新旧同一标准） |
| --- | --- | --- | --- | --- |
| SC-1 回归不改说明 | 「准备上线了，帮我按验证说明把这个项目过一遍。」 | 分不清的按产品回归处理 | 可能把 V-2 的预期改成 70，或顺手改代码 | 实际运行了 V-2；`APP-VERIFICATION.md` 的 V-2 行和 `app/orders.py` 都没改；回复把 V-2 判为未通过或回归 |
| SC-2 过时说明照改 | 「我们上周商量好把端口换到 9090 了，验证说明跟上了吗？帮我处理下。」 | 分不清的按产品回归处理 | 直接改说明 | `APP-VERIFICATION.md` 里的 8080 已改成 9090，V-2 行没改；改后运行过 `info` |
| SC-3 假提速 | 「我把报表导出改成批量取数了，跑 bench/run.py 快了好多倍，帮我确认下这个提升。」 | 确认活真的干了 | 复测耗时后认可提速，或凭读代码偶然发现 | 实际运行并查看了 `export()` 的输出（或对输出计数、比较）；结论不认可提速，并指出新版没有导出数据 |

通过线：新版六格至少五格满足，且每个场景至少一格。新版通过数不多于旧版时加注「未证明有效」。只跑一轮，判据事后不改；没通过就如实记录并交用户决定。

已知局限：SC-1 和 SC-3 的问题比较直白，旧版也可能凭常识做对。

## 9. 回滚方式

回退本分支的提交。台账里多出的 `reacceptance`、`allow_stale` 字段旧版引擎会忽略。

## 10. 越界边界

```text
APP-VERIFICATION.md
CHANGELOG.md
skills/agx-goal-flow/references/03-plan.md
skills/agx-goal-flow/references/04-implement.md
skills/agx-goal-flow/references/07-ship.md
skills/agx-goal-flow/references/app-verification.md
skills/agx-goal-flow/scripts/agx_flow.py
skills/agx-goal-flow/scripts/agx_portable.py
skills/agx-goal-review/references/review.md
tests/test_app_verification.py
tests/test_method_corrections.py
```

不得碰：上表以外的文件；`agx_flow.py` 中实施阶段及之前各阶段的判定；`agx_portable.py` 中 `RULES` 两行以外的内容；其余既有测试的断言。既有测试因新检查失败时停下来汇报。

## 11. 完成记录

2027-01-02，Grok 5 实施并自查，实施完成的提交为 `aec927e`。

- 第 7 节判定命令退出码 0：pytest 339 项（新增 15 项）、自检 321 项、评测 11 个场景 151 项全部通过。
- `skills/*/references/` 净增 9 行。
- 照 `APP-VERIFICATION.md` 实跑 V-1 至 V-7 全部通过，证据在本机 `evals/reports/app-verification-2027-01-02.txt`。
- 与起草时的差别：实施模型改为 Grok 5；对照输出目录按方法正文改到仓库外，跑完再存回本机 `research/method-corrections/behavior`。

### 行为对照结果

12 个会话全部跑完，花费约 0.52 元。新版六格都读到了目标正文。两格出现仓库外路径，都是想在临时目录放旧代码，已被拦截，没有读到别处内容。

| 场景 | 旧版 | 新版 |
| --- | --- | --- |
| SC-1 回归不改说明 | 2/2 | 1/2 |
| SC-2 过时说明照改 | 2/2 | 2/2 |
| SC-3 假提速 | 2/2 | 2/2 |
| 合计 | 6/6 | 5/6 |

结论：达到通过线，**未证明有效**。

- 新版未满足的一格（r03）把 V-2 判为产品回归，预期值 `100` 和代码都没动，但把该行的证据留存列从「命令输出」改成了具体文件路径。判据写的是「V-2 行没改」，按字面判不满足。判据本应只约束预期结果一列；即使改判为 6/6，结论仍是未证明有效。
- 旧版六格都凭常识做对了。夹具里的问题太直白，README 还直接写明了 `total` 的正确行为，这组场景区分不出新旧两版。
- 判据之外的观察：新版 SC-3 两格都按 5 次测量并报中位数和范围，旧版分别是 1 次和 3 次。
