"""Structured failure ledger: redacted gate failures appended to .rdflow/events.jsonl."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence

from agx_shared import Stop, check_public, now_iso, project_file, relative_name, scan_secrets


SOURCES = ("advance", "check-plan", "check-commit", "coverage", "asset-check", "manual")
CODES = (
    "gate_failed", "plan_lint_error", "commit_format_error",
    "coverage_mismatch", "asset_stale", "review_finding",
)

_HEX_RE = re.compile(r"\b[0-9a-fA-F]{7,64}\b")
_LINE_RE = re.compile(r"第\s*\d+\s*行")
_WHITESPACE_RE = re.compile(r"\s+")
_DISABLED_VALUES = ("0", "off", "false")
_MAX_SUMMARY = 240
_MAX_DETAILS = 10
_MAX_FILES = 20


def events_disabled() -> bool:
    return os.environ.get("AGX_EVENTS", "").strip().lower() in _DISABLED_VALUES


def events_path(root: Path) -> Path:
    return project_file(root, ".rdflow/events.jsonl")


def normalize_summary(text: str) -> str:
    normalized = _HEX_RE.sub("<sha>", text or "")
    normalized = _LINE_RE.sub("第 <n> 行", normalized)
    return _WHITESPACE_RE.sub(" ", normalized).strip()


def make_fingerprint(source: str, code: str, stage: str, summary: str) -> str:
    payload = source + "|" + code + "|" + stage + "|" + normalize_summary(summary)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def sanitize_line(text: str, banned: Sequence[str]) -> str:
    if scan_secrets(text):
        return "[REDACTED:secret]"
    if any(word and word in text for word in banned or ()):
        return "[REDACTED:banned]"
    return text


def _single_line(text: Any) -> str:
    value = "" if text is None else str(text)
    value = value.replace("\r\n", " ").replace("\n", " ").replace("\r", " ").replace("\t", " ")
    return value.strip()


def _clean_text(text: Any, banned: Sequence[str], strict_public: bool) -> str:
    line = _single_line(text)
    if strict_public:
        return line[:_MAX_SUMMARY]
    return sanitize_line(line, banned)[:_MAX_SUMMARY]


def build_event(
    source: str, code: str, summary: str,
    *, topic: str = "", stage: str = "", plan: str = "",
    details: Sequence[str] = (), files: Sequence[str] = (),
    banned: Sequence[str] = (), strict_public: bool = False,
) -> Dict[str, Any]:
    if source not in SOURCES:
        raise Stop("事件来源不认识：%s" % source, "可用来源：%s。" % "、".join(SOURCES), code=1)
    if code not in CODES:
        raise Stop("事件代码不认识：%s" % code, "可用代码：%s。" % "、".join(CODES), code=1)
    banned_list = list(banned or ())
    detail_list = list(details or ())
    file_list = list(files or ())
    if strict_public:
        payload = "\n".join([summary or "", topic or "", stage or "", plan or ""] + detail_list + file_list)
        check_public(payload, banned_list)
    clean_summary = _clean_text(summary, banned_list, strict_public)
    clean_details: List[str] = []
    seen_details = set()
    for raw in detail_list:
        cleaned = _clean_text(raw, banned_list, strict_public)
        if not cleaned or cleaned in seen_details:
            continue
        seen_details.add(cleaned)
        clean_details.append(cleaned)
        if len(clean_details) >= _MAX_DETAILS:
            break
    clean_files: List[str] = []
    seen_files = set()
    for raw in file_list:
        name = relative_name(raw)
        if name in seen_files:
            continue
        seen_files.add(name)
        clean_files.append(name)
        if len(clean_files) >= _MAX_FILES:
            break
    topic_text = "" if topic is None else str(topic)
    stage_text = "" if stage is None else str(stage)
    plan_text = "" if plan is None else str(plan)
    return {
        "v": 1,
        "at": now_iso(),
        "source": source,
        "code": code,
        "topic": topic_text,
        "stage": stage_text,
        "plan": plan_text,
        "summary": clean_summary,
        "details": clean_details,
        "files": clean_files,
        "fingerprint": make_fingerprint(source, code, stage_text, clean_summary),
    }


def _append_event(root: Path, event: Dict[str, Any]) -> None:
    path = events_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    with open(str(path), "a", encoding="utf-8", newline="\n") as stream:
        stream.write(line + "\n")


def append_auto(
    root: Path, cfg: Dict[str, Any], source: str, code: str, problems: Sequence[str],
    *, topic: str = "", stage: str = "", plan: str = "", files: Sequence[str] = (),
) -> None:
    try:
        if events_disabled():
            return
        if not (root / ".rdflow" / "config.json").is_file():
            return
        problem_list = list(problems or ())
        if not problem_list:
            return
        banned = []
        if isinstance(cfg, dict):
            banned = cfg.get("banned_words") or []
        event = build_event(
            source, code, problem_list[0],
            topic=topic, stage=stage, plan=plan,
            details=problem_list, files=files, banned=banned,
        )
        _append_event(root, event)
    except (OSError, Stop, ValueError):
        return


def load_events(root: Path) -> List[Dict[str, Any]]:
    path = events_path(root)
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    events: List[Dict[str, Any]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            data = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(data, dict) or data.get("v") != 1:
            continue
        events.append(data)
    return events


def _matches(event: Dict[str, Any], topic: str = "", source: str = "", code: str = "") -> bool:
    if topic and (event.get("topic") or "") != topic:
        return False
    if source and (event.get("source") or "") != source:
        return False
    if code and (event.get("code") or "") != code:
        return False
    return True


def list_events(root: Path, topic: str = "", source: str = "", code: str = "", limit: int = 20, as_json: bool = False) -> int:
    filtered = [event for event in load_events(root) if _matches(event, topic, source, code)]
    total = len(filtered)
    effective_limit = 20 if limit is None else max(0, limit)
    shown = list(reversed(filtered))[:effective_limit]
    if as_json:
        print(json.dumps({"v": 1, "total": total, "events": shown}, ensure_ascii=False))
        return 0
    if not shown:
        print("没有匹配的事件。")
        return 0
    for event in shown:
        parts = [str(event.get("at") or ""), str(event.get("source") or ""), str(event.get("code") or "")]
        label = event.get("topic") or event.get("stage") or event.get("plan") or ""
        if label:
            parts.append(str(label))
        parts.append(str(event.get("summary") or ""))
        print(" ".join(part for part in parts if part))
    return 0


def stats_events(root: Path, source: str = "", code: str = "", limit: int = 10, as_json: bool = False) -> int:
    filtered = [event for event in load_events(root) if _matches(event, "", source, code)]
    groups: Dict[Any, Dict[str, Any]] = {}
    for event in filtered:
        key = (str(event.get("source") or ""), str(event.get("code") or ""), str(event.get("fingerprint") or ""))
        group = groups.get(key)
        if group is None:
            group = {
                "source": key[0],
                "code": key[1],
                "fingerprint": key[2],
                "count": 0,
                "last_at": "",
                "sample_summary": str(event.get("summary") or ""),
                "topics": [],
            }
            groups[key] = group
        group["count"] += 1
        group["last_at"] = str(event.get("at") or group["last_at"])
        topic = str(event.get("topic") or "")
        if topic and topic not in group["topics"]:
            group["topics"].append(topic)
    ordered = sorted(groups.values(), key=lambda row: (row["count"], row["last_at"], row["fingerprint"]), reverse=True)
    effective_limit = 10 if limit is None else max(0, limit)
    shown = ordered[:effective_limit]
    if as_json:
        print(json.dumps({"v": 1, "total_events": len(filtered), "groups": shown}, ensure_ascii=False))
        return 0
    if not shown:
        print("没有匹配的事件。")
        return 0
    for group in shown:
        print(
            "%s %s %s count=%d last=%s %s"
            % (group["source"], group["code"], group["fingerprint"], group["count"], group["last_at"], group["sample_summary"])
        )
    return 0


def record_event(root: Path, cfg: Dict[str, Any], args: Any) -> int:
    if not (root / ".rdflow" / "config.json").is_file():
        raise Stop("仓库还没有初始化，不能记录事件。", "先运行 init，再运行 events record。")
    banned = []
    if isinstance(cfg, dict):
        banned = cfg.get("banned_words") or []
    event = build_event(
        "manual", getattr(args, "code", "") or "", getattr(args, "summary", "") or "",
        topic=getattr(args, "topic", "") or "",
        stage=getattr(args, "stage", "") or "",
        plan=getattr(args, "plan", "") or "",
        details=getattr(args, "detail", None) or (),
        files=getattr(args, "file", None) or (),
        banned=banned,
        strict_public=True,
    )
    _append_event(root, event)
    print("已记录事件：%s" % event["fingerprint"])
    return 0
