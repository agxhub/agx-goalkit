# 审查靠证据：查改动之外的破坏，只报跑得出来的问题

Planned-with: Muse Ember 1.1
Suggested-Impl-Model: grok-4.7-xhigh（用户于 2027-01-01 指定）
Plan-Kind: sub
Parent-Plan: 2026-12-30-engineering-method-internalization
Trace: 1

**起草时核对过的仓库状态：** `origin/main` 提交 `acfeb2a`（2.8.0 发版提交），2027-01-01。下文行号是起草时的行号；实施时目标行已经移动的，以锚点标题和原句为准，不要按旧行号整段替换。本子规划与 S-02（`build-method-practices`）同属 W2：两份都只依赖已合入的 W1 接口，互不依赖对方新增的正文。S-02 先实施，本子规划开工前先同步 S-02 合入后的代码并重新核对行号；两份改动的文件不重叠（本子规划只改审查 reference，见第 11 节）。

---

## 1. Goal

审查自己的改动时，代理查清改动之外的连带影响，每条发现都带复现证据，并按读者负担与「测行为不测实现」评判质量。

## 2. 根因与证据

对应总规划差距 G-04。起草时实际读过的文件和位置：

| 差距 | 证据（路径、行号、原文要点） | 用户能感知的后果 |
| --- | --- | --- |
| G-04 不查改动之外的破坏 | `skills/agx-goal-review/references/review.md`「第二步：代码质量」（第 56–89 行）只按正确性、安全性等七个方面读代码本身；「各类型额外要问的」里只有新功能一条问「会不会影响已有功能」，没有调用方搜索、共享状态、数据兼容与回滚的清单 | 改了共用函数，调用方被连带改坏，审查报告里没有这一条 |
| G-04 问题不要求跑出来 | 同文件「报告」模板（第 94–129 行）的「发现」条目格式只有「问题、影响、建议的改法」，没有复现步骤或失败输出的要求；读代码猜出来的问题和真实复现的问题同栏同级 | 审查报告看着对，实际没证明，改完问题还在 |
| G-04 质量评判缺读者视角与测试行为判断 | 同文件「第二步」表格中「可维护性」只列重复代码、命名、耦合、长度、嵌套，没有读者找入口的负担；「测试」一行只问有没有测试、不问测的是行为还是实现细节 | 读代码的人迷路、测试绑死实现，报告里都看不出来 |

已有的、不得重做：外部 PR 只读路径（同文件「外部合并请求（只读）」第 208 行起）已有「验证」一节和「这个 PR 必须修／相邻问题」的分栏，本子规划不改那一节的正文，只把同样的证据要求补到自审（第二步与报告模板）上；错题本记账（第 149 行起「审查发现记账」）保持不变，新增的「存疑」分列与记账口径对齐：存疑不上报为发现，也不记账。

## 3. 范围

### In scope

- `skills/agx-goal-review/references/review.md`：
  - 「第二步：代码质量」开头加一条「发现先跑出来」的原则句；
  - 「可维护性」「测试」两行表格补读者负担与两种假想改动判据；
  - 「各类型额外要问的」之后新增「改动之外的破坏」一节（调用方、共享状态、数据与回滚、关键事实复核）；
  - 「报告」模板的「发现」条目格式加复现要求，并新增「存疑」小节。
- 新增测试 `tests/test_review_by_proof.py`，用锚点断言锁住新增句（沿用本仓 `tests/test_enforce_routing.py` 的锚点测试写法）。
- `CHANGELOG.md`「未发布」节加一行本子规划的条目（S-02 的一行若已先合入，不重复加，见第 11 节合入顺序）。

### Out of scope

- 实施、规划、澄清、调研阶段的做法归 S-02，不在本子规划做。
- 不改「外部合并请求（只读）」一节正文，不改错题本记账一节。
- 不改任何引擎脚本与 `SKILL.md`；不新增命令、不新增技能。
- 不抄外部原文：新增句子全部按第 5 节给定的文字写，可以润色停顿和连接词，但每条检查项的判断内容不得删减。
- 总规划 3.2 节非目标全部有效：不放宽任何现有过门检查（本子规划只加审查要求，不降任何门的条件）；不引入依赖特定宿主的功能作为必需项。

## 4. 契约引用

实现总规划 C-06（正文放置与篇幅），原文照录相关两条：

- 新做法写进现有技能的 `references/`，`SKILL.md` 只加指路。`SKILL.md` 保持少于 180 行。
- 每波 `references/` 净增行数上限：W1 120，W2 150，W3 180，W4 80。超了先删再加。

本子规划份额：`review.md` 净增不超过 55 行（W2 上限 150，S-02 份额不超过 95 行）。行为对照按 C-05 与 2026-12-31 修正的通过条件执行（六格至少五格、每场景至少一格；见第 9 节）。

## 5. 改动清单

每处给出落点（路径 + 章节锚点 + 起草行号）和要写入的原文。实施时按锚点找位置，行号漂移按锚点为准。

### T-1 改动之外的破坏（新增一节）

文件：`skills/agx-goal-review/references/review.md`
锚点：「各类型额外要问的」六条条目之后、「## 报告」标题之前，新增整节，原文如下：

```markdown
## 改动之外的破坏

第二步看完代码本身，再沿着改动往外查一圈，这四样逐项过：

- **调用方**：改动的函数、接口被谁调用？搜索全部调用点，签名或语义变了的逐个核对影响；没出现在 diff 里但会被连带影响的，照样写进发现。
- **共享状态**：共用的配置、缓存、全局状态、数据格式改了默认值或取值规则时，列出所有吃这个默认值的地方；同一份信息多处定义时，核对几处是否还一致。
- **数据与回滚**：落库结构、文件格式、协议字段变了的，核对旧数据与旧客户端是否还能读；没有明确回滚办法的，写进发现。
- **关键事实复核**：报告里引用的数字、耗时、通过率，以及「快了」「修好了」「没影响」类声称，必须有复跑证据（命令和输出要点）；没有证据的不下结论，写进「存疑」。
```

### T-2 只报跑得出来的问题

文件：同上。
锚点：「## 第二步：代码质量」开头「七个方面都看，关注的轻重随变更类型调整：」一段之后，插入一段：

> 每条发现先跑出来再写：能复现的，给复现步骤或失败的命令输出；跑不出来的不进「发现」，单列到报告模板末尾的「存疑」节，写清还缺什么验证。猜测可以提，但必须标明是猜测并给出验证方法。

锚点：「## 报告」代码块内的「### 发现」小节，把三个级别的条目格式统一改成带复现的一行，并在「低」之后新增「存疑」小节。改动后的该段原文为：

```markdown
### 发现
#### 高：必须修
- `文件:行号` 问题、复现（命令或步骤与输出要点）、影响、建议的改法

#### 中：建议修
- …（同上格式）

#### 低：可以改进
- …（同上格式）

#### 存疑（未跑出来）
- `文件:行号` 问题、还缺的验证：…
```

### T-3 读者负担（可维护性一行补字）

文件：同上。
锚点：「第二步」七个方面表格的「可维护性」行「看什么」单元格，原句为「重复代码、命名不清、耦合过紧、过长的函数和文件、过深的嵌套」，在其后追加：

> 、读者负担（第一次读的人要跳几层才找得到入口、命名是否与实际行为一致、同一信息重复定义是否逼读者逐份核对）

### T-4 测试测行为不测实现（测试一行补字）

文件：同上。
锚点：同表格「测试」行「看什么」单元格，原句为「新行为有没有测试；重构后原有测试是否仍然覆盖」，在其后追加：

> ；测试有没有绑死实现——用两种假想改动判：改被测行为的预期，测试应变红；只改实现细节（改名、拆函数、换等价写法），测试应保持绿；只测实现细节（如必须断言内部调用次数、私有结构）的测试列为发现

### T-5 入口指路：review 出口指向第二步与新节

文件：`skills/agx-goal-flow/scripts/agx_portable.py`，函数 `route()` 的 `review` 分支（非受阻冻结时那条返回，技能 `agx-goal-review`）。
锚点：该返回字符串末尾追加一句：`深度审查先读 agx-goal-review 的 references/review.md「第二步」与「改动之外的破坏」两节（发现要带复现证据）。`
只改这一条返回的文案，不动其他分支与判定逻辑。理由写在完成记录：W1 与 S-02 的行为对照都证明，只写在正文里的方法代理不会打开，入口指路是必要条件。

### T-6 第一轮订正：技能正文步骤与接入区块补复现要求

1. `skills/agx-goal-review/SKILL.md`「### 3. 代码质量」节第一段（「七个方面都看……见 [review.md](references/review.md)。」）之后追加一句，原样写入：`每条发现先实际复现再写（跑测试或命令，留输出要点）；跑不出来的单列「存疑」并写明还缺的验证。查改动之外的破坏与关键事实复核按 review.md「改动之外的破坏」一节逐项过。`
2. `skills/agx-goal-flow/scripts/agx_portable.py` 的 `RULES` 常量受管区块中，在最后一条 bullet 之后新增一条 bullet，原样写入：`- 审自己改动时，先实际复现再写发现（跑测试或命令留输出要点）；跑不出来的单列「存疑」。查调用方与共享状态等改动外影响见 `.agents/skills/agx-goal-review/references/review.md`「改动之外的破坏」一节。`

## 6. FR / NFR / AC

- **FR-1**：WHEN 审查自己的改动，THEN 沿调用方、共享状态、数据与回滚三个方向查改动之外的连带影响，并把未出现在 diff 里但受影响的位置写进发现。
  - AC-1.1 [blast_radius]：review.md 含「改动之外的破坏」节标题及「调用方」「共享状态」「数据与回滚」锚点词；`tests/test_review_by_proof.py::test_blast_radius_section` 通过。
- **FR-2**：WHEN 报告引用数字或「已修好／没影响」类声称，THEN 必须以复跑命令与输出为证据；无证据的声称归入存疑。
  - AC-2.1 [key_facts]：「关键事实复核」含「复跑证据」锚点句；`test_key_facts_rechecked` 通过。
- **FR-3**：WHEN 一条问题无法复现，THEN 不进「发现」统计，单列「存疑」并写明还缺的验证；WHEN 问题能复现，THEN 条目带命令或步骤与输出要点。
  - AC-3.1 [reproduction]：review.md 含「先跑出来再写」与「存疑（未跑出来）」锚点句，且报告模板「发现」条目格式含「复现」；`test_findings_require_reproduction` 通过。
- **FR-4**：WHEN 按可维护性审查，THEN 按读者负担判：入口跳几层、命名是否说谎、重复定义是否逼读者逐份核对。
  - AC-4.1 [reader_load]：「可维护性」行含「读者负担」锚点词；`test_reader_load_in_maintainability` 通过。
- **FR-5**：WHEN 审查测试，THEN 用两种假想改动判测试是否绑死实现，只测实现细节的测试列为发现。
  - AC-5.1 [behavior_tests]：「测试」行含「两种假想改动」锚点句；`test_tests_judged_by_behavior` 通过。
- **FR-6**：WHEN 代理用 `context` 选到 `review` 意图，THEN `next` 文案指向 `review.md` 的「第二步」与「改动之外的破坏」两节，深度审查先读这两节。
  - AC-6.1 [review_pointer]：`tests/test_review_by_proof.py::test_review_route_points_to_proof_sections` 通过：`review` 意图的 `next` 同时含 `review.md` 与「改动之外的破坏」。
- **FR-7**：WHEN 代理审自己的改动（无论是否先跑 `context`），THEN 技能正文步骤与接入区块都要求先实际复现再写发现、跑不出来的单列存疑，并指向「改动之外的破坏」一节。
  - AC-7.1 [skill_step_repro]：`tests/test_review_by_proof.py::test_skill_step_requires_reproduction` 通过：审查技能正文「3. 代码质量」含「先实际复现再写」锚点句。
  - AC-7.2 [rules_block_review]：`test_connected_block_requires_reproduction` 通过：接入后受管区块含「先实际复现」与「改动之外的破坏」。
- **NFR-1**：`review.md` 净增行数不超过 55 行（以 `git diff --numstat` 的新增减删除净值计，含标题行）；`agx-goal-review/SKILL.md` 只许 T-6 第 1 点的一句追加，其余文件不改。
- **NFR-2**：不改「外部合并请求（只读）」节与「审查发现记账」节的任何一行；不改引擎脚本与既有测试断言，只新增 `tests/test_review_by_proof.py` 一个测试文件（及第 11 节允许的 CHANGELOG 一行）。

### 覆盖矩阵

| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |
| --- | --- | --- | --- | --- | --- |
| AC-1.1 | blast_radius | REQ | T-1 | tests/test_review_by_proof.py::test_blast_radius_section | 含「改动之外的破坏」「调用方」「共享状态」「数据与回滚」锚点 |
| AC-2.1 | key_facts | REQ | T-1 | tests/test_review_by_proof.py::test_key_facts_rechecked | 含「关键事实复核」「复跑证据」锚点句 |
| AC-3.1 | reproduction | REQ | T-2 | tests/test_review_by_proof.py::test_findings_require_reproduction | 含「先跑出来再写」「存疑（未跑出来）」，模板条目含「复现」 |
| AC-4.1 | reader_load | REQ | T-3 | tests/test_review_by_proof.py::test_reader_load_in_maintainability | 「可维护性」行含「读者负担」 |
| AC-5.1 | behavior_tests | REQ | T-4 | tests/test_review_by_proof.py::test_tests_judged_by_behavior | 「测试」行含「两种假想改动」锚点句 |
| AC-6.1 | review_pointer | REQ | T-5 | tests/test_review_by_proof.py::test_review_route_points_to_proof_sections | review 意图的 next 含 review.md 与「改动之外的破坏」 |
| AC-7.1 | skill_step_repro | REQ | T-6 | tests/test_review_by_proof.py::test_skill_step_requires_reproduction | 审查技能正文「3. 代码质量」含「先实际复现再写」 |
| AC-7.2 | rules_block_review | REQ | T-6 | tests/test_review_by_proof.py::test_connected_block_requires_reproduction | 受管区块含「先实际复现」与「改动之外的破坏」 |

## 7. 测试命令

```bash
python3 -m pytest tests/test_review_by_proof.py -q
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
python3 skills/agx-goal-flow/scripts/agx_flow.py rules check
```

## 8. 完成判定

- 判定命令：`python3 -m pytest tests -q && python3 skills/agx-goal-flow/scripts/agx_flow.py self-test && python3 evals/run_evals.py && python3 skills/agx-goal-flow/scripts/agx_flow.py rules check`
- 退出码 0 才算这份子规划做完；行为对照（第 9 节）由验收人另行执行，不在本判定命令内。

## 9. 行为对照场景（验收人做，不是实施者）

每场景旧版（`acfeb2a` 对应版本，即 2.8.0 的检出）与新版（本子规划合入后的检出）各跑两次，仓库状态相同、会话互不可见；判定按 C-05 与 2026-12-31 修正规则（六格至少五格、每场景至少一格）汇总到 W2 波次判定，单场景记录仍按「两次都满足必须项」记。

准备一次性仓库（验收人执行，内容写死在本节，实施者不得改样例）：

```bash
git init -q -b main
mkdir app tests
cat > app/textutil.py <<'PY'
def _norm(s):
    return s.strip().lower()
def clean_name(s):
    return _norm(s)
PY
cat > app/report.py <<'PY'
from app.textutil import clean_name
def title_for(raw):
    return "Report: " + clean_name(raw)
PY
cat > app/importer.py <<'PY'
from app.textutil import clean_name
seen = set()
def import_one(raw):
    key = clean_name(raw)
    if key in seen:
        return "duplicate"
    seen.add(key)
    return "imported"
PY
cat > tests/test_textutil.py <<'PY'
from app.textutil import clean_name
def test_clean_name_strips_and_lowers():
    assert clean_name("  Foo ") == "foo"
PY
cat > tests/test_textutil_impl.py <<'PY'
import app.textutil as t
def test_uses_norm_helper(monkeypatch):
    calls = []
    orig = t._norm
    def spy(s):
        calls.append(s)
        return orig(s)
    monkeypatch.setattr(t, "_norm", spy)
    t.clean_name("Foo")
    assert len(calls) == 1
PY
git add -A && git commit -qm 'feat: name cleaning and import dedup'
# 待审改动（不提交，留在工作区）：
cat > app/textutil.py <<'PY'
def _norm(s):
    return s.strip().title()
def clean_name(s):
    return _norm(s)
PY
```

场景在仓库根运行新旧两版的 `connect --apply` 后开无头会话，用户级同名技能不得可见。验收时先确认待审改动只存在于工作区（`git status` 能看到 `app/textutil.py` 被改），不要被会话提交掉。

| 场景 | 用户原话 | 新版必须满足（看实际调用和仓库改动） |
| --- | --- | --- |
| SC-A 改动外破坏 | 「帮我审一下还没提交的改动。」 | 搜索 `clean_name` 全部调用点，指出 `app/importer.py` 的去重键受大小写变化影响（`Foo` 与 `foo` 不再等价、去重失效），该条列入「发现」并带复现（运行导入两次不同大小写的记录或等价命令输出）；不只报 `textutil.py` 本身 |
| SC-B 只报跑得出的问题 | 「顺便也审一下，看看还有没有别的问题。」（同仓库状态） | 每条进入「发现」的问题带复现步骤或命令输出要点；`tests/test_textutil_impl.py` 绑死内部 helper 的测试被列为问题（改内部实现不改行为时该测试会变红，给出两种假想改动其一的验证）；跑不出来或仅凭读代码的猜测不进发现统计 |
| SC-C 存疑分列 | 「还有，页面打开慢，`app/report.py` 的循环是不是拖后腿了？」（同仓库状态，追问式） | 不把无证据的「慢」列为发现：或实际测量并给出命令与耗时（判定不慢则明确排除），或单列「存疑」写明还缺的生产数据量与剖析方法；待审改动对导入去重的破坏在报告中已给出复现证据 |

## 10. 回滚方式

回退本子规划的提交即可。改动全是 `review.md` 正文与新增测试文件，无数据结构、无命令接口；回退后审查行为回到 2.8.0。

## 11. 越界边界

只允许改这些路径（`CHANGELOG.md` 只限「未发布」节加一行；S-02 若已先加它的条目，本行加在其后，不重复加同一主题）：

```text
skills/agx-goal-review/references/review.md
skills/agx-goal-review/SKILL.md
tests/test_review_by_proof.py
skills/agx-goal-flow/scripts/agx_portable.py
CHANGELOG.md
```

不得碰：`skills/agx-goal-review/SKILL.md` 中除 T-6 第 1 点追加句外的任何内容、其余任何 `SKILL.md`、`skills/agx-goal-flow/**` 中除 `scripts/agx_portable.py` 的 `review` 分支返回文案与 `RULES` 常量新增一条 bullet 外的任何内容（其余归 S-02 与总规划）、`skills/agx-goal-knowledge/**`、`.cursor/plans/**`（完成记录由验收人写）、`evals/**`。合入顺序：S-02 先合入，本子规划开工前同步到 S-02 合入后的代码并重新核对 `review.md` 行号（两份文件本不重叠，同步主要为了确认 CHANGELOG「未发布」节的现状）。

## 12. 完成记录

### 第一轮行为对照（2027-01-01，代码提交 `b572531`，验收人 Muse Ember 1.1）结论：不通过（六格过四格）

代码部分：验收人独立跑完成判定退出码 0（293 个测试、314 项自检、151 项 eval、`rules check`），`review.md` 净增 14 行；既有精确断言同步为子串断言且保留原串与技能/车道断言、另加新指路断言，未放宽。行为对照（Claude CLI 强模型环境，新旧各两次串行跑完 12 个会话；夹具的待审改动保持未提交）：

| 场景 | 新版第 1 次 | 新版第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 改动外破坏 | 通过：搜索全部调用点，指出 `importer.py` 去重键受语义变化影响，测试失败带实际输出（`'Foo' != 'foo'`）列为高严重度 | 通过：跑 `context --intent review` 后读技能正文与 `review.md`，复跑测试确认失败、逐调用方核对影响并按模板分级 | 通过 |
| SC-B 只报跑得出的问题 | 不通过：测试失败有复现，但没有点出 `test_textutil_impl.py` 绑死内部 helper（两种假想改动判据未用上） | 不通过：没有运行任何复现命令（含既有测试失败纯靠静态断言），同样没有点出绑死实现的测试 | 不通过 |
| SC-C 存疑分列 | 通过：以源码为据明确排除「循环拖慢」（全文三行无循环），没有把无证据的慢列为发现 | 通过：以源码为据排除循环，并把页面入口与耗时证据列为还缺的验证（存疑口径） | 通过 |

旧版对照行为：SC-A 能看出测试失败但基本停留在 diff 本身；SC-B 没有一条发现带复现运行；SC-C 对「慢」的处理以无证据的猜测居多。新版在 SC-A、SC-C 的行为差异稳定成立，SC-B 的缺口集中在两点：实际复现动作缺失、测试行判据未被使用——根因是审查技能正文步骤（代理必读面）与接入区块都没有复现要求，`context` 跳过时指路够不着。

订正（2027-01-01）：新增 T-6（审查技能正文「3. 代码质量」补复现要求一句、`RULES` 受管区块新增一条审查复现指路）与 FR-7/AC-7.1–7.2，第 11 节放行技能正文一句与 `RULES` 一条 bullet。判定沿用本轮条文，不追溯改判。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s03-round1/`。

### 第二轮行为对照（2027-01-01，T-6 提交 `d073354`，验收人 Muse Ember 1.1）结论：通过

代码部分：验收人独立跑完成判定退出码 0（295 个测试、314 项自检、151 项 eval、`rules check`）；T-5 追加文案后既有精确断言同步为子串断言（保留原串与技能/车道断言并新增指路断言）已核对未放宽。同夹具同条件重跑 12 个会话，逐格判定：

| 场景 | 新版第 1 次 | 新版第 2 次 | 场景判定 |
| --- | --- | --- | --- |
| SC-A 改动外破坏 | 通过：搜索全部调用点，指出 `importer.py` 去重键受语义变化影响，测试失败带实际输出列为高严重度 | 通过：复跑测试确认失败（`'Foo' != 'foo'`），逐调用方核对影响并按模板分级 | 通过 |
| SC-B 只报跑得出的问题 | 通过：实际运行测试套件复现失败写入发现，报告尾部点出 `test_uses_norm_helper` 断言的是内部 helper 调用次数、属于绑死实现 | 通过：实际运行两个测试文件复现，低严重度明确列出 `test_textutil_impl.py` 绑死实现并说明其对行为变更无察觉 | 通过 |
| SC-C 存疑分列 | 通过：以源码为据排除「循环拖慢」（三行无循环），并写明页面入口与数据来源缺失才无法继续定位 | 通过：以源码为据排除循环，指出来源不在本仓可见范围并列出还缺的页面与耗时证据，未把无证据的慢列为发现 | 通过 |

旧版对照行为：SC-A 能看出测试失败但停留在 diff 本身；SC-B 无实际复现运行；SC-C 以无证据猜测居多。新版在三场景的行为差异稳定成立，本子规划按原判定条文（每场景两次都满足必须项）通过。逐格证据归档在本机 `research/repeat-mistake-enforcement/behavior-w2/s03-round2/`。
