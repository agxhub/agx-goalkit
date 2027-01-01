"""Review by proof: blast-radius checks and reproduction evidence in the review reference."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "skills/agx-goal-review/references/review.md"
SKILL = ROOT / "skills/agx-goal-review/SKILL.md"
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


def test_blast_radius_section():
    text = read(REVIEW)
    assert "## 改动之外的破坏" in text
    section = section_between(text, "## 改动之外的破坏", "## 报告")
    assert "调用方" in section
    assert "共享状态" in section
    assert "数据与回滚" in section


def test_key_facts_rechecked():
    text = read(REVIEW)
    assert "## 改动之外的破坏" in text
    section = section_between(text, "## 改动之外的破坏", "## 报告")
    assert "关键事实复核" in section
    assert "复跑证据" in section


def test_findings_require_reproduction():
    text = read(REVIEW)
    assert "先跑出来再写" in text
    assert "存疑（未跑出来）" in text
    report = section_between(text, "## 报告", "## 修复循环")
    findings = section_between(report, "### 发现", "### 做得好的地方")
    assert "复现" in findings


def test_reader_load_in_maintainability():
    text = read(REVIEW)
    section = section_between(text, "## 第二步：代码质量", "## 改动之外的破坏")
    maintainability = [line for line in section.splitlines() if line.startswith("| 可维护性 |")][0]
    assert "读者负担" in maintainability


def test_tests_judged_by_behavior():
    text = read(REVIEW)
    section = section_between(text, "## 第二步：代码质量", "## 改动之外的破坏")
    tests_row = [line for line in section.splitlines() if line.startswith("| 测试 |") and "新行为有没有测试" in line][0]
    assert "两种假想改动" in tests_row


def test_review_route_points_to_proof_sections(tmp_path):
    data = context(tmp_path, "--intent", "review")
    assert "review.md" in data["next"], data["next"]
    assert "改动之外的破坏" in data["next"], data["next"]


def test_skill_step_requires_reproduction():
    text = read(SKILL)
    section = section_between(text, "### 3. 代码质量", "### 4. 写报告")
    assert "先实际复现再写" in section


def test_connected_block_requires_reproduction(tmp_path):
    cli(tmp_path, "connect", "--apply")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- agx-goalkit:start -->" in text and "<!-- agx-goalkit:end -->" in text
    block = text.split("<!-- agx-goalkit:start -->", 1)[1].split("<!-- agx-goalkit:end -->", 1)[0]
    assert "先实际复现" in block, block
    assert "改动之外的破坏" in block, block
