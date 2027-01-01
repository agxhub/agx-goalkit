"""Rule table check: every recorded rule names what enforces it. Reads only, runs nothing."""

import ast
import importlib.util
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
SCRIPTS = FLOW.parent
SPEC = importlib.util.spec_from_file_location("flow_for_rules_tests", FLOW)
flow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flow)

HEADER = "| 编号 | 规则 | 层级 | 执行物 | 来源 | 为什么不能更高 |"
SEPARATOR = "| --- | --- | --- | --- | --- | --- |"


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


def write_table(repo, rows, name="AGENTS.md"):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# 规则", "", HEADER, SEPARATOR] + list(rows)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_file(repo, name, text):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_valid_table_passes(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "app/settings.py", "TIMEOUT = 30\n")
    write_file(repo, "scripts/check.py", "def check_it():\n    pass\n")
    write_file(repo, "tests/test_x.py", "def test_y():\n    pass\n")
    write_table(repo, [
        "| R-01 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | a1b2c3d | - |",
        "| R-02 | 禁止直读环境变量 | check | `scripts/check.py::check_it` | b2c3d4e | - |",
        "| R-03 | 三个入口超时一致 | test | `tests/test_x.py::test_y` | c3d4e5f | - |",
        "| R-04 | 兼容判断 | text | - | d4e5f6a | 需要人工判断 |",
    ])
    out = call(repo, "rules", "check")
    assert "R-01" not in out


def test_repo_rule_table_is_valid():
    call(ROOT, "rules", "check")


def test_missing_target(tmp_path):
    repo = make_repo(tmp_path)
    write_table(repo, [
        "| R-01 | 超时只定义一次 | structure | `app/missing.py::TIMEOUT` | a1b2c3d | - |",
    ])
    out = call(repo, "rules", "check", expected=1)
    assert "R-01" in out


def test_missing_symbol(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "app/settings.py", "OTHER = 1\n")
    write_table(repo, [
        "| R-01 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | a1b2c3d | - |",
    ])
    out = call(repo, "rules", "check", expected=1)
    assert "R-01" in out


def test_text_needs_reason(tmp_path):
    repo = make_repo(tmp_path)
    write_table(repo, [
        "| R-01 | 兼容判断 | text | - | a1b2c3d | - |",
    ])
    out = call(repo, "rules", "check", expected=1)
    assert "R-01" in out


def test_duplicate_id(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "app/settings.py", "TIMEOUT = 30\n")
    write_table(repo, [
        "| R-01 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | a1b2c3d | - |",
        "| R-01 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | b2c3d4e | - |",
    ])
    out = call(repo, "rules", "check", expected=1)
    assert "R-01" in out


def test_bad_level(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "app/settings.py", "TIMEOUT = 30\n")
    write_table(repo, [
        "| R-01 | 超时只定义一次 | doc | `app/settings.py::TIMEOUT` | a1b2c3d | - |",
    ])
    out = call(repo, "rules", "check", expected=1)
    assert "R-01" in out


def test_escape_path(tmp_path):
    repo = make_repo(tmp_path)
    write_table(repo, [
        "| R-01 | 超时只定义一次 | structure | `../x.py::TIMEOUT` | a1b2c3d | - |",
    ])
    out = call(repo, "rules", "check", expected=1)
    assert "R-01" in out


def test_no_file(tmp_path):
    repo = make_repo(tmp_path)
    call(repo, "rules", "check", expected=2)


def test_no_table(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "AGENTS.md").write_text("# 没有表\n\n只有文字。\n", encoding="utf-8")
    call(repo, "rules", "check", expected=2)


def test_fenced_example_is_ignored(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "app/settings.py", "TIMEOUT = 30\n")
    lines = [
        "# 规则",
        "",
        "```markdown",
        HEADER,
        SEPARATOR,
        "| R-99 | 示例行 | structure | `app/missing.py::TIMEOUT` | a1b2c3d | - |",
        "```",
        "",
        HEADER,
        SEPARATOR,
        "| R-01 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | a1b2c3d | - |",
    ]
    (repo / "AGENTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = call(repo, "rules", "check")
    assert "R-99" not in out


def test_missing_separator(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "app/settings.py", "TIMEOUT = 30\n")
    lines = [
        "# 规则",
        "",
        HEADER,
        "| R-01 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | a1b2c3d | - |",
    ]
    (repo / "AGENTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = call(repo, "rules", "check", expected=1)
    assert "R-01" in out


def test_row_outside_table(tmp_path):
    repo = make_repo(tmp_path)
    write_file(repo, "app/settings.py", "TIMEOUT = 30\n")
    lines = [
        "# 规则",
        "",
        HEADER,
        SEPARATOR,
        "| R-01 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | a1b2c3d | - |",
        "",
        "| R-02 | 超时只定义一次 | structure | `app/settings.py::TIMEOUT` | b2c3d4e | - |",
    ]
    (repo / "AGENTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = call(repo, "rules", "check", expected=1)
    assert "R-02" in out
    assert "在规则表外" in out


def test_rules_module_is_offline():
    tree = ast.parse((SCRIPTS / "agx_rules.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not (imported & {"socket", "urllib", "http", "subprocess"}), imported
