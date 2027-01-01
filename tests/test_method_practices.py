"""Method practices: stage references carry the new root-cause, refactor, and design anchors."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IMPLEMENT = ROOT / "skills/agx-goal-flow/references/04-implement.md"
PLAN = ROOT / "skills/agx-goal-flow/references/03-plan.md"
CLARIFY = ROOT / "skills/agx-goal-flow/references/01-clarify.md"
RESEARCH = ROOT / "skills/agx-goal-flow/references/02-research.md"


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


def test_design_checklist_in_plan_ref():
    text = read(PLAN)
    assert "## 设计检查清单" in text
    section = section_between(text, "## 设计检查清单", "## 规模决定 plan 的形态")
    for token in (
        "基本面",
        "领域建模",
        "边界纪律",
        "共享状态",
        "幂等",
        "先迁调用方",
        "先减后加",
        "杠杆",
        "简单优先",
        "读者负担",
    ):
        assert token in section, token


def test_scoring_items_before_comparison():
    clarify = read(CLARIFY)
    plan = read(PLAN)
    scoring = section_between(clarify, "## 给出方案", "## 两次收敛")
    experiment = section_between(plan, "## 规格驱动：一条需求怎么走到底", "## 设计检查清单")
    assert "先定评分项" in scoring
    assert "分叉先实验" in experiment


def test_acceptance_evidence_independent():
    text = read(CLARIFY)
    section = section_between(text, "## 简报怎么写", "用户问题的来源只能是")
    assert "证据来源" in section
    assert "独立于实施者" in section


def test_research_traces_causes_mark_inference():
    text = read(RESEARCH)
    section = section_between(text, "### S2 核对本项目现状", "### S3 核实外部实现或产品行为")
    assert "追原因先看历史" in section
    assert "标「推断」" in section


def test_premise_needs_two_boundary_values():
    text = read(IMPLEMENT)
    section = section_between(text, "## 查问题：先找根因", "## 不越界")
    assert "两个边界取值" in section


def test_scoring_table_required():
    text = read(CLARIFY)
    section = section_between(text, "## 给出方案", "## 两次收敛")
    assert "评分要落成一张表" in section


def test_scoring_table_in_reply():
    text = read(CLARIFY)
    section = section_between(text, "## 给出方案", "## 两次收敛")
    assert "把评分表直接写进回复" in section
