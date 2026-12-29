"""Optional companion skills are routed per stage without becoming hard dependencies."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOW_SKILL = ROOT / "skills/agx-goal-flow/SKILL.md"
RESEARCH = ROOT / "skills/agx-goal-flow/references/02-research.md"
IMPLEMENT = ROOT / "skills/agx-goal-flow/references/04-implement.md"
SHIP = ROOT / "skills/agx-goal-flow/references/07-ship.md"
REVIEW_SKILL = ROOT / "skills/agx-goal-review/SKILL.md"
REVIEW_REF = ROOT / "skills/agx-goal-review/references/review.md"
CREDITS = ROOT / "skills/agx-goal-flow/references/credits.md"
CHANGELOG = ROOT / "CHANGELOG.md"


def read(path):
    return path.read_text(encoding="utf-8")


def section_between(text, start, end):
    start_idx = text.index(start)
    end_idx = text.index(end, start_idx + len(start))
    return text[start_idx:end_idx]


def test_flow_skill_has_companion_routing_table():
    text = read(FLOW_SKILL)
    assert "## 和其他技能一起用" in text
    positions = [text.index("## 阶段"), text.index("## 和其他技能一起用"), text.index("## 其它命令")]
    assert positions == sorted(positions), positions
    companion = section_between(text, "## 和其他技能一起用", "## 其它命令")
    for token in ("find-skills", "web-access", "frontend-design", "agent-browser", "superpowers", "OpenSpec"):
        assert token in companion, token


def test_flow_skill_companion_guardrails():
    text = read(FLOW_SKILL)
    companion = section_between(text, "## 和其他技能一起用", "## 其它命令")
    assert "用户明确同意" in companion
    assert "不传 `-y`" in companion
    assert "不阻塞任何门" in companion or "不阻塞" in companion
    assert "以本族为准" in companion


def test_research_s0_capability_discovery_rules():
    text = read(RESEARCH)
    s0 = section_between(text, "### S0 范围和工具", "### S1 锁定来源")
    assert "find-skills" in s0
    assert "安全审计" in s0
    assert "用户明确同意" in s0
    assert "不传 `-y`" in s0


def test_research_s3_web_trial_rules():
    text = read(RESEARCH)
    s3 = section_between(text, "### S3 核实外部实现或产品行为", "### S4 二手来源")
    assert "web-access" in s3
    assert "sources/" in s3
    assert "不写进 `.rdflow/`" in s3
    assert "只当证据" in s3


def test_implement_frontend_design_guidance():
    text = read(IMPLEMENT)
    assert "### 前端设计与页面端到端验收" in text
    section = section_between(text, "### 前端设计与页面端到端验收", "### 这些念头出现时，停下")
    assert "frontend-design" in section
    assert "不能替代逻辑测试" in section


def test_implement_e2e_verification_fallback():
    text = read(IMPLEMENT)
    section = section_between(text, "### 前端设计与页面端到端验收", "### 这些念头出现时，停下")
    assert "仓库已有可重复 e2e 命令" in section
    assert "agent-browser" in section
    assert "不替代 CI" in section
    assert "页面主流程未跑" in section


def test_review_docs_cover_web_e2e_verification():
    for path in (REVIEW_SKILL, REVIEW_REF):
        text = read(path)
        assert "项目已有" in text and "e2e" in text, path
        assert "agent-browser" in text, path
        assert "未跑" in text or "未运行" in text, path
        assert "不得标为通过" in text, path


def test_review_docs_have_no_install_commands():
    for path in (REVIEW_SKILL, REVIEW_REF):
        text = read(path)
        assert "npx skills" not in text, path
        assert "npm i -g" not in text, path


def test_ship_web_frontend_verification_guidance():
    text = read(SHIP)
    assert "网页前端的预览验收与部署后验证" in text
    assert "e2e" in text
    assert "agent-browser" in text
    assert "--note" in text
    assert "尚未验证" in text


def test_changelog_unreleased_records_companion_routing():
    changelog = read(CHANGELOG)
    section_273 = changelog.split("## 2.7.2", 1)[0]
    assert "## 2.7.3" in section_273
    assert "可选伴随技能路由" in section_273
    assert "公开发布说明定下阅读骨架" in section_273
    section_272 = changelog.split("## 2.7.2", 1)[1].split("## 2.7.1", 1)[0]
    assert "中英并列" in section_272


def test_credits_companion_section_link_resolved():
    credits = read(CREDITS)
    flow = read(FLOW_SKILL)
    assert "和其他技能一起用" in credits
    assert "## 和其他技能一起用" in flow
