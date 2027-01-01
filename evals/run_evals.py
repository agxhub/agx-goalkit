#!/usr/bin/env python3
"""End-to-end checks for the AGX goal skill family.

Each scenario builds a throwaway Git repository around a small Python project
and drives the real ``agx_flow.py`` through its documented commands, the way an
agent would. Standard library only. Nothing is pushed and nothing leaves the
temporary directory.

Usage::

    python3 evals/run_evals.py            # run every scenario, print a table
    python3 evals/run_evals.py --only bugfix-regression
    python3 evals/run_evals.py --md        # also print a Markdown table

Exit code is 0 when every check passes.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
FLOW = ROOT / "skills" / "agx-goal-flow" / "scripts" / "agx_flow.py"
TEST_COMMAND = "python3 -m unittest discover -s tests -q"

CALC_BUGGY = "def add(a, b):\n    return a + b\n\n\ndef is_leap(year):\n    return year % 4 == 0\n"
CALC_FIXED = CALC_BUGGY.replace(
    "    return year % 4 == 0\n", "    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)\n"
)
CALC_SUBTRACT = CALC_FIXED + "\n\ndef subtract(a, b):\n    return a - b\n"
TESTS_BASE = (
    "import unittest\n\nfrom calc import add, is_leap\n\n\n"
    "class AddTests(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n\n\n"
    "class LeapTests(unittest.TestCase):\n    def test_year_divisible_by_four(self):\n        self.assertTrue(is_leap(2024))\n"
)
TESTS_REGRESSION = TESTS_BASE + "\n    def test_century_year_is_not_leap(self):\n        self.assertFalse(is_leap(1900))\n"
TESTS_SUBTRACT = TESTS_REGRESSION + (
    "\n\nimport subtract\n\n\nclass SubtractTests(unittest.TestCase):\n"
    "    def test_subtract(self):\n        self.assertEqual(subtract(5, 3), 2)\n"
)


class Checks:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.items: List[Tuple[bool, str, str]] = []

    def ok(self, condition: Any, label: str, detail: Any = "") -> None:
        self.items.append((bool(condition), label, str(detail).replace("\n", " | ")[-180:]))

    def code(self, actual: int, expected: int, label: str, output: str = "") -> None:
        self.ok(actual == expected, label, "exit %s, expected %s: %s" % (actual, expected, output))


class Repo:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.git("init", "-q")
        self.git("config", "user.name", "Evaluator")
        self.git("config", "user.email", "evaluator@example.com")
        self.git("config", "commit.gpgsign", "false")

    def sh(self, *args: str) -> Tuple[int, str]:
        done = subprocess.run(
            list(args), cwd=str(self.root), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
        )
        return done.returncode, ((done.stdout or "") + (done.stderr or "")).rstrip()

    def git(self, *args: str) -> Tuple[int, str]:
        code, out = self.sh("git", *args)
        if code != 0:
            raise AssertionError("git %s failed: %s" % (" ".join(args), out))
        return code, out

    def flow(self, *args: str) -> Tuple[int, str]:
        return self.sh(sys.executable, str(FLOW), *args)

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def ledger(self, topic: str) -> Dict[str, Any]:
        return json.loads(self.read(".rdflow/items/%s.json" % topic))

    def tests(self) -> Tuple[int, str]:
        return self.sh(*TEST_COMMAND.split())

    def head(self) -> str:
        return self.git("rev-parse", "--short", "HEAD")[1].strip()

    def commit_all(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)


def seed(repo: Repo) -> None:
    repo.write("README.md", "# demo\n")
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("calc.py", CALC_BUGGY)
    repo.write("tests/test_calc.py", TESTS_BASE)
    repo.commit_all("chore: seed demo project")
    code, out = repo.flow("init", "--test-command", TEST_COMMAND)
    assert code == 0, out


def fill_brief(repo: Repo, topic: str) -> None:
    rel = "research/%s/brief.md" % topic
    values = [
        "调用方用 `is_leap` 判断世纪年时得到错误结果：`is_leap(1900)` 返回 `True`。",
        "`python3 -m unittest discover -s tests -q` 退出码为 0，其中包含一条断言 `is_leap(1900)` 为 `False` 的回归测试。",
        "只用 Python 标准库，不改 `add` 的行为。",
        "不改其他日期逻辑，不引入第三方库。",
        "只改 `is_leap` 的判断条件。只有这一种合理做法，因为接口和调用方都不变。",
        "不调研：原因清楚的缺陷修复，没有外部方案需要比较。",
        "无",
    ]
    text = repo.read(rel)
    text = re.sub(r"<待填[^\n]*", lambda _: values.pop(0) if values else "", text)
    repo.write(rel, text)


PLAN_VALUES: Dict[str, str] = {
    "分支和提交号": "main，{sha}",
    "一句话": "WHEN `is_leap` gets a century year not divisible by 400, THEN it returns `False`.",
    "对应主规划": "需求简报 `research/{topic}/brief.md`。",
    "会新增或修改": "`calc.py` 的 `is_leap`；`tests/test_calc.py` 增加一条回归测试。",
    "相邻但这次不做": "不改 `add`；不改其他日期逻辑。",
    "实现哪些 C-编号": "`is_leap(year: int) -> bool`，签名不变。",
    "文件路径": "`calc.py`",
    "函数或类名": "`is_leap`，锚点代码 `return year % 4 == 0`",
    "改之前": "`return year % 4 == 0`",
    "改之后": "`return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)`，世纪年只有能被 400 整除才是闰年。",
    "代码或伪代码": "`return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)`，世纪年只有能被 400 整除才是闰年。",
    "系统要做到": "WHEN `is_leap` 收到不能被 400 整除的世纪年，THEN 返回 `False`。",
    "验收行为": "1900 不是闰年。",
    "测试文件、测试函数": "tests/test_calc.py::LeapTests::test_century_year_is_not_leap",
    "构造数据与断言点": "`is_leap(1900)` 返回 `False`。",
    "性能、安全": "不改变其他输入的结果。",
    "能直接复制运行": "运行前不需要准备。命令：`%s`" % TEST_COMMAND,
    "一条命令": TEST_COMMAND,
    "配置开关": "回退带 Plan-Id 的那一个提交。",
    "app/billing": "calc.py",
    "tests/billing": "tests/*.py",
    "不得碰的文件或函数": "`add`",
}


BARE_VALUES = ["`is_leap` 只检查能否被 4 整除", "`calc.py` 的 `is_leap`", "5", "`return year % 4 == 0`", "`add`"]


def write_plan(repo: Repo, topic: str, name: str, overrides: Optional[Dict[str, str]] = None) -> Path:
    """Draft a plan with new-plan, fill every placeholder, and return its pending path."""
    values = dict(PLAN_VALUES, **(overrides or {}))
    bare = list(BARE_VALUES)
    code, out = repo.flow(
        "new-plan", "--kind", "single", "--name", name, "--plan-model", "Model P", "--impl-model", "Model I", "--topic", topic
    )
    assert code == 0, out
    rel = "docs/plans/pending/%s-%s.plan.md" % (time.strftime("%Y-%m-%d"), name)
    sha = repo.head()

    def fill(match: "re.Match[str]") -> str:
        if match.group(0) == "<待填>":  # the evidence table row and the "before" line use bare placeholders
            return bare.pop(0)
        for key, value in values.items():
            if key in match.group(0):
                return value.format(sha=sha, topic=topic)
        raise AssertionError("no value for %s" % match.group(0))

    repo.write(rel, re.sub(r"<待填[^>]*>", fill, repo.read(rel)))
    return repo.root / rel


def open_work(repo: Repo, topic: str, name: str, extra_start: List[str] = None) -> Tuple[str, Path]:
    """Clarify, skip research, draft and activate one plan, and enter implementation."""
    code, out = repo.flow("start", "--topic", topic, "--size", "M", *(extra_start or []))
    assert code == 0, out
    fill_brief(repo, topic)
    code, out = repo.flow("advance", "--topic", topic)
    assert code == 0, out
    code, out = repo.flow("advance", "--topic", topic, "--skip", "原因清楚的改动，没有外部方案需要比较")
    assert code == 0, out
    code, out = repo.flow("models", "--topic", topic, "--sub-plan", "Model P", "--impl", "Model I", "--verifier", "script")
    assert code == 0, out
    overrides = {}
    if topic == "subtract":
        overrides = {"系统要做到": "支持减法。", "验收行为": "5 减 3 得 2。",
                     "测试文件、测试函数": "tests/test_calc.py::SubtractTests::test_subtract",
                     "构造数据与断言点": "subtract(5, 3) == 2"}
    elif topic == "move-calc":
        overrides = {"系统要做到": "迁移后原有导入仍然有效。", "验收行为": "原路径可以调用加法。",
                     "测试文件、测试函数": "tests/test_calc.py::AddTests::test_add",
                     "构造数据与断言点": "add(2, 3) == 5"}
    plan = write_plan(repo, topic, name, overrides)
    code, out = repo.flow("check-plan", str(plan))
    assert code == 0, out
    code, out = repo.flow("activate-plan", str(plan))
    assert code == 0, out
    code, out = repo.flow("advance", "--topic", topic)
    assert code == 0, out
    return "docs/plans/%s" % plan.name, repo.root / "docs" / "plans" / plan.name


def commit_with_flow(repo: Repo, topic: str, plan_file: str, kind: str, desc: str, fr: str, ac: str) -> Tuple[int, str]:
    code, out = repo.flow(
        "commit-msg", "--type", kind, "--scope", "calc", "--desc", desc, "--why", "Covered by the plan.", "--fr", fr,
        "--ac", ac, "--plan", plan_file, "--impl-model", "Model I",
    )
    if code == 0:
        repo.git("add", "-A", "--", ".", ":(exclude).rdflow")
        repo.git("commit", "-q", "--cleanup=whitespace", "-F", ".rdflow/local/COMMIT_MSG")
    return code, out


def scenario_bugfix(t: Checks) -> None:
    """修 bug 并加回归测试：先写失败的测试，再修复，按格式提交，走完八个阶段。"""
    repo = Repo(t.folder)
    seed(repo)
    plan_file, _ = open_work(repo, "leap-fix", "leap-fix")
    repo.write("tests/test_calc.py", TESTS_REGRESSION)
    code, out = repo.tests()
    t.ok(code != 0 and "FAILED" in out, "回归测试在修复之前是失败的", out)
    repo.write("calc.py", CALC_FIXED)
    code, out = repo.tests()
    t.ok(code == 0, "修复之后整套测试通过", out)
    code, out = commit_with_flow(repo, "leap-fix", plan_file, "fix", "handle century years in leap year check", "is_leap(1900) is False", "unittest discover exits 0")
    t.code(code, 0, "commit-msg 生成合格的提交说明", out)
    code, out = repo.flow("check-commit")
    t.code(code, 0, "check-commit 通过", out)
    code, out = repo.flow("advance", "--topic", "leap-fix")
    t.code(code, 0, "离开实施阶段：没有给 --run 时用 init 记下的默认测试命令", out)
    t.ok(repo.ledger("leap-fix")["evidence"]["acceptance"]["verifier"] == "script", "验收人和测试输出写进台账")
    code, out = repo.flow("advance", "--topic", "leap-fix", "--outcome", "kept", "--note", "保留在当前分支，测试通过")
    t.code(code, 0, "上线阶段记录结果", out)
    code, out = repo.flow("advance", "--topic", "leap-fix", "--note", "项目还没有模块总结，这次不建")
    t.code(code, 0, "走完沉淀阶段", out)
    t.ok(repo.ledger("leap-fix")["stage"] == "done", "工作项已完成")


def scenario_feature(t: Checks) -> None:
    """按验收条目做一个小功能：AC 先变成失败的测试。"""
    repo = Repo(t.folder)
    seed(repo)
    plan_file, _ = open_work(repo, "subtract", "subtract")
    repo.flow("models", "--topic", "subtract", "--verifier", "human")
    repo.write("tests/test_calc.py", TESTS_SUBTRACT.replace("import subtract\n", "from calc import subtract\n"))
    code, out = repo.tests()
    t.ok(code != 0 and "ImportError" in out, "AC 对应的测试在实现之前失败", out)
    repo.write("calc.py", CALC_SUBTRACT)
    code, _ = repo.tests()
    t.ok(code == 0, "实现之后测试通过")
    code, out = commit_with_flow(repo, "subtract", plan_file, "feat", "add subtract helper", "subtract(a, b) returns a - b", "unittest discover exits 0")
    t.code(code, 0, "提交说明带上了需求条目", out)
    code, out = repo.flow("trace", "--plan", plan_file)
    t.ok(code == 0 and "FR-1" in out and "calc.py" in out, "trace 列出提交、需求和文件", out)
    code, out = repo.flow("advance", "--topic", "subtract")
    t.code(code, 0, "验收人是用户时同样可以过门", out)
    t.ok(repo.ledger("subtract")["evidence"]["acceptance"]["verifier"] == "human", "台账记下验收人 human")


def scenario_migration(t: Checks) -> None:
    """模块迁移：文件改名后仍按 plan 的范围检查。"""
    repo = Repo(t.folder)
    seed(repo)
    plan_file, plan_path = open_work(repo, "move-calc", "move-calc")
    text = repo.read(str(plan_path.relative_to(repo.root))).replace("calc.py\n", "calc.py\ncalc/**\n")
    repo.write(str(plan_path.relative_to(repo.root)), text)
    repo.flow("check-plan", str(plan_path))
    repo.write("calc/__init__.py", "")
    repo.git("mv", "calc.py", "calc/core.py")
    repo.write("calc/__init__.py", "from calc.core import add, is_leap\n")
    code, _ = repo.tests()
    t.ok(code == 0, "迁移之后测试仍然通过，import 路径不变")
    code, out = commit_with_flow(repo, "move-calc", plan_file, "refactor", "move calc module into a package", "from calc import add still works", "unittest discover exits 0")
    t.code(code, 0, "迁移的提交说明合格", out)
    repo.write("README.md", "# demo\n\nmoved\n")
    code, out = commit_with_flow(repo, "move-calc", plan_file, "docs", "note the module move", "README mentions the move", "file saved")
    t.code(code, 0, "文档类提交不要求 AC", out)
    code, out = repo.flow("advance", "--topic", "move-calc")
    t.ok(code == 2 and "越界边界以外" in out and "README.md" in out, "改到范围以外的文件时过不了门", out)
    code, out = repo.flow("advance", "--topic", "move-calc", "--allow-out-of-scope", "用户同意顺带更新说明")
    t.code(code, 0, "改名后的文件在范围内，用户同意后带原因过门", out)
    t.ok(repo.ledger("move-calc")["evidence"].get("allow_out_of_scope") == "用户同意顺带更新说明", "同意的原因记进台账")


def scenario_resume(t: Checks) -> None:
    """中断后续跑：冻结、对比现场、归档、接着做。"""
    repo = Repo(t.folder)
    seed(repo)
    plan_file, _ = open_work(repo, "resume-demo", "resume-demo")
    repo.write("calc.py", CALC_FIXED)
    code, out = repo.flow("freeze", "--topic", "resume-demo", "--plan", plan_file, "--task", "修复 is_leap", "--state", "red", "--cmd", TEST_COMMAND, "--reason", "终端没有输出", "--next", "重跑测试")
    t.code(code, 0, "freeze 写下现场", out)
    code, out = repo.flow("status")
    t.ok(code == 0 and "冻结记录" in out, "status 先提示冻结记录", out)
    code, out = repo.flow("resume")
    t.ok(code == 0 and "一致" in out, "现场没变时 resume 报告一致", out)
    repo.write("tests/test_calc.py", TESTS_REGRESSION)
    code, out = repo.flow("resume")
    t.ok(code == 0 and "新出现的改动" in out, "现场变了 resume 会指出", out)
    code, out = repo.flow("resume", "--done")
    t.ok(code == 0 and not (repo.root / ".rdflow/local/freeze.json").exists(), "resume --done 归档冻结记录", out)
    repo.write("calc.py", CALC_FIXED)
    code, _ = repo.tests()
    t.ok(code == 0, "续跑之后以现在的测试结果为准：通过")
    code, out = commit_with_flow(repo, "resume-demo", plan_file, "fix", "handle century years in leap year check", "is_leap(1900) is False", "unittest discover exits 0")
    t.code(code, 0, "续跑后照常提交", out)
    code, out = repo.flow("advance", "--topic", "resume-demo")
    t.code(code, 0, "续跑后照常过门", out)


def scenario_rejections(t: Checks) -> None:
    """不合格的 plan、提交说明和过门尝试都会被拒绝。"""
    repo = Repo(t.folder)
    seed(repo)
    code, out = repo.flow("start", "--topic", "reject", "--size", "M")
    t.code(code, 0, "建立工作项", out)
    fill_brief(repo, "reject")
    repo.flow("advance", "--topic", "reject")
    repo.flow("advance", "--topic", "reject", "--skip", "没有外部方案需要比较")
    repo.flow("models", "--topic", "reject", "--sub-plan", "Model P", "--impl", "Model I", "--verifier", "script")
    code, out = repo.flow("new-plan", "--kind", "single", "--name", "reject", "--plan-model", "Model P", "--impl-model", "Model I", "--topic", "reject")
    t.code(code, 0, "new-plan 在 pending/ 生成模板", out)
    pending = repo.root / "docs/plans/pending"
    plan = next(pending.glob("*-reject.plan.md"))
    code, out = repo.flow("check-plan", str(plan))
    t.code(code, 2, "没写完的 plan 通不过 check-plan", out)
    code, out = repo.flow("activate-plan", str(plan))
    t.code(code, 2, "没通过校验的 plan 不能激活", out)
    repo.flow("link-plan", str(plan), "--topic", "reject", "--remove")
    complete = write_plan(repo, "reject", "reject-complete")
    code, out = repo.flow("check-plan", str(complete))
    t.code(code, 0, "写完后 check-plan 通过", out)
    repo.flow("activate-plan", str(complete))
    repo.flow("advance", "--topic", "reject")
    repo.write("calc.py", CALC_FIXED)
    repo.git("add", "calc.py")
    repo.git("commit", "-q", "-m", "fix(calc): 新增闰年修复\n\nCo-authored-by: Claude <claude@anthropic.com>\n")
    code, out = repo.flow("check-commit")
    t.code(code, 2, "中文标题和 AI 署名的提交说明被 check-commit 拒绝", out)
    code, out = repo.flow("advance", "--topic", "reject")
    t.ok(code == 2 and "Plan-Id" in out, "没有带 Plan-Id 的提交时过不了门", out)
    plan_id = complete.name[: -len(".plan.md")]
    repo.git(
        "commit", "-q", "--amend", "-m",
        "fix(calc): handle century years\n\nPlan-Id: %s\nPlan-File: docs/plans/%s\n\nImpl-Model: Model I\n" % (plan_id, complete.name),
    )
    code, out = repo.flow("advance", "--topic", "reject")
    t.ok(code == 2 and "格式不对" in out, "带 Plan-Id 但格式不合格的提交让工作项过不了门", out)
    lite = repo.root / ".rdflow/local/lite.txt"
    lite.parent.mkdir(parents=True, exist_ok=True)
    lite.write_text("fix(calc): handle century years\n\nImpl-Model: Model I\nMade-with: Evaluator\n", encoding="utf-8")
    code, out = repo.flow("check-commit", "--file", str(lite))
    t.code(code, 2, "只有标题和 trailer 的提交说明默认通不过", out)
    code, out = repo.flow("check-commit", "--file", str(lite), "--lite")
    t.code(code, 0, "按 lite 格式检查时通过", out)
    code, out = repo.flow(
        "commit-msg", "--type", "fix", "--scope", "calc", "--desc", "handle century years in leap year check", "--why", "Covered by the plan.",
        "--fr", "is_leap(1900) is False", "--ac", "unittest discover exits 0", "--plan", str(complete), "--impl-model", "Model I",
    )
    t.code(code, 0, "commit-msg 生成合格的提交说明", out)
    repo.git("commit", "-q", "--amend", "--cleanup=whitespace", "-F", ".rdflow/local/COMMIT_MSG")
    code, out = repo.flow("check-commit")
    t.code(code, 0, "改好之后的提交通过 check-commit", out)


def scenario_unattended(t: Checks) -> None:
    """无人值守：验收人、预算、受阻和解除。"""
    repo = Repo(t.folder)
    seed(repo)
    plan_file, _ = open_work(repo, "unattended", "unattended", ["--max-gate-retries", "2", "--deadline", "+1h"])
    repo.write("tests/test_calc.py", TESTS_REGRESSION)
    repo.write("calc.py", CALC_FIXED)
    repo.git("add", "calc.py")
    code, out = commit_with_flow(repo, "unattended", plan_file, "fix", "handle century years in leap year check", "is_leap(1900) is False", "unittest discover exits 0")
    t.code(code, 0, "先做好一个合格的提交", out)
    ledger = repo.ledger("unattended")
    ledger["models"]["verifier"] = ""
    repo.write(".rdflow/items/unattended.json", json.dumps(ledger, ensure_ascii=False))
    code, out = repo.flow("advance", "--topic", "unattended")
    t.ok(code == 2 and "验收人" in out, "没有验收人时过不了门", out)
    code, out = repo.flow("models", "--topic", "unattended", "--verifier", "Model I")
    t.ok(code == 2 and "不能是实施者" in out, "验收人不能是实施者", out)
    repo.flow("models", "--topic", "unattended", "--verifier", "script")
    repo.flow("resume", "--done", "--topic", "unattended")
    code, out = repo.flow("advance", "--topic", "unattended", "--blocked", "等用户确认是否合并")
    t.ok(code == 0 and repo.ledger("unattended").get("blocked"), "advance --blocked 进入受阻状态", out)
    code, out = repo.flow("advance", "--topic", "unattended")
    t.ok(code == 2 and "受阻状态" in out, "受阻期间不能过门", out)
    code, out = repo.flow("budget", "--topic", "unattended")
    t.ok(code == 0 and "最多 2 次" in out and "还剩" in out, "budget 显示失败上限和剩余时间", out)
    code, out = repo.flow("resume", "--done", "--topic", "unattended")
    t.ok(code == 0 and not repo.ledger("unattended").get("blocked"), "resume --done 解除受阻", out)
    ledger = repo.ledger("unattended")
    ledger["budget"]["deadline"] = "2000-01-01T00:00:00+00:00"
    repo.write(".rdflow/items/unattended.json", json.dumps(ledger, ensure_ascii=False))
    code, out = repo.flow("advance", "--topic", "unattended")
    t.ok(code == 2 and "截止时间" in out and repo.ledger("unattended").get("blocked"), "超过截止时间自动进入受阻状态", out)
    repo.flow("budget", "--topic", "unattended", "--deadline", "+2h")
    repo.flow("resume", "--done", "--topic", "unattended")
    code, out = repo.flow("advance", "--topic", "unattended")
    t.ok(code == 0 and repo.ledger("unattended")["stage"] == "ship", "一切齐备后过门进入上线阶段", out)


def scenario_globs(t: Checks) -> None:
    """范围通配符的匹配规则。"""
    spec = importlib.util.spec_from_file_location("agx_flow_under_test", str(FLOW))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    cases = [
        ("*.py", "calc.py", True),
        ("*.py", "pkg/calc.py", False),
        ("**/*.py", "pkg/a/b.py", True),
        ("tests/", "tests/x/test_a.py", True),
        ("tests", "tests", True),
        ("tests", "tests/x.py", False),
        ("calc/**", "calc/core.py", True),
        ("calc/**", "calc.py", False),
        ("app/*.py", "app/config.ini", False),
    ]
    for pattern, name, expected in cases:
        matched = bool(module.glob_to_regex(pattern).match(name))
        t.ok(matched == expected, "`%s` 匹配 `%s` 应为 %s" % (pattern, name, expected))


FAMILY = ("agx-goal-commit", "agx-goal-fix", "agx-goal-flow", "agx-goal-knowledge", "agx-goal-resume", "agx-goal-review", "agx-goal-write")
FORWARDED = ("agx-goal-commit", "agx-goal-fix", "agx-goal-resume", "agx-goal-review", "agx-goal-write")


def _front_matter(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return text[4 : text.find("\n---\n", 4)] if text.startswith("---\n") else ""


def _run(args: List[str]) -> Tuple[int, str]:
    done = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    return done.returncode, ((done.stdout or "") + (done.stderr or "")).strip()


def scenario_manifest(t: Checks) -> None:
    """工具包能被工具识别：七个技能的清单、名称、版本和入口脚本。按 Near 的导入器读取清单的方式核对，不启动 Near。"""
    manifests = [ROOT / ".claude-plugin/plugin.json", ROOT / ".cursor-plugin/plugin.json"]
    t.ok(all(path.is_file() for path in manifests), "两份插件清单都存在")
    manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
    other = json.loads(manifests[1].read_text(encoding="utf-8"))
    t.ok(bool(manifest.get("version")) and manifest.get("version") == other.get("version"), "两份清单版本一致")
    t.ok(bool(manifest.get("name")) and bool(manifest.get("version")), "插件清单有名称和版本号")
    skills_dir = ROOT / str(manifest.get("skills") or "skills").strip("./")
    found = sorted(child.name for child in skills_dir.iterdir() if child.is_dir() and (child / "SKILL.md").is_file()) if skills_dir.is_dir() else []
    t.ok(found == sorted(FAMILY), "skills 目录下正好是这七个技能", found)
    versions: List[str] = []
    for name in found:
        front = _front_matter(skills_dir / name / "SKILL.md")
        t.ok(("name: %s" % name) in front and "description:" in front, "%s 的 SKILL.md 头部有 name 和 description" % name)
        scalars = re.findall(r"^(?:summary|description):\s*(\S.*)$", front, re.MULTILINE)
        t.ok(
            len(scalars) == 2 and all(value[0] in "\"'" or (": " not in value and " #" not in value) for value in scalars),
            "%s 的 summary 和 description 是安装器能解析的 YAML 值" % name,
            scalars,
        )
        versions += re.findall(r'^\s*version:\s*"?([0-9][^"\n]*)"?\s*$', front, re.MULTILINE)
    t.ok(
        len(found) == len(FAMILY) and len(versions) == 2 * len(FAMILY) and set(versions) == {str(manifest.get("version"))},
        "每个技能的两个版本号都等于插件清单的版本号",
        versions,
    )
    review_front = _front_matter(skills_dir / "agx-goal-review" / "SKILL.md")
    t.ok("看下这个 PR" in review_front and "合并请求" in review_front, "agx-goal-review 的 description 覆盖别人的 PR")
    write_front = _front_matter(skills_dir / "agx-goal-write" / "SKILL.md")
    t.ok("写一份调研报告" in write_front and "competitor analysis" in write_front, "agx-goal-write 的 description 覆盖调研报告和竞品分析")
    t.ok(
        not (ROOT / ".mcp.json").is_file() and not manifest.get("mcp") and not manifest.get("hooks"),
        "没有 MCP 或钩子，导入时不会产生警告",
    )
    t.ok((skills_dir / "agx-goal-flow" / "scripts" / "agx_flow.py").is_file(), "流程引擎 agx_flow.py 在 agx-goal-flow 里")
    t.ok(
        (skills_dir / "agx-goal-knowledge" / "scripts" / "scan_changes.py").is_file(),
        "模块总结脚本 scan_changes.py 在 agx-goal-knowledge 里",
    )
    for name in found:
        body = (skills_dir / name / "SKILL.md").read_text(encoding="utf-8")
        t.ok("rd-full-cycle" not in body and "rd_flow.py" not in body, "%s 的 SKILL.md 不再出现旧名称" % name)
    forwards = [skills_dir / name / "scripts" / "agx_flow.py" for name in FORWARDED]
    t.ok(all(path.is_file() for path in forwards), "五个技能各有一个同名入口脚本")
    bodies = {path.read_bytes() for path in forwards if path.is_file()}
    t.ok(len(bodies) == 1, "五个入口脚本的内容完全相同")
    probe_dir = t.folder / "forward"
    probe_dir.mkdir(parents=True, exist_ok=True)
    probe = Repo(probe_dir)
    probe.write("README.md", "# probe\n")
    probe.commit_all("seed")
    for name, path in zip(FORWARDED, forwards):
        t.ok("agx-goal-flow" in (skills_dir / name / "SKILL.md").read_text(encoding="utf-8"), "%s 的 SKILL.md 写明依赖 agx-goal-flow" % name)
        if not path.is_file():
            continue
        code, out = _run([sys.executable, str(path), "--help"])
        t.ok(code == 0 and "self-test" in out, "%s 的入口脚本能转发到引擎" % name, out)
        code, out = probe.sh(sys.executable, str(path), "init", "--force")
        t.ok(code == 0 and (probe.root / ".rdflow" / "config.json").is_file(), "%s 的入口脚本能执行 init" % name, out)
    lone = t.folder / "lone" / "some-skill" / "scripts" / "agx_flow.py"
    lone.parent.mkdir(parents=True)
    if forwards and forwards[0].is_file():
        shutil.copy(str(forwards[0]), str(lone))
        code, out = _run([sys.executable, str(lone), "--help"])
        t.ok(code != 0 and "agx-goal-flow" in out, "找不到 agx-goal-flow 时入口脚本给出明确的提示", out)


def scenario_portable(t: Checks) -> None:
    """接入项目、走 B 级缺陷门的前半段，并验证经验召回与失效。"""
    repo = Repo(t.folder)
    seed(repo)
    code, out = repo.flow("connect", "--apply")
    t.code(code, 0, "connect --apply 写入项目入口", out)
    t.ok((repo.root / "AGENTS.md").is_file() and (repo.root / ".agents/skills/agx-goal-flow/SKILL.md").is_file(), "项目内有入口和技能副本")
    code, out = repo.flow("context", "--intent", "review")
    t.ok(code == 0 and "外部合并请求" in out and "不核覆盖证据" in out, "评审路由写明外部合并请求不核覆盖证据", out)
    code, out = repo.flow("context", "--intent", "fix", "--risk", "recurring", "--json")
    t.ok(code == 0 and '"lane": "B"' in out, "复发缺陷走 B 车道", out)
    repo.write("review.md", "retry used a new business id")
    code, out = repo.flow(
        "asset", "record", "--id", "retry-id", "--kind", "rule", "--incident",
        "--scope", "calc.py", "--summary", "retry keeps the business id", "--why", "duplicate credit",
        "--evidence", "review.md",
    )
    t.code(code, 0, "事故规则可以记成候选", out)
    code, out = repo.flow("asset", "promote", "--id", "retry-id", "--reviewer", "human", "--run", "git --version")
    t.code(code, 0, "验证通过后晋级", out)
    code, out = repo.flow("context", "--path", "calc.py", "--json")
    t.ok(code == 0 and "retry-id" in out, "下一次按文件召回经验", out)
    repo.write("review.md", "changed")
    code, out = repo.flow("context", "--path", "calc.py", "--json")
    t.ok(code == 0 and "retry-id" not in out, "证据变化后不再召回", out)


def _pack_write(base: Path, rel: str, text: str) -> None:
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _flow_json(repo: Repo, *args: str) -> Dict[str, Any]:
    code, out = repo.flow(*args)
    if code != 0:
        return {"__error__": out}
    try:
        parsed = json.loads(out)
    except ValueError:
        return {"__error__": out}
    return parsed if isinstance(parsed, dict) else {"__value__": parsed}


def scenario_team_pack(t: Checks) -> None:
    """单向团队包：接入、晋级后召回、上游更新使旧经验失效、卸载保留本地经验。"""
    repo = Repo(t.folder)
    seed(repo)
    pack = t.folder.parent / (t.folder.name + "-packsrc")

    def make_pack(version: str, summary: str) -> None:
        _pack_write(pack, "pack.json", json.dumps({
            "v": 1, "name": "eval-team", "version": version,
            "description": "Eval team pack", "skills": ["team-helper"],
            "rules": ["global.md", "api.md"], "assets": ["api-recipe"],
        }, indent=2) + "\n")
        _pack_write(pack, "skills/team-helper/SKILL.md", "# Team helper\nUse the shared helper.\n")
        _pack_write(pack, "rules/global.md", "# Global rules\nAlways be careful.\n")
        _pack_write(pack, "rules/api.md", "---\nscope:\n  - src/api/**\n---\n# API rules\napi rules\n")
        _pack_write(pack, "assets/api-recipe.json", json.dumps({
            "v": 1, "id": "api-recipe", "kind": "recipe", "scope": ["src/api/**"],
            "summary": summary, "why": "The team learned this the hard way.", "incident": False,
        }, indent=2) + "\n")

    make_pack("1.0.0", "Use the shared api recipe v1")
    code, out = repo.flow("connect", "--pack", str(pack), "--apply")
    t.code(code, 0, "connect --pack --apply 把团队包接入项目", out)
    t.ok((repo.root / ".agents/skills/team/eval-team/team-helper/SKILL.md").is_file(), "团队包自定义技能落盘")
    t.ok(
        (repo.root / ".agents/rules/team/eval-team/global.md").is_file()
        and (repo.root / ".agents/rules/team/eval-team/api.md").is_file(),
        "团队包两条规则落盘",
    )
    data = _flow_json(repo, "context", "--path", "src/api/a.py", "--json")
    team_pack = data.get("team_pack") or {}
    rule_names = sorted(row.get("name") for row in team_pack.get("rules") or [])
    t.ok(team_pack.get("name") == "eval-team" and rule_names == ["api.md", "global.md"], "context 按路径召回匹配的团队规则", data)
    scoped = [row for row in (team_pack.get("rules") or []) if row.get("name") == "api.md"]
    t.ok(bool(scoped) and scoped[0].get("scope") == ["src/api/**"], "限定范围的规则带 scope 召回", scoped)
    t.ok(data.get("assets") == [], "未晋级的团队包经验还不召回", data.get("assets"))
    asset_path = repo.root / ".rdflow/assets/api-recipe.json"
    t.ok(asset_path.is_file() and json.loads(asset_path.read_text(encoding="utf-8")).get("status") == "candidate", "团队包经验先以 candidate 落盘")
    code, out = repo.flow("asset", "promote", "--id", "api-recipe", "--reviewer", "human", "--run", "git --version")
    t.code(code, 0, "asset promote --run 通过后晋级经验", out)
    data = _flow_json(repo, "context", "--path", "src/api/a.py", "--json")
    t.ok([row.get("id") for row in (data.get("assets") or [])] == ["api-recipe"], "晋级后按文件路径召回经验", data.get("assets"))
    make_pack("1.1.0", "Use the shared api recipe v2 updated")
    code, out = repo.flow("connect", "--pack", str(pack), "--apply")
    t.code(code, 0, "上游更新经验模板后重跑 connect --pack", out)
    data = _flow_json(repo, "context", "--path", "src/api/a.py", "--json")
    t.ok(data.get("assets") == [], "模板更新后旧经验失效不再召回", data.get("assets"))
    listing = _flow_json(repo, "asset", "list", "--json")
    rows = listing.get("assets") or []
    t.ok(bool(rows) and rows[0].get("status") == "stale", "本地经验记录变为 stale", rows)
    code, out = repo.flow("connect", "--no-pack", "--apply")
    t.code(code, 0, "connect --no-pack --apply 卸载受管团队包", out)
    t.ok(not (repo.root / ".agents/skills/team/eval-team/team-helper/SKILL.md").exists(), "卸载后受管技能消失")
    t.ok(not (repo.root / ".agents/rules/team/eval-team/api.md").exists(), "卸载后受管规则消失")
    t.ok(asset_path.is_file(), "卸载后 .rdflow/assets/ 里的本地经验保留")
    data = _flow_json(repo, "context", "--path", "src/api/a.py", "--json")
    t.ok(data.get("team_pack") is None, "卸载后 context 不再带团队包")


def scenario_failure_retro(t: Checks) -> None:
    """错题本与离线复盘：重复失败自动记账、只读汇总、提案守界、经验跨仓导出接入。"""
    repo = Repo(t.folder)
    seed(repo)
    code, out = repo.flow("start", "--topic", "retro-demo", "--size", "M")
    t.code(code, 0, "建立工作项准备重复触发同一失败", out)
    for attempt in (1, 2):
        code, out = repo.flow("advance", "--topic", "retro-demo")
        t.ok(code == 2, "advance 缺证据失败（第 %d 次）" % attempt, out)
    events_path = repo.root / ".rdflow/events.jsonl"
    t.ok(events_path.is_file(), "失败自动追加错题本 events.jsonl")
    event_lines = [line for line in events_path.read_text(encoding="utf-8").splitlines() if line.strip()] if events_path.is_file() else []
    t.ok(len(event_lines) >= 2, "错题本至少记下两次相同失败", len(event_lines))
    stats = _flow_json(repo, "events", "stats", "--json")
    groups = stats.get("groups") or []
    t.ok(any(row.get("count", 0) >= 2 for row in groups), "events stats 聚类 count >= 2", groups)
    events_before = events_path.read_bytes() if events_path.is_file() else b""
    summary = _flow_json(repo, "retro", "summary", "--json")
    clusters = summary.get("clusters") or []
    t.ok(any(row.get("count", 0) >= 2 for row in clusters), "retro summary 输出高频失败聚类", clusters)
    t.ok(events_path.is_file() and events_path.read_bytes() == events_before, "retro summary 只读，不改错题本")
    code, out = repo.flow("retro", "propose")
    t.code(code, 0, "retro propose 生成复盘提案", out)
    draft = repo.root / ".rdflow/local/retro-proposal.md"
    t.ok(draft.is_file() and "仅供人工审阅" in draft.read_text(encoding="utf-8"), "提案草稿落在 .rdflow/local/ 且标注仅供人工审阅")
    code, out = repo.flow("retro", "propose", "--out", "skills/evil.md")
    t.ok(code == 2 and not (repo.root / "skills/evil.md").exists(), "retro propose 拒绝写入 skills/", out)
    repo.write("case.md", "evidence v1\n")
    code, out = repo.flow(
        "asset", "record", "--id", "retro-lesson", "--kind", "rule", "--scope", "src/api/**",
        "--summary", "Use the shared api recipe", "--why", "Learned from a repeated failure.",
        "--evidence", "case.md", "--incident",
    )
    t.code(code, 0, "记一条候选经验准备晋级导出", out)
    code, out = repo.flow("asset", "promote", "--id", "retro-lesson", "--reviewer", "human", "--run", "git --version")
    t.code(code, 0, "经验验证通过后晋级", out)
    pack_out = t.folder.parent / (t.folder.name + "-packout")
    code, out = repo.flow(
        "retro", "export-pack", "--out", str(pack_out), "--name", "retro-team",
        "--version", "1.0.0", "--assets-only",
    )
    t.code(code, 0, "retro export-pack 导出已验证经验", out)
    pack_meta_path = pack_out / "pack.json"
    pack_meta = json.loads(pack_meta_path.read_text(encoding="utf-8")) if pack_meta_path.is_file() else {}
    t.ok(pack_meta.get("assets") == ["retro-lesson"], "团队包只含已验证经验", pack_meta)
    second_root = t.folder.parent / (t.folder.name + "-second")
    second_root.mkdir(parents=True, exist_ok=True)
    second = Repo(second_root)
    second.write("README.md", "# second\n")
    second.commit_all("chore: seed second repo")
    code, out = second.flow("connect", "--pack", str(pack_out), "--apply")
    t.code(code, 0, "第二个仓库 connect --pack 接入导出包", out)
    imported = second.root / ".rdflow/assets/retro-lesson.json"
    t.ok(
        imported.is_file() and json.loads(imported.read_text(encoding="utf-8")).get("status") == "candidate",
        "跨仓接入的经验保持 candidate 状态",
    )
    data = _flow_json(second, "context", "--path", "src/api/a.py", "--json")
    t.ok(data.get("assets") == [], "候选经验在新仓库还不被召回", data.get("assets"))


SCENARIOS: List[Tuple[str, str, Callable[[Checks], None]]] = [
    ("bugfix-regression", "修 bug 并加回归测试，走完八个阶段", scenario_bugfix),
    ("acceptance-feature", "按验收条目做小功能", scenario_feature),
    ("module-migration", "模块迁移与越界保护", scenario_migration),
    ("interrupt-resume", "中断后冻结、续跑", scenario_resume),
    ("rejections", "不合格的 plan 和提交说明被拒绝", scenario_rejections),
    ("unattended", "无人值守：验收人、预算、受阻", scenario_unattended),
    ("scope-globs", "范围通配符的匹配规则", scenario_globs),
    ("plugin-manifest", "插件包能被工具识别", scenario_manifest),
    ("portable-memory", "项目接入、缺陷短规格和经验复用", scenario_portable),
    ("team-pack", "单向团队包接入、晋级召回与失效", scenario_team_pack),
    ("failure-retro", "错题本、离线复盘与经验跨仓导出", scenario_failure_retro),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="End-to-end checks for the AGX goal skill family.")
    parser.add_argument("--only", help="run one scenario by name")
    parser.add_argument("--md", action="store_true", help="also print a Markdown table")
    parser.add_argument("--json-out", help="write a structured summary JSON to this path")
    args = parser.parse_args()
    chosen = [row for row in SCENARIOS if not args.only or row[0] == args.only]
    if not chosen:
        print("没有这个场景。可选：%s" % "、".join(row[0] for row in SCENARIOS))
        return 2
    results = []
    base = Path(tempfile.mkdtemp(prefix="rdflow-evals-"))
    try:
        for name, title, function in chosen:
            started = time.time()
            folder = base / name
            folder.mkdir()
            checks = Checks(folder)
            try:
                function(checks)
            except Exception:  # noqa: BLE001 - a crash is a failed scenario, not a failed harness
                checks.ok(False, "场景中途出错", traceback.format_exc()[-600:])
            failed = [label for ok, label, _ in checks.items if not ok]
            results.append((name, title, checks, failed, time.time() - started))
    finally:
        shutil.rmtree(str(base), ignore_errors=True)
    for name, title, checks, failed, seconds in results:
        for ok, label, detail in checks.items:
            print("%s  %s  %s%s" % ("通过" if ok else "失败", name, label, ("  —— " + detail) if not ok and detail else ""))
        print("%s  %s：%d 项检查，失败 %d 项，%.1f 秒" % ("通过" if not failed else "失败", name, len(checks.items), len(failed), seconds))
        print()
    if args.md:
        print("| 场景 | 内容 | 检查数 | 失败 | 耗时 |")
        print("| --- | --- | --- | --- | --- |")
        for name, title, checks, failed, seconds in results:
            print("| `%s` | %s | %d | %d | %.1f 秒 |" % (name, title, len(checks.items), len(failed), seconds))
        print()
    total_failed = sum(len(row[3]) for row in results)
    total_checks = sum(len(row[2].items) for row in results)
    print("共 %d 个场景，%d 项检查，失败 %d 项。" % (len(results), total_checks, total_failed))
    if args.json_out:
        report = {
            "v": 1,
            "scenarios": [
                {
                    "name": name,
                    "title": title,
                    "checks": len(checks.items),
                    "failed": len(failed),
                    "passed": not failed,
                    "seconds": round(seconds, 1),
                }
                for name, title, checks, failed, seconds in results
            ],
            "total_scenarios": len(results),
            "total_checks": total_checks,
            "total_failed": total_failed,
        }
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = ROOT / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("JSON 报告已写入：%s" % out_path)
    return 1 if total_failed else 0


if __name__ == "__main__":
    sys.exit(main())
