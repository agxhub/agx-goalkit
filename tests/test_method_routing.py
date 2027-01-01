"""Entry routing: context next text points at the implementation and planning methods."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"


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


def test_context_points_to_implement_methods(tmp_path):
    for intent in ("diagnose", "fix", "auto"):
        data = context(tmp_path, "--intent", intent)
        assert "04-implement.md" in data["next"], (intent, data["next"])
    diagnose = context(tmp_path, "--intent", "diagnose")
    assert "01-clarify.md" in diagnose["next"], diagnose["next"]
    auto = context(tmp_path, "--intent", "auto")
    assert "01-clarify.md" in auto["next"], auto["next"]
    feature = context(tmp_path, "--intent", "feature")
    assert "03-plan.md" in feature["next"], feature["next"]
    assert "01-clarify.md" in feature["next"], feature["next"]
    assert "04-implement.md" in feature["next"], feature["next"]


def test_connected_block_points_to_clarify_scoring(tmp_path):
    cli(tmp_path, "connect", "--apply")
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- agx-goalkit:start -->" in text and "<!-- agx-goalkit:end -->" in text
    block = text.split("<!-- agx-goalkit:start -->", 1)[1].split("<!-- agx-goalkit:end -->", 1)[0]
    assert "01-clarify.md" in block, block
    assert "评分落成表" in block, block
