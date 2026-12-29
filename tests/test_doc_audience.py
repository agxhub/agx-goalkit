"""Documents are split by reader: people, agents, or both. Style advice never becomes a gate."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
FLOW = SKILLS / "agx-goal-flow/scripts/agx_flow.py"
WRITE = SKILLS / "agx-goal-write"
SKILL = WRITE / "SKILL.md"
RULES = WRITE / "references/human-writing.md"
VERSION = "2.7.3"
WRITE_ROUTE = (
    "先定读者：给人看、给 AI 看，还是两者都看；给人看的写完按技能里的清单改一遍。"
    "只写用户要的那份文档，不建项、不推进台账。"
)


def read(path):
    return path.read_text(encoding="utf-8")


def section(text, heading):
    assert text.count("\n" + heading + "\n") == 1, heading
    level = heading.split(" ", 1)[0]
    body = text.split("\n" + heading + "\n", 1)[1]
    return re.split(r"\n#{1,%d} " % len(level), body, maxsplit=1)[0]


def run(repo, *args, engine=FLOW, expected=0):
    result = subprocess.run(
        [sys.executable, str(engine), *args], cwd=str(repo), capture_output=True, text=True, encoding="utf-8"
    )
    assert result.returncode == expected, result.stdout + result.stderr
    return result.stdout + result.stderr


def context(repo, *args):
    return json.loads(run(repo, "context", "--json", *args))


def reader_rows():
    rows = {}
    for line in section(read(SKILL), "## 先定读者").splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if line.startswith("| ") and len(cells) == 3 and cells[0] in ("给人看", "给 AI 看", "两者都看"):
            rows[cells[0]] = cells[1]
    return rows


# --- FR-1 -------------------------------------------------------------------


def test_audience_table_covers_outputs():
    rows = reader_rows()
    assert set(rows) == {"给人看", "给 AI 看", "两者都看"}
    expected = {
        "给人看": ("技术调研报告", "竞品调研报告", "`proposal.md`", "审查报告", "README", "发布说明", "合并请求正文"),
        "给 AI 看": ("子规划", "单份 plan", "`meta.md`", "`source_notes.md`", "`SKILL.md`", "`AGENTS.md`"),
        "两者都看": ("`brief.md`", "主规划", "`gap_analysis.md`", "模块总结", "提交说明"),
    }
    for reader, outputs in expected.items():
        for output in outputs:
            assert output in rows[reader], (reader, output)
            assert all(output not in rows[other] for other in rows if other != reader), output


def test_reader_priority_is_explicit():
    text = section(read(SKILL), "## 先定读者")
    order = [text.index(needle) for needle in ("用户当场说", "上表", "按给人看处理")]
    assert order == sorted(order)
    assert "拆成" in text


# --- FR-2 -------------------------------------------------------------------


def test_human_rules_cover_chinese_and_english():
    text = read(RULES)
    common = section(text, "## 中英文都有的毛病")
    for needle in ("段尾", "凑", "加粗", "标题", "聊天", "引导"):
        assert needle in common, needle
    chinese = section(text, "## 中文里常见的")
    for needle in ("值得注意的是", "综上所述", "赋能", "闭环", "不是", "而是", "破折号"):
        assert needle in chinese, needle
    english = section(text, "## 英文里常见的")
    for needle in ("crucial", "Additionally", "serves as", "not just"):
        assert needle in english, needle
    assert "## 什么时候不改" in text


def test_human_rules_lay_out_research_reports():
    text = read(RULES)
    technical = section(text, "### 技术调研报告")
    competitor = section(text, "### 竞品调研报告")
    for body in (technical, competitor):
        assert "结论" in body and "没核实" in body and "底稿" in body
    assert "访问日期" in competitor and "版本" in technical


def test_protected_content_is_listed():
    text = section(read(RULES), "## 不能动的内容")
    for needle in ("引文", "数字", "日期", "`E-`", "`G-`", "`FR-`", "`AC-`", "`Q-`", "`Verdict:`", "代码", "路径",
                   "把握程度", "截止时间"):
        assert needle in text, needle
    assert "human-writing.md" in read(SKILL) and "原样保留" in read(SKILL)


# --- FR-3 -------------------------------------------------------------------


def test_agent_docs_are_not_polished():
    text = section(read(SKILL), "## 给 AI 看的怎么写")
    assert "不润色" in text
    for needle in ("字段", "编号", "路径", "命令"):
        assert needle in text, needle


# --- FR-4 -------------------------------------------------------------------


def test_description_triggers_on_document_requests():
    line = next(row for row in read(SKILL).splitlines() if row.startswith("description: "))
    value = line[len("description: "):]
    assert value.startswith("Use when")
    for needle in ("research report", "competitor analysis", "README", "写一份调研报告", "写竞品分析", "写发布说明",
                   "AI 味太重", "agx-goal-flow", "agx-goal-commit", "不用于"):
        assert needle in value, needle
    assert ": " not in value and " #" not in value


def test_write_route_is_read_only(tmp_path):
    data = context(tmp_path, "--intent", "write")
    assert (data["skill"], data["lane"], data["next"]) == ("agx-goal-write", None, WRITE_ROUTE)
    assert "尚未 init" not in run(tmp_path, "context", "--intent", "write")
    assert not list(tmp_path.iterdir())


def test_blocked_item_does_not_divert_writing(tmp_path):
    run(tmp_path, "start", "--topic", "demo", "--size", "M")
    run(tmp_path, "advance", "--topic", "demo", "--blocked", "wait")
    assert context(tmp_path, "--intent", "write", "--topic", "demo")["skill"] == "agx-goal-write"
    assert context(tmp_path, "--intent", "fix", "--small")["skill"] == "agx-goal-resume"


def test_connected_project_gets_write_skill(tmp_path):
    run(tmp_path, "connect", "--apply")
    local = tmp_path / ".agents/skills/agx-goal-write"
    for name in ("SKILL.md", "references/human-writing.md", "scripts/agx_flow.py"):
        assert read(local / name) == read(WRITE / name)
    rules = read(tmp_path / "AGENTS.md")
    assert "`--intent write`" in rules and "review, write, commit" in rules
    out = run(tmp_path, "context", "--intent", "write", engine=local / "scripts/agx_flow.py")
    assert "agx-goal-write" in out


def test_upgrade_from_six_skill_connection(tmp_path):
    run(tmp_path, "connect", "--apply")
    shutil.rmtree(str(tmp_path / ".agents/skills/agx-goal-write"))
    lock = tmp_path / ".rdflow/portable.json"
    record = json.loads(read(lock))
    record["version"] = "2.6.0"
    record["files"] = {name: value for name, value in record["files"].items() if "/agx-goal-write/" not in name}
    lock.write_text(json.dumps(record), encoding="utf-8")
    run(tmp_path, "connect", "--check", expected=2)
    run(tmp_path, "connect", "--apply")
    run(tmp_path, "connect", "--check")
    assert (tmp_path / ".agents/skills/agx-goal-write/SKILL.md").is_file()


# --- FR-5 -------------------------------------------------------------------


@pytest.mark.parametrize("name", [
    "agx-goal-flow/SKILL.md",
    "agx-goal-flow/references/01-clarify.md",
    "agx-goal-flow/references/02-research.md",
    "agx-goal-flow/references/03-plan.md",
    "agx-goal-flow/references/07-ship.md",
    "agx-goal-review/SKILL.md",
    "agx-goal-review/references/review.md",
    "agx-goal-knowledge/SKILL.md",
])
def test_stage_docs_point_to_write_skill(name):
    assert "agx-goal-write" in read(SKILLS / name)


# --- FR-6 -------------------------------------------------------------------


def test_rules_do_not_depend_on_other_plugins():
    assert "不需要安装" in read(SKILL)
    for path in (SKILL, RULES):
        assert not re.search(r"npx |https?://|~/\.|plugins?/", read(path)), path.name


def test_style_never_blocks_a_gate(tmp_path):
    run(tmp_path, "start", "--topic", "demo", "--size", "M")
    brief = tmp_path / "research/demo/brief.md"
    filler = "值得注意的是，这不仅是一次升级，更是一场变革——综上所述，它将全面赋能业务闭环。"
    brief.write_text(re.sub(r"<待填[^>]*>", filler, read(brief)), encoding="utf-8")
    assert "阶段 2 调研" in run(tmp_path, "advance", "--topic", "demo")


# --- FR-7 -------------------------------------------------------------------


def test_release_metadata_2_7_0():
    skills = sorted(SKILLS.glob("*/SKILL.md"))
    assert len(skills) == 7
    for skill in skills:
        assert read(skill).count('version: "%s"' % VERSION) == 2, skill
    for manifest in (".cursor-plugin/plugin.json", ".claude-plugin/plugin.json"):
        assert json.loads(read(ROOT / manifest))["version"] == VERSION, manifest
    changelog = read(ROOT / "CHANGELOG.md")
    assert changelog.index("## 2.7.3") < changelog.index("## 2.7.2") < changelog.index("## 2.6.0")
    assert "agx-goal-write" in changelog.split("## 2.6.0", 1)[0]


def test_docs_count_seven_skills():
    documents = [ROOT / "README.md", ROOT / "README.en.md", *sorted(SKILLS.glob("*/SKILL.md")),
                 *sorted((SKILLS / "agx-goal-flow/references").glob("*.md"))]
    for path in documents:
        assert not re.search(r"六个技能|六技能|另外五个|[Ss]ix skills|all six|Five sibling", read(path)), path
    for path in (ROOT / "README.md", ROOT / "README.en.md", SKILLS / "agx-goal-flow/references/quickstart-en.md"):
        assert "agx-goal-write" in read(path), path
    assert "给人看" in read(SKILLS / "agx-goal-flow/references/faq.md")
