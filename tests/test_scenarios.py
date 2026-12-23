"""Spec-to-test and real execution evidence, including the legacy path."""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest


FLOW = Path(__file__).resolve().parents[1] / "skills/agx-goal-flow/scripts/agx_flow.py"
SPEC = importlib.util.spec_from_file_location("flow_for_gate_tests", FLOW)
flow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flow)

QUESTION = "| Q-1 | 时间 | 原文 2 | 边界是否连续？A 是 / B 否 | critical | confirmed | 是 | 产品 | ac |\n"
MONTH = "| AC-1.1 | month | Q-1 | T-1 | tests/test_date.py::test_month | 月末加一 |\n"
YEAR = "| AC-1.1 | year | Q-1 | T-1 | tests/test_date.py::test_year | 年末加一 |\n"
TOPIC = ("--topic", "dates")
PLAN_ID = "2026-12-23-dates"
TESTS = "def test_month():\n    assert 1 + 1 == 2\n\ndef test_year():\n    assert 6 + 1 == 7\n"


def call(root, *args, expected=0):
    code, text = flow._call([*args, "--repo", str(root)])
    assert code == expected, text
    return text


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def start(root):
    call(root, "init", "--signer", "Tester")
    call(root, "start", *TOPIC, "--size", "M", "--max-gate-retries", "15")
    brief = root / "research/dates/brief.md"
    text = re.sub(r"<待填[^>]*>", "业务事实已明确", brief.read_text(encoding="utf-8"))
    brief.write_text(text + "\n" + QUESTION, encoding="utf-8")
    return brief


def plan(root):
    call(root, "advance", *TOPIC)
    call(root, "advance", *TOPIC, "--skip", "内部行为")
    call(root, "models", *TOPIC, "--impl", "Builder", "--verifier", "script")
    call(root, "new-plan", *TOPIC, "--kind", "single", "--name", PLAN_ID, "--plan-model", "Planner")
    path = root / ("docs/plans/pending/%s.plan.md" % PLAN_ID)
    path.write_text(
        "# 日期\nPlanned-with: Planner\nSuggested-Impl-Model: Builder\nPlan-Kind: single\nTrace: 1\n"
        "## Goal\n连续\n## 根因与证据\n日期相减\n## In scope / Out of scope\n仅日期\n"
        "## 改动清单\n### T-1 日期\n按自然日\n## FR / NFR / AC\n"
        "- **FR-1**：跨月跨年仍连续\n  - AC-1.1 [month,year]：分界点也加一\n"
        "### 覆盖矩阵\n| AC | 场景 | 来源 | 任务 | 验证位置 | 断言 |\n|---|---|---|---|---|---|\n"
        + MONTH + YEAR + "## 测试命令\n### 完成判定\n`python3 -m pytest`\n"
        "## 回滚\n还原日期比较\n## 越界边界\n```text\ntests/*.py\n```\n",
        encoding="utf-8",
    )
    return path


def test_questions(tmp_path):
    brief = start(tmp_path)
    good = brief.read_text(encoding="utf-8")
    for invalid in (good.replace("confirmed", "pending"), good + QUESTION, good.replace("产品", "-")):
        brief.write_text(invalid, encoding="utf-8")
        assert "Q-1" in call(tmp_path, "advance", *TOPIC, expected=2)
    brief.write_text(good, encoding="utf-8")
    path = plan(tmp_path)
    assert len(json.loads(call(tmp_path, "coverage", *TOPIC, "--json"))["scenarios"]) == 2
    call(tmp_path, "activate-plan", str(path))
    brief.write_text(good + QUESTION.replace("Q-1", "Q-2"), encoding="utf-8")
    assert "Q-2" in call(tmp_path, "advance", *TOPIC, expected=2)
    brief.write_text(good.replace("confirmed", "pending"), encoding="utf-8")
    assert "Q-1" in call(tmp_path, "advance", *TOPIC, expected=2)
    brief.write_text(good + QUESTION.replace("Q-1", "Q-2").replace("| ac |", "| out |"), encoding="utf-8")
    call(tmp_path, "advance", *TOPIC)


def test_matrix(tmp_path):
    start(tmp_path)
    path = plan(tmp_path)
    good = path.read_text(encoding="utf-8")
    call(tmp_path, "check-plan", str(path))
    for bad in ("", YEAR + YEAR, YEAR.replace("T-1", "T-2"), YEAR.replace("year |", "extra |"),
                YEAR.replace("test_year", "test_month"), YEAR.replace("tests/", "../"),
                YEAR.replace("年末加一", ""), "```md\n" + YEAR + "```\n"):
        path.write_text(good.replace(YEAR, bad), encoding="utf-8")
        call(tmp_path, "check-plan", str(path), expected=2)
    path.write_text(good.replace("Q-1", "Q-2"), encoding="utf-8")
    assert "Q-2" in call(tmp_path, "coverage", *TOPIC, expected=2)
    path.write_text(good.replace("Trace: 1\n", ""), encoding="utf-8")
    assert "Trace" in call(tmp_path, "advance", *TOPIC, expected=2)
    path.write_text(good, encoding="utf-8")
    assert "test_date.py" in call(tmp_path, "coverage", *TOPIC, "--check", expected=2)
    (tmp_path / "tests").mkdir()
    test = tmp_path / "tests/test_date.py"
    test.write_text(TESTS.replace("test_year", "test_year_old"))
    assert "test_year" in call(tmp_path, "coverage", *TOPIC, "--check", expected=2)
    test.write_text(TESTS)
    assert "mapped" in call(tmp_path, "coverage", *TOPIC, "--check")


def test_legacy(tmp_path):
    start(tmp_path)
    path = plan(tmp_path)
    text = path.read_text(encoding="utf-8").replace("Trace: 1\n", "")
    text = text[:text.index("### 覆盖矩阵")] + text[text.index("## 测试命令"):]
    path.write_text(text.replace(" [month,year]", ""), encoding="utf-8")
    ledger = tmp_path / ".rdflow/items/dates.json"
    data = json.loads(ledger.read_text())
    data.pop("trace_version")
    ledger.write_text(json.dumps(data))
    (tmp_path / "research/dates/brief.md").unlink()
    call(tmp_path, "check-plan", str(path))
    call(tmp_path, "activate-plan", str(path))
    call(tmp_path, "advance", *TOPIC)
    report = json.loads(call(tmp_path, "coverage", *TOPIC, "--json"))
    assert report["legacy"] == [PLAN_ID] and not report["scenarios"]


def test_bug(tmp_path):
    call(tmp_path, "start", *TOPIC, "--size", "B")
    assert not (tmp_path / "research").exists()
    assert "bugfix" in call(tmp_path, "status", *TOPIC)
    call(tmp_path, "new-plan", *TOPIC, "--kind", "single", "--name", "other", "--plan-model", "P", expected=2)
    call(tmp_path, "new-plan", *TOPIC, "--kind", "bugfix", "--name", PLAN_ID, "--plan-model", "P")
    path = tmp_path / ("docs/plans/pending/%s.plan.md" % PLAN_ID)
    good = path.read_text(encoding="utf-8")
    assert "不变行为" in good and "REPRO" in good and "INV-1" in good
    good = good.replace("<待填：复现测试>", "tests/t.py::regression").replace("<待填：回归测试>", "tests/t.py::kept")
    good = re.sub(r"<待填[^>]*>", "具体的行为", good)
    path.write_text(good.replace("INV-1 |", "INV-2 |"), encoding="utf-8")
    assert "INV-1" in call(tmp_path, "check-plan", str(path), expected=2)
    path.write_text(good.replace("REPRO |", "INV-1 |"), encoding="utf-8")
    assert "REPRO" in call(tmp_path, "check-plan", str(path), expected=2)
    path.write_text(good, encoding="utf-8")
    call(tmp_path, "activate-plan", str(path))
    call(tmp_path, "models", *TOPIC, "--impl", "I", "--verifier", "script")
    call(tmp_path, "advance", *TOPIC)
    assert "build" in call(tmp_path, "context", *TOPIC, "--json")


@pytest.fixture
def ready(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.org")
    git(tmp_path, "config", "user.name", "Tester")
    git(tmp_path, "config", "commit.gpgsign", "false")
    start(tmp_path)
    path = plan(tmp_path)
    call(tmp_path, "activate-plan", str(path))
    call(tmp_path, "advance", *TOPIC)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_date.py").write_text(TESTS)
    call(tmp_path, "commit-msg", "--type", "test", "--desc", "exercise date boundaries",
         "--why", "Dates", "--fr", "Dates", "--ac", "Regression", "--plan", PLAN_ID, "--impl-model", "Builder")
    git(tmp_path, "add", "tests", "docs", "research")
    git(tmp_path, "commit", "-q", "--cleanup=whitespace", "-F", ".rdflow/local/COMMIT_MSG")
    return tmp_path


def test_evidence(ready):
    config = ready / ".rdflow/config.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "require_junit": True}))
    ok = "git --version"
    result = ".rdflow/local/result.xml"
    assert "--junit" in call(ready, "advance", *TOPIC, "--run", ok, expected=2)
    (ready / result).write_text("<testsuite/>")
    opts = ("advance", *TOPIC, "--junit", result, "--run")
    assert "更新" in call(ready, *opts, ok, expected=2)
    # Deliberately return zero even for missing/skipped/ambiguous cases.
    for child in ("", "<testcase name='test_year'><skipped/></testcase>",
                  "<testcase name='test_year'><failure/></testcase>", "<testcase name='test_year'/>" * 2):
        report = "<testsuite><testcase name='test_month'/>%s</testsuite>" % child
        (ready / "fake.py").write_text("from pathlib import Path\nPath(%r).write_text(%r)" % (result, report))
        assert "test_year" in call(ready, *opts, '"%s" fake.py' % sys.executable, expected=2)
    ledger = ready / ".rdflow/items/dates.json"
    assert "acceptance" not in json.loads(ledger.read_text())["evidence"]
    call(ready, *opts, '"%s" -m pytest tests -q --junitxml=%s' % (sys.executable, result))
    data = json.loads(ledger.read_text())
    assert data["stage"] == "ship"
    assert [row["result"] for row in data["evidence"]["coverage"]] == ["passed", "passed"]


def test_checks(ready):
    marker = ready / "ran"
    config = ready / ".rdflow/project.json"
    checks = [
        {"name": "dates", "scope": ["tests/**"], "command": "git no-such-command"},
        {"name": "mail", "scope": ["mail/**"], "command": "git no-such-command"},
    ]
    config.write_text(json.dumps({"v": 1, "entrypoints": [], "checks": checks}))
    opts = ("advance", *TOPIC, "--run", "git --version > ran")
    assert "--check dates" in call(ready, *opts, expected=2)
    assert not marker.exists()
    assert "dates" in call(ready, *opts, "--check", "dates", expected=2)
    assert not marker.exists()
    checks[0]["command"] = "git --version"
    config.write_text(json.dumps({"v": 1, "entrypoints": [], "checks": checks}))
    call(ready, *opts, "--check", "dates")
    assert marker.is_file()
    evidence = json.loads((ready / ".rdflow/items/dates.json").read_text())["evidence"]
    assert evidence["checks"]["dates"]["exit_code"] == 0
    assert {row["result"] for row in evidence["coverage"]} == {"mapped"}


def test_unrelated_dirty_override_cannot_replace_test_evidence(ready):
    (ready / "tests/test_date.py").write_text(TESTS.replace("test_year", "renamed"))
    output = call(ready, "advance", *TOPIC, "--run", "git --version", "--allow-dirty", "other work", expected=2)
    assert "test_year" in output


def _junit_row(location):
    return {
        "plan": "p", "ac": "AC-1.1", "scenario": "s", "source": "REQ", "task": "T-1",
        "location": location, "assertion": "x", "result": "planned",
    }


def test_junit_matches_declared_file(tmp_path):
    spec = importlib.util.spec_from_file_location("agx_spec_for_junit", FLOW.parent / "agx_spec.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_a.py").write_text("def test_same():\n    assert False\n")
    (tests / "test_b.py").write_text("def test_same():\n    assert True\n")
    xml = tmp_path / "r.xml"
    subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml=%s" % xml, "tests/test_b.py"],
        cwd=tmp_path, check=False,
    )
    rows = [_junit_row("tests/test_a.py::test_same")]
    errors = module.check_junit(tmp_path, "r.xml", None, rows)
    assert errors and rows[0]["result"] != "passed"
    (tests / "test_a.py").write_text("def test_same():\n    assert True\n")
    subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml=%s" % xml, "tests"],
        cwd=tmp_path, check=True,
    )
    rows = [_junit_row("tests/test_a.py::test_same")]
    assert module.check_junit(tmp_path, "r.xml", None, rows) == []
    assert rows[0]["result"] == "passed"
