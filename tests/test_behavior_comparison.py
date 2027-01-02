"""Behavior comparison: serial runner, method anchors, pruning budget, habit flow."""

import importlib.util
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "evals/run_behavior_evals.py"
METHOD = ROOT / "skills/agx-goal-flow/references/behavior-comparison.md"
KNOWLEDGE = ROOT / "skills/agx-goal-flow/references/08-knowledge.md"
PRUNE_FILES = (
    ROOT / "skills/agx-goal-flow/references/04-implement.md",
    ROOT / "skills/agx-goal-flow/references/07-ship.md",
    ROOT / "skills/agx-goal-review/references/review.md",
    ROOT / "skills/agx-goal-resume/SKILL.md",
)
ANCHOR_TESTS = (
    "tests/test_enforce_routing.py",
    "tests/test_method_practices.py",
    "tests/test_method_routing.py",
    "tests/test_review_by_proof.py",
    "tests/test_app_verification.py",
    "tests/test_numbers_unattended.py",
)
BASELINE_LINES = 787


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


def test_behavior_method_doc():
    text = METHOD.read_text(encoding="utf-8")
    assert "场景怎么写" in text
    assert "怎么跑" in text
    assert "怎么判读" in text


def test_pruning_keeps_anchors():
    for rel in ANCHOR_TESTS:
        path = ROOT / rel
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    done = subprocess.run(
        [sys.executable, "-m", "pytest", *ANCHOR_TESTS, "-q"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_references_net_not_grown():
    total = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in PRUNE_FILES)
    assert total <= BASELINE_LINES, total


def test_authoring_rules_present():
    text = METHOD.read_text(encoding="utf-8")
    assert "改技能正文的规矩" in text
    assert "先有场景再改正文" in text


def test_habits_distillation_section():
    text = KNOWLEDGE.read_text(encoding="utf-8")
    assert "从对话里提炼个人习惯" in text
    assert "确认的才写" in text


def test_prune_must_shrink_lines():
    text = METHOD.read_text(encoding="utf-8")
    assert "行数必须少于原文" in text


def test_habits_no_write_before_confirm():
    text = KNOWLEDGE.read_text(encoding="utf-8")
    assert "没确认之前不许改" in text
