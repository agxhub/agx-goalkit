"""2.6.0 release: trigger-eval entry, extended offline scenarios, version metadata and docs sync."""

import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
FAMILY = {
    "agx-goal-flow",
    "agx-goal-fix",
    "agx-goal-commit",
    "agx-goal-review",
    "agx-goal-resume",
    "agx-goal-knowledge",
    "agx-goal-write",
}
BANNED_MODULES = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "requests", "httpx", "aiohttp"}


def read(path):
    return path.read_text(encoding="utf-8")


def run(*args, timeout=300):
    result = subprocess.run(
        [sys.executable, *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", timeout=timeout
    )
    return result.returncode, (result.stdout or "") + (result.stderr or "")


def in_order(text, *needles):
    positions = [text.index(needle) for needle in needles]
    assert positions == sorted(positions), needles


def test_trigger_eval_dry_run_dataset_and_report(tmp_path):
    out_path = tmp_path / "trigger-dry.json"
    code, out = run("evals/run_trigger_evals.py", "--dry-run", "--json-out", str(out_path))
    assert code == 0, out
    report = json.loads(read(out_path))
    assert report["ok"] is True and report["errors"] == []
    assert report["total"] >= 20 and report["total_cases"] == report["total"]
    assert report["negative"] >= 5
    assert set(report["covered_skills"]) == FAMILY
    cases = report["cases"]
    assert len(cases) == report["total"]
    assert len({case["id"] for case in cases}) == len(cases)
    assert {case["expected_skill"] for case in cases if case["expected_skill"]} == FAMILY
    assert sum(1 for case in cases if case.get("kind") == "negative") >= 5
    assert all(case.get("expected_skill") is None for case in cases if case.get("kind") == "negative")
    assert all(case.get("lang") in ("zh", "en") for case in cases)
    code, out = run("evals/run_trigger_evals.py", "--list")
    assert code == 0, out
    assert "flow-01" in out and "negative-01" in out


def test_run_evals_new_scenarios_and_json_out(tmp_path):
    for name in ("team-pack", "failure-retro"):
        code, out = run("evals/run_evals.py", "--only", name, timeout=180)
        assert code == 0, out
        assert name in out and "失败 0 项" in out, out
    out_path = tmp_path / "evals-summary.json"
    code, out = run("evals/run_evals.py", "--json-out", str(out_path), timeout=300)
    assert code == 0, out
    assert "11 个场景" in out and "151 项检查" in out and "失败 0 项" in out, out
    report = json.loads(read(out_path))
    assert report["v"] == 1
    assert report["total_scenarios"] == 11
    assert report["total_checks"] == 151
    assert report["total_failed"] == 0
    names = [row["name"] for row in report["scenarios"]]
    assert "team-pack" in names and "failure-retro" in names
    assert all(row["passed"] and row["failed"] == 0 for row in report["scenarios"])


def test_release_metadata_and_changelog_2_6_0():
    skill_paths = sorted(SKILLS.glob("*/SKILL.md"))
    assert {path.parent.name for path in skill_paths} == FAMILY
    for skill in skill_paths:
        assert read(skill).count('version: "2.7.0"') == 2, skill
    for manifest in (".cursor-plugin/plugin.json", ".claude-plugin/plugin.json"):
        assert json.loads(read(ROOT / manifest))["version"] == "2.7.0", manifest
    in_order(read(ROOT / "CHANGELOG.md"), "## 2.6.0", "## 2.5.0")


def test_docs_sync_for_2_6_0():
    readme = read(ROOT / "README.md")
    readme_en = read(ROOT / "README.en.md")
    faq = read(SKILLS / "agx-goal-flow/references/faq.md")
    for text in (readme, readme_en, faq):
        assert "events" in text
        assert "connect --pack" in text
        assert "retro" in text
    assert "11 个场景" in readme and "151 项检查" in readme
    assert "11 scenarios with 151 checks" in readme_en
    assert "团队共享包" in faq
    assert "离线复盘 `retro` 会不会自动改代码或放宽过门校验？" in faq
    assert "retro export-pack" in read(SKILLS / "agx-goal-knowledge/SKILL.md")
    assert "connect --pack" in read(SKILLS / "agx-goal-knowledge/SKILL.md")


def test_eval_scripts_use_stdlib_only_no_network():
    for rel in ("evals/run_evals.py", "evals/run_trigger_evals.py"):
        source = read(ROOT / rel)
        assert "removeprefix" not in source and "removesuffix" not in source, rel
        imported = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported.update(item.name.split(".")[0] for item in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        assert not imported & BANNED_MODULES, (rel, imported & BANNED_MODULES)
    code, out = run("skills/agx-goal-flow/scripts/agx_flow.py", "self-test", timeout=180)
    assert code == 0, out
    assert "失败 0 项" in out, out
