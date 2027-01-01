"""Method practices: stage references carry the new root-cause, refactor, and design anchors."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IMPLEMENT = ROOT / "skills/agx-goal-flow/references/04-implement.md"


def read(path):
    return path.read_text(encoding="utf-8")


def section_between(text, start, end):
    start_idx = text.index(start)
    end_idx = text.index(end, start_idx + len(start))
    return text[start_idx:end_idx]


def test_root_cause_premise_check():
    text = read(IMPLEMENT)
    section = section_between(text, "## 查问题：先找根因", "## 不越界")
    assert "共同前提" in section
    assert "证伪" in section


def test_root_cause_state_legality_and_siblings():
    text = read(IMPLEMENT)
    section = section_between(text, "## 查问题：先找根因", "## 不越界")
    assert "状态是否合法" in section
    assert "同类一起修" in section


def test_refactor_pins_behavior_first():
    text = read(IMPLEMENT)
    section = section_between(text, "## 每个功能点的循环", "### 先写了代码怎么办")
    assert "重构先钉住现有行为" in section


def test_test_quality_two_hypothetical_changes():
    text = read(IMPLEMENT)
    section = section_between(text, "## 每个功能点的循环", "### 先写了代码怎么办")
    assert "两种假想改动" in section


def test_batch_change_rerunnable_script():
    text = read(IMPLEMENT)
    section = section_between(text, "## 每个功能点的循环", "### 先写了代码怎么办")
    assert "批量改动先写可重跑的脚本" in section


def test_visual_restructure_baseline_first():
    text = read(IMPLEMENT)
    section = section_between(text, "### 前端设计与页面端到端验收", "### 这些念头出现时，停下")
    assert "视觉重构先截基线" in section


def test_subagent_summarizes_large_output():
    text = read(IMPLEMENT)
    section = section_between(text, "## 三种做法", "## 冻结、受阻、续跑")
    assert "归纳" in section
