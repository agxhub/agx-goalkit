"""Behavior comparison: serial runner cells and serial execution constraints."""

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "evals/run_behavior_evals.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_behavior_evals", RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runner_builds_cells():
    spec = {
        "fixture": "git init -q -b main",
        "prompts": {"1": "第一轮原话甲", "2": "第一轮原话乙", "3": "第一轮原话丙"},
    }
    cells = load_runner().build_cells(spec, "grok")
    assert len(cells) == 12
    keys = ("env", "arm", "scenario", "rep")
    for cell in cells:
        for key in keys:
            assert key in cell, cell
        assert cell["env"] == "grok"
    assert {cell["arm"] for cell in cells} == {"a", "b"}
    assert {str(cell["scenario"]) for cell in cells} == {"1", "2", "3"}
    assert {int(cell["rep"]) for cell in cells} == {1, 2}


def test_runner_is_serial():
    source = RUNNER.read_text(encoding="utf-8")
    assert "ThreadPoolExecutor" not in source
    assert "--gap" in source
    assert "default=20" in source
