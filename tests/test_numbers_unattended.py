"""Performance numbers, diagnosis evidence, PR body, and unattended decision records."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IMPLEMENT = ROOT / "skills/agx-goal-flow/references/04-implement.md"
SHIP = ROOT / "skills/agx-goal-flow/references/07-ship.md"
RESUME = ROOT / "skills/agx-goal-resume/SKILL.md"
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"


def read(path):
    return path.read_text(encoding="utf-8")


def section_between(text, start, end):
    start_idx = text.index(start)
    end_idx = text.index(end, start_idx + len(start))
    return text[start_idx:end_idx]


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


def test_perf_numbers_baseline_rule():
    text = read(IMPLEMENT)
    assert "## 性能数字核对" in text
    section = section_between(text, "## 性能数字核对", "## 说「做完了」之前")
    assert "基线先行" in section
    assert "留或退" in section


def test_diagnosis_evidence_required():
    text = read(IMPLEMENT)
    section = section_between(text, "## 查问题：先找根因", "## 不越界")
    assert "只诊断不修时" in section


def test_pr_body_structure():
    text = read(SHIP)
    assert "## 合并请求正文" in text
    section = section_between(text, "## 合并请求正文", "## 发版")
    for heading in ("做什么", "验证", "风险与回滚", "未验证与残留"):
        assert heading in section, heading


def test_resume_report_order():
    text = read(RESUME)
    section = section_between(text, "## 怎么续跑", "## 受阻：卡住了，等人处理")
    assert "先列等用户决定的事" in section
    assert "第一部分必须是待你决定的事" in section


def test_decision_log_format():
    text = read(RESUME)
    assert "### 无人值守决定记录" in text
    section = text.split("### 无人值守决定记录", 1)[1]
    assert "退出条件" in section
    for token in ("决定", "依据", "回滚", "需用户复核"):
        assert token in section, token
    assert "只写在回复里不算记录" in section
    assert ".rdflow/local/decisions.md" in section


def test_ship_route_points_to_numbers(tmp_path):
    data = context(tmp_path, "--intent", "ship")
    assert "07-ship.md" in data["next"], data["next"]


def test_resume_route_points_to_report_order(tmp_path):
    data = context(tmp_path, "--intent", "resume")
    assert "待你决定的事" in data["next"], data["next"]


def test_connected_block_requires_baseline(tmp_path):
    cli(tmp_path, "connect", "--apply")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- agx-goalkit:start -->" in text and "<!-- agx-goalkit:end -->" in text
    block = text.split("<!-- agx-goalkit:start -->", 1)[1].split("<!-- agx-goalkit:end -->", 1)[0]
    assert "性能数字核对" in block, block
    assert "没测过的不许说快了" in block, block
