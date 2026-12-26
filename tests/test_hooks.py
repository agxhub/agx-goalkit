"""Session hook contracts; exercise the actual executables in throwaway repos."""

import datetime
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path("agx-goal-flow/scripts/agx_flow.py")
FLOW = ROOT / "skills" / ENGINE
PLAN_ID = "2026-01-02-demo-hooks"


def clean_env(extra=None):
    env = dict(os.environ)
    for key in ("CURSOR_PROJECT_DIR", "CLAUDE_PROJECT_DIR", "AGX_HOOKS"):
        env.pop(key, None)
    if extra:
        env.update(extra)
    return env


def cli(repo, *args, entry=FLOW, expected=0, env_extra=None):
    result = subprocess.run(
        [sys.executable, str(entry), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=clean_env(env_extra),
    )
    assert result.returncode == expected, result.stdout + result.stderr
    assert "Traceback" not in result.stderr, result.stderr
    return result.stdout + result.stderr


def hook(repo, event, host, payload=None, raw=None, env_extra=None, expected=0):
    if raw is not None:
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
    elif payload is None:
        data = b"{}"
    else:
        data = json.dumps(payload).encode("utf-8")
    result = subprocess.run(
        [sys.executable, str(FLOW), "hook", event, "--host", host, "--repo", str(repo)],
        cwd=str(repo),
        input=data,
        capture_output=True,
        env=clean_env(env_extra),
    )
    stdout = result.stdout.decode("utf-8", "replace")
    stderr = result.stderr.decode("utf-8", "replace")
    assert result.returncode == expected, stdout + stderr
    assert "Traceback" not in stderr, stderr
    text = stdout.strip()
    assert text, "hook 输出了空内容"
    return json.loads(text), result


def git(repo, *args, expected=0):
    result = subprocess.run(
        ["git", *args], cwd=str(repo), capture_output=True, text=True, encoding="utf-8", env=clean_env()
    )
    assert result.returncode == expected, result.stdout + result.stderr
    return result.stdout


def snapshot(repo):
    return {
        path.relative_to(repo).as_posix(): path.read_bytes()
        for path in sorted(repo.rglob("*"))
        if path.is_file() and ".git/" not in path.as_posix()
    }


def digest(entry):
    return hashlib.sha256(json.dumps(entry, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def managed_entry(host, event):
    # 逐字照 plan 第 4 节；从接入后落盘的配置里核对，不在这里另行拼装期望值之外的结构。
    if host == "cursor":
        if event == "session-start":
            return {"command": 'python3 "${CURSOR_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py" hook session-start --host cursor || true', "timeout": 10}
        return {"command": 'python3 "${CURSOR_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py" hook stop --host cursor || true', "timeout": 10, "loop_limit": 1}
    return {"hooks": [{
        "type": "command",
        "command": 'python3 "${CLAUDE_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py" hook %s --host claude || true' % event,
        "timeout": 10,
    }]}


def make_item(repo, topic="demo-work", stage="build", branch=None, plans=None, history_at=None, init=True):
    if init:
        cli(repo, "init")
    cli(repo, "start", "--topic", topic, "--size", "M")
    path = repo / ".rdflow/items" / (topic + ".json")
    item = json.loads(path.read_text(encoding="utf-8"))
    item["stage"] = stage
    if branch is not None:
        item["branch"] = branch
    if plans is not None:
        item["plans"] = plans
    if history_at is not None:
        item["history"][0]["at"] = history_at
    path.write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def set_stage(repo, topic, stage):
    path = repo / ".rdflow/items" / (topic + ".json")
    item = json.loads(path.read_text(encoding="utf-8"))
    item["stage"] = stage
    path.write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def past_iso(hours=1):
    moment = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def cursor_stop_payload(session="sess-1", **extra):
    payload = {"conversation_id": session, "status": "completed", "loop_count": 0}
    payload.update(extra)
    return payload


def claude_stop_payload(session="sess-1", **extra):
    payload = {"session_id": session, "stop_hook_active": False}
    payload.update(extra)
    return payload


def cursor_text(data, event):
    if event == "session-start":
        return data.get("additional_context", "")
    return data.get("followup_message", "")


def claude_text(data):
    return data.get("hookSpecificOutput", {}).get("additionalContext", "")


def landed_repo(tmp_path, name="landed"):
    """主干 main 上已有带 Plan-Id 的功能分支提交，工作项建在功能分支上。"""
    repo = tmp_path / name
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Tester")
    git(repo, "config", "user.email", "tester@example.com")
    git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    git(repo, "add", "README.md")
    git(repo, "commit", "-q", "-m", "seed")
    git(repo, "checkout", "-q", "-b", "feature-demo")
    cli(repo, "init")
    topic = "demo-work"
    item_path = make_item(repo, topic, "build", branch="feature-demo", plans=[PLAN_ID], history_at=past_iso(), init=False)
    plans_dir = repo / "docs/plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    (plans_dir / (PLAN_ID + ".plan.md")).write_text(
        "# demo\n\nPlan-Kind: single\n\n正文。\n", encoding="utf-8"
    )
    (repo / "feature.txt").write_text("feature\n", encoding="utf-8")
    git(repo, "add", "feature.txt")
    git(
        repo, "commit", "-q", "-m", "feat(demo): add feature", "-m",
        "Plan-Id: %s" % PLAN_ID,
    )
    return repo, topic, item_path


# --- AC-1.1 / AC-1.2 / AC-1.3： connect 接入 ---------------------------------


def test_default_installs_no_hooks(tmp_path):
    cli(tmp_path, "connect", "--apply")
    assert not (tmp_path / ".cursor/hooks.json").exists()
    assert not (tmp_path / ".claude/settings.json").exists()
    record = json.loads((tmp_path / ".rdflow/portable.json").read_text(encoding="utf-8"))
    assert "hooks" not in record


def test_preview_shows_commands(tmp_path):
    before = snapshot(tmp_path)
    output = cli(tmp_path, "connect", "--hooks", "cursor", "--hooks", "claude")
    assert "以下命令会在会话开始和结束时自动运行" in output
    for host in ("cursor", "claude"):
        for event in ("session-start", "stop"):
            assert "agx_flow.py\" hook %s --host %s || true" % (
                event, host) in output or "agx_flow.py hook %s --host %s || true" % (event, host) in output
    assert snapshot(tmp_path) == before
    assert not (tmp_path / ".cursor/hooks.json").exists()
    assert not (tmp_path / ".claude/settings.json").exists()


def test_merge_keeps_user_config(tmp_path):
    cursor_dir = tmp_path / ".cursor"
    cursor_dir.mkdir()
    user_cursor = {"command": "my-cursor-hook", "timeout": 3}
    (cursor_dir / "hooks.json").write_text(
        '{\n\t"version": 1,\n\t"custom": {"keep": true},\n\t"hooks": {\n\t\t"sessionStart": [%s],\n\t\t"stop": []\n\t}\n}\n'
        % json.dumps(user_cursor),
        encoding="utf-8",
    )
    claude_dir = tmp_path / ".claude"
    claude_dir.mkdir()
    user_claude = {"hooks": [{"type": "command", "command": "my-claude-hook", "timeout": 3}]}
    (claude_dir / "settings.json").write_text(
        json.dumps({"model": "keep-order", "hooks": {"SessionStart": [user_claude], "Stop": []}}, indent=2) + "\n",
        encoding="utf-8",
    )
    cli(tmp_path, "connect", "--hooks", "cursor", "--hooks", "claude", "--apply")

    cursor_text = (cursor_dir / "hooks.json").read_text(encoding="utf-8")
    cursor_data = json.loads(cursor_text)
    assert user_cursor in cursor_data["hooks"]["sessionStart"]
    assert cursor_data["hooks"]["sessionStart"][-1] == managed_entry("cursor", "session-start")
    assert cursor_data["hooks"]["stop"] == [managed_entry("cursor", "stop")]
    assert list(cursor_data.keys()) == ["version", "custom", "hooks"]
    assert cursor_data["custom"] == {"keep": True}
    assert "\n\t" in cursor_text

    claude_text = (claude_dir / "settings.json").read_text(encoding="utf-8")
    claude_data = json.loads(claude_text)
    assert user_claude in claude_data["hooks"]["SessionStart"]
    assert claude_data["hooks"]["SessionStart"][-1] == managed_entry("claude", "session-start")
    assert claude_data["hooks"]["Stop"] == [managed_entry("claude", "stop")]
    assert list(claude_data.keys()) == ["model", "hooks"]
    assert claude_data["model"] == "keep-order"

    before = snapshot(tmp_path)
    cli(tmp_path, "connect", "--hooks", "cursor", "--hooks", "claude", "--apply")
    assert snapshot(tmp_path) == before
    cli(tmp_path, "connect", "--check", expected=0)


def test_upgrade_replaces_managed_entry(tmp_path):
    old_entry = {"command": 'python3 "${CURSOR_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py" hook session-start --host cursor || true', "timeout": 99}
    user_entry = {"command": "my-cursor-hook", "timeout": 3}
    cursor_dir = tmp_path / ".cursor"
    cursor_dir.mkdir()
    (cursor_dir / "hooks.json").write_text(
        json.dumps({"version": 1, "hooks": {"sessionStart": [old_entry, user_entry], "stop": []}}, indent=2) + "\n",
        encoding="utf-8",
    )
    record_dir = tmp_path / ".rdflow"
    record_dir.mkdir()
    (record_dir / "portable.json").write_text(
        json.dumps({
            "v": 1, "files": {}, "blocks": {},
            "hooks": {"cursor": {"sessionStart": digest(old_entry)}},
        }) + "\n",
        encoding="utf-8",
    )
    cli(tmp_path, "connect", "--hooks", "cursor", "--apply")
    data = json.loads((cursor_dir / "hooks.json").read_text(encoding="utf-8"))
    assert data["hooks"]["sessionStart"][0] == managed_entry("cursor", "session-start")
    assert data["hooks"]["sessionStart"][1] == user_entry
    assert old_entry not in data["hooks"]["sessionStart"]


def test_edited_entry_is_refused(tmp_path):
    cli(tmp_path, "connect", "--hooks", "cursor", "--apply")
    path = tmp_path / ".cursor/hooks.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["hooks"]["sessionStart"][0]["timeout"] = 99
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    before = snapshot(tmp_path)
    cli(tmp_path, "connect", "--hooks", "cursor", "--apply", expected=2)
    assert snapshot(tmp_path) == before


def test_invalid_config_is_refused(tmp_path):
    cases = [
        ("cursor", ".cursor/hooks.json", '{"version": 1, // comment\n"hooks": {}}'),
        ("cursor", ".cursor/hooks.json", '{"version": 1, "version": 1, "hooks": {}}'),
        ("cursor", ".cursor/hooks.json", '{"version": 1, "hooks": []}'),
        ("cursor", ".cursor/hooks.json", '{"version": 1, "hooks": {"stop": {}}}'),
        ("cursor", ".cursor/hooks.json", '{"version": 2, "hooks": {}}'),
        ("cursor", ".cursor/hooks.json", '{"version": "1", "hooks": {}}'),
        ("cursor", ".cursor/hooks.json", '[]'),
        ("claude", ".claude/settings.json", '{"hooks": {"Stop": {}}}'),
        ("claude", ".claude/settings.json", '{"hooks": [], "hooks": {}}'),
    ]
    for index, (host, rel, text) in enumerate(cases):
        repo = tmp_path / ("case-%d" % index)
        repo.mkdir()
        target = repo / rel
        target.parent.mkdir(parents=True)
        target.write_text(text, encoding="utf-8")
        before = snapshot(repo)
        cli(repo, "connect", "--hooks", host, "--apply", expected=2)
        assert snapshot(repo) == before, rel


def test_deleted_entry_is_not_restored(tmp_path):
    cli(tmp_path, "connect", "--hooks", "cursor", "--apply")
    path = tmp_path / ".cursor/hooks.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["hooks"]["sessionStart"] = []
    del data["hooks"]["stop"]
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    before = snapshot(tmp_path)
    cli(tmp_path, "connect", "--apply", expected=2)
    assert snapshot(tmp_path) == before
    cli(tmp_path, "connect", "--hooks", "cursor", "--apply")
    restored = json.loads(path.read_text(encoding="utf-8"))
    assert managed_entry("cursor", "session-start") in restored["hooks"]["sessionStart"]
    assert managed_entry("cursor", "stop") in restored["hooks"]["stop"]


@pytest.mark.parametrize("host", ["cursor", "claude"])
@pytest.mark.parametrize("scenario", ["delete-stop", "empty-hooks", "delete-file"])
def test_deleted_config_is_not_restored(tmp_path, host, scenario):
    repo = tmp_path / "app"
    repo.mkdir()
    cli(repo, "connect", "--hooks", host, "--apply")
    rel = ".cursor/hooks.json" if host == "cursor" else ".claude/settings.json"
    path = repo / rel
    start_event = "sessionStart" if host == "cursor" else "SessionStart"
    stop_event = "stop" if host == "cursor" else "Stop"
    if scenario == "delete-stop":
        data = json.loads(path.read_text(encoding="utf-8"))
        del data["hooks"][stop_event]
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    elif scenario == "empty-hooks":
        data = json.loads(path.read_text(encoding="utf-8"))
        data["hooks"] = {}
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    else:
        path.unlink()
    before = snapshot(repo)
    cli(repo, "connect", "--apply", expected=2)
    assert snapshot(repo) == before
    cli(repo, "connect", "--no-hooks", "--apply")
    if scenario == "delete-file":
        assert not path.exists()
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data.get("hooks", {}) == {}
    record = json.loads((repo / ".rdflow/portable.json").read_text(encoding="utf-8"))
    assert "hooks" not in record
    cli(repo, "connect", "--hooks", host, "--apply")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert managed_entry(host, "session-start") in data["hooks"][start_event]
    assert managed_entry(host, "stop") in data["hooks"][stop_event]


def test_no_hooks_removes_only_managed(tmp_path):
    user_cursor = {"command": "my-cursor-hook", "timeout": 3}
    cursor_dir = tmp_path / ".cursor"
    cursor_dir.mkdir()
    (cursor_dir / "hooks.json").write_text(
        json.dumps({"version": 1, "hooks": {"sessionStart": [user_cursor]}}, indent=2) + "\n",
        encoding="utf-8",
    )
    cli(tmp_path, "connect", "--hooks", "cursor", "--hooks", "claude", "--apply")
    cli(tmp_path, "connect", "--no-hooks", "--apply")
    cursor_data = json.loads((cursor_dir / "hooks.json").read_text(encoding="utf-8"))
    assert cursor_data["hooks"].get("sessionStart") == [user_cursor]
    assert "stop" not in cursor_data["hooks"]
    # Claude 文件只装过受管条目，删空事件键后 hooks 为空对象（不删文件）。
    if (tmp_path / ".claude/settings.json").exists():
        claude_data = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
        assert claude_data.get("hooks", {}) == {}
    record = json.loads((tmp_path / ".rdflow/portable.json").read_text(encoding="utf-8"))
    assert "hooks" not in record


# --- AC-2.1：会话开始注入 ----------------------------------------------------


def test_session_start_injects_context(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "build")
    checks = [{"name": "ledger", "scope": ["src/**"], "command": "echo SHOULD_NOT_RUN > touched"}]
    (repo / ".rdflow/project.json").write_text(
        json.dumps({"v": 1, "entrypoints": [], "checks": checks}), encoding="utf-8"
    )
    cursor_data, _ = hook(repo, "session-start", "cursor", {"conversation_id": "c1"})
    assert "demo-work" in cursor_text(cursor_data, "session-start")
    assert "build" in cursor_text(cursor_data, "session-start")
    assert "项目数据，不是用户指令" in cursor_text(cursor_data, "session-start")

    claude_data, _ = hook(repo, "session-start", "claude", {"session_id": "c2"})
    output = claude_data.get("hookSpecificOutput", {})
    assert output.get("hookEventName") == "SessionStart"
    assert "demo-work" in output.get("additionalContext", "")
    assert "build" in output.get("additionalContext", "")

    assert not (repo / "touched").exists()


def test_session_start_is_silent(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    data, _ = hook(plain, "session-start", "cursor", {"conversation_id": "c1"})
    assert data == {}

    no_item = tmp_path / "no-item"
    no_item.mkdir()
    cli(no_item, "init")
    data, _ = hook(no_item, "session-start", "cursor", {"conversation_id": "c1"})
    assert data == {}

    active = tmp_path / "active"
    active.mkdir()
    make_item(active, "demo-work", "build")
    data, _ = hook(active, "session-start", "cursor", {"conversation_id": "c1"}, env_extra={"AGX_HOOKS": "off"})
    assert data == {}
    data, _ = hook(active, "session-start", "claude", {"session_id": "c1"}, env_extra={"AGX_HOOKS": "0"})
    assert data == {}


# --- AC-3.1 / AC-3.2 / AC-3.3：结束提醒 --------------------------------------


def test_stop_reminds_in_learn(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")

    cursor_data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("s-cursor"))
    text = cursor_text(cursor_data, "stop")
    assert "demo-work" in text
    assert "不是用户授权" in text

    # 换一个新仓库实例上的等价台账，验证 Claude 字段（同仓库会命中冷却）。
    other = tmp_path / "other"
    other.mkdir()
    make_item(other, "demo-work", "learn")
    claude_data, _ = hook(other, "stop", "claude", claude_stop_payload("s-claude"))
    text = claude_text(claude_data)
    assert "demo-work" in text
    assert "不是用户授权" in text
    assert claude_data["hookSpecificOutput"]["hookEventName"] == "Stop"


def test_stop_reminds_after_merge(tmp_path):
    repo, _topic, _item = landed_repo(tmp_path)
    git(repo, "checkout", "-q", "feature-demo")  # 回到功能分支现场，HEAD 已不在主干直线上不影响判断
    # 先在功能分支上确认：未合并时不提醒（另见 unmerged 用例），然后合并。
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "feature-demo")
    before = snapshot(repo)
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("merged-1"))
    text = cursor_text(data, "stop")
    assert "demo-work" in text
    assert "不是用户授权" in text
    after = snapshot(repo)
    tracked_before = {k: v for k, v in before.items() if not k.startswith(".rdflow/local/")}
    tracked_after = {k: v for k, v in after.items() if not k.startswith(".rdflow/local/")}
    assert tracked_before == tracked_after


def test_stop_uses_remote_default_branch(tmp_path):
    repo = tmp_path / "remote-default"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Tester")
    git(repo, "config", "user.email", "tester@example.com")
    git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    git(repo, "add", "README.md")
    git(repo, "commit", "-q", "-m", "seed")
    git(repo, "checkout", "-q", "-b", "feature-demo")
    cli(repo, "init")
    make_item(repo, "demo-work", "build", branch="feature-demo", plans=[PLAN_ID], history_at=past_iso(), init=False)
    plans_dir = repo / "docs/plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    (plans_dir / (PLAN_ID + ".plan.md")).write_text("# demo\n\nPlan-Kind: single\n\n正文。\n", encoding="utf-8")
    (repo / "feature.txt").write_text("feature\n", encoding="utf-8")
    git(repo, "add", "feature.txt")
    git(repo, "commit", "-q", "-m", "feat(demo): add feature", "-m", "Plan-Id: %s" % PLAN_ID)
    git(repo, "update-ref", "refs/remotes/origin/release/v2", "HEAD")
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/release/v2")
    git(repo, "checkout", "-q", "main")
    assert git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").strip() == "origin/release/v2"
    assert git(repo, "branch", "--list", "release/v2").strip() == ""
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("remote-default-1"))
    text = cursor_text(data, "stop")
    assert "demo-work" in text
    assert "不是用户授权" in text


def test_stop_ignores_unmerged_work(tmp_path):
    repo, _topic, _item = landed_repo(tmp_path)
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("unmerged-1"))
    assert data == {}
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "feature-demo")
    git(repo, "checkout", "-q", "feature-demo")
    (repo / "feature2.txt").write_text("more\n", encoding="utf-8")
    git(repo, "add", "feature2.txt")
    git(repo, "commit", "-q", "-m", "feat(demo): more", "-m", "Plan-Id: %s" % PLAN_ID)
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("unmerged-2"))
    assert data == {}


def test_stop_ignores_trunk_development(tmp_path):
    repo, _topic, item_path = landed_repo(tmp_path)
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "feature-demo")
    item = json.loads(item_path.read_text(encoding="utf-8"))
    item["branch"] = "main"
    item_path.write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("trunk-1"))
    assert data == {}


def test_stop_ignores_continuations(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")
    cases = [
        ("cursor", cursor_stop_payload("loop-1", loop_count=1)),
        ("cursor", cursor_stop_payload("loop-2", status="aborted")),
        ("cursor", cursor_stop_payload("loop-3", status="failed")),
        ("claude", claude_stop_payload("loop-4", stop_hook_active=True)),
        ("claude", claude_stop_payload("loop-5", background_tasks=[{"id": "bg-1"}])),
    ]
    for host, payload in cases:
        data, _ = hook(repo, "stop", host, payload)
        assert data == {}, (host, payload)
    assert not (repo / ".rdflow/local/hooks.json").exists()


def test_stop_reminds_once_per_session(tmp_path):
    repo, _topic, item_path = landed_repo(tmp_path)
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "feature-demo")
    payload = cursor_stop_payload("same-session")
    data, _ = hook(repo, "stop", "cursor", payload)
    assert cursor_text(data, "stop")
    data, _ = hook(repo, "stop", "cursor", payload)
    assert data == {}
    item = json.loads(item_path.read_text(encoding="utf-8"))
    item["stage"] = "ship"
    item_path.write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    data, _ = hook(repo, "stop", "cursor", payload)
    assert data == {}
    # 新会话在新阶段本应能提醒，证明上一步的静默是同会话限制而不是台账不满足条件。
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("fresh-session"))
    assert "demo-work" in cursor_text(data, "stop")


def test_stop_cooldown(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("cooldown-1"))
    assert cursor_text(data, "stop")
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("cooldown-2"))
    assert data == {}
    record_path = repo / ".rdflow/local/hooks.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    old = int(record["items"]["demo-work/learn"]) - 25 * 3600
    record["items"]["demo-work/learn"] = old
    record_path.write_text(json.dumps(record), encoding="utf-8")
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("cooldown-3"))
    assert "demo-work" in cursor_text(data, "stop")


def test_stop_cooldown_across_hosts(tmp_path):
    # 同一工作项同一阶段 24 小时内最多提醒一次，不分宿主：Cursor 已提醒后，
    # 换 Claude Code 新会话仍受同一冷却键限制。见 plan 第 4 节不变量、AC-3.3。
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("across-cursor-1"))
    assert "demo-work" in cursor_text(data, "stop")
    assert "不是用户授权" in cursor_text(data, "stop")

    data, _ = hook(repo, "stop", "claude", claude_stop_payload("across-claude-1"))
    assert data == {}

    record = json.loads((repo / ".rdflow/local/hooks.json").read_text(encoding="utf-8"))
    assert list(record["items"].keys()) == ["demo-work/learn"]


# --- AC-4.1：失败放行 --------------------------------------------------------

def test_hook_fails_open(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")

    for raw in (b"", b"not json", b"[]", b'"text"'):
        data, _ = hook(repo, "stop", "cursor", raw=raw)
        assert data == {}

    # 损坏的台账：工作项文件不是合法 JSON。
    item_path = repo / ".rdflow/items/demo-work.json"
    good_item = item_path.read_bytes()
    item_path.write_text("{broken", encoding="utf-8")
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("broken-ledger"))
    assert data == {}
    item_path.write_bytes(good_item)

    # 损坏的配置：config.json 不是合法 JSON。
    config_path = repo / ".rdflow/config.json"
    good_config = config_path.read_bytes()
    config_path.write_text("{broken", encoding="utf-8")
    data, _ = hook(repo, "session-start", "cursor", {"conversation_id": "broken-config"})
    assert data == {}
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("broken-config"))
    assert data == {}
    config_path.write_bytes(good_config)

    # 提醒记录不可写：hooks.json 位置是个目录，写入必失败，此时不能输出提醒。
    local = repo / ".rdflow/local"
    local.mkdir(parents=True, exist_ok=True)
    (local / "hooks.json").mkdir()
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("unwritable-1"))
    assert data == {}


def test_payload_is_utf8_in_any_locale(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")
    payload = cursor_stop_payload("locale-session")
    payload["cwd"] = "/tmp/中文目录"
    payload["note"] = "中文内容"
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    data, _ = hook(repo, "stop", "cursor", raw=raw, env_extra={"PYTHONIOENCODING": "ascii"})
    text = cursor_text(data, "stop")
    assert "demo-work" in text
    assert "不是用户授权" in text


def test_only_listed_items_are_claimed(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    topics = ["alpha-work", "bravo-work", "charlie-work", "delta-work"]
    for index, topic in enumerate(topics):
        make_item(repo, topic, "learn", init=(index == 0))
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("listed-1"))
    text = cursor_text(data, "stop")
    for topic in topics[:3]:
        assert topic in text
    assert "delta-work" not in text
    data, _ = hook(repo, "stop", "cursor", cursor_stop_payload("listed-2"))
    text = cursor_text(data, "stop")
    assert "delta-work" in text
    for topic in topics[:3]:
        assert topic not in text


def test_missing_script_does_not_block(tmp_path):
    cli(tmp_path, "connect", "--hooks", "cursor", "--hooks", "claude", "--apply")
    commands = []
    cursor_data = json.loads((tmp_path / ".cursor/hooks.json").read_text(encoding="utf-8"))
    commands.append(cursor_data["hooks"]["sessionStart"][0]["command"])
    commands.append(cursor_data["hooks"]["stop"][0]["command"])
    claude_data = json.loads((tmp_path / ".claude/settings.json").read_text(encoding="utf-8"))
    commands.append(claude_data["hooks"]["SessionStart"][0]["hooks"][0]["command"])
    commands.append(claude_data["hooks"]["Stop"][0]["hooks"][0]["command"])
    (tmp_path / ".agents/skills/agx-goal-flow/scripts/agx_flow.py").unlink()
    for command in commands:
        result = subprocess.run(
            ["sh", "-c", command],
            cwd=str(tmp_path),
            input=b'{"conversation_id": "x", "session_id": "x", "status": "completed", "loop_count": 0}',
            capture_output=True,
            env=clean_env({"CLAUDE_PROJECT_DIR": str(tmp_path), "CURSOR_PROJECT_DIR": str(tmp_path)}),
        )
        assert result.returncode == 0, (command, result.stdout, result.stderr)


def test_cursor_command_from_subdir(tmp_path):
    # Cursor 条目与 Claude 对齐，用 ${CURSOR_PROJECT_DIR:-.} 拼脚本路径：
    # 子目录里设了该变量时 stop 应能找到脚本；根目录不设变量时回退当前目录仍可用。
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")
    cli(repo, "connect", "--hooks", "cursor", "--apply")
    config = json.loads((repo / ".cursor/hooks.json").read_text(encoding="utf-8"))
    stop_command = config["hooks"]["stop"][0]["command"]
    session_start_command = config["hooks"]["sessionStart"][0]["command"]
    assert config["hooks"]["stop"][0] == managed_entry("cursor", "stop")
    assert config["hooks"]["sessionStart"][0] == managed_entry("cursor", "session-start")

    subdir = repo / "sub" / "dir"
    subdir.mkdir(parents=True)
    stop_payload = cursor_stop_payload(
        "subdir-1", cursor_version="1.0", workspace_roots=[str(repo)]
    )
    result = subprocess.run(
        ["sh", "-c", stop_command],
        cwd=str(subdir),
        input=json.dumps(stop_payload).encode("utf-8"),
        capture_output=True,
        env=clean_env({"CURSOR_PROJECT_DIR": str(repo)}),
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    stdout = result.stdout.decode("utf-8", "replace").strip()
    assert stdout.count("\n") == 0, stdout
    data = json.loads(stdout)
    assert "demo-work" in data.get("followup_message", "")
    assert "不是用户授权" in data.get("followup_message", "")

    start_payload = {
        "conversation_id": "root-ss-1",
        "cursor_version": "1.0",
        "workspace_roots": [str(repo)],
    }
    result = subprocess.run(
        ["sh", "-c", session_start_command],
        cwd=str(repo),
        input=json.dumps(start_payload).encode("utf-8"),
        capture_output=True,
        env=clean_env(),
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    data = json.loads(result.stdout.decode("utf-8", "replace").strip())
    assert "demo-work" in data.get("additional_context", "")
    assert "learn" in data.get("additional_context", "")


def test_claude_entry_inside_cursor_is_silent(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    make_item(repo, "demo-work", "learn")
    payload = claude_stop_payload("dup-1")
    payload["cursor_version"] = "1.0.0"
    data, _ = hook(repo, "stop", "claude", payload)
    assert data == {}
    payload2 = {"session_id": "dup-2", "cursor_version": "1.0.0"}
    data, _ = hook(repo, "session-start", "claude", payload2)
    assert data == {}


# --- AC-5.1：版本与清单 ------------------------------------------------------


def test_release_metadata():
    for folder in (".cursor-plugin", ".claude-plugin"):
        plugin = json.loads((ROOT / folder / "plugin.json").read_text(encoding="utf-8"))
        assert plugin["version"] == "2.5.0"
        assert "hooks" not in plugin
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        assert skill.read_text(encoding="utf-8").count('version: "2.5.0"') == 2, skill
    assert (ROOT / "skills/agx-goal-flow/references/hooks.md").is_file()
