"""Entry routing: connected projects and context point at the repeat-mistake method."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
ENFORCE_RELATIVE = ".agents/skills/agx-goal-knowledge/references/enforce.md"


def cli(repo, *args, expected=0):
    result = subprocess.run(
        [sys.executable, str(FLOW), *args], cwd=str(repo), capture_output=True, text=True, encoding="utf-8"
    )
    out = result.stdout + result.stderr
    assert result.returncode == expected, out
    assert "Traceback" not in result.stderr
    return out


def context(repo, *args):
    return json.loads(cli(repo, "context", "--json", *args))


def test_connected_project_points_to_method(tmp_path):
    cli(tmp_path, "connect", "--apply")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- agx-goalkit:start -->" in text and "<!-- agx-goalkit:end -->" in text
    block = text.split("<!-- agx-goalkit:start -->", 1)[1].split("<!-- agx-goalkit:end -->", 1)[0]
    assert ENFORCE_RELATIVE in block
    assert (tmp_path / ENFORCE_RELATIVE).is_file()


def test_context_points_to_method(tmp_path):
    for intent in ("read", "diagnose", "fix"):
        data = context(tmp_path, "--intent", intent)
        assert "references/enforce.md" in data["next"], (intent, data["next"])
    small = context(tmp_path, "--intent", "fix", "--small")
    assert "references/enforce.md" in small["next"], small["next"]
    feature = context(tmp_path, "--intent", "feature")
    assert "references/enforce.md" not in feature["next"], feature["next"]


def test_remember_wording_points_to_method(tmp_path):
    cli(tmp_path, "connect", "--apply")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    block = text.split("<!-- agx-goalkit:start -->", 1)[1].split("<!-- agx-goalkit:end -->", 1)[0]
    assert "记住" in block and "记得" in block
    assert "不要只记进会话记忆" in block
    assert ENFORCE_RELATIVE in block
    for intent in ("read", "diagnose", "auto"):
        data = context(tmp_path, "--intent", intent)
        assert "references/enforce.md" in data["next"], (intent, data["next"])
        assert "不要只记进会话记忆" in data["next"], (intent, data["next"])


def test_method_merges_evidence_across_files():
    text = (ROOT / "skills/agx-goal-knowledge/references/enforce.md").read_text(encoding="utf-8")
    section = text.split("## 1. 找出类别", 1)[1].split("## 2.", 1)[0]
    assert "跨文件合并计数" in section
    assert "只改其中一处的修复也算该类的证据" in section
    assert "不要因为每个文件单独看都不满足门槛，就否认定性" in section


def test_method_remember_runs_history_first():
    text = (ROOT / "skills/agx-goal-knowledge/references/enforce.md").read_text(encoding="utf-8")
    section = text.split("## 1. 找出类别", 1)[1].split("## 3.", 1)[0]
    assert "报告时列进同一类" in section


def test_method_remember_collects_history_evidence_first():
    text = (ROOT / "skills/agx-goal-knowledge/references/enforce.md").read_text(encoding="utf-8")
    section = text.split("## 1. 找出类别", 1)[1].split("## 3.", 1)[0]
    assert "先跑 retro history 拿提交号再提落点" in section
    assert "至少带一处提交号" in section


def test_method_executes_agreed_landing_without_reasking():
    text = (ROOT / "skills/agx-goal-knowledge/references/enforce.md").read_text(encoding="utf-8")
    section = text.split("## 3. 先给用户看", 1)[1].split("## 4.", 1)[0]
    assert "报告已列明的完整落点（含规则表、跑 rules check）直接执行，不再逐项重复提问" in section
    assert "落点实质超出报告内容时才停下来问" in section


def test_method_stops_without_consent():
    text = (ROOT / "skills/agx-goal-knowledge/references/enforce.md").read_text(encoding="utf-8")
    section = text.split("## 3. 先给用户看", 1)[1].split("## 4.", 1)[0]
    assert "问不到时" in section
    assert "停在报告" in section
