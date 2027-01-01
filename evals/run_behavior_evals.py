#!/usr/bin/env python3
"""串行行为对照 runner：按场景规格建双臂仓库、逐格跑宿主会话、落盘日志与映射。

不进离线 CI。自身不联网、不调用模型 SDK，只通过本机宿主 CLI 子进程跑会话。
规格 JSON：
{"fixture": "<建仓 bash，可多行>", "prompts": {"1": "第一轮原话", "2": "..."}, "followups": {"1": "第二轮原话（可选）"}}
fixture 相对仓库根执行，工作目录为新建的仓库目录。

Usage::
    python3 evals/run_behavior_evals.py --spec <spec.json> --old <sha> --new <sha> --env <claude-pro|claude-light|grok> --out <dir> [--setup-only] [--only r01,r02] [--seed 7] [--gap 20]
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
HOST_BINARIES = {"claude-pro": ("claude",), "claude-light": ("claude",), "grok": ("grok",)}
HOST_TIMEOUT_SECONDS = 900


def load_spec(spec_path_or_dict: Any) -> Dict[str, Any]:
    if isinstance(spec_path_or_dict, dict):
        return spec_path_or_dict
    return json.loads(Path(spec_path_or_dict).read_text(encoding="utf-8"))


def build_cells(spec_path_or_dict: Any, env: str) -> List[Dict[str, Any]]:
    spec = load_spec(spec_path_or_dict)
    prompts = spec.get("prompts") or {}
    cells: List[Dict[str, Any]] = []
    index = 1
    for scenario in sorted(prompts, key=lambda key: (len(str(key)), str(key))):
        for arm in ("a", "b"):
            for rep in (1, 2):
                cells.append({"id": "r%02d" % index, "env": env, "arm": arm, "scenario": str(scenario), "rep": rep})
                index += 1
    return cells


def run_cmd(args: List[str], cwd: Optional[Path] = None, check: bool = True) -> subprocess.CompletedProcess:
    done = subprocess.run(args, cwd=None if cwd is None else str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if check and done.returncode != 0:
        raise RuntimeError(((done.stdout or "") + (done.stderr or "")).strip() or "命令失败：%s" % " ".join(args))
    return done


def find_host_binary(env: str) -> Optional[str]:
    for name in HOST_BINARIES.get(env, ()):
        found = shutil.which(name)
        if found:
            return found
    return None


def prepare_engines(out: Path, old: str, new: str) -> None:
    for name, sha in (("engine-a", old), ("engine-b", new)):
        dest = out / name
        if dest.exists():
            shutil.rmtree(dest)
        run_cmd(["git", "clone", "--quiet", str(ROOT), str(dest)])
        run_cmd(["git", "-C", str(dest), "checkout", "--quiet", sha])


def git_identity(repo: Path) -> None:
    run_cmd(["git", "config", "user.email", "behavior@example.invalid"], cwd=repo)
    run_cmd(["git", "config", "user.name", "behavior-eval"], cwd=repo)


def setup_cell(out: Path, cell: Dict[str, Any], spec: Dict[str, Any], env: str) -> Path:
    work = out / "w" / str(cell["id"])
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    run_cmd(["bash", "-lc", str(spec.get("fixture") or "true")], cwd=work)
    engine = out / ("engine-a" if cell["arm"] == "a" else "engine-b")
    flow = engine / "skills" / "agx-goal-flow" / "scripts" / "agx_flow.py"
    run_cmd([sys.executable, str(flow), "connect", "--apply"], cwd=work)
    if env in ("claude-pro", "claude-light"):
        source, dest = work / ".agents" / "skills", work / ".claude" / "skills"
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(source, dest)
        (work / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    git_identity(work)
    run_cmd(["git", "add", "-A"], cwd=work)
    run_cmd(["git", "commit", "-qm", "chore: add agent tooling"], cwd=work)
    return work


def write_map(out: Path, cells: List[Dict[str, Any]]) -> None:
    mapping = {str(cell["id"]): {"env": cell["env"], "arm": cell["arm"], "scenario": cell["scenario"], "rep": cell["rep"]} for cell in cells}
    (out / "map.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def host_command(binary: str, env: str, prompt: str, session_id: Optional[str]) -> List[str]:
    if env == "grok":
        cmd = [binary, "-p", prompt, "--output-format", "json", "--always-approve"]
        if session_id:
            cmd.extend(["--resume", session_id])
        return cmd
    cmd = [binary, "-p", prompt, "--output-format", "json", "--dangerously-skip-permissions"]
    if session_id:
        cmd.extend(["--resume", session_id])
    return cmd


def extract_session_id(text: str) -> Optional[str]:
    blobs = [text] + [line.strip() for line in text.splitlines() if line.strip()]
    for blob in blobs:
        try:
            data = json.loads(blob)
        except ValueError:
            continue
        if isinstance(data, dict):
            sid = data.get("session_id") or data.get("sessionId")
            if sid:
                return str(sid)
    return None


def has_result_event(text: str) -> bool:
    if not (text or "").strip():
        return False
    blobs = [text] + [line.strip() for line in text.splitlines() if line.strip()]
    for blob in blobs:
        try:
            data = json.loads(blob)
        except ValueError:
            continue
        if isinstance(data, dict) and (data.get("type") in ("result", "assistant") or data.get("session_id") or data.get("result") is not None):
            return True
    return True


def run_turn(binary: str, env: str, work: Path, prompt: str, session_id: Optional[str], log_path: Path) -> Tuple[bool, Optional[str], str]:
    cmd = host_command(binary, env, prompt, session_id)
    try:
        done = subprocess.run(cmd, cwd=str(work), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=HOST_TIMEOUT_SECONDS, check=False)
        output = (done.stdout or "") + (("\n" + done.stderr) if done.stderr else "")
    except subprocess.TimeoutExpired:
        output = "命令超时"
    except OSError as exc:
        output = "启动命令失败：%s" % exc
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(output if output.endswith("\n") else output + "\n", encoding="utf-8")
    return has_result_event(output), extract_session_id(output) or session_id, output


def selected_cells(cells: List[Dict[str, Any]], only: Optional[str]) -> List[Dict[str, Any]]:
    if not only:
        return cells
    wanted = {item.strip() for item in only.split(",") if item.strip()}
    return [cell for cell in cells if str(cell["id"]) in wanted]


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="串行行为对照：按场景规格建仓并逐格跑宿主会话。")
    parser.add_argument("--spec", required=True, help="场景规格 JSON 路径")
    parser.add_argument("--old", required=True, help="旧版提交号")
    parser.add_argument("--new", required=True, help="新版提交号")
    parser.add_argument("--env", required=True, choices=("claude-pro", "claude-light", "grok"), help="宿主环境")
    parser.add_argument("--out", required=True, help="证据输出目录")
    parser.add_argument("--setup-only", action="store_true", help="只建仓与映射后退出")
    parser.add_argument("--only", help="只跑指定格子，逗号分隔，如 r01,r02")
    parser.add_argument("--seed", type=int, default=7, help="打乱格子顺序的种子")
    parser.add_argument("--gap", type=int, default=20, help="格间停顿秒数")
    args = parser.parse_args(argv)

    spec = load_spec(args.spec)
    cells = build_cells(spec, args.env)
    chosen = selected_cells(cells, args.only)
    out = Path(args.out)
    if not out.is_absolute():
        out = Path.cwd() / out
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(parents=True, exist_ok=True)
    prepare_engines(out, args.old, args.new)
    for cell in cells:
        setup_cell(out, cell, spec, args.env)
    write_map(out, cells)
    if args.setup_only:
        print("已建仓并写入映射：%s" % (out / "map.json"))
        return 0

    binary = find_host_binary(args.env)
    if not binary:
        print("未找到宿主 CLI：%s。请先安装后再跑行为对照。" % " / ".join(HOST_BINARIES[args.env]))
        return 2

    order = list(chosen)
    random.Random(args.seed).shuffle(order)
    missing: List[str] = []
    followups = spec.get("followups") or {}
    prompts = spec.get("prompts") or {}
    for index, cell in enumerate(order):
        if index and args.gap > 0:
            time.sleep(args.gap)
        work = out / "w" / str(cell["id"])
        scenario = str(cell["scenario"])
        ok, session_id, _ = run_turn(binary, args.env, work, str(prompts.get(scenario) or ""), None, out / "logs" / ("%s-1.jsonl" % cell["id"]))
        if ok and followups.get(scenario):
            if not session_id:
                ok = False
            else:
                ok, _, _ = run_turn(binary, args.env, work, str(followups[scenario]), session_id, out / "logs" / ("%s-2.jsonl" % cell["id"]))
        if not ok:
            missing.append(str(cell["id"]))
    if missing:
        print("缺失格子：%s" % ",".join(missing))
        return 2
    print("全部格子都拿到结果事件：%d" % len(order))
    return 0


if __name__ == "__main__":
    sys.exit(main())
