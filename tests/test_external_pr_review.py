"""External merge request review: a read-only path that never touches the reviewer's own gates."""

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
FLOW = SKILLS / "agx-goal-flow/scripts/agx_flow.py"
SKILL = SKILLS / "agx-goal-review/SKILL.md"
DETAIL = SKILLS / "agx-goal-review/references/review.md"
HEADING = "\n## 外部合并请求（只读）\n"
ROUTE = (
    "只读：自己的工作项先核项目检查和覆盖证据，再评审差异；"
    "别人的 PR 走技能里的「外部合并请求」一节，不核覆盖证据；不自动推进台账。"
)
BLOCKED_REVIEW_ROUTE = (
    "只读：自己的工作项受阻或冻结时，审别人的 PR 仍走「外部合并请求」一节，"
    "不用转去 resume，也不要解除受阻；自己的工作项先核项目检查和覆盖证据，再评审差异；"
    "别人的 PR 不核覆盖证据；不自动推进台账。"
)


def read(path):
    return path.read_text(encoding="utf-8")


def section(path):
    text = read(path)
    assert text.count(HEADING) == 1, path
    return text.split(HEADING, 1)[1].split("\n## ", 1)[0]


def run(repo, *args):
    result = subprocess.run(
        [sys.executable, str(FLOW), *args], cwd=str(repo), capture_output=True, text=True, encoding="utf-8"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def context(repo, *args):
    return json.loads(run(repo, "context", "--json", *args))


def in_order(text, *needles):
    positions = [text.index(needle) for needle in needles]
    assert positions == sorted(positions), needles


def test_description_triggers_on_external_pr():
    line = next(row for row in read(SKILL).splitlines() if row.startswith("description: "))
    value = line[len("description: "):]
    assert value.startswith("Use when")
    for needle in ("pull request", "merge request", "看下这个 PR", "审一下这个合并请求", "PR/MR 链接"):
        assert needle in value, needle
    for needle in ("审一下", "提交前审一下", "帮我 review", "这份 plan 做完了，看看对不对"):
        assert "「%s」" % needle in value, needle
    assert ": " not in value and " #" not in value


@pytest.mark.parametrize("intent", ["read", "diagnose"])
def test_plain_explanation_stays_read_only(tmp_path, intent):
    data = context(tmp_path, "--intent", intent)
    assert data["skill"] is None and data["lane"] is None
    assert not list(tmp_path.iterdir())
    text = section(SKILL)
    assert "看下这段代码是什么意思" in text and "context --intent %s" % intent in text


def test_lane_table_lists_external_pr():
    rows = [row for row in read(SKILLS / "agx-goal-flow/SKILL.md").splitlines() if row.startswith("| 别人的 PR")]
    assert len(rows) == 1
    assert "agx-goal-review" in rows[0] and "不建工作项" in rows[0]


def test_review_route_covers_both_paths(tmp_path):
    data = context(tmp_path, "--intent", "review")
    assert (data["skill"], data["lane"], data["next"]) == ("agx-goal-review", None, ROUTE)
    assert not list(tmp_path.iterdir())
    run(tmp_path, "start", "--topic", "own-work", "--size", "M")
    assert context(tmp_path, "--intent", "review")["next"] == ROUTE


def test_blocked_own_item_does_not_divert_external_review(tmp_path):
    run(tmp_path, "start", "--topic", "demo", "--size", "M")
    run(tmp_path, "advance", "--topic", "demo", "--blocked", "wait")
    data = context(tmp_path, "--intent", "review")
    assert (data["skill"], data["lane"], data["next"]) == ("agx-goal-review", None, BLOCKED_REVIEW_ROUTE)
    assert "受阻" in run(tmp_path, "status", "--topic", "demo")
    assert context(tmp_path, "--intent", "fix", "--small")["skill"] == "agx-goal-resume"


def test_fetch_wording_matches_git_behavior():
    text = section(DETAIL)
    assert "只更新 `FETCH_HEAD`" not in text
    assert "远程跟踪分支" in text
    assert "当前检出的分支" in text or "当前分支" in text


def test_connected_rules_send_pr_links_to_review(tmp_path):
    run(tmp_path, "connect", "--apply")
    rules = read(tmp_path / "AGENTS.md")
    assert "给出 PR/MR 链接或说「看下这个 PR」时用 `--intent review`" in rules
    assert "Read-only questions never authorize edits." in rules


def test_external_path_forbids_gates_and_outward_actions():
    for path in (SKILL, DETAIL):
        text = section(path)
        for needle in ("不建工作项", "`coverage --topic`", "`advance`", "不 commit", "不 push", "不合并", "不 approve"):
            assert needle in text, (path.name, needle)
        assert "用户明确要求留评论时" in text, path.name
        assert "advance --topic" not in text and "gh pr merge" not in text and "gh pr review" not in text
    assert "agx-goal-resume" in section(SKILL)


def test_engine_scripts_never_import_network_modules():
    banned = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "requests", "httpx", "aiohttp"}
    for path in sorted(SKILLS.glob("*/scripts/*.py")):
        for node in ast.walk(ast.parse(read(path))):
            names = [item.name for item in node.names] if isinstance(node, ast.Import) else []
            names += [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not {name.split(".")[0] for name in names} & banned, path


def test_spec_priority_is_explicit():
    for path in (SKILL, DETAIL):
        in_order(section(path), "用户当场的要求 >", "PR 正文 >", "提交说明 >", "仓库现有行为")


def test_missing_plan_id_is_not_a_reason_to_refuse():
    for path in (SKILL, DETAIL):
        assert "没有 Plan-Id 不编造，也不因此拒绝审查" in section(path), path.name


def test_collects_pull_request_facts():
    text = section(DETAIL)
    for needle in (
        "gh pr view", "baseRefName", "headRefOid", "mergeable", "mergeStateStatus", "statusCheckRollup",
        "comments", "reviews", "author_association", "actions/runs?head_sha=", "action_required",
        "/-/merge_requests/", "引擎不联网",
    ):
        assert needle in text, needle


def test_scope_is_commit_to_commit():
    text = section(DETAIL)
    assert "git diff <基准提交>...<PR 提交>" in text
    assert "git rev-list --left-right --count <基准提交>...<PR 提交>" in text
    assert "不含本地未提交的改动" in text
    assert "git checkout <PR" not in text and "gh pr checkout" not in text


def test_unrun_tests_are_never_reported_as_passed():
    text = section(DETAIL)
    in_order(text, "先读再运行", "git worktree add --detach", "git worktree remove --force")
    assert "没有复跑" in text and "都不等于复跑过" in text
    assert "没有运行的检查不说通过" in section(SKILL)


def test_report_lists_external_facts():
    text = section(DETAIL)
    in_order(
        text, "- 审查对象：外部 PR", "- 能否合并：", "- 是否落后基准分支：", "- CI 状态：",
        "- 作者是否首次贡献：", "- 声称的测试是否复跑：", "- 可追溯性：",
    )
    assert "报告只发在对话里" in text


def test_findings_separate_this_pr_from_adjacent_issues():
    in_order(section(DETAIL), "#### 高：这个 PR 必须修", "#### 相邻问题：另开，不要求这个 PR 修")
    assert "相邻问题" in section(SKILL)


def test_own_review_paths_are_unchanged():
    skill, detail = read(SKILL), read(DETAIL)
    in_order(
        skill,
        "先 `context --intent review --path <改动文件>`，再跑项目已登记的检查，然后 `coverage --topic <id> --check`。",
        "### 1. 圈定范围", "| 一份 plan 刚做完的代码 |", "| 还没提交的改动 |", "| 一个分支 |", "| 某个提交 |",
        "### 2. 对照规格", "### 3. 代码质量", "### 4. 写报告", "### 5. 修复循环", "### 6. 离开实施阶段",
        'advance --topic <名称> --run "<整套测试的命令>"', HEADING, "## 收到别人的审查意见时",
    )
    in_order(
        detail,
        "## 审什么", "## 谁来审", "## 第一步：对照规格", "先运行 `coverage --topic <工作项> --check`",
        "## 第二步：代码质量", "## 报告", "- 审查对象：<plan / 未提交改动 / 分支 / 提交>", "## 修复循环",
        "## 审完之后：离开「实施、提交、审查」", HEADING, "## 收到别人的审查意见时", "## 常见错误",
    )


def test_docs_mention_external_review():
    faq = read(SKILLS / "agx-goal-flow/references/faq.md")
    assert "**怎么审别人的 PR？**" in faq and "../../agx-goal-review/references/review.md" in faq
    assert "别人的 PR 走只读路径" in read(ROOT / "README.md")
    assert "Someone else's pull request takes a read-only path" in read(ROOT / "README.en.md")
    assert "11 scenarios with 144 checks" in read(ROOT / "README.en.md")


def test_release_metadata_2_6_0():
    for skill in sorted(SKILLS.glob("*/SKILL.md")):
        assert read(skill).count('version: "2.6.0"') == 2, skill
    for manifest in (".cursor-plugin/plugin.json", ".claude-plugin/plugin.json"):
        assert json.loads(read(ROOT / manifest))["version"] == "2.6.0", manifest
    in_order(read(ROOT / "CHANGELOG.md"), "## 2.6.0", "## 2.5.0")
