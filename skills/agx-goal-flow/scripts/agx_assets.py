"""Project lessons stay candidates until evidence, review and a passing check agree."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from agx_shared import (
    SLUG_RE, Stop, check_public, checked_scope, matches, now_iso, project_file, read_json,
    relative_name, write_json,
)


KINDS = ("rule", "decision", "recipe", "case")
SHA = re.compile(r"^[0-9a-f]{7,64}$")
HEX = re.compile(r"^[0-9a-f]{64}$")
REQUIRED = ("v", "id", "kind", "scope", "summary", "why", "topic", "incident", "evidence", "status")
STATUSES = ("candidate", "verified", "stale", "retired")


def assets_dir(root: Path) -> Path:
    folder = root / ".rdflow" / "assets"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise Stop("经验目录不可用。")
    return folder


def asset_path(root: Path, asset_id: str) -> Path:
    if not isinstance(asset_id, str) or not SLUG_RE.fullmatch(asset_id):
        raise Stop("经验编号只能用小写字母、数字、点、横线、下划线。")
    return project_file(root, ".rdflow/assets/%s.json" % asset_id)


def _git(root: Path, *args: str) -> Tuple[int, str]:
    try:
        done = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args], cwd=str(root),
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
        )
    except (FileNotFoundError, NotADirectoryError):
        return 127, ""
    return done.returncode, (done.stdout or "").strip()


def _blocked_ref(name: str) -> bool:
    lower = name.lower()
    return (
        lower == ".env" or lower.startswith(".env.")
        or lower == ".git" or lower.startswith(".git/")
        or lower == ".rdflow/local" or lower.startswith(".rdflow/local/")
    )


def _file_evidence(root: Path, ref: str) -> Dict[str, str]:
    name = relative_name(ref)
    if _blocked_ref(name):
        raise Stop("这类路径不能作为经验证据。")
    path = project_file(root, name)
    if not path.is_file():
        raise Stop("找不到证据文件。")
    return {"ref": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def _commit_evidence(root: Path, raw: str) -> Dict[str, str]:
    token = raw[4:] if raw.startswith("git:") else raw
    if token.upper() == "HEAD" or not SHA.fullmatch(token.lower()):
        raise Stop("提交证据要写成 git: 加提交号，不能用 HEAD 或其它名字。")
    code, sha = _git(root, "rev-parse", "--verify", "%s^{commit}" % token.lower())
    if code != 0 or not sha:
        raise Stop("找不到这个提交。")
    return {"ref": "git:" + sha, "sha256": sha}


def parse_evidence(root: Path, refs: Sequence[str]) -> List[Dict[str, str]]:
    found: List[Dict[str, str]] = []
    seen = set()
    for raw in refs:
        item = _commit_evidence(root, raw) if raw.startswith("git:") else _file_evidence(root, raw)
        if item["sha256"] in seen:
            continue
        seen.add(item["sha256"])
        found.append(item)
    if not found:
        raise Stop("至少提供一条可定位的证据。")
    return found


def _fingerprint(record: Dict[str, Any]) -> str:
    payload = {key: record.get(key) for key in ("id", "kind", "scope", "summary", "why", "topic", "incident", "evidence")}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _load(path: Path) -> Dict[str, Any]:
    data = read_json(path)
    if not isinstance(data, dict) or data.get("v") != 1:
        raise Stop("经验文件结构不对。")
    missing = [key for key in REQUIRED if key not in data]
    if missing or data.get("status") not in STATUSES or data.get("kind") not in KINDS:
        raise Stop("经验文件结构不对。")
    if data.get("id") != path.stem or not isinstance(data.get("evidence"), list) or not data["evidence"]:
        raise Stop("经验文件结构不对。")
    checked_scope(data.get("scope"))
    for row in data["evidence"]:
        if not isinstance(row, dict) or not isinstance(row.get("ref"), str) or not HEX.fullmatch(str(row.get("sha256") or "")) and not SHA.fullmatch(str(row.get("sha256") or "")):
            raise Stop("经验文件结构不对。")
    return data


def _current_digest(root: Path, row: Dict[str, str]) -> Optional[str]:
    ref = row["ref"]
    try:
        if ref.startswith("git:"):
            return _commit_evidence(root, ref)["sha256"]
        return _file_evidence(root, ref)["sha256"]
    except Stop:
        return None


def live_status(root: Path, record: Dict[str, Any]) -> str:
    if record.get("status") == "retired":
        return "retired"
    if record.get("status") == "verified":
        if record.get("fingerprint") != _fingerprint(record):
            return "stale"
        for row in record["evidence"]:
            if _current_digest(root, row) != row["sha256"]:
                return "stale"
        return "verified"
    return "candidate" if record.get("status") != "stale" else "stale"


def _public(record: Dict[str, Any], status: str, slim: bool = False) -> Dict[str, Any]:
    row = {
        "id": record["id"], "kind": record["kind"], "status": status,
        "scope": record["scope"], "summary": record["summary"], "why": record["why"],
        "topic": record.get("topic") or "", "incident": bool(record.get("incident")),
        "evidence": [item["ref"] for item in record["evidence"]],
    }
    if not slim and record.get("reason"):
        row["reason"] = record["reason"]
    return row


def _all(root: Path) -> List[Tuple[Path, Dict[str, Any]]]:
    folder = assets_dir(root)
    if not folder.is_dir():
        return []
    rows = []
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            raise Stop("经验目录含有不能读取的文件。")
        rows.append((path, _load(path)))
    return rows


def _guard(text: str, banned: Sequence[str]) -> None:
    check_public(text, banned)


def record_asset(root: Path, args: Any, banned: Sequence[str], topic_exists: Callable[[str], bool]) -> int:
    path = asset_path(root, args.id)
    incoming = parse_evidence(root, args.evidence)
    if path.exists():
        current = _load(path)
        if current["status"] == "retired":
            raise Stop("已退役的经验不能再追加证据。")
        for field in ("kind", "summary", "why", "topic"):
            value = getattr(args, field, None)
            if value not in (None, "", current.get(field) if field != "topic" else current.get("topic") or ""):
                if field == "kind" and value == current["kind"]:
                    continue
                if field != "kind" and value == current.get(field):
                    continue
                raise Stop("已有经验只能追加证据，不能改写摘要、原因、类型或工作项。")
        if args.scope and checked_scope(args.scope) != current["scope"]:
            raise Stop("已有经验只能追加证据，不能改写作用范围。")
        by_ref = {row["ref"]: row for row in current["evidence"]}
        changed = False
        for row in incoming:
            previous = by_ref.get(row["ref"])
            if previous is None:
                if row["sha256"] not in {item["sha256"] for item in by_ref.values()}:
                    current["evidence"].append(row)
                    by_ref[row["ref"]] = row
                    changed = True
            elif previous["sha256"] != row["sha256"]:
                previous["sha256"] = row["sha256"]
                changed = True
        if not changed and not args.incident:
            return 0
        if args.incident:
            current["incident"] = True
        current["status"] = "candidate"
        current.pop("fingerprint", None)
        current.pop("verification", None)
        current["updated_at"] = now_iso()
        write_json(path, current)
        print("已追加证据：%s" % args.id)
        return 0

    if args.kind not in KINDS:
        raise Stop("新建经验要指定 --kind rule|decision|recipe|case。")
    for field in ("summary", "why"):
        if not getattr(args, field, None):
            raise Stop("新建经验要写 --summary 和 --why。")
    if not args.scope:
        raise Stop("新建经验要写 --scope。")
    topic = args.topic or ""
    if topic:
        if not SLUG_RE.fullmatch(topic) or not topic_exists(topic):
            raise Stop("工作项不存在。")
    payload = {
        "v": 1, "id": args.id, "kind": args.kind, "scope": checked_scope(args.scope),
        "summary": args.summary.strip(), "why": args.why.strip(), "topic": topic,
        "incident": bool(args.incident), "evidence": incoming, "status": "candidate",
        "created_at": now_iso(), "updated_at": now_iso(),
    }
    _guard(json.dumps(payload, ensure_ascii=False), banned)
    write_json(path, payload)
    print("已记录候选经验：%s" % args.id)
    return 0


def promote_asset(root: Path, args: Any, banned: Sequence[str], run_gate: Callable[..., Dict[str, Any]]) -> int:
    path = asset_path(root, args.id)
    if not path.is_file():
        raise Stop("没有这条经验。")
    record = _load(path)
    if record["status"] == "retired":
        raise Stop("已退役的经验不能晋级。")
    reviewer = (args.reviewer or "").strip()
    if not reviewer or reviewer.lower() in {"tbd", "todo", "unknown", "待定", "未知"}:
        raise Stop("晋级要写审核人。")
    command = (args.run or "").strip()
    if not command:
        raise Stop("晋级要给出本次验证命令。")
    _guard(command, banned)
    status = live_status(root, record)
    if record["status"] == "verified" and status == "stale":
        record["status"] = "candidate"
    if record["kind"] == "rule" and not record.get("incident") and len({row["sha256"] for row in record["evidence"]}) < 3:
        raise Stop("规则至少要有 3 条独立证据，或一次明确事故。")
    for row in record["evidence"]:
        if _current_digest(root, row) != row["sha256"]:
            raise Stop("证据已变化或缺失，先重新记录再晋级。")
    result = run_gate(root, command, getattr(args, "timeout", 1800) or 1800)
    record["verification"] = {
        "reviewer": reviewer, "command": command, "exit_code": result["exit_code"], "at": now_iso(),
    }
    if result["exit_code"] != 0:
        record["status"] = "candidate"
        record.pop("fingerprint", None)
        record["updated_at"] = now_iso()
        write_json(path, record)
        raise Stop("验证命令退出码是 %d，不能晋级。" % result["exit_code"])
    record["status"] = "verified"
    record["fingerprint"] = _fingerprint(record)
    record["updated_at"] = now_iso()
    write_json(path, record)
    print("已晋级：%s" % args.id)
    return 0


def retire_asset(root: Path, args: Any, banned: Sequence[str]) -> int:
    path = asset_path(root, args.id)
    if not path.is_file():
        raise Stop("没有这条经验。")
    record = _load(path)
    reason = (args.reason or "").strip()
    if not reason:
        raise Stop("退役要写原因。")
    _guard(reason, banned)
    record["status"] = "retired"
    record["reason"] = reason
    record["updated_at"] = now_iso()
    write_json(path, record)
    print("已退役：%s" % args.id)
    return 0


def list_assets(root: Path, query: str = "", as_json: bool = False) -> int:
    rows = []
    needle = (query or "").strip().lower()
    for _, record in _all(root):
        status = live_status(root, record)
        blob = " ".join([record["id"], record["summary"], record["why"], record.get("topic") or ""]).lower()
        if needle and needle not in blob:
            continue
        rows.append(_public(record, status))
    if as_json:
        print(json.dumps({"v": 1, "assets": rows}, ensure_ascii=False))
        return 0
    if not rows:
        print("没有匹配的经验。")
        return 0
    for row in rows:
        print("%s [%s/%s] %s" % (row["id"], row["kind"], row["status"], row["summary"]))
    return 0


def check_assets(root: Path, as_json: bool = False) -> int:
    problems = []
    rows = []
    folder = root / ".rdflow" / "assets"
    if folder.exists():
        if folder.is_symlink() or not folder.is_dir():
            raise Stop("经验目录不可用。")
        for path in sorted(folder.glob("*.json")):
            try:
                record = _load(path)
            except Stop as exc:
                problems.append("%s：%s" % (path.name, exc.message))
                continue
            status = live_status(root, record)
            rows.append(_public(record, status))
            if status == "stale":
                problems.append("%s stale：证据或内容已变化" % record["id"])
    if as_json:
        print(json.dumps({"v": 1, "assets": rows, "problems": problems}, ensure_ascii=False))
    else:
        for problem in problems:
            print(problem)
        if not problems:
            print("经验记录可用。")
    return 2 if problems else 0


def recall(root: Path, paths: Sequence[str]) -> List[Dict[str, Any]]:
    if not paths:
        return []
    found = []
    folder = root / ".rdflow" / "assets"
    if not folder.is_dir() or folder.is_symlink():
        return []
    for path in sorted(folder.glob("*.json")):
        try:
            record = _load(path)
        except Stop:
            continue
        if live_status(root, record) != "verified":
            continue
        if matches(record["scope"], paths):
            found.append(_public(record, "verified", slim=True))
    return found


def linked_assets(root: Path, topic: str, ids: Sequence[str]) -> List[str]:
    problems = []
    for asset_id in ids:
        path = asset_path(root, asset_id)
        if not path.is_file():
            problems.append("没有经验 %s" % asset_id)
            continue
        record = _load(path)
        if record.get("topic") and record["topic"] != topic:
            problems.append("%s 不属于工作项 %s" % (asset_id, topic))
    return problems
