"""Offline installation and hand-off contracts; exercise the actual executables."""

import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path("agx-goal-flow/scripts/agx_flow.py")
FLOW = ROOT / "skills" / ENGINE
LOCAL = Path(".agents/skills") / ENGINE


def cli(repo, *args, entry=FLOW, expected=0):
    result = subprocess.run(
        [sys.executable, str(entry), *args], cwd=repo, capture_output=True, text=True, encoding="utf-8"
    )
    assert result.returncode == expected, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    return result.stdout + result.stderr


def context(repo, *args, entry=FLOW):
    return json.loads(cli(repo, "context", "--json", *args, entry=entry))


def test_move(tmp_path):
    repo = tmp_path / "有空格 repo"
    repo.mkdir()
    old = b"# Team rules\r\nKeep exactly.\r\n"
    (repo / "AGENTS.md").write_bytes(old)
    (repo / "README.md").write_text("example", encoding="utf-8")
    targets = ["--target", "claude", "--target", "gemini", "--target", "copilot", "--target", "cursor"]
    assert "AGENTS.md" in cli(tmp_path, "connect", "--repo", str(repo), *targets)
    assert not (repo / ".rdflow").exists()
    cli(repo, "connect", "--check", expected=2)
    assert not (repo / LOCAL).exists()
    cli(repo, "connect", "--apply", *targets)
    assert (repo / "AGENTS.md").read_bytes().startswith(old)
    assert (repo / "AGENTS.md").read_text(encoding="utf-8").count("<!-- agx-goalkit:start -->") == 1
    for adapter in ["CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md", ".cursor/rules/agx-goalkit.mdc"]:
        assert "AGENTS.md" in (repo / adapter).read_text(encoding="utf-8")
    assert (repo / ".cursor/rules/agx-goalkit.mdc").read_text(encoding="utf-8").startswith("---\n")
    assert len(list((repo / ".agents/skills").glob("*/SKILL.md"))) == 6
    assert all(p.suffix in (".py", ".md") for p in (repo / ".agents").rglob("*") if p.is_file())
    assert not (repo / ".rdflow/config.json").exists()
    profile = repo / ".rdflow/project.json"
    assert "README.md" in json.loads(profile.read_text(encoding="utf-8"))["entrypoints"]
    profile.write_text('{"v":1,"entrypoints":[],"checks":[]}', encoding="utf-8")
    before = {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    cli(repo, "connect", "--apply")
    assert before == {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    moved = repo.rename(tmp_path / "another place")
    cli(moved, "connect", "--check", entry=LOCAL)
    assert context(moved, "--intent", "feature", entry=LOCAL)["lane"] == "M"
    forward = ".agents/skills/agx-goal-review/scripts/agx_flow.py"
    assert context(moved, "--intent", "review", entry=forward)["skill"] == "agx-goal-review"
    assert not list(moved.rglob("*.pyc"))
    assert str(ROOT) not in (moved / "AGENTS.md").read_text(encoding="utf-8")
    cli(moved, "init", entry=LOCAL)
    assert context(moved, entry=LOCAL)["initialized"]
    assert (moved / ".rdflow/project.json").read_bytes() == before[Path(".rdflow/project.json")]


def test_conflict(tmp_path):
    cli(tmp_path, "connect", "--apply")
    custom = tmp_path / LOCAL
    custom.write_text("# my edits", encoding="utf-8")
    cli(tmp_path, "connect", "--check", expected=2)
    cli(tmp_path, "connect", "--apply", "--target", "claude", expected=2)
    assert custom.read_text(encoding="utf-8") == "# my edits"
    assert not (tmp_path / "CLAUDE.md").exists()
    custom.write_bytes(FLOW.read_bytes())
    rules = tmp_path / "AGENTS.md"
    hand_edit = rules.read_text(encoding="utf-8").replace("<!-- agx-goalkit:start -->", "<!-- agx-goalkit:start -->\ncustom")
    rules.write_text(hand_edit, encoding="utf-8")
    cli(tmp_path, "connect", "--apply", expected=2)
    assert rules.read_text(encoding="utf-8") == hand_edit
    rules.write_text("<!-- agx-goalkit:start -->", encoding="utf-8")
    cli(tmp_path, "connect", "--apply", expected=2)
    assert rules.read_text(encoding="utf-8") == "<!-- agx-goalkit:start -->"


def test_foreign_and_linked_targets(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    other = tmp_path / "other"
    other.mkdir()
    (repo / ".agents").symlink_to(other, target_is_directory=True)
    cli(repo, "connect", "--apply", expected=2)
    assert not list(other.iterdir())
    assert not (repo / "AGENTS.md").exists()
    (repo / ".agents").unlink()
    (repo / LOCAL).parent.mkdir(parents=True)
    (repo / LOCAL).write_text("foreign", encoding="utf-8")
    cli(repo, "connect", "--apply", expected=2)
    assert (repo / LOCAL).read_text(encoding="utf-8") == "foreign"
    assert not (repo / ".rdflow").exists()


@pytest.mark.parametrize("args, lane, skill", [
    (["read"], None, None),
    (["diagnose"], None, None),
    (["fix", "--small"], "S", "agx-goal-fix"),
    (["fix"], "B", "agx-goal-fix"),
    (["fix", "--small", "--risk", "recurring"], "B", "agx-goal-fix"),
    (["fix", "--small", "--risk", "critical"], "B", "agx-goal-fix"),
    (["fix", "--small", "--risk", "contract"], "M", "agx-goal-flow"),
    (["feature", "--risk", "multi"], "L", "agx-goal-flow"),
    (["review"], None, "agx-goal-review"),
    (["commit"], None, "agx-goal-commit"),
    (["learn"], None, "agx-goal-knowledge"),
])
def test_routing(tmp_path, args, lane, skill):
    data = context(tmp_path, "--intent", *args)
    assert (data["lane"], data["skill"]) == (lane, skill)
    assert data["next"]
    assert not list(tmp_path.iterdir())


def test_resume_priority(tmp_path):
    for name in ("work-one", "work-two"):
        cli(tmp_path, "start", "--topic", name, "--size", "M")
    data = context(tmp_path)
    assert data["topic"] is None and "--topic" in data["next"]
    assert context(tmp_path, "--topic", "work-one")["stage"] == "clarify"
    cli(tmp_path, "advance", "--topic", "work-two", "--blocked", "needs decision")
    assert context(tmp_path, "--intent", "fix", "--small")["skill"] == "agx-goal-resume"
    assert context(tmp_path, "--intent", "diagnose")["skill"] is None
    cli(tmp_path, "context", "--topic", "../oops", expected=2)


def test_scope(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    cli(tmp_path, "init")
    checks = [
        {"name": "ledger", "scope": ["src/pay/**"], "command": "echo SHOULD_NOT_RUN > touched"},
        {"name": "other", "scope": ["src/mail/**"], "command": "echo other"},
    ]
    (tmp_path / ".rdflow/project.json").write_text(json.dumps({"v": 1, "entrypoints": [], "checks": checks}), encoding="utf-8")
    control = tmp_path / "code-summaries"
    control.mkdir()
    modules = [
        {"id": key, "name": key, "roots": [base], "shared_paths": ["common.py"],
         "summary_path": "code-summaries/modules/%s.md" % key, "mapping_revision": 1}
        for key, base in [("all", "."), ("pay", "src/pay")]
    ]
    (control / "registry.json").write_text(json.dumps({"schema_version": 1, "layout": "centralized", "modules": modules}), encoding="utf-8")
    (control / "modules").mkdir()
    for key in ("all", "pay"):
        (control / "modules" / (key + ".md")).write_text("# " + key, encoding="utf-8")
    data = context(tmp_path, "--path", "src/pay/logic.py", "--intent", "review")
    assert [row["name"] for row in data["checks"]] == ["ledger"]
    assert [row["id"] for row in data["summaries"]] == ["pay"]
    assert {row["id"] for row in context(tmp_path, "--path", "common.py")["summaries"]} == {"all", "pay"}
    assert not (tmp_path / "touched").exists()
    cli(tmp_path, "context", "--path", "../other", expected=2)
    (tmp_path / ".rdflow/project.json").write_text('{"v":1,"checks":[{}]}', encoding="utf-8")
    cli(tmp_path, "context", expected=2)


def test_manifest():
    manifests = [ROOT / item / "plugin.json" for item in (".cursor-plugin", ".claude-plugin")]
    assert all(p.is_file() for p in manifests)
    for path in manifests:
        plugin = json.loads(path.read_text(encoding="utf-8"))
        assert plugin["name"] == "agx-goalkit"
        assert (ROOT / plugin["skills"]).resolve() == ROOT / "skills"
        for skill in (ROOT / "skills").glob("*/SKILL.md"):
            body = skill.read_text(encoding="utf-8")
            assert body.count('version: "%s"' % plugin["version"]) == 2
            assert "description: Use when" in body
            assert "context" in body[:1800]
    assert len((ROOT / "skills" / ENGINE.parent.parent / "SKILL.md").read_text(encoding="utf-8").splitlines()) < 180


def test_connected_self_test(tmp_path):
    cli(tmp_path, "connect", "--apply")
    output = cli(tmp_path, "self-test", entry=tmp_path / LOCAL)
    assert "失败 0 项" in output
    assert "plugin.json 存在" not in output
