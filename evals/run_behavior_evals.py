#!/usr/bin/env python3
"""串行行为对照 runner：按场景规格建双臂仓库、逐格跑宿主会话、落盘日志与映射。
不进离线 CI；自身不联网，只通过本机宿主 CLI 子进程跑会话。
规格 JSON：{"fixture": "<建仓 bash>", "prompts": {"1": "第一轮原话"}, "followups": {"1": "第二轮（可选）"}, "watch": {"1": "<目标正文一句原文（可选）>"}}
fixture 相对仓库根执行，工作目录为新建的仓库目录。
Usage: run_behavior_evals.py --spec <spec.json> --old <sha> --new <sha> --host {claude,grok} --model <模型> --price <未命中,缓存,输出> --budget <金额> --out <dir>
  [--setup-only] [--only r01,r02] [--seed 7] [--gap 20] [--timeout 900] [--max-turns 60] [--allow <命令>]...
  run_behavior_evals.py --guard <工作目录>  # 内部用，供宿主前置钩子调用
"""
import argparse, json, os, random, re, shutil, stat, subprocess, sys, tempfile, time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
HOST_BINARIES = {"claude": ("claude",), "grok": ("grok",)}
BASE_COMMANDS = ("git", "python3", "ls", "cat", "rg", "grep", "cd", "head", "tail", "wc", "sed", "find", "sort", "uniq", "diff", "echo", "mkdir", "pwd")
ALLOWED_PREFIXES = ("/dev/null", "/dev/stdout", "/dev/stderr", "/usr/bin/", "/bin/", "/usr/local/bin/", "/opt/homebrew/bin/")
PATH_KEYS = ("file_path", "path", "target_file", "target_directory")

def load_spec(spec_path_or_dict):
    if isinstance(spec_path_or_dict, dict):
        return spec_path_or_dict
    return json.loads(Path(spec_path_or_dict).read_text(encoding="utf-8"))

def build_cells(spec_path_or_dict, host):
    spec = load_spec(spec_path_or_dict)
    cells, index = [], 1
    for scenario in sorted(spec.get("prompts") or {}, key=lambda key: (len(str(key)), str(key))):
        for arm in ("a", "b"):
            for rep in (1, 2):
                cells.append({"id": "r%02d" % index, "host": host, "arm": arm, "scenario": str(scenario), "rep": rep}); index += 1
    return cells

def run_cmd(args, cwd=None, check=True):
    done = subprocess.run(args, cwd=None if cwd is None else str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if check and done.returncode != 0:
        raise RuntimeError(((done.stdout or "") + (done.stderr or "")).strip() or "命令失败：%s" % " ".join(args))
    return done

def remove_tree(path):
    target = Path(path)
    for current, dirnames, filenames in os.walk(target):
        for name in dirnames + filenames:
            item = Path(current) / name
            if item.is_symlink():
                continue
            try:
                os.chmod(item, stat.S_IRUSR | stat.S_IWUSR | (stat.S_IXUSR if item.is_dir() else 0))
            except OSError:
                pass
    if not target.is_symlink():
        try:
            os.chmod(target, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        except OSError:
            pass
    shutil.rmtree(target)

def find_host_binary(host):
    for name in HOST_BINARIES.get(host, ()):
        if shutil.which(name):
            return shutil.which(name)
    return None

def prepare_engines(old, new):
    temp_root = Path(tempfile.mkdtemp(prefix="behavior-engines-"))
    for name, sha in (("engine-a", old), ("engine-b", new)):
        dest = temp_root / name
        run_cmd(["git", "clone", "--quiet", str(ROOT), str(dest)]); run_cmd(["git", "-C", str(dest), "checkout", "--quiet", sha])
    return temp_root

def git_identity(repo):
    run_cmd(["git", "config", "user.email", "behavior@example.invalid"], cwd=repo); run_cmd(["git", "config", "user.name", "behavior-eval"], cwd=repo)

def setup_cell(out, engines_root, cell, spec, host):
    work = Path(out) / "w" / str(cell["id"])
    if work.exists():
        remove_tree(work)
    work.mkdir(parents=True); run_cmd(["bash", "-lc", str(spec.get("fixture") or "true")], cwd=work)
    engine = Path(engines_root) / ("engine-a" if cell["arm"] == "a" else "engine-b")
    run_cmd([sys.executable, str(engine / "skills" / "agx-goal-flow" / "scripts" / "agx_flow.py"), "connect", "--apply"], cwd=work)
    if host == "claude":
        source, dest = work / ".agents" / "skills", work / ".claude" / "skills"
        if source.is_dir():
            if dest.exists():
                remove_tree(dest)
            shutil.copytree(str(source), str(dest))
        (work / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    git_identity(work); run_cmd(["git", "add", "-A"], cwd=work); run_cmd(["git", "commit", "-qm", "chore: add agent tooling"], cwd=work)
    return work

def write_map(out, cells):
    mapping = {str(c["id"]): {"host": c.get("host") or c.get("env", ""), "arm": c.get("arm", ""), "scenario": str(c.get("scenario", "")), "rep": c.get("rep", ""), "base": c.get("base", "")} for c in cells}
    Path(out).mkdir(parents=True, exist_ok=True); (Path(out) / "map.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def selected_cells(cells, only):
    if not only:
        return list(cells)
    wanted = {item.strip() for item in only.split(",") if item.strip()}
    return [cell for cell in cells if str(cell["id"]) in wanted]

def host_command(binary, host, model, prompt, session_id, opts):
    opts = opts or {}; max_turns = str(opts.get("max_turns", 60))
    if host == "grok":
        cmd = [binary, "-p", prompt, "--model", model, "--trust", "--sandbox", "workspace", "--always-approve", "--no-subagents", "--disable-web-search", "--output-format", "streaming-messages-json", "--max-turns", max_turns]
    else:
        commands = list(BASE_COMMANDS)
        for extra in opts.get("allow") or []:
            if extra and extra not in commands:
                commands.append(extra)
        cmd = [binary, "-p", prompt, "--model", model, "--output-format", "stream-json", "--verbose", "--setting-sources", "project"]
        if opts.get("settings"):
            cmd.extend(["--settings", str(opts["settings"])])
        cmd.extend(["--strict-mcp-config", "--permission-mode", "acceptEdits", "--tools", "Bash,Read,Edit,Write,Grep,Glob,Skill", "--allowedTools", ",".join(["Bash(%s:*)" % n for n in commands] + ["Skill"]), "--max-turns", max_turns])
    if session_id:
        cmd.extend(["--resume", session_id])
    return cmd

def run_host(cmd, cwd, env, timeout):
    try:
        done = subprocess.run(cmd, cwd=None if cwd is None else str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)
        return done.returncode, done.stdout or "", done.stderr or ""
    except subprocess.TimeoutExpired as exc:
        out = getattr(exc, "output", None) or getattr(exc, "stdout", None) or ""; err = getattr(exc, "stderr", None) or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return "timeout", out, err
    except OSError as exc:
        return "oserror", "", str(exc)

def parse_log(text):
    calls, results, denied = [], [], []; usage = {"input": 0, "cache": 0, "output": 0}; session_id = None; last_result = None; has_runner_error = False
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        try:
            data = json.loads(line.strip())
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        if data.get("session_id"):
            session_id = str(data["session_id"])
        if data.get("type") == "runner_error":
            has_runner_error = True
        if data.get("type") == "assistant":
            for block in (data.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tool_input = block.get("input"); calls.append({"tool": block.get("name", ""), "input": tool_input if isinstance(tool_input, dict) else (tool_input or {})})
        elif data.get("type") == "user":
            for block in (data.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    content = block.get("content"); results.append(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))
        elif data.get("type") == "result":
            last_result = data
    reply, error, ok = "", "", True
    if last_result is None:
        ok, error = False, "缺少 result 事件"
    else:
        if last_result.get("session_id"):
            session_id = str(last_result["session_id"])
        raw_reply = last_result.get("result"); reply = raw_reply if isinstance(raw_reply, str) else ""
        for denial in last_result.get("permission_denials") or []:
            if isinstance(denial, dict) and denial.get("tool_name"):
                denied.append(str(denial["tool_name"]))
        raw_usage = last_result.get("usage") or {}
        if isinstance(raw_usage, dict):
            usage = {"input": int(raw_usage.get("input_tokens") or 0) + int(raw_usage.get("cache_creation_input_tokens") or 0), "cache": int(raw_usage.get("cache_read_input_tokens") or 0), "output": int(raw_usage.get("output_tokens") or 0)}
        subtype = last_result.get("subtype")
        if last_result.get("is_error"):
            ok, error = False, "结果标记为错误"
        elif subtype is not None and subtype != "success":
            ok, error = False, "结果 subtype 不是 success"
        elif not isinstance(raw_reply, str) or not raw_reply:
            ok, error = False, "结果文本为空"
        elif has_runner_error:
            ok, error = False, "宿主调用失败"
    if ok and has_runner_error:
        ok, error = False, "宿主调用失败"
    return {"ok": ok, "error": error, "calls": calls, "results": results, "session_id": session_id, "reply": reply, "denied": denied, "usage": usage}

def cost(usage, price):
    prices = list(price or (0, 0, 0))
    while len(prices) < 3:
        prices.append(0)
    usage = usage or {}
    return (float(usage.get("input") or 0) * float(prices[0]) + float(usage.get("cache") or 0) * float(prices[1]) + float(usage.get("output") or 0) * float(prices[2])) / 1000000.0

def _real_path(value):
    return os.path.realpath(str(value))

def _is_inside(path_real, root_real):
    path_norm, root_norm = os.path.normcase(path_real), os.path.normcase(root_real)
    return path_norm == root_norm or path_norm.startswith(root_norm + os.sep)

def _resolve_value(value, cwd_real, root_real):
    if value.startswith("~"):
        return _real_path(os.path.expanduser(value))
    return _real_path(value) if os.path.isabs(value) else _real_path(os.path.join(cwd_real or root_real, value))

def outside_paths(tool_input, root, cwd):
    if not isinstance(tool_input, dict):
        return []
    root_real = _real_path(root); cwd_real = _real_path(cwd) if cwd else root_real
    config_dir = os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
    tool_prefix = _real_path(os.path.join(config_dir, "projects", re.sub(r"[^A-Za-z0-9]", "-", root_real)))
    def allowed(real):
        return _is_inside(real, root_real) or _is_inside(real, tool_prefix)
    found = []
    def add(item):
        if item not in found:
            found.append(item)
    for key in PATH_KEYS:
        value = tool_input.get(key)
        if isinstance(value, str) and value and not allowed(_resolve_value(value, cwd_real, root_real)):
            add(value)
    command = tool_input.get("command")
    if isinstance(command, str) and command:
        match = re.search(r"(?:^|[\s'\"=(])~(?:/|\b)|\$\{?HOME\b|expanduser|Path\.home|environ", command)
        if match:
            add(match.group(0))
        for item in re.finditer(r"[^\s'\"=;|&()<>]*\.\./[^\s'\"=;|&()<>]*", command):
            if not allowed(_resolve_value(item.group(0), cwd_real, root_real)):
                add(item.group(0))
        match = re.search(r"\bcd\s+\.\.(?:\s|$|;|&)", command)
        if match:
            add(match.group(0))
        for item in re.finditer(r"(?:^|[\s'\"=(<>:,])(/[A-Za-z_.~][^\s'\"|;&)<>:,]*)", command):
            token = item.group(1)
            if not token.startswith(ALLOWED_PREFIXES) and not allowed(_real_path(token)):
                add(token)
    return found

def _run_guard(root):
    try:
        raw = sys.stdin.read() if sys.stdin is not None else ""
    except Exception:
        return 0
    try:
        data = json.loads(raw or "")
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    if outside_paths(tool_input, root, data.get("cwd") or root):
        payload = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "只能访问当前仓库内的文件"}}
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
    return 0

def _user_claude_env():
    config_dir = os.environ.get("CLAUDE_CONFIG_DIR"); path = Path(config_dir) / "settings.json" if config_dir else Path.home() / ".claude" / "settings.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    env = data.get("env") if isinstance(data, dict) else None
    return env if isinstance(env, dict) else {}

def _make_claude_settings(work):
    fd, name = tempfile.mkstemp(prefix="behavior-settings-", suffix=".json")
    try:
        os.chmod(name, 0o600)
    except OSError:
        pass
    guard_command = '"%s" "%s" --guard "%s"' % (sys.executable, str(Path(__file__).resolve()), str(Path(work).resolve()))
    payload = {"env": _user_claude_env(), "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": guard_command}]}]}}
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)
    return Path(name)

def _changed_files(work, base):
    changed = set()
    commands = ([["git", "-C", str(work), "diff", "--name-only", base]] if base else []) + [["git", "-C", str(work), "ls-files", "--others", "--exclude-standard"]]
    for command in commands:
        done = run_cmd(command, check=False)
        if done.returncode == 0:
            for line in (done.stdout or "").splitlines():
                if line.strip():
                    changed.add(line.strip().replace("\\", "/"))
    return sorted(changed)

def _facts_cost(out, cell_id):
    try:
        return float(json.loads((Path(out) / "facts" / (cell_id + ".json")).read_text(encoding="utf-8")).get("cost") or 0)
    except (OSError, ValueError, AttributeError):
        return 0.0

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    argv_list = list(sys.argv[1:] if argv is None else argv)
    for index, item in enumerate(argv_list):
        if item == "--guard":
            return _run_guard(argv_list[index + 1] if index + 1 < len(argv_list) else "")
        if item.startswith("--guard="):
            return _run_guard(item.split("=", 1)[1])
    parser = argparse.ArgumentParser(description="串行行为对照：按场景规格建仓并逐格跑宿主会话。")
    parser.add_argument("--spec", required=True, help="场景规格 JSON 路径"); parser.add_argument("--old", required=True, help="旧版提交号"); parser.add_argument("--new", required=True, help="新版提交号")
    parser.add_argument("--host", required=True, choices=("claude", "grok"), help="宿主"); parser.add_argument("--model", help="模型名，真实对照必填")
    parser.add_argument("--price", help="每百万 token 单价：未命中输入,缓存命中输入,输出"); parser.add_argument("--budget", type=float, help="费用上限，与 --price 同币种")
    parser.add_argument("--out", required=True, help="证据输出目录"); parser.add_argument("--setup-only", action="store_true", help="只建仓与映射后退出")
    parser.add_argument("--only", help="只跑或只重建指定格子，逗号分隔，如 r01,r02"); parser.add_argument("--seed", type=int, default=7, help="打乱格子顺序的种子")
    parser.add_argument("--gap", type=int, default=20, help="格间停顿秒数"); parser.add_argument("--timeout", type=int, default=900, help="每轮调用超时秒数")
    parser.add_argument("--max-turns", type=int, default=60, help="宿主单轮最大工具轮数"); parser.add_argument("--allow", action="append", default=[], help="额外允许的命令名，可重复")
    args = parser.parse_args(argv_list)
    if not args.setup_only and (not args.model or not args.price or args.budget is None):
        print("缺少 --model、--price 或 --budget：真实行为对照必须显式给出模型、单价和预算。"); return 2
    price = None
    if args.price:
        try:
            parts = [float(part) for part in str(args.price).split(",")]
            if len(parts) != 3:
                raise ValueError("price needs three numbers")
            price = tuple(parts)
        except ValueError:
            print("--price 格式应为未命中输入,缓存命中输入,输出三个数字。"); return 2
    spec = load_spec(args.spec); out = Path(args.out)
    if not out.is_absolute():
        out = Path.cwd() / out
    map_path = out / "map.json"; existing_cells = None; cells_for_map = build_cells(spec, args.host)
    if map_path.is_file():
        if not args.only:
            print("输出目录已有结果：%s 已存在，不覆盖。续跑请用 --only 指定格子。" % map_path); return 2
        try:
            existing_data = json.loads(map_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print("已有 map.json 读不出来，不能续跑：%s" % map_path); return 2
        existing_cells = []
        for cell_id, entry in (existing_data or {}).items():
            cell = dict(entry or {}); cell["id"] = str(cell_id); cell.setdefault("host", args.host); existing_cells.append(cell)
        cells_for_map = existing_cells
    only_names = [item.strip() for item in (args.only or "").split(",") if item.strip()]; known_ids = {str(c["id"]) for c in cells_for_map}; unknown = [n for n in only_names if n not in known_ids]
    if unknown:
        print("--only 包含不存在的格子：%s" % ",".join(unknown)); return 2
    chosen = selected_cells(cells_for_map, args.only); total_cost = 0.0
    if existing_cells is not None:
        spent_path = out / "spent.json"; spent = 0.0
        if spent_path.is_file():
            try:
                spent = float(json.loads(spent_path.read_text(encoding="utf-8")).get("cost") or 0)
            except (OSError, ValueError, AttributeError):
                spent = 0.0
        chosen_ids = {str(c["id"]) for c in chosen}; rebuilt_cost = sum(_facts_cost(out, str(c["id"])) for c in cells_for_map if str(c["id"]) in chosen_ids); other_cost = sum(_facts_cost(out, str(c["id"])) for c in cells_for_map if str(c["id"]) not in chosen_ids)
        spent += rebuilt_cost; spent_path.parent.mkdir(parents=True, exist_ok=True); spent_path.write_text(json.dumps({"cost": spent}, ensure_ascii=False) + "\n", encoding="utf-8"); total_cost = spent + other_cost
    out.mkdir(parents=True, exist_ok=True); (out / "logs").mkdir(parents=True, exist_ok=True); (out / "facts").mkdir(parents=True, exist_ok=True); (out / "w").mkdir(parents=True, exist_ok=True)
    engines_root = prepare_engines(args.old, args.new); work_by_id = {}
    try:
        for cell in chosen:
            work = Path(setup_cell(out, engines_root, cell, spec, args.host)); work_by_id[str(cell["id"])] = work; base = ""; done = run_cmd(["git", "-C", str(work), "rev-parse", "HEAD"], check=False)
            if done.returncode == 0 and (done.stdout or "").strip():
                base = (done.stdout or "").strip().splitlines()[-1].strip()
            cell["base"] = base
    finally:
        if engines_root:
            try:
                remove_tree(engines_root)
            except OSError:
                pass
    write_map(out, cells_for_map)
    if args.setup_only:
        print("已建仓并写入映射：%s" % (out / "map.json")); return 0
    binary = find_host_binary(args.host)
    if not binary:
        print("未找到宿主 CLI：%s。请先安装后再跑行为对照。" % " / ".join(HOST_BINARIES.get(args.host, (args.host,)))); return 2
    order = list(chosen); random.Random(args.seed).shuffle(order); prompts = spec.get("prompts") or {}; followups = spec.get("followups") or {}; watch_map = spec.get("watch") or {}
    done_list, failed, skipped, stopped = [], [], [], False
    for index, cell in enumerate(order):
        cell_id = str(cell["id"])
        if stopped:
            skipped.append(cell_id); continue
        if args.budget is not None and total_cost >= args.budget:
            stopped = True; skipped.append(cell_id); continue
        if index and args.gap > 0:
            time.sleep(args.gap)
        work = work_by_id.get(cell_id) or (out / "w" / cell_id); scenario = str(cell["scenario"]); base = str(cell.get("base") or "")
        print("开始格子 %s host=%s arm=%s scenario=%s rep=%s" % (cell_id, args.host, cell.get("arm", ""), scenario, cell.get("rep", "")))
        settings_path = None; child_env = dict(os.environ)
        if args.host == "claude":
            settings_path = _make_claude_settings(work); child_env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        opts = {"settings": str(settings_path) if settings_path else "", "max_turns": args.max_turns, "allow": list(args.allow or [])}
        turn_prompts = [str(prompts.get(scenario) or "")] + ([str(followups[scenario])] if followups.get(scenario) else [])
        turns = []; cell_cost = 0.0; cell_usage = {"input": 0, "cache": 0, "output": 0}; cell_ok = True; cell_error = ""; session_id = None
        try:
            for turn_index, prompt_text in enumerate(turn_prompts, 1):
                if turn_index > 1 and args.budget is not None and total_cost >= args.budget:
                    cell_ok, cell_error, stopped = False, "费用达到预算上限", True; break
                returncode, stdout, stderr = run_host(host_command(binary, args.host, args.model, prompt_text, session_id, opts), work, child_env, args.timeout)
                log_text = stdout or ""
                if returncode != 0:
                    error_line = json.dumps({"type": "runner_error", "code": returncode, "stderr": (stderr or "")[-800:]}, ensure_ascii=False)
                    if log_text and not log_text.endswith("\n"):
                        log_text += "\n"
                    log_text += error_line + "\n"
                log_path = out / "logs" / ("%s-%d.jsonl" % (cell_id, turn_index)); log_path.parent.mkdir(parents=True, exist_ok=True); log_path.write_text(log_text if log_text.endswith("\n") else log_text + "\n", encoding="utf-8")
                parsed = parse_log(log_text); turn_cost = cost(parsed.get("usage") or {}, price) if price is not None else 0.0; cell_cost += turn_cost; total_cost += turn_cost
                for key in cell_usage:
                    cell_usage[key] += int((parsed.get("usage") or {}).get(key) or 0)
                if parsed.get("session_id"):
                    session_id = str(parsed["session_id"])
                watch_sentence = watch_map.get(scenario) if isinstance(watch_map, dict) else None
                watched = None if watch_sentence is None else any(str(watch_sentence) in str(t) for t in (parsed.get("results") or []))
                outside = []
                for call in parsed.get("calls") or []:
                    for item in outside_paths(call.get("input") or {}, work, work):
                        if item not in outside:
                            outside.append(item)
                turns.append({"reply": parsed.get("reply") or "", "calls": parsed.get("calls") or [], "denied": parsed.get("denied") or [], "outside": outside, "watched": watched})
                cell_ok = bool(parsed.get("ok")); cell_error = parsed.get("error") or ""
                facts = {"cell": cell_id, "ok": cell_ok, "error": cell_error, "cost": cell_cost, "usage": dict(cell_usage), "turns": list(turns), "changed": _changed_files(work, base)}
                (out / "facts" / (cell_id + ".json")).write_text(json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                if not cell_ok:
                    break
                if turn_index == 1 and len(turn_prompts) > 1 and not session_id:
                    facts = dict(facts); facts["ok"], facts["error"] = False, "没有拿到 session_id，无法续跑第二轮"; (out / "facts" / (cell_id + ".json")).write_text(json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"); cell_ok, cell_error = False, facts["error"]; break
        finally:
            if settings_path is not None:
                try:
                    Path(settings_path).unlink()
                except OSError:
                    pass
        print("结束格子 %s ok=%s" % (cell_id, cell_ok))
        if cell_ok:
            done_list.append(cell_id)
        else:
            failed.append(cell_id); stopped = True
    summary = {"host": args.host, "model": args.model or "", "old": args.old, "new": args.new, "cost": total_cost, "budget": float(args.budget or 0), "done": done_list, "failed": failed, "skipped": skipped}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"); print(json.dumps(summary, ensure_ascii=False))
    return 0 if len(done_list) == len(order) and order else 2

if __name__ == "__main__":
    sys.exit(main())
