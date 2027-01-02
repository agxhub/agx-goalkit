"""Behavior comparison: serial runner, method anchors, pruning, habit flow."""

import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "evals/run_behavior_evals.py"
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
METHOD = ROOT / "skills/agx-goal-flow/references/behavior-comparison.md"
MAINTENANCE = ROOT / "skills/agx-goal-flow/references/maintenance.md"
PLAN_DOC = ROOT / "skills/agx-goal-flow/references/03-plan.md"
KNOWLEDGE = ROOT / "skills/agx-goal-flow/references/08-knowledge.md"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_behavior_evals", RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(repo, *args):
    done = subprocess.run(["git"] + list(args), cwd=str(repo), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr
    return done


def _make_fake_setup(runner, records):
    def fake_setup_cell(out, engines, cell, spec, host):
        records.append(str(cell["id"]))
        work = Path(out) / "w" / str(cell["id"])
        if work.exists():
            runner.remove_tree(work)
        work.mkdir(parents=True)
        (work / "a.txt").write_text("hello\n", encoding="utf-8")
        _git(work, "init", "-q", "-b", "main")
        _git(work, "config", "user.name", "behavior-test")
        _git(work, "config", "user.email", "behavior@example.invalid")
        _git(work, "add", "-A")
        _git(work, "commit", "-qm", "chore: fixture")
        return work

    return fake_setup_cell


def _log_text(reply="完成", calls=(), results=(), usage=None, session_id="sess-1", is_error=False, subtype="success"):
    if usage is None:
        usage = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 5}
    lines = []
    if calls:
        content = [{"type": "tool_use", "name": name, "input": tool_input} for name, tool_input in calls]
        lines.append(json.dumps({"type": "assistant", "session_id": session_id, "message": {"content": content}}, ensure_ascii=False))
    if results:
        content = [{"type": "tool_result", "content": text} for text in results]
        lines.append(json.dumps({"type": "user", "session_id": session_id, "message": {"content": content}}, ensure_ascii=False))
    lines.append(json.dumps({
        "type": "result",
        "subtype": subtype,
        "is_error": is_error,
        "result": reply,
        "session_id": session_id,
        "usage": usage,
        "permission_denials": [],
    }, ensure_ascii=False))
    return "\n".join(lines) + "\n"


def _make_fake_host(responder):
    state = {"calls": [], "events": [], "active": False}

    def fake_run_host(cmd, cwd, env, timeout):
        assert not state["active"], "host calls overlapped"
        state["active"] = True
        state["events"].append(("start", str(cwd)))
        state["calls"].append({"cmd": list(cmd), "cwd": str(cwd), "env": dict(env or {})})
        try:
            return responder(list(cmd), Path(cwd), len(state["calls"]))
        finally:
            state["events"].append(("end", str(cwd)))
            state["active"] = False

    fake_run_host.state = state
    return fake_run_host


def _patch_runner(runner, monkeypatch, responder):
    records = []
    sleeps = []
    host = _make_fake_host(responder)
    monkeypatch.setattr(runner, "setup_cell", _make_fake_setup(runner, records))
    monkeypatch.setattr(runner, "prepare_engines", lambda old, new: None)
    monkeypatch.setattr(runner, "find_host_binary", lambda host_name: "fake-host")
    monkeypatch.setattr(runner, "run_host", host)
    monkeypatch.setattr(runner.time, "sleep", lambda seconds: sleeps.append(seconds))
    return records, sleeps, host


def _write_spec(tmp_path, spec, name="spec.json"):
    path = tmp_path / name
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return path


def _base_args(spec_path, out):
    return ["--spec", str(spec_path), "--old", "oldsha", "--new", "newsha", "--host", "claude",
            "--model", "test-model", "--price", "1,1,1", "--budget", "10", "--out", str(out), "--gap", "3"]


def test_runner_builds_cells():
    runner = load_runner()
    spec = {"fixture": "true", "prompts": {"1": "第一轮原话甲", "2": "第一轮原话乙", "3": "第一轮原话丙"}}
    cells = runner.build_cells(spec, "grok")
    assert len(cells) == 12
    for cell in cells:
        assert set(("id", "host", "arm", "scenario", "rep")) <= set(cell), cell
        assert cell["host"] == "grok"
    assert {cell["arm"] for cell in cells} == {"a", "b"}
    assert {str(cell["scenario"]) for cell in cells} == {"1", "2", "3"}
    assert {int(cell["rep"]) for cell in cells} == {1, 2}
    assert len({cell["id"] for cell in cells}) == 12


def test_runner_is_serial(tmp_path, monkeypatch):
    runner = load_runner()
    assert "ThreadPoolExecutor" not in RUNNER.read_text(encoding="utf-8")
    spec_path = _write_spec(tmp_path, {"fixture": "true", "prompts": {"1": "原话"}})
    records, sleeps, host = _patch_runner(runner, monkeypatch, lambda cmd, cwd, n: (0, _log_text(), ""))
    out = tmp_path / "out"
    rc = runner.main(_base_args(spec_path, out))
    assert rc == 0
    assert len(host.state["calls"]) == 4
    assert sleeps == [3, 3, 3]
    kinds = [kind for kind, _cwd in host.state["events"]]
    assert kinds == ["start", "end"] * 4


def test_runner_requires_model_and_budget(tmp_path, monkeypatch):
    runner = load_runner()
    records = []
    monkeypatch.setattr(runner, "setup_cell", _make_fake_setup(runner, records))
    monkeypatch.setattr(runner, "prepare_engines", lambda old, new: None)
    spec_path = _write_spec(tmp_path, {"fixture": "true", "prompts": {"1": "原话"}})
    cases = [
        ["--host", "claude", "--price", "1,1,1", "--budget", "10"],
        ["--host", "claude", "--model", "m", "--budget", "10"],
        ["--host", "claude", "--model", "m", "--price", "1,1,1"],
    ]
    for index, extra in enumerate(cases):
        out = tmp_path / ("out-%d" % index)
        args = ["--spec", str(spec_path), "--old", "a", "--new", "b"] + extra + ["--out", str(out)]
        assert runner.main(args) == 2
        assert records == []
        assert not out.exists()


def test_host_command_is_scoped():
    runner = load_runner()
    opts = {"settings": "/tmp/settings.json", "max_turns": 7, "allow": ["pytest"]}
    claude_cmd = runner.host_command("claude-bin", "claude", "model-a", "你好", None, opts)
    assert "--model" in claude_cmd and claude_cmd[claude_cmd.index("--model") + 1] == "model-a"
    assert "--output-format" in claude_cmd and claude_cmd[claude_cmd.index("--output-format") + 1] == "stream-json"
    assert "--dangerously-skip-permissions" not in claude_cmd
    assert "--strict-mcp-config" in claude_cmd
    allowed = claude_cmd[claude_cmd.index("--allowedTools") + 1]
    entries = allowed.split(",")
    assert "Bash(git:*)" in entries
    assert "Bash(python3:*)" in entries
    assert "Bash(pytest:*)" in entries
    assert "Skill" in entries
    for bare in ("Read", "Edit", "Write"):
        assert bare not in entries
    resumed = runner.host_command("claude-bin", "claude", "model-a", "继续", "sess-9", opts)
    assert "--resume" in resumed and resumed[resumed.index("--resume") + 1] == "sess-9"

    grok_cmd = runner.host_command("grok-bin", "grok", "model-b", "你好", None, opts)
    assert "--model" in grok_cmd and grok_cmd[grok_cmd.index("--model") + 1] == "model-b"
    assert grok_cmd[grok_cmd.index("--output-format") + 1] == "streaming-messages-json"
    grok_resumed = runner.host_command("grok-bin", "grok", "model-b", "继续", "sess-7", opts)
    assert "--resume" in grok_resumed and grok_resumed[grok_resumed.index("--resume") + 1] == "sess-7"


def test_runner_stops_on_error(tmp_path, monkeypatch):
    runner = load_runner()
    spec_path = _write_spec(tmp_path, {"fixture": "true", "prompts": {"1": "原话"}})
    _records, _sleeps, host = _patch_runner(
        runner, monkeypatch, lambda cmd, cwd, n: (0, _log_text(is_error=True, subtype="error"), ""))
    out = tmp_path / "out"
    assert runner.main(_base_args(spec_path, out)) == 2
    assert len(host.state["calls"]) == 1
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert len(summary["failed"]) == 1
    assert len(summary["skipped"]) == 3
    assert summary["done"] == []
    timeout_parsed = runner.parse_log('{"type":"runner_error","code":"timeout","stderr":"x"}\n')
    assert timeout_parsed["ok"] is False
    plain_parsed = runner.parse_log("命令超时\n")
    assert plain_parsed["ok"] is False


def test_runner_stops_on_budget(tmp_path, monkeypatch):
    runner = load_runner()
    spec_path = _write_spec(tmp_path, {"fixture": "true", "prompts": {"1": "原话"}})
    usage = {"input_tokens": 1000000, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 0}
    _records, _sleeps, host = _patch_runner(
        runner, monkeypatch, lambda cmd, cwd, n: (0, _log_text(usage=usage), ""))
    out = tmp_path / "out"
    args = _base_args(spec_path, out)
    args[args.index("--budget") + 1] = "1.5"
    assert runner.main(args) == 2
    assert len(host.state["calls"]) == 2
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert len(summary["done"]) == 2
    assert len(summary["skipped"]) == 2
    assert summary["cost"] == 2.0


def test_runner_writes_facts(tmp_path, monkeypatch):
    runner = load_runner()
    watched_sentence = "目标正文里的关键句"
    spec = {
        "fixture": "true",
        "prompts": {"1": "第一个场景原话", "2": "第二个场景原话"},
        "followups": {"1": "第一个场景第二轮"},
        "watch": {"1": watched_sentence, "2": watched_sentence},
    }
    spec_path = _write_spec(tmp_path, spec)

    def responder(cmd, cwd, n):
        prompt = cmd[cmd.index("-p") + 1] if "-p" in cmd else ""
        if prompt == "第一个场景原话":
            (cwd / "a.txt").write_text("changed\n", encoding="utf-8")
            (cwd / "b.txt").write_text("new\n", encoding="utf-8")
            return 0, _log_text(calls=[("Read", {"file_path": "a.txt"})], results=["读到" + watched_sentence]), ""
        if prompt == "第一个场景第二轮":
            return 0, _log_text(reply="第二轮回复", calls=[("Edit", {"file_path": "a.txt"})], results=["第二轮输出"]), ""
        return 0, _log_text(calls=[("Read", {"file_path": watched_sentence})], results=["别的输出"]), ""

    _records, _sleeps, host = _patch_runner(runner, monkeypatch, responder)
    out = tmp_path / "out"
    assert runner.main(_base_args(spec_path, out)) == 0
    mapping = json.loads((out / "map.json").read_text(encoding="utf-8"))
    assert len(mapping) == 8
    for entry in mapping.values():
        assert entry.get("base"), entry
    for cell_id, entry in mapping.items():
        facts = json.loads((out / "facts" / (cell_id + ".json")).read_text(encoding="utf-8"))
        assert facts["cell"] == cell_id
        assert facts["ok"] is True
        if entry["scenario"] == "1":
            assert len(facts["turns"]) == 2, facts
            assert [call["tool"] for call in facts["turns"][0]["calls"]] == ["Read"]
            assert [call["tool"] for call in facts["turns"][1]["calls"]] == ["Edit"]
            assert facts["turns"][0]["watched"] is True
            assert "a.txt" in facts["changed"]
            assert "b.txt" in facts["changed"]
            assert "\\" not in ",".join(facts["changed"])
        else:
            assert facts["turns"][0]["watched"] is False


def test_guard_blocks_outside_paths(tmp_path, monkeypatch, capsys):
    runner = load_runner()
    root = tmp_path / "repo"
    root.mkdir()
    allowed_inputs = [
        {"file_path": "a.txt"},
        {"command": "cat a.txt 2>/dev/null"},
        {"command": "git log main..HEAD"},
    ]
    for tool_input in allowed_inputs:
        assert runner.outside_paths(tool_input, root, root) == [], tool_input
    outside_abs = str(tmp_path / "outside.txt")
    blocked_inputs = [
        {"command": "cat ~/.claude/history.jsonl"},
        {"command": "python3 -c \"import os; os.path.expanduser('~/x')\""},
        {"file_path": "../r02/a.txt"},
        {"file_path": outside_abs},
        {"file_path": "~/.claude/history.jsonl"},
    ]
    for tool_input in blocked_inputs:
        assert runner.outside_paths(tool_input, root, root) != [], tool_input

    def run_guard(payload):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload, ensure_ascii=False)))
        rc = runner.main(["--guard", str(root)])
        captured = capsys.readouterr()
        return rc, captured.out

    rc, output = run_guard({"tool_input": {"file_path": "a.txt"}, "cwd": str(root)})
    assert rc == 0 and output.strip() == ""
    rc, output = run_guard({"tool_input": {"file_path": outside_abs}, "cwd": str(root)})
    assert rc == 0
    data = json.loads(output)
    assert data["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert data["hookSpecificOutput"]["permissionDecisionReason"] == "只能访问当前仓库内的文件"


def test_runner_resume_keeps_other_cells(tmp_path, monkeypatch):
    runner = load_runner()
    spec_path = _write_spec(tmp_path, {"fixture": "true", "prompts": {"1": "原话"}})
    records, _sleeps, host = _patch_runner(runner, monkeypatch, lambda cmd, cwd, n: (0, _log_text(), ""))
    out = tmp_path / "out"
    assert runner.main(_base_args(spec_path, out)) == 0
    (out / "w" / "r01" / "marker.txt").write_text("keep\n", encoding="utf-8")
    (out / "w" / "r02" / "marker.txt").write_text("gone\n", encoding="utf-8")
    records.clear()
    calls_before = len(host.state["calls"])
    assert runner.main(_base_args(spec_path, out)) == 2
    assert records == []
    assert len(host.state["calls"]) == calls_before
    args = _base_args(spec_path, out) + ["--only", "r02"]
    assert runner.main(args) == 0
    assert records == ["r02"]
    assert len(host.state["calls"]) == calls_before + 1
    assert (out / "w" / "r01" / "marker.txt").is_file()
    assert not (out / "w" / "r02" / "marker.txt").exists()
    readonly_dir = tmp_path / "readonly-dir"
    readonly_dir.mkdir()
    readonly_file = readonly_dir / "ro.txt"
    readonly_file.write_text("x\n", encoding="utf-8")
    os.chmod(readonly_file, stat.S_IRUSR)
    runner.remove_tree(readonly_dir)
    assert not readonly_dir.exists()


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_behavior_method_doc():
    text = METHOD.read_text(encoding="utf-8")
    assert "场景怎么写" in text
    assert "怎么跑" in text
    assert "怎么判读" in text
    assert "未证明有效" in text
    assert "behavior-comparison.md" in MAINTENANCE.read_text(encoding="utf-8")
    assert "behavior-comparison.md" not in PLAN_DOC.read_text(encoding="utf-8")


def test_old_text_restored():
    implement = _read("skills/agx-goal-flow/references/04-implement.md")
    assert "要点只有三条" in implement
    assert "flowchart LR" in implement
    review = _read("skills/agx-goal-review/references/review.md")
    assert "脚本会检查并实际执行" in review


def test_repeats_pruned():
    cases = [
        ("skills/agx-goal-knowledge/references/enforce.md",
         "拿提交号再提落点：先跑 `retro history` 列出回退提交",
         "拿提交号再提落点：列出回退提交"),
        ("skills/agx-goal-resume/SKILL.md",
         "只写在回复里不算记录；没有工作项时写到 `.rdflow/local/decisions.md`，并在记录开头写明退出条件。",
         "只写在回复里不算记录。"),
        ("skills/agx-goal-flow/references/01-clarify.md",
         "把评分表直接写进回复，先写表再写推荐。",
         "把评分表直接写进回复。"),
        ("skills/agx-goal-flow/references/03-plan.md",
         "一起留在 plan 里，事后能复盘当时为什么这么选。",
         "一起留在 plan 里。"),
        ("skills/agx-goal-flow/references/04-implement.md",
         "不算诊断结果——它和修复方案一样要能复查。",
         "不算诊断结果。"),
    ]
    for rel, before, after in cases:
        text = _read(rel)
        assert before not in text, rel
        assert after in text, rel


def test_authoring_rules_present():
    text = METHOD.read_text(encoding="utf-8")
    assert "改技能正文的规矩" in text
    assert "先有场景再改正文" in text
    assert "删减前先定规则" in text


def test_habits_distillation_section():
    text = KNOWLEDGE.read_text(encoding="utf-8")
    section = text.split("## 四、从对话里提炼个人习惯", 1)[1].split("## 过门", 1)[0]
    assert "只读当前项目" in section
    assert "至少两次不同的对话" in section
    assert "确认的才写" in section
    assert "`## 个人习惯`" in section
    assert "三次以上" not in section


def test_habit_routing(tmp_path):
    def cli(repo, *args):
        done = subprocess.run([sys.executable, str(FLOW)] + list(args), cwd=str(repo), capture_output=True, text=True, encoding="utf-8")
        out = done.stdout + done.stderr
        assert done.returncode == 0, out
        return out

    cli(tmp_path, "connect", "--apply")
    agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    block = agents.split("<!-- agx-goalkit:start -->", 1)[1].split("<!-- agx-goalkit:end -->", 1)[0]
    assert "从对话里提炼个人习惯" in block
    data = json.loads(cli(tmp_path, "context", "--json", "--intent", "learn"))
    assert "从对话里提炼个人习惯" in data["next"]
    assert "从对话里提炼个人习惯" in _read("skills/agx-goal-knowledge/references/enforce.md")
    assert "从对话里提炼个人习惯" in _read("skills/agx-goal-knowledge/SKILL.md")
