"""Failure ledger: gate failures are redacted, retained and queryable without changing exit codes."""

import ast
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
SCRIPTS = FLOW.parent
SPEC = importlib.util.spec_from_file_location("flow_for_failure_ledger_tests", FLOW)
flow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flow)
EVENTS = flow.agx_events


def call(repo, *args, expected=0):
    code, out = flow._call([*args, "--repo", str(repo)])
    assert code == expected, out
    return out


def git(repo, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=str(repo), check=True, capture_output=True)


def make_repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Tester")
    git(tmp_path, "config", "user.email", "tester@example.org")
    (tmp_path / "README.md").write_text("seed\n", encoding="utf-8")
    git(tmp_path, "add", "README.md")
    git(tmp_path, "commit", "-q", "-m", "chore: seed")
    call(tmp_path, "init", "--signer", "Tester")
    return tmp_path


def read_events(repo):
    path = repo / ".rdflow/events.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def events_text(repo):
    path = repo / ".rdflow/events.jsonl"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def test_advance_failure_recorded_and_retained(tmp_path):
    repo = make_repo(tmp_path)
    call(repo, "start", "--topic", "demo", "--size", "M")
    out = call(repo, "advance", "--topic", "demo", expected=2)
    assert "还不能离开" in out
    events = read_events(repo)
    assert len(events) == 1
    event = events[0]
    assert event["v"] == 1 and event["source"] == "advance" and event["code"] == "gate_failed"
    assert event["topic"] == "demo" and event["stage"] == "clarify"
    assert event["summary"] and len(event["summary"]) <= 240
    assert len(event["fingerprint"]) == 16
    brief = repo / "research/demo/brief.md"
    brief.write_text(
        re.sub(r"<待填[^>]*>", "业务事实已明确", brief.read_text(encoding="utf-8")), encoding="utf-8"
    )
    call(repo, "advance", "--topic", "demo")
    retained = read_events(repo)
    assert len(retained) == 1 and retained[0]["fingerprint"] == event["fingerprint"]


def test_check_plan_failure_recorded(tmp_path):
    repo = make_repo(tmp_path)
    path = repo / "docs/plans/pending/2026-12-27-demo.plan.md"
    path.parent.mkdir(parents=True)
    path.write_text("# Demo\n\n<待填：内容>\n", encoding="utf-8")
    call(repo, "check-plan", str(path), expected=2)
    events = read_events(repo)
    assert len(events) == 1
    assert events[0]["source"] == "check-plan" and events[0]["code"] == "plan_lint_error"
    assert events[0]["plan"] == "2026-12-27-demo"


def test_check_commit_failure_recorded(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "draft.txt").write_text("wip\n", encoding="utf-8")
    call(repo, "check-commit", "--file", "draft.txt", expected=2)
    call(repo, "check-commit", "--hook", "--file", "draft.txt", expected=2)
    events = read_events(repo)
    assert len(events) == 2
    assert all(event["source"] == "check-commit" for event in events)
    assert all(event["code"] == "commit_format_error" for event in events)


def test_coverage_failure_recorded(tmp_path):
    repo = make_repo(tmp_path)
    call(repo, "start", "--topic", "demo", "--size", "M")
    call(repo, "coverage", "--topic", "demo", "--check", expected=2)
    events = read_events(repo)
    assert len(events) == 1
    assert events[0]["source"] == "coverage" and events[0]["code"] == "coverage_mismatch"
    assert events[0]["topic"] == "demo"


def test_uninitialized_repo_creates_no_state_dir(tmp_path):
    path = tmp_path / "bad.plan.md"
    path.write_text("# Bad\n\n<待填：内容>\n", encoding="utf-8")
    call(tmp_path, "check-plan", str(path), expected=2)
    assert not (tmp_path / ".rdflow").exists()


def test_env_flag_disables_auto_events(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    call(repo, "start", "--topic", "demo", "--size", "M")
    for value in ("off", "0", "false", " OFF ", "False"):
        monkeypatch.setenv("AGX_EVENTS", value)
        assert EVENTS.events_disabled() is True
    monkeypatch.setenv("AGX_EVENTS", "off")
    call(repo, "advance", "--topic", "demo", expected=2)
    assert not (repo / ".rdflow/events.jsonl").exists()
    monkeypatch.setenv("AGX_EVENTS", "")
    assert EVENTS.events_disabled() is False
    monkeypatch.setenv("AGX_EVENTS", "on")
    assert EVENTS.events_disabled() is False


def test_auto_event_redacts_secrets_and_banned_words(tmp_path):
    repo = make_repo(tmp_path)
    cfg = flow.load_config(repo)
    cfg["banned_words"] = ["ForbiddenWord"]
    secret = "password = 'hunter2hunter2'"
    EVENTS.append_auto(
        repo, cfg, "check-plan", "plan_lint_error",
        ["bad ForbiddenWord here", secret],
    )
    text = events_text(repo)
    assert "ForbiddenWord" not in text
    assert "hunter2" not in text
    assert "[REDACTED:banned]" in text
    assert "[REDACTED:secret]" in text
    assert EVENTS.sanitize_line(secret, []) == "[REDACTED:secret]"
    assert EVENTS.sanitize_line("mention ForbiddenWord", ["ForbiddenWord"]) == "[REDACTED:banned]"
    assert EVENTS.sanitize_line("ordinary failure", ["ForbiddenWord"]) == "ordinary failure"
    events = read_events(repo)
    assert events[0]["summary"] == "[REDACTED:banned]"


def test_manual_record_rejects_secret_with_code_3(tmp_path):
    repo = make_repo(tmp_path)
    secret = "sk-" + "z" * 32
    out = call(
        repo, "events", "record", "--code", "review_finding",
        "--summary", "leaked %s" % secret, "--topic", "demo", expected=3,
    )
    assert secret not in out
    assert not (repo / ".rdflow/events.jsonl").exists()
    config_path = repo / ".rdflow/config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["banned_words"] = ["BannedWord"]
    config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    out = call(
        repo, "events", "record", "--code", "gate_failed",
        "--summary", "contains BannedWord here", expected=3,
    )
    assert "BannedWord" not in out
    assert not (repo / ".rdflow/events.jsonl").exists()


def test_manual_record_and_filtered_list(tmp_path):
    repo = make_repo(tmp_path)
    call(
        repo, "events", "record", "--code", "review_finding",
        "--summary", "first finding", "--topic", "demo", "--stage", "build",
        "--plan", "2026-12-27-demo", "--detail", "detail one", "--file", "src/example.py",
    )
    call(
        repo, "events", "record", "--code", "gate_failed",
        "--summary", "second finding", "--topic", "other", "--stage", "build",
    )
    events = read_events(repo)
    assert [event["source"] for event in events] == ["manual", "manual"]
    assert events[0]["files"] == ["src/example.py"] and events[0]["details"] == ["detail one"]
    data = json.loads(call(repo, "events", "list", "--json"))
    assert data["v"] == 1 and data["total"] == 2
    assert [event["summary"] for event in data["events"]] == ["second finding", "first finding"]
    filtered = json.loads(call(repo, "events", "list", "--topic", "demo", "--code", "review_finding", "--json"))
    assert filtered["total"] == 1
    assert filtered["events"][0]["summary"] == "first finding"
    assert filtered["events"][0]["code"] == "review_finding"
    assert "first finding" in call(repo, "events", "list", "--topic", "demo")


def test_stats_clusters_by_normalized_fingerprint(tmp_path):
    repo = make_repo(tmp_path)
    cfg = flow.load_config(repo)
    first = "提交 abc1234 第 12 行校验失败"
    second = "提交 9999eee 第 99 行校验失败"
    assert EVENTS.normalize_summary(first) == EVENTS.normalize_summary(second)
    assert EVENTS.make_fingerprint("check-plan", "plan_lint_error", "", first) == EVENTS.make_fingerprint(
        "check-plan", "plan_lint_error", "", second
    )
    EVENTS.append_auto(repo, cfg, "check-plan", "plan_lint_error", [first], topic="demo")
    EVENTS.append_auto(repo, cfg, "check-plan", "plan_lint_error", [second], topic="demo")
    EVENTS.append_auto(repo, cfg, "check-plan", "plan_lint_error", ["完全不同的失败"], topic="demo")
    data = json.loads(call(repo, "events", "stats", "--source", "check-plan", "--json"))
    assert data["v"] == 1 and data["total_events"] == 3
    assert len(data["groups"]) == 2
    assert data["groups"][0]["count"] == 2
    assert data["groups"][0]["fingerprint"] == EVENTS.make_fingerprint("check-plan", "plan_lint_error", "", first)
    assert data["groups"][0]["topics"] == ["demo"]
    assert data["groups"][1]["count"] == 1
    counts = [group["count"] for group in data["groups"]]
    assert counts == sorted(counts, reverse=True)


def test_events_module_is_offline_and_in_selftest():
    banned = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "requests", "httpx", "aiohttp"}
    source = (SCRIPTS / "agx_events.py").read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(item.name.split(".")[0] for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert not imported & banned, imported & banned
    skill = (ROOT / "skills/agx-goal-flow/SKILL.md").read_text(encoding="utf-8")
    other_commands = skill.split("## 其它命令", 1)[1].split("\n## ", 1)[0]
    assert "`events`" in other_commands
    result = subprocess.run(
        [sys.executable, str(FLOW), "self-test"], cwd=str(ROOT),
        capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode == 0, result.stdout + result.stderr
