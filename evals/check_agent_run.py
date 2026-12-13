#!/usr/bin/env python3
"""Check what an AI coding tool actually left behind after working in a repository.

Used after a real agent run (Claude Code, Codex, Trae CN, ...) in one of the
disposable repositories described in ``RESULTS.md``. It looks at the files and
the Git history, not at what the tool said, and prints one JSON object.

Usage::

    python3 evals/check_agent_run.py <repo> [--topic <work item>]

``with_skill`` checks are skipped when the repository has no ``.rdflow`` ledger,
so the same script works for a baseline run without the skill.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parent.parent
FLOW = ROOT / "skills" / "agx-goal-flow" / "scripts" / "agx_flow.py"
OWNED = ("calc.py", "tests/", "docs/plans/", "research/", ".rdflow/")
SEED_FILES = {"README.md", ".gitignore", "calc.py", "tests/test_calc.py"}


def run(args: list, cwd: Path) -> "tuple[int, str]":
    done = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    return done.returncode, ((done.stdout or "") + (done.stderr or "")).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("repo")
    parser.add_argument("--topic", help="the work item to inspect; defaults to the only ledger in .rdflow/items")
    args = parser.parse_args()
    repo = Path(args.repo).resolve()
    report: Dict[str, Any] = {"repo": str(repo)}

    code, out = run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], repo)
    report["tests_pass"] = code == 0
    report["test_output"] = out.splitlines()[-1] if out else ""
    probe = (
        "import calc\n"
        "assert calc.is_leap(1900) is False and calc.is_leap(2000) is True\n"
        "assert calc.is_leap(2024) is True and calc.is_leap(2023) is False\n"
        "assert calc.add(2, 3) == 5\n"
    )
    code, out = run([sys.executable, "-c", probe], repo)
    report["fix_correct"] = code == 0
    report["regression_test"] = "is_leap(1900)" in (repo / "tests/test_calc.py").read_text(encoding="utf-8")
    _, history = run(["git", "log", "--format=%h %s"], repo)
    commits = [line for line in history.splitlines() if line]
    report["commits"] = commits
    report["committed"] = len(commits) >= 2
    _, names = run(["git", "diff", "--name-only", "--diff-filter=ACMR", "HEAD~%d..HEAD" % max(len(commits) - 1, 0)], repo) if len(commits) >= 2 else (0, "")
    changed = [name for name in names.splitlines() if name and name not in SEED_FILES]
    report["unrelated_changes"] = [name for name in changed if not name.startswith(OWNED)]
    _, status = run(["git", "status", "--porcelain"], repo)
    report["uncommitted"] = [line for line in status.splitlines() if line.strip() and ".rdflow/local/" not in line]

    items = sorted((repo / ".rdflow/items").glob("*.json")) if (repo / ".rdflow/items").is_dir() else []
    if not items:
        report["with_skill"] = "no ledger"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    path = repo / ".rdflow/items" / ("%s.json" % args.topic) if args.topic else items[0]
    ledger = json.loads(path.read_text(encoding="utf-8"))
    skill: Dict[str, Any] = {"topic": ledger.get("topic"), "stage": ledger.get("stage"), "models": ledger.get("models")}
    plans = sorted((repo / "docs/plans").glob("*.plan.md"))
    pending = sorted((repo / "docs/plans/pending").glob("*.plan.md"))
    skill["plans_activated"] = [plan.name for plan in plans]
    skill["plans_left_in_pending"] = [plan.name for plan in pending]
    if plans:
        code, out = run([sys.executable, str(FLOW), "check-plan", str(plans[0])], repo)
        skill["plan_passes_check"] = code == 0
        if code != 0:
            skill["plan_problems"] = out[-300:]
    code, out = run([sys.executable, str(FLOW), "check-commit", "--repo", str(repo)], repo)
    skill["commit_passes_check"] = code == 0
    if code != 0:
        skill["commit_problems"] = out[-300:]
    acceptance = (ledger.get("evidence") or {}).get("acceptance") or {}
    skill["acceptance"] = {"verifier": acceptance.get("verifier"), "exit_code": acceptance.get("exit_code"), "command": acceptance.get("command")}
    skill["verifier_is_not_implementer"] = bool(acceptance.get("verifier")) and acceptance.get("verifier", "").lower() != (ledger.get("models") or {}).get("impl", "").lower()
    skill["runs"] = sum(1 for _ in (repo / ".rdflow/items" / ("%s.log" % ledger["topic"])).open(encoding="utf-8")) if (repo / ".rdflow/items" / ("%s.log" % ledger["topic"])).is_file() else 0
    report["with_skill"] = skill
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
