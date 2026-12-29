"""Gate hardening: ledger integrity, build-base scope, secrets, JUnit instances, timeouts and release metadata."""

import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest


FLOW = Path(__file__).resolve().parents[1] / "skills/agx-goal-flow/scripts/agx_flow.py"
ROOT = FLOW.parents[3]
SPEC = importlib.util.spec_from_file_location("flow_for_hardening_tests", FLOW)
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


def broken_ledgers(data):
    hand_edited = json.loads(json.dumps(data))
    hand_edited["stage"] = "ship"
    dropped = json.loads(json.dumps(data))
    dropped["history"] = [dropped["history"][0], dropped["history"][-1]]
    after_abandon = json.loads(json.dumps(data))
    after_abandon["history"] = [
        {"from": "", "to": "clarify", "at": "t"}, {"from": "clarify", "to": "abandoned", "at": "t"}, {"from": "abandoned", "to": "blocked", "at": "t"},
    ]
    after_abandon.update({"stage": "clarify", "blocked": {"reason": "伪造", "at": "t"}})
    return [hand_edited, dropped, after_abandon]


def test_hand_edited_ledger_is_refused(ready):
    good = (ready / ".rdflow/items/gates.json").read_text(encoding="utf-8")
    attempts = len(flow.read_runs(ready, "gates"))
    for broken in broken_ledgers(ledger_of(ready)):
        (ready / ".rdflow/items/gates.json").write_text(json.dumps(broken), encoding="utf-8")
        out = call(ready, "advance", *TOPIC, expected=2)
        assert "履历" in out
        assert ledger_of(ready) == broken
        assert len(flow.read_runs(ready, "gates")) == attempts
        call(ready, "advance", *TOPIC, "--abandon", "清理坏掉的台账")
        assert ledger_of(ready)["stage"] == "abandoned"
    (ready / ".rdflow/items/gates.json").write_text(good, encoding="utf-8")
    call(ready, "advance", *TOPIC, "--run", "git --version")


def test_blocked_round_trip_stays_consistent(ready):
    call(ready, "advance", *TOPIC, "--blocked", "等用户确认", expected=0)
    assert flow.ledger_problems(flow.load_item(ready, "gates")) == []
    call(ready, "resume", "--done", *TOPIC)
    assert flow.ledger_problems(flow.load_item(ready, "gates")) == []
    call(ready, "advance", *TOPIC, "--run", "git --version")
    assert ledger_of(ready)["stage"] == "ship"


def test_unlinked_commit_outside_scope_blocks(ready):
    (ready / "config").mkdir()
    (ready / "config/outside.ini").write_text("[demo]\n", encoding="utf-8")
    sha = commit(ready, ["config"], "--lite", "--impl-model", "Builder")
    out = call(ready, "advance", *TOPIC, "--run", "git --version", expected=2)
    assert sha in out and "越界边界以外" in out and "config/outside.ini" in out
    call(ready, "advance", *TOPIC, "--run", "git --version", "--allow-out-of-scope", "用户看过并同意")
    assert ledger_of(ready)["evidence"]["allow_out_of_scope"] == "用户看过并同意"


def test_untracked_file_inside_scope_blocks(ready):
    (ready / "notes.txt").write_text("scratch\n", encoding="utf-8")
    (ready / "tests/test_extra.py").write_text("def test_extra():\n    assert True\n", encoding="utf-8")
    out = call(ready, "advance", *TOPIC, "--run", "git --version", expected=2)
    assert "未提交的新文件" in out and "tests/test_extra.py" in out and "notes.txt" not in out
    commit(ready, ["tests/test_extra.py"], "--plan", PLAN_ID, "--impl-model", "Builder")
    call(ready, "advance", *TOPIC, "--run", "git --version")
    assert ledger_of(ready)["stage"] == "ship"


def test_merged_trunk_commits_are_not_checked(ready):
    git(ready, "checkout", "-q", "main")
    (ready / "trunk.txt").write_text("from main\n", encoding="utf-8")
    git(ready, "add", "trunk.txt")
    git(ready, "commit", "-q", "-m", "chore: change on main")
    git(ready, "checkout", "-q", "feature")
    git(ready, "merge", "-q", "--no-edit", "main")
    call(ready, "advance", *TOPIC, "--run", "git --version")
    assert ledger_of(ready)["stage"] == "ship"


def test_rebase_onto_trunk_checks_only_own_commits(ready):
    (ready / "early.txt").write_text("before the build stage\n", encoding="utf-8")
    git(ready, "add", "early.txt")
    git(ready, "commit", "-q", "-m", "early note")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ready, check=True, capture_output=True, text=True).stdout.strip()
    write_ledger(ready, lambda data: data.update(base=head))
    git(ready, "checkout", "-q", "main")
    (ready / "trunk.txt").write_text("from main\n", encoding="utf-8")
    git(ready, "add", "trunk.txt")
    git(ready, "commit", "-q", "-m", "squashed change on main")
    git(ready, "checkout", "-q", "feature")
    git(ready, "rebase", "-q", "main")
    (ready / "config").mkdir()
    (ready / "config/outside.ini").write_text("[demo]\n", encoding="utf-8")
    sha = commit(ready, ["config"], "--lite", "--impl-model", "Builder")
    out = call(ready, "advance", *TOPIC, "--run", "git --version", expected=2)
    assert sha in out and "config/outside.ini" in out
    assert "trunk.txt" not in out and "early.txt" not in out and "提交说明格式不对" not in out
    git(ready, "reset", "-q", "--hard", "HEAD~1")
    call(ready, "advance", *TOPIC, "--run", "git --version")
    assert ledger_of(ready)["stage"] == "ship"


def test_work_on_trunk_itself_is_still_checked(ready):
    git(ready, "branch", "-q", "-M", "feature", "main")
    write_ledger(ready, lambda data: data.update(branch="main"))
    (ready / "config").mkdir()
    (ready / "config/outside.ini").write_text("[demo]\n", encoding="utf-8")
    sha = commit(ready, ["config"], "--lite", "--impl-model", "Builder")
    out = call(ready, "advance", *TOPIC, "--run", "git --version", expected=2)
    assert sha in out and "config/outside.ini" in out


def test_unlinked_commit_with_bad_message_blocks(ready):
    (ready / "tests/test_wip.py").write_text("def test_wip():\n    assert True\n", encoding="utf-8")
    git(ready, "add", "tests/test_wip.py")
    git(ready, "commit", "-q", "-m", "wip")
    sha = subprocess.run(["git", "rev-parse", "--short=10", "HEAD"], cwd=ready, check=True, capture_output=True, text=True).stdout.strip()
    out = call(ready, "advance", *TOPIC, "--run", "git --version", expected=2)
    assert "提交说明格式不对" in out and sha in out


def test_item_without_base_keeps_legacy_check(ready):
    write_ledger(ready, lambda data: data.pop("base"))
    (ready / "config").mkdir()
    (ready / "config/outside.ini").write_text("[demo]\n", encoding="utf-8")
    commit(ready, ["config"], "--lite", "--impl-model", "Builder")
    out = call(ready, "advance", *TOPIC, "--run", "git --version")
    assert "没有记下基线提交" in out and ledger_of(ready)["stage"] == "ship"


SECRET_SAMPLES = {
    "GitHub 细粒度令牌": "github_" + "pat_" + "A" * 22 + "_" + "b" * 59,
    "GitLab 令牌": "glpat-" + "c" * 20,
    "Slack Webhook": "https://hooks.slack.com/services/" + "T0A1B2C3D/B0A1B2C3D/" + "AbCdEfGhIjKlMnOp",
    "Stripe 密钥": "sk_live_" + "d" * 24,
    "Google API 密钥": "AIza" + "e" * 35,
    "JWT": "eyJ" + "hbGciOiJIUzI1NiJ9." + "eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0." + "c2lnbmF0dXJlLXZhbHVlLWhlcmU",
    "字面量的口令或令牌": "password = '" + "hunter2" * 2 + "'",
}
SAFE_LINES = [
    "password: at least eight characters",
    'api_key = os.environ["GATES_API_KEY"]',
    'token = response.json()["token"]',
    "secret: 顶部对齐",
    "password: required",
    "Authorization: required for all calls",
    "- token: refreshed automatically",
    "token = access_token",
    "token=your-token-here",
]
LITERAL_LINES = [
    "password: " + "hunter2" * 2,
    "API_KEY=" + "a1b2c3d4" * 2,
    '"secret": "' + "correcthorse" + '"',
    "pwd = '" + "correcthorse" + "'",
]


def test_secret_scan_covers_common_prefixes():
    for kind, sample in SECRET_SAMPLES.items():
        found = flow.scan_secrets("line one\nvalue = %s\n" % sample)
        assert found == ["第 2 行：%s" % kind], (kind, found)
        assert sample not in " ".join(found)


def test_secret_scan_ignores_prose_and_indirection():
    for line in SAFE_LINES:
        assert flow.scan_secrets(line) == [], line


def test_secret_scan_still_reports_literals():
    for line in LITERAL_LINES:
        assert flow.scan_secrets(line) == ["第 1 行：字面量的口令或令牌"], line


def test_literal_assignment_rejected_in_plan_and_commit(tmp_path):
    literal = "hunter2" * 2
    message = (
        "feat(demo): rotate the gate credential\n\n## What & Why\nRotate it.\n\n## Requirements\n- FR-1: rotate\n"
        "- AC-1: pytest passes\n\nImpl-Model: Model I\nMade-with: Tester\n"
    ).replace("Rotate it.", "password = '%s'" % literal)
    errors, _ = flow.check_message(message, dict(flow.DEFAULT_CONFIG, signer="Tester"))
    assert any(line.startswith("疑似密钥") for line in errors)
    assert literal not in " ".join(errors)
    plan = tmp_path / "docs/plans/pending/2026-12-24-leak.plan.md"
    plan.parent.mkdir(parents=True)
    plan.write_text(PLAN.replace("过门\n", "过门\n\npassword = '%s'\n" % literal, 1), encoding="utf-8")
    code, out = flow._call(["check-plan", str(plan), "--repo", str(tmp_path)])
    assert code == 2 and "疑似密钥" in out
    assert literal not in out


JUNIT_ROW = {
    "plan": "p", "ac": "AC-1.1", "scenario": "s", "source": "REQ", "task": "T-1",
    "location": "tests/test_leap.py::test_leap", "assertion": "x", "result": "planned",
}
JUNIT_CASE = "<testcase name='%s' classname='tests.test_leap'>%s</testcase>"


def spec_module():
    spec = importlib.util.spec_from_file_location("agx_spec_for_hardening", FLOW.parent / "agx_spec.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_junit(tmp_path, cases):
    (tmp_path / "report.xml").write_text("<testsuite>%s</testsuite>" % cases, encoding="utf-8")
    return "report.xml"


def test_junit_row_matches_parametrized_instances(tmp_path):
    module = spec_module()
    passing = JUNIT_CASE % ("test_leap[2000]", "") + JUNIT_CASE % ("test_leap[2001]", "")
    rows = [dict(JUNIT_ROW)]
    assert module.check_junit(tmp_path, write_junit(tmp_path, passing), None, rows) == []
    assert rows[0]["result"] == "passed"
    rows = [dict(JUNIT_ROW)]
    assert module.check_junit(tmp_path, write_junit(tmp_path, passing + JUNIT_CASE % ("test_leap", "")), None, rows) == []
    rows = [dict(JUNIT_ROW)]
    assert "重名" in module.check_junit(tmp_path, write_junit(tmp_path, JUNIT_CASE % ("test_leap", "") * 2), None, rows)[0]
    rows = [dict(JUNIT_ROW)]
    other_file = passing.replace("tests.test_leap", "tests.test_other")
    assert module.check_junit(tmp_path, write_junit(tmp_path, other_file), None, rows)
    assert rows[0]["result"] != "passed"


def test_junit_parametrized_instance_failure_blocks(tmp_path):
    module = spec_module()
    for child in ("<failure/>", "<error/>", "<skipped/>"):
        rows = [dict(JUNIT_ROW)]
        cases = JUNIT_CASE % ("test_leap[2000]", "") + JUNIT_CASE % ("test_leap[2001]", child)
        errors = module.check_junit(tmp_path, write_junit(tmp_path, cases), None, rows)
        assert errors and "失败或跳过" in errors[0] and rows[0]["result"] != "passed", child


def test_gate_timeout_kills_process_tree_and_keeps_output(tmp_path):
    beat = tmp_path / "beat"
    child = "import time\nf = open(r'%s', 'a')\nfor _ in range(300):\n    f.write('x')\n    f.flush()\n    time.sleep(0.2)\n" % beat
    (tmp_path / "slow.py").write_text(
        "import subprocess, sys, time\nprint('started', flush=True)\n"
        "subprocess.Popen([sys.executable, '-c', %r])\ntime.sleep(60)\n" % child, encoding="utf-8"
    )
    result = flow._run_gate_command(tmp_path, '"%s" slow.py' % sys.executable, 2)
    assert result["exit_code"] == 124
    assert "started" in result["tail"] and any("已终止" in line for line in result["tail"])
    time.sleep(1.5)
    size = beat.stat().st_size
    time.sleep(1)
    assert beat.stat().st_size == size


def test_gate_command_records_exit_code_and_output(tmp_path):
    code = "import sys; print(3, flush=True); print(2, file=sys.stderr); sys.exit(3)"
    result = flow._run_gate_command(tmp_path, '"%s" -c "%s"' % (sys.executable, code), 30)
    assert result["exit_code"] == 3
    assert [line for line in result["tail"] if line.strip()] == ["3", "2"]


def test_scripts_stay_compatible_with_python_38():
    tracked = subprocess.run(["git", "ls-files", "*.py"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.split()
    assert "skills/agx-goal-knowledge/scripts/scan_changes.py" in tracked
    for name in tracked:
        source = (ROOT / name).read_text(encoding="utf-8")
        ast.parse(source, filename=name, feature_version=(3, 8))
        assert not re.search(r"\.(removeprefix|removesuffix)\(", source), name


def test_ci_workflow_runs_three_suites_on_three_systems():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for needle in (
        "pull_request", "push", "branches: [main]", "ubuntu-24.04", "windows-latest", "macos-latest", '"3.8"', '"3.13"',
        "python -m pytest tests -q", "agx_flow.py self-test", "evals/run_evals.py",
    ):
        assert needle in text, needle
    exclude = text.split("exclude:", 1)
    assert len(exclude) == 2, "CI matrix must exclude macos-latest / Python 3.8"
    assert "os: macos-latest" in exclude[1]
    assert 'python: "3.8"' in exclude[1]


def test_evals_script_forces_utf8_output():
    main_body = (ROOT / "evals/run_evals.py").read_text(encoding="utf-8").split("def main()", 1)[1]
    first_lines = main_body.split("parser = argparse", 1)[0]
    assert "sys.stdout" in first_lines and "sys.stderr" in first_lines
    assert 'reconfigure(encoding="utf-8"' in first_lines


def test_release_metadata_2_4_0():
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        assert skill.read_text(encoding="utf-8").count('version: "2.7.3"') == 2, skill
    for manifest in (".cursor-plugin/plugin.json", ".claude-plugin/plugin.json"):
        assert json.loads((ROOT / manifest).read_text(encoding="utf-8"))["version"] == "2.7.3", manifest
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog.index("## 2.4.0") < changelog.index("## 2.3.0")
    results = (ROOT / "evals/RESULTS.md").read_text(encoding="utf-8")
    assert results.index("## 2.4.0") < results.index("## 2.0.0") and "没有用真实工具跑" in results


def test_docs_match_current_behaviour():
    assert "共 8 个场景" not in (ROOT / "README.md").read_text(encoding="utf-8")
    references = ROOT / "skills/agx-goal-flow/references"
    for path in (references / "quickstart-en.md", references / "01-clarify.md", ROOT / "skills/agx-goal-resume/SKILL.md"):
        text = path.read_text(encoding="utf-8")
        assert "--size B|M|L" in text and "--size S|M|L" not in text and "--size M|L" not in text, path
    assert 'size") == "S"' not in FLOW.read_text(encoding="utf-8")


def test_ship_and_learn_gates_require_evidence(ready):
    call(ready, "advance", *TOPIC, "--run", "git --version")
    del_evidence = lambda data, key: data["evidence"].pop(key)  # noqa: E731
    write_ledger(ready, lambda data: del_evidence(data, "acceptance"))
    out = call(ready, "advance", *TOPIC, "--outcome", "kept", "--note", "先保留", expected=2)
    assert "验收记录" in out
    call(ready, "advance", *TOPIC, "--outcome", "kept", "--note", "先保留", "--allow-missing-evidence", "2.0.0 之前的台账")
    data = ledger_of(ready)
    assert data["stage"] == "learn" and data["evidence"]["allow_missing_evidence"] == "2.0.0 之前的台账"
    write_ledger(ready, lambda data: del_evidence(data, "ship"))
    out = call(ready, "advance", *TOPIC, "--note", "更新了总结", expected=2)
    assert "上线记录" in out
    call(ready, "advance", *TOPIC, "--note", "更新了总结", "--allow-missing-evidence", "2.0.0 之前的台账")
    assert ledger_of(ready)["stage"] == "done"
