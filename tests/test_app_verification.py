"""App verification: ship-stage guide template and pre-ship run checklist."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "skills/agx-goal-flow/references/app-verification.md"
SHIP = ROOT / "skills/agx-goal-flow/references/07-ship.md"
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"


def read(path):
    return path.read_text(encoding="utf-8")


def test_template_has_required_sections():
    assert TEMPLATE.is_file()
    text = read(TEMPLATE)
    for heading in (
        "## 启动",
        "## 主流程清单",
        "## 数据准备",
        "## 证据留存",
        "## 未覆盖",
        "## 维护",
    ):
        assert heading in text, heading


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


def test_ship_checklist_includes_app_verification():
    text = read(SHIP)
    section = section_between(text, "过门之后，上线前再对着这张清单逐条确认", "## 合并：四个选项")
    assert "应用验证说明已实跑" in section


def test_ship_section_points_to_template():
    text = read(SHIP)
    assert "## 上线前按应用验证说明实跑" in text
    section = section_between(text, "## 上线前按应用验证说明实跑", "## 合并：四个选项")
    assert "先按" in section
    assert "app-verification.md" in section


def test_truth_table_partial_verification_row():
    text = read(SHIP)
    section = section_between(text, "## 说真话", "## 上线记录")
    assert "只验了部分" in section
    assert "未验" in section


def test_connected_block_points_to_verification(tmp_path):
    cli(tmp_path, "connect", "--apply")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- agx-goalkit:start -->" in text and "<!-- agx-goalkit:end -->" in text
    block = text.split("<!-- agx-goalkit:start -->", 1)[1].split("<!-- agx-goalkit:end -->", 1)[0]
    assert "APP-VERIFICATION.md" in block, block
    assert "当场改说明" in block, block


def test_template_maintenance_fixes_doc():
    template = read(TEMPLATE)
    maintenance = template.split("## 维护", 1)[1]
    assert "不需要另外请示" in maintenance
    ship = read(SHIP)
    section = section_between(ship, "## 上线前按应用验证说明实跑", "## 合并：四个选项")
    assert "当场改说明" in section
