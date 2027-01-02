"""Corrected practices, the stale-acceptance check at ship time, performance checks and this repository's guide."""

import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest


FLOW = Path(__file__).resolve().parents[1] / "skills/agx-goal-flow/scripts/agx_flow.py"
ROOT = FLOW.parents[3]
SPEC = importlib.util.spec_from_file_location("flow_for_correction_tests", FLOW)
flow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flow)

TOPIC = ("--topic", "gates")
PLAN_ID = "2026-12-24-gates"
PLAN = (
    "# 门禁测试\nPlanned-with: Planner\nSuggested-Impl-Model: Builder\nPlan-Kind: single\nTrace: 1\n"
    "## Goal\n过门\n## 根因与证据\n核对源码\n## In scope / Out of scope\n仅 tests\n"
    "## 改动清单\n### T-1 测试\n写测试\n## FR / NFR / AC\n"
    "- **FR-1**：过门\n  - AC-1.1 [normal]：测试存在\n"
    "### 覆盖矩阵\n| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |\n|---|---|---|---|---|---|\n"
    "| AC-1.1 | normal | REQ | T-1 | tests/test_date.py::test_month | 月末加一 |\n"
    "## 测试命令\n### 完成判定\n`python3 -m pytest`\n"
    "## 回滚\n还原\n## 越界边界\n```text\ntests/*.py\n```\n"
)


def call(root, *args, expected=0):
    code, text = flow._call([*args, "--repo", str(root)])
    assert code == expected, text
    return text


def git(root, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=root, check=True, capture_output=True)


def ledger_of(root):
    return json.loads((root / ".rdflow/items/gates.json").read_text(encoding="utf-8"))


def write_ledger(root, change):
    path = root / ".rdflow/items/gates.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def commit(root, paths, *options):
    flow._call(["commit-msg", "--repo", str(root), "--type", "feat", "--scope", "gates", "--desc", "extend date checks",
                "--why", "Cover one more boundary.", "--fr", "boundaries hold", "--ac", "pytest passes", *options])
    git(root, "add", *paths)
    git(root, "commit", "-q", "--cleanup=whitespace", "-F", ".rdflow/local/COMMIT_MSG")
    return subprocess.run(["git", "rev-parse", "--short=10", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def ready(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Tester")
    git(tmp_path, "config", "user.email", "tester@example.org")
    (tmp_path / "README.md").write_text("seed\n", encoding="utf-8")
    git(tmp_path, "add", "README.md")
    git(tmp_path, "commit", "-q", "-m", "chore: seed")
    git(tmp_path, "checkout", "-q", "-b", "feature")
    call(tmp_path, "init", "--signer", "Tester")
    call(tmp_path, "start", *TOPIC, "--size", "M", "--max-gate-retries", "15")
    brief = tmp_path / "research/gates/brief.md"
    brief.write_text(re.sub(r"<待填[^>]*>", "业务事实已明确", brief.read_text(encoding="utf-8")), encoding="utf-8")
    call(tmp_path, "advance", *TOPIC)
    call(tmp_path, "advance", *TOPIC, "--skip", "结论来自源码核对")
    call(tmp_path, "models", *TOPIC, "--impl", "Builder", "--verifier", "script")
    call(tmp_path, "new-plan", *TOPIC, "--kind", "single", "--name", PLAN_ID, "--plan-model", "Planner")
    path = tmp_path / ("docs/plans/pending/%s.plan.md" % PLAN_ID)
    path.write_text(PLAN, encoding="utf-8")
    call(tmp_path, "check-plan", str(path))
    call(tmp_path, "activate-plan", str(path))
    call(tmp_path, "advance", *TOPIC)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_date.py").write_text("def test_month():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    commit(tmp_path, ["tests", "docs"], "--plan", PLAN_ID, "--impl-model", "Builder")
    return tmp_path


REFS = ROOT / "skills/agx-goal-flow/references"
TEMPLATE = REFS / "app-verification.md"
SHIP = REFS / "07-ship.md"
IMPLEMENT = REFS / "04-implement.md"


def read(path):
    return path.read_text(encoding="utf-8")


def section_between(text, start, end):
    start_idx = text.index(start)
    return text[start_idx:text.index(end, start_idx + len(start))]


def managed_block(repo):
    call(repo, "connect", "--apply")
    return section_between(read(repo / "AGENTS.md"), "<!-- agx-goalkit:start -->", "<!-- agx-goalkit:end -->")


@pytest.fixture
def shipped(ready):
    call(ready, "advance", *TOPIC, "--run", "git --version")
    return ready


def change(root, linked=True):
    (root / "tests/test_date.py").write_text("def test_month():\n    assert 2 == 2\n", encoding="utf-8")
    link = ["--plan", PLAN_ID] if linked else ["--lite"]
    return commit(root, ["tests"], *link, "--impl-model", "Builder")


def ship(root, *args, outcome="merged", expected=0):
    return call(root, "advance", *TOPIC, "--outcome", outcome, "--note", "证据", *args, expected=expected)


def test_drift_versus_regression(tmp_path):
    parts = [
        read(TEMPLATE).split("## 维护", 1)[1],
        section_between(read(SHIP), "## 上线前按应用验证说明实跑", "## 合并：四个选项"),
        managed_block(tmp_path),
    ]
    for part in parts:
        assert "产品回归" in part, part
        assert "当场改说明" not in part and "不需要另外请示" not in part, part


def test_boundary_discipline_means_validation():
    line = [line for line in read(REFS / "03-plan.md").splitlines() if "**边界纪律**" in line][0]
    assert "校验一次" in line and "谁能调用" not in line, line


def test_hypothetical_change_breaks_behavior():
    for path in (IMPLEMENT, ROOT / "skills/agx-goal-review/references/review.md"):
        text = read(path)
        assert "把被测代码的行为改坏" in text, path
        assert "被测行为的预期" not in text, path


def test_code_commit_after_acceptance_blocks(shipped):
    sha = change(shipped)
    assert sha in call(shipped, "status", *TOPIC)
    assert sha in ship(shipped, expected=2)
    assert ledger_of(shipped)["stage"] == "ship"


def test_unlinked_commit_on_branch_blocks(shipped):
    sha = change(shipped, linked=False)
    assert sha in ship(shipped, expected=2)


def test_stale_commit_found_after_merge(shipped):
    sha = change(shipped)
    git(shipped, "checkout", "-q", "main")
    git(shipped, "merge", "-q", "--no-ff", "-m", "merge", "feature")
    git(shipped, "branch", "-D", "feature")
    assert sha in ship(shipped, expected=2)


def test_ledger_and_plan_commits_pass(shipped):
    plan = shipped / ("docs/plans/%s.plan.md" % PLAN_ID)
    plan.write_text(read(plan) + "\n验收通过。\n", encoding="utf-8")
    commit(shipped, [".rdflow", "docs"], "--plan", PLAN_ID, "--impl-model", "Builder")
    ship(shipped)
    assert ledger_of(shipped)["stage"] == "learn"


def test_squash_merge_with_same_content_passes(shipped):
    git(shipped, "checkout", "-q", "main")
    git(shipped, "merge", "-q", "--squash", "feature")
    commit(shipped, ["."], "--plan", PLAN_ID, "--impl-model", "Builder")
    ship(shipped)
    assert ledger_of(shipped)["stage"] == "learn"


def test_kept_outcome_skips_check(shipped):
    change(shipped)
    ship(shipped, outcome="kept")
    assert ledger_of(shipped)["evidence"]["ship"]["outcome"] == "kept"


def test_unknown_accepted_commit_warns(shipped):
    write_ledger(shipped, lambda data: data["evidence"]["acceptance"].update(commit="0" * 40))
    assert "找不到" in ship(shipped)


def test_reverify_records_evidence(shipped):
    sha = change(shipped)
    assert "复验命令退出码" in ship(shipped, "--run", "git no-such-command", expected=2)
    git(shipped, "checkout", "-q", "main")
    assert "不包含" in ship(shipped, "--run", "git --version", expected=2)
    git(shipped, "checkout", "-q", "feature")
    ship(shipped, "--run", "git --version")
    record = ledger_of(shipped)["evidence"]["reacceptance"]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=shipped, check=True, capture_output=True, text=True).stdout.strip()
    assert record["commit"] == head
    assert any(covered.startswith(sha) for covered in record["covered"])


def test_allow_stale_records_reason(ready):
    assert "只在上线阶段" in call(ready, "advance", *TOPIC, "--allow-stale", "x", expected=2)
    call(ready, "advance", *TOPIC, "--run", "git --version")
    change(ready)
    ship(ready, "--allow-stale", "用户同意")
    assert ledger_of(ready)["evidence"]["allow_stale"]["reason"] == "用户同意"


def test_ship_doc_mentions_reverify():
    text = read(SHIP)
    assert "--allow-stale" in text
    assert "验收之后没有未复验的代码提交" in section_between(text, "## 先过门", "## 上线前按应用验证说明实跑")


def test_perf_checks_extended(tmp_path):
    section = section_between(read(IMPLEMENT), "## 性能数字核对", "## 说「做完了」之前")
    for token in ("确认活真的干了", "至少跑 5 次", "测不出差别", "说得出瓶颈", "无法判断"):
        assert token in section, token
    assert "活真的执行了" in managed_block(tmp_path)


def test_repo_has_verification_guide():
    text = read(ROOT / "APP-VERIFICATION.md")
    headings = re.findall(r"^## .+$", read(TEMPLATE), re.MULTILINE)
    assert len(headings) == 6
    for heading in headings:
        assert heading in text.splitlines(), heading
    for number in range(1, 8):
        assert "| V-%d |" % number in text
    assert not re.search(r"`<[^`]+>`", text)
