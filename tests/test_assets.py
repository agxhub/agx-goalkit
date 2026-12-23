"""From evidence to a reusable project rule, without trusting an agent's prose."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest


FLOW = Path(__file__).resolve().parents[1] / "skills/agx-goal-flow/scripts/agx_flow.py"
SPEC = importlib.util.spec_from_file_location("flow_for_asset_tests", FLOW)
flow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flow)
KEY = "stable-dates"
ID = ("--id", KEY)
FACTS = ("--scope", "billing/**", "--summary", "Use the business calendar", "--why", "Year boundary")
PROMOTE = ("asset", "promote", *ID, "--reviewer", "human", "--run")
SUCCESS = '"%s" -c "assert 6 + 1 == 7"' % sys.executable
FAILED = '"%s" -c "raise SystemExit(9)"' % sys.executable


def call(repo, *args, expected=0):
    code, out = flow._call([*args, "--repo", str(repo)])
    assert code == expected, out
    return out


def data(repo, *args):
    return json.loads(call(repo, *args, "--json"))["assets"]


def record(repo, kind="rule", *extra):
    (repo / "case.md").write_text("date boundary issue")
    call(repo, "asset", "record", *ID, "--kind", kind, *FACTS, "--evidence", "case.md", *extra)


def add(repo, name, text):
    (repo / name).write_text(text)
    call(repo, "asset", "record", *ID, "--evidence", name)


def test_sources(tmp_path):
    record(tmp_path)
    path = tmp_path / ".rdflow/assets/stable-dates.json"
    first = path.read_bytes()
    assert b"date boundary issue" not in first
    call(tmp_path, "asset", "record", *ID, "--evidence", "case.md")
    assert path.read_bytes() == first
    add(tmp_path, "copy.md", "date boundary issue")
    add(tmp_path, "second.md", "new failure")
    assert "3" in call(tmp_path, *PROMOTE, SUCCESS, expected=2)
    add(tmp_path, "third.md", "third failure")
    call(tmp_path, *PROMOTE, SUCCESS)
    assert data(tmp_path, "asset", "list")[0]["status"] == "verified"
    before = path.read_bytes()
    call(tmp_path, "asset", "record", *ID, "--summary", "changed", "--evidence", "third.md", expected=2)
    assert path.read_bytes() == before


def test_commit_is_one_source(tmp_path):
    for cmd in (["init", "-q"], ["-c", "user.name=Tester", "-c", "user.email=test@example.org",
                                 "commit", "--allow-empty", "--no-gpg-sign", "-m", "seed"]):
        subprocess.run(["git", *cmd], cwd=tmp_path, check=True, capture_output=True)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True).strip()
    call(tmp_path, "asset", "record", *ID, "--kind", "rule", *FACTS,
         "--evidence", "git:" + sha, "--evidence", "git:" + sha[:10])
    row = data(tmp_path, "asset", "list")[0]
    assert row["evidence"] == ["git:" + sha]
    call(tmp_path, "asset", "record", *ID, "--evidence", "git:000000000", expected=2)
    call(tmp_path, "asset", "record", *ID, "--evidence", "git:HEAD", expected=2)


def test_limits(tmp_path):
    (tmp_path / "case.md").write_text("sample")
    (tmp_path / "link.md").symlink_to(tmp_path / "case.md")
    fields = ("asset", "record", *ID, "--kind", "rule", *FACTS)
    for ref in ("../case.md", "/etc/passwd", "C:\\private", "link.md", "missing", ".git/config",
                ".rdflow/local/freeze.json", ".env", "git:HEAD"):
        call(tmp_path, *fields, "--evidence", ref, expected=2)
    call(tmp_path, "asset", "record", "--id", "../outside", "--kind", "rule", *FACTS,
         "--evidence", "case.md", expected=2)
    secret = "sk-" + "z" * 32
    out = call(tmp_path, *fields, "--summary", secret, "--evidence", "case.md", expected=3)
    assert secret not in out and not (tmp_path / ".rdflow/assets/stable-dates.json").exists()
    call(tmp_path, "asset", "record", *ID, "--kind", "rule", *FACTS, "--topic", "absent",
         "--evidence", "case.md", expected=2)
    call(tmp_path, "init")
    config = tmp_path / ".rdflow/config.json"
    config.write_text(json.dumps({"banned_words": ["calendar"]}))
    assert "calendar" not in call(tmp_path, *fields, "--evidence", "case.md", expected=3)


def test_promotion(tmp_path):
    record(tmp_path, "rule", "--incident")
    call(tmp_path, "asset", "promote", *ID, "--reviewer", "TBD", "--run", SUCCESS, expected=2)
    assert "9" in call(tmp_path, *PROMOTE, FAILED, expected=2)
    assert data(tmp_path, "asset", "list")[0]["status"] == "candidate"
    assert not data(tmp_path, "context", "--path", "billing/issue.py")
    call(tmp_path, *PROMOTE, "echo PRIVATE_OUTPUT")
    path = tmp_path / ".rdflow/assets/stable-dates.json"
    raw = json.loads(path.read_text())
    assert raw["verification"]["exit_code"] == 0
    assert raw["verification"]["reviewer"] == "human"
    assert "tail" not in raw["verification"]
    call(tmp_path, *PROMOTE, FAILED, expected=2)
    assert not data(tmp_path, "context", "--path", "billing/issue.py")


def test_drift(tmp_path):
    record(tmp_path, "recipe")
    call(tmp_path, *PROMOTE, SUCCESS)
    assert len(data(tmp_path, "context", "--path", "billing/next.py")) == 1
    (tmp_path / "case.md").write_text("the facts changed")
    assert data(tmp_path, "asset", "list")[0]["status"] == "stale"
    assert "stale" in call(tmp_path, "asset", "check", expected=2)
    assert not data(tmp_path, "context", "--path", "billing/next.py")
    call(tmp_path, *PROMOTE, SUCCESS, expected=2)
    call(tmp_path, "asset", "record", *ID, "--evidence", "case.md")
    assert data(tmp_path, "asset", "list")[0]["status"] == "candidate"
    call(tmp_path, *PROMOTE, SUCCESS)
    path = tmp_path / ".rdflow/assets/stable-dates.json"
    original = path.read_text()
    path.write_text(original.replace("business calendar", "different advice"))
    assert not data(tmp_path, "context", "--path", "billing/next.py")
    path.write_text(original)
    (tmp_path / "case.md").unlink()
    assert not data(tmp_path, "context", "--path", "billing/next.py")
    call(tmp_path, "asset", "retire", *ID, "--reason", "source removed")
    call(tmp_path, "asset", "check")


def test_recall(tmp_path):
    call(tmp_path, "start", "--size", "B", "--topic", "date-fix")
    record(tmp_path, "decision", "--topic", "date-fix")
    call(tmp_path, *PROMOTE, SUCCESS + " > executed")
    (tmp_path / "executed").unlink()
    assert not data(tmp_path, "context", "--path", "admin/other.py")
    assert not data(tmp_path, "context")
    rows = data(tmp_path, "context", "--path", "billing/new/sub.py", "--intent", "review")
    assert [r["id"] for r in rows] == [KEY]
    assert rows[0]["topic"] == "date-fix" and rows[0]["evidence"] == ["case.md"]
    assert "verification" not in rows[0]
    assert "business calendar" in call(tmp_path, "context", "--path", "billing/new.py")
    assert not (tmp_path / "executed").exists()
    assert data(tmp_path, "asset", "list", "--query", "boundary")[0]["id"] == KEY
    call(tmp_path, "asset", "retire", *ID, "--reason", "new policy")
    assert data(tmp_path, "asset", "list")[0]["status"] == "retired"
    assert not data(tmp_path, "context", "--path", "billing/new.py")
    call(tmp_path, *PROMOTE, SUCCESS, expected=2)


@pytest.mark.parametrize("corrupt", ["not JSON", "{}", '{"status":"verified"}'])
def test_bad_asset_fails_explicitly(tmp_path, corrupt):
    path = tmp_path / ".rdflow/assets/not-real.json"
    path.parent.mkdir(parents=True)
    path.write_text(corrupt)
    call(tmp_path, "asset", "check", expected=2)
    assert path.read_text() == corrupt


def test_repo_flag_before_action(tmp_path):
    target, other = tmp_path / "target", tmp_path / "other"
    target.mkdir()
    other.mkdir()
    (target / "case.md").write_text("evidence")
    (other / "case.md").write_text("evidence")
    result = subprocess.run(
        [sys.executable, str(FLOW), "asset", "--repo", str(target), "record",
         "--id", KEY, "--kind", "recipe", "--scope", "billing/**",
         "--summary", "Use the business calendar", "--why", "Year boundary",
         "--evidence", "case.md"],
        cwd=other, capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (target / ".rdflow/assets/stable-dates.json").is_file()
    assert not (other / ".rdflow").exists()


def test_asset_requires_action(tmp_path):
    output = call(tmp_path, "asset", expected=2)
    assert "Traceback" not in output
    assert "record" in output
