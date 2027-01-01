"""Retro history: read-only leads from commit history, plus the proposal level table."""

import importlib.util
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
SCRIPTS = FLOW.parent
SPEC = importlib.util.spec_from_file_location("flow_for_retro_history_tests", FLOW)
flow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flow)


def call(repo, *args, expected=0):
    code, out = flow._call([*args, "--repo", str(repo)])
    assert code == expected, out
    return out


def git(repo, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=str(repo), check=True, capture_output=True)


def make_repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Tester")
    git(tmp_path, "config", "user.email", "tester@example.org")
    (tmp_path / "README.md").write_text("seed\n", encoding="utf-8")
    git(tmp_path, "add", "README.md")
    git(tmp_path, "commit", "-q", "-m", "chore: seed")
    call(tmp_path, "init", "--signer", "Tester")
    return tmp_path


def commit_file(repo, name, text, subject):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", subject)


def record_events(repo, count, summary="gate keeps failing on missing evidence"):
    for _ in range(count):
        call(repo, "events", "record", "--code", "gate_failed", "--summary", summary)


def test_repeat_fix_files(tmp_path):
    repo = make_repo(tmp_path)
    commit_file(repo, "app/a.py", "x = 1\n", "fix: first repair")
    commit_file(repo, "app/a.py", "x = 2\n", "fix(app): second repair")
    commit_file(repo, "app/b.py", "y = 1\n", "fix: only once")
    data = json.loads(call(repo, "retro", "history", "--json"))
    assert data["v"] == 1
    rows = {row["file"]: row for row in data["repeat_fix_files"]}
    assert rows["app/a.py"]["count"] == 2
    assert len(rows["app/a.py"]["commits"]) == 2
    assert "app/b.py" not in rows


def test_reverts(tmp_path):
    repo = make_repo(tmp_path)
    commit_file(repo, "app/a.py", "x = 1\n", 'Revert "feat: add a"')
    commit_file(repo, "app/a.py", "x = 2\n", "revert(core): drop the change")
    data = json.loads(call(repo, "retro", "history", "--json"))
    subjects = [row["subject"] for row in data["reverts"]]
    assert any(subject.startswith("Revert") for subject in subjects)
    assert any(subject.startswith("revert(core):") for subject in subjects)
    assert len(data["reverts"]) == 2


def test_skipped_paths(tmp_path):
    repo = make_repo(tmp_path)
    for index in (1, 2):
        commit_file(repo, ".cursor/plans/demo.plan.md", "plan %d\n" % index, "fix: plan tweak %d" % index)
        commit_file(repo, ".rdflow/state.json", "{\"n\": %d}\n" % index, "fix: state tweak %d" % index)
        commit_file(repo, "CHANGELOG.md", "notes %d\n" % index, "fix: notes tweak %d" % index)
    data = json.loads(call(repo, "retro", "history", "--json"))
    files = {row["file"] for row in data["repeat_fix_files"]}
    assert files == set(), data


def test_history_is_readonly(tmp_path):
    repo = make_repo(tmp_path)
    commit_file(repo, "app/a.py", "x = 1\n", "fix: first repair")
    commit_file(repo, "app/a.py", "x = 2\n", "fix: second repair")
    before = subprocess.run(
        ["git", "status", "--porcelain"], cwd=str(repo), capture_output=True, text=True, encoding="utf-8"
    ).stdout
    call(repo, "retro", "history")
    call(repo, "retro", "history", "--json")
    after = subprocess.run(
        ["git", "status", "--porcelain"], cwd=str(repo), capture_output=True, text=True, encoding="utf-8"
    ).stdout
    assert before == after


def commit_many(repo, mapping, subject):
    for name, text in mapping.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", subject)
    return subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=str(repo), capture_output=True, text=True, encoding="utf-8"
    ).stdout.strip()


def test_history_trajectory_candidates_merge_across_files(tmp_path):
    repo = make_repo(tmp_path)
    commit_many(repo, {
        "src/a.txt": "LEVEL = 10\n",
        "src/b.json": '{"level_ms": 10000}\n',
        "src/c.txt": "level = 10\n",
    }, "feat: seed levels")
    raised = commit_many(repo, {"src/a.txt": "LEVEL = 20\n"}, "feat: raise level")
    scaled = commit_many(repo, {"src/b.json": '{"level_ms": 20000}\n'}, "fix: scaled copy caught up")
    single = commit_many(repo, {"src/c.txt": "level = 20\n"}, "fix: third copy caught up")
    out = call(repo, "retro", "history")
    assert "跨文件" in out and "轨迹" in out, out
    section = out.split("跨文件", 1)[1]
    for name in ("src/a.txt", "src/b.json", "src/c.txt"):
        assert name in section, section
    for sha in (raised, scaled, single):
        assert sha in section, (sha, section)
    data = json.loads(call(repo, "retro", "history", "--json"))
    groups = data["trajectory_candidates"]
    assert len(groups) == 1
    assert set(groups[0]["files"]) == {"src/a.txt", "src/b.json", "src/c.txt"}
    assert {row["sha"] for row in groups[0]["commits"]} == {raised, scaled, single}


def test_history_trajectory_lists_every_matching_transition(tmp_path):
    repo = make_repo(tmp_path)
    commit_many(repo, {"src/x.txt": "LEVEL = 10\n", "src/y.txt": "level = 10\n"}, "feat: seed levels")
    x_first = commit_many(repo, {"src/x.txt": "LEVEL = 20\n"}, "feat: raise x first step")
    y_first = commit_many(repo, {"src/y.txt": "level = 20\n"}, "fix: y catches up first step")
    x_second = commit_many(repo, {"src/x.txt": "LEVEL = 30\n"}, "feat: raise x second step")
    y_second = commit_many(repo, {"src/y.txt": "level = 30\n"}, "fix: y catches up second step")
    data = json.loads(call(repo, "retro", "history", "--json"))
    groups = data["trajectory_candidates"]
    assert len(groups) == 1
    assert set(groups[0]["files"]) == {"src/x.txt", "src/y.txt"}
    commits = groups[0]["commits"]
    assert {row["sha"] for row in commits} == {x_first, y_first, x_second, y_second}
    assert [row["sha"] for row in commits if row["file"] == "src/x.txt"] == [x_first, x_second]
    assert [row["sha"] for row in commits if row["file"] == "src/y.txt"] == [y_first, y_second]


def test_proposal_has_level_table(tmp_path):
    repo = make_repo(tmp_path)
    record_events(repo, 2)
    call(repo, "retro", "propose", "--window", "0")
    text = (repo / ".rdflow/local/retro-proposal.md").read_text(encoding="utf-8")
    assert "## 落点选择" in text
    assert "| 指纹 | 选定层级 | 执行物 | 为什么不能更高 |" in text
    # Proposal has a fingerprint row under the level table.
    level_section = text.split("## 落点选择", 1)[1].split("## 建议执行的沉淀命令", 1)[0]
    assert "structure、check、test、text" in level_section
    assert "| " in level_section and " |  |  |  |" in level_section


def test_proposal_without_cluster(tmp_path):
    repo = make_repo(tmp_path)
    call(repo, "retro", "propose", "--window", "0")
    text = (repo / ".rdflow/local/retro-proposal.md").read_text(encoding="utf-8")
    assert "## 落点选择" in text
    assert "暂无：没有达到阈值的聚类。" in text
