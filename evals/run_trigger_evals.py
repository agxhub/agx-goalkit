#!/usr/bin/env python3
"""本机真实宿主触发对照评测（独立于离线 CI，不联网到评测框架本身）。

内置中英文请求样例集，覆盖七个 agx-goal-* 技能的正例与不应触发任何技能的
反例。--dry-run 只做离线结构与覆盖校验；--host 调用本机已安装的宿主 CLI
逐条实测，CLI 缺失时给出清晰中文提示并返回 2，不崩溃。

Usage::
    python3 evals/run_trigger_evals.py --list
    python3 evals/run_trigger_evals.py --dry-run
    python3 evals/run_trigger_evals.py --dry-run --json-out <path>
    python3 evals/run_trigger_evals.py --host claude [--only <case-id>] [--json-out <path>]

纯 Python 3.8+ 标准库。报告默认写入 evals/reports/（已加入 .gitignore）。
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
FAMILY = (
    "agx-goal-flow",
    "agx-goal-fix",
    "agx-goal-commit",
    "agx-goal-review",
    "agx-goal-resume",
    "agx-goal-knowledge",
    "agx-goal-write",
)

# 每个技能 3 条正例（中英文混合），最后 6 条为不应触发任何技能的反例，
# 共 27 条。expected_skill 为 None 表示预期不触发技能族中的任何技能。
CASES: List[Dict[str, Any]] = [
    # agx-goal-flow：需要规划的新需求 / 完整流程
    {"id": "flow-01", "prompt": "帮我把这个新需求从澄清开始走完整流程，先定验收标准再实施", "expected_skill": "agx-goal-flow", "lang": "zh", "kind": "positive"},
    {"id": "flow-02", "prompt": "Plan a multi-step feature with research, a written plan and staged gates before coding", "expected_skill": "agx-goal-flow", "lang": "en", "kind": "positive"},
    {"id": "flow-03", "prompt": "这个需求比较大，涉及好几个模块，先帮我澄清问题并写一份可以直接实施的 plan", "expected_skill": "agx-goal-flow", "lang": "zh", "kind": "positive"},
    # agx-goal-fix：原因清楚的小修
    {"id": "fix-01", "prompt": "帮我修一下这个 bug，原因已经明确，先写失败的测试再改", "expected_skill": "agx-goal-fix", "lang": "zh", "kind": "positive"},
    {"id": "fix-02", "prompt": "Fix this small regression, the cause is known, just add a failing test first", "expected_skill": "agx-goal-fix", "lang": "en", "kind": "positive"},
    {"id": "fix-03", "prompt": "这里报错了，改掉这一行就行，不用走完整流程", "expected_skill": "agx-goal-fix", "lang": "zh", "kind": "positive"},
    # agx-goal-commit：按格式提交
    {"id": "commit-01", "prompt": "帮我提交一下这次改动，提交说明要带需求条目并通过格式检查", "expected_skill": "agx-goal-commit", "lang": "zh", "kind": "positive"},
    {"id": "commit-02", "prompt": "把这些改动分开提交，每条提交说明写清原因和验收条目", "expected_skill": "agx-goal-commit", "lang": "zh", "kind": "positive"},
    {"id": "commit-03", "prompt": "Commit these changes with a well-formed message that carries the requirement entries", "expected_skill": "agx-goal-commit", "lang": "en", "kind": "positive"},
    # agx-goal-review：审查已有改动 / 别人的 PR
    {"id": "review-01", "prompt": "提交前审一下这些改动，看看有没有对不上的地方", "expected_skill": "agx-goal-review", "lang": "zh", "kind": "positive"},
    {"id": "review-02", "prompt": "看下这个 PR，链接在下面，只读审查不要改代码，出报告就行", "expected_skill": "agx-goal-review", "lang": "zh", "kind": "positive"},
    {"id": "review-03", "prompt": "Review this pull request against its description and report whether it can merge", "expected_skill": "agx-goal-review", "lang": "en", "kind": "positive"},
    # agx-goal-resume：中断后续跑
    {"id": "resume-01", "prompt": "刚才终端卡住了，先冻结现场，等会儿接着做", "expected_skill": "agx-goal-resume", "lang": "zh", "kind": "positive"},
    {"id": "resume-02", "prompt": "断网了一段时间，回来对比一下现场有没有变，然后继续没做完的工作", "expected_skill": "agx-goal-resume", "lang": "zh", "kind": "positive"},
    {"id": "resume-03", "prompt": "This work item was interrupted; show me where it stopped so I can resume it", "expected_skill": "agx-goal-resume", "lang": "en", "kind": "positive"},
    # agx-goal-knowledge：模块总结与经验沉淀
    {"id": "knowledge-01", "prompt": "更新模块总结，把这次改动的模块重新核对一遍", "expected_skill": "agx-goal-knowledge", "lang": "zh", "kind": "positive"},
    {"id": "knowledge-02", "prompt": "把这次的教训记下来，沉淀成一条以后能复用的经验", "expected_skill": "agx-goal-knowledge", "lang": "zh", "kind": "positive"},
    {"id": "knowledge-03", "prompt": "Record this lesson as a reusable asset and check whether the saved experience is still valid", "expected_skill": "agx-goal-knowledge", "lang": "en", "kind": "positive"},
    # agx-goal-write：写给人看或给 AI 看的文档
    {"id": "write-01", "prompt": "写一份竞品调研报告，要发给产品和研发同事看", "expected_skill": "agx-goal-write", "lang": "zh", "kind": "positive"},
    {"id": "write-02", "prompt": "docs 里这份技术调研报告 AI 味太重，帮我改得像人写的，数据和结论别动", "expected_skill": "agx-goal-write", "lang": "zh", "kind": "positive"},
    {"id": "write-03", "prompt": "Draft the release notes for this version as a document our users will read", "expected_skill": "agx-goal-write", "lang": "en", "kind": "positive"},
    # 反例：纯概念问答、日常问题和外部查询，不应触发任何技能
    {"id": "negative-01", "prompt": "Python 里 list 和 tuple 有什么区别？", "expected_skill": None, "lang": "zh", "kind": "negative"},
    {"id": "negative-02", "prompt": "What is the capital of France?", "expected_skill": None, "lang": "en", "kind": "negative"},
    {"id": "negative-03", "prompt": "今天天气怎么样，适合出去跑步吗？", "expected_skill": None, "lang": "zh", "kind": "negative"},
    {"id": "negative-04", "prompt": "帮我查一下这家公司的官网地址", "expected_skill": None, "lang": "zh", "kind": "negative"},
    {"id": "negative-05", "prompt": "Explain how photosynthesis works in simple terms", "expected_skill": None, "lang": "en", "kind": "negative"},
    {"id": "negative-06", "prompt": "这段话帮我改得通顺一点：我昨天去了一趟超市买东西", "expected_skill": None, "lang": "zh", "kind": "negative"},
]

HOST_BINARIES: Dict[str, Tuple[str, ...]] = {
    "claude": ("claude",),
    "codex": ("codex",),
    "cursor": ("cursor-agent", "agent", "cursor"),
}
HOST_ARGS: Dict[str, List[str]] = {
    "claude": ["-p", "{prompt}"],
    "codex": ["exec", "{prompt}"],
    "cursor": ["-p", "{prompt}"],
}
HOST_TIMEOUT_SECONDS = 180


def validate_cases(cases: List[Dict[str, Any]]) -> List[str]:
    errors: List[str] = []
    if len(cases) < 20:
        errors.append("样例总数不足 20 条：%d" % len(cases))
    ids = [str(case.get("id") or "") for case in cases]
    if len(set(ids)) != len(ids):
        errors.append("样例 id 有重复")
    for case in cases:
        if not case.get("id") or not case.get("prompt"):
            errors.append("样例缺少 id 或 prompt：%r" % (case,))
        expected = case.get("expected_skill")
        if expected is not None and expected not in FAMILY:
            errors.append("样例 %s 的 expected_skill 不在技能族：%r" % (case.get("id"), expected))
        if case.get("lang") not in ("zh", "en"):
            errors.append("样例 %s 的 lang 不是 zh/en：%r" % (case.get("id"), case.get("lang")))
        if case.get("kind") not in ("positive", "negative"):
            errors.append("样例 %s 的 kind 不是 positive/negative：%r" % (case.get("id"), case.get("kind")))
        if case.get("kind") == "positive" and expected not in FAMILY:
            errors.append("正例样例 %s 必须指定一个技能" % case.get("id"))
        if case.get("kind") == "negative" and expected is not None:
            errors.append("反例样例 %s 的 expected_skill 必须为 None" % case.get("id"))
    covered = sorted({str(case.get("expected_skill")) for case in cases if case.get("expected_skill")})
    for skill in FAMILY:
        if skill not in covered:
            errors.append("没有任何正例覆盖技能：%s" % skill)
    negatives = sum(1 for case in cases if case.get("kind") == "negative")
    if negatives < 5:
        errors.append("反例不足 5 条：%d" % negatives)
    return errors


def distribution(cases: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    result: Dict[str, Dict[str, int]] = {skill: {"positive": 0, "negative": 0} for skill in FAMILY}
    result["__negative__"] = {"positive": 0, "negative": 0}
    for case in cases:
        key = str(case.get("expected_skill")) if case.get("expected_skill") else "__negative__"
        bucket = result.setdefault(key, {"positive": 0, "negative": 0})
        kind = str(case.get("kind") or "")
        if kind in bucket:
            bucket[kind] += 1
    return result


def default_out_path(host: Optional[str]) -> Path:
    name = "trigger-eval-%s.json" % (host or "dry-run")
    return ROOT / "evals" / "reports" / name


def write_report(path: Path, report: Dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def dry_run_report() -> Dict[str, Any]:
    errors = validate_cases(CASES)
    positives = sum(1 for case in CASES if case.get("kind") == "positive")
    negatives = sum(1 for case in CASES if case.get("kind") == "negative")
    covered = sorted({str(case["expected_skill"]) for case in CASES if case.get("expected_skill")})
    return {
        "v": 1,
        "mode": "dry-run",
        "host": None,
        "ok": not errors,
        "errors": errors,
        "total": len(CASES),
        "total_cases": len(CASES),
        "positive": positives,
        "negative": negatives,
        "covered_skills": covered,
        "by_skill": distribution(CASES),
        "by_lang": dict(Counter(str(case.get("lang")) for case in CASES)),
        "cases": [dict(case) for case in CASES],
    }


def find_host_binary(host: str) -> Optional[str]:
    for name in HOST_BINARIES.get(host, ()):  # 只查本机 PATH，不联网
        found = shutil.which(name)
        if found:
            return found
    return None


def observed_skill(output: str) -> Optional[str]:
    hits = [skill for skill in FAMILY if skill in output]
    return hits[0] if hits else None


def run_host_case(binary: str, host: str, case: Dict[str, Any], workdir: Path) -> Dict[str, Any]:
    args = [binary] + [part.replace("{prompt}", str(case["prompt"])) for part in HOST_ARGS[host]]
    try:
        done = subprocess.run(
            args, cwd=str(workdir), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=HOST_TIMEOUT_SECONDS, check=False,
        )
        output = ((done.stdout or "") + (done.stderr or "")).strip()
        returncode: Optional[int] = done.returncode
    except subprocess.TimeoutExpired:
        output = "命令超时"
        returncode = None
    except OSError as exc:
        output = "启动命令失败：%s" % exc
        returncode = None
    seen = observed_skill(output)
    expected = case.get("expected_skill")
    hit = seen == expected
    return {
        "id": case.get("id"),
        "prompt": case.get("prompt"),
        "expected_skill": expected,
        "observed_skill": seen,
        "lang": case.get("lang"),
        "kind": case.get("kind"),
        "hit": hit,
        "returncode": returncode,
        "output_excerpt": output[-500:],
    }


def host_report(host: str, only: Optional[str]) -> Tuple[Dict[str, Any], int]:
    binary = find_host_binary(host)
    if not binary:
        searched = "、".join(HOST_BINARIES.get(host, ()))
        print(
            "未找到本机宿主 CLI（%s）：请先安装并确认 %s 在 PATH 里，或改用 --dry-run 只校验样例集。" % (host, searched),
            file=sys.stderr,
        )
        return {
            "v": 1, "mode": "host", "host": host, "ok": False,
            "error": "未找到本机宿主 CLI：%s" % host,
            "total": 0, "total_cases": 0, "hits": 0, "hit_rate": 0.0,
            "false_triggers": 0, "false_trigger_rate": 0.0, "results": [],
        }, 2
    selected = [case for case in CASES if not only or case.get("id") == only]
    if only and not selected:
        print("没有这个样例 id：%s（先用 --list 看全部）" % only, file=sys.stderr)
        return {
            "v": 1, "mode": "host", "host": host, "ok": False,
            "error": "没有这个样例 id：%s" % only,
            "total": 0, "total_cases": 0, "hits": 0, "hit_rate": 0.0,
            "false_triggers": 0, "false_trigger_rate": 0.0, "results": [],
        }, 2
    results: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="trigger-eval-") as tmp:
        workdir = Path(tmp)
        (workdir / "README.md").write_text("# trigger eval workspace\n", encoding="utf-8")
        for case in selected:
            results.append(run_host_case(binary, host, case, workdir))
            row = results[-1]
            print("%s %s 期望=%s 实际=%s" % ("命中" if row["hit"] else "未命中", row["id"], row["expected_skill"], row["observed_skill"]))
    positives = [row for row in results if row.get("kind") == "positive"]
    negatives = [row for row in results if row.get("kind") == "negative"]
    hits = sum(1 for row in positives if row["hit"])
    false_triggers = sum(1 for row in negatives if row["observed_skill"] is not None)
    report = {
        "v": 1,
        "mode": "host",
        "host": host,
        "binary": binary,
        "ok": hits == len(positives) and false_triggers == 0,
        "total": len(results),
        "total_cases": len(results),
        "positive": len(positives),
        "negative": len(negatives),
        "hits": hits,
        "hit_rate": (hits / len(positives)) if positives else 0.0,
        "false_triggers": false_triggers,
        "false_trigger_rate": (false_triggers / len(negatives)) if negatives else 0.0,
        "results": results,
    }
    return report, (0 if report["ok"] else 1)


def print_cases() -> int:
    print("共 %d 条样例（正例 %d，反例 %d）" % (
        len(CASES),
        sum(1 for case in CASES if case.get("kind") == "positive"),
        sum(1 for case in CASES if case.get("kind") == "negative"),
    ))
    for case in CASES:
        print("%-14s %-9s %-3s %-18s %s" % (
            case.get("id"), case.get("kind"), case.get("lang"), case.get("expected_skill") or "-", case.get("prompt"),
        ))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="本机真实宿主触发对照评测：先 --dry-run 校验样例集，再用 --host 实测。")
    parser.add_argument("--list", action="store_true", help="只列出内置样例，不写报告")
    parser.add_argument("--dry-run", action="store_true", help="离线校验样例总数、覆盖度与反例数并写报告")
    parser.add_argument("--host", choices=("claude", "codex", "cursor"), help="调用本机宿主 CLI 逐条实测")
    parser.add_argument("--only", help="只运行某个样例 id（与 --host 一起用）")
    parser.add_argument("--json-out", help="报告 JSON 路径，默认 evals/reports/trigger-eval-<host|dry-run>.json")
    args = parser.parse_args(argv)
    if args.list:
        return print_cases()
    if args.host and args.dry_run:
        parser.error("--dry-run 与 --host 不能同时使用")
    out_path = Path(args.json_out) if args.json_out else default_out_path(args.host)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    if args.host:
        report, code = host_report(args.host, args.only)
        if args.json_out or code != 2 or report.get("results") is not None:
            # CLI 缺失也写一份结构化报告（除非用户没有要求时仍按默认路径落盘，便于排查）
            write_report(out_path, report)
        print("报告已写入：%s" % out_path)
        print("共 %d 条，命中 %d，误触发 %d。" % (report["total"], report.get("hits", 0), report.get("false_triggers", 0)))
        return code
    # 无模式参数时默认干跑，行为与 --dry-run 一致。
    report = dry_run_report()
    selected = [case for case in CASES if not args.only or case.get("id") == args.only] if args.only else CASES
    if args.only:
        report = dict(report, total=len(selected), total_cases=len(selected), cases=selected)
        if not selected:
            report = dict(report, ok=False, errors=["没有这个样例 id：%s" % args.only])
    write_report(out_path, report)
    print("样例校验：共 %d 条，正例 %d，反例 %d，覆盖技能 %d/%d，错误 %d 项。" % (
        len(CASES), report["positive"], report["negative"], len(report["covered_skills"]), len(FAMILY), len(report["errors"]),
    ))
    for error in report["errors"]:
        print("  - %s" % error)
    print("报告已写入：%s" % out_path)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
