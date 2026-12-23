"""Host session hooks: config merge, hook replies and the remind-once record."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agx_shared import Stop, write_json

HOSTS = {"cursor": ".cursor/hooks.json", "claude": ".claude/settings.json"}
EVENTS = {"cursor": {"session-start": "sessionStart", "stop": "stop"},
          "claude": {"session-start": "SessionStart", "stop": "Stop"}}
PROJECT_ENV = {"cursor": "CURSOR_PROJECT_DIR", "claude": "CLAUDE_PROJECT_DIR"}
OWNED = re.compile(r"agx-goal-flow/scripts/agx_flow\.py\"?\s+hook\s")

MAX_PAYLOAD = 8 * 1024 * 1024
COOLDOWN_SECONDS = 86400
RECORD_TTL_SECONDS = 7 * 86400


def digest(entry: Any) -> str:
    return hashlib.sha256(json.dumps(entry, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def entries(host: str, event: str) -> Dict[str, Dict[str, Any]]:
    """宿主事件名 -> 第 4 节的条目（单条）。"""
    if host not in HOSTS:
        raise Stop("未知宿主：%s。" % host)
    if event not in EVENTS[host]:
        raise Stop("未知钩子事件：%s。" % event)
    host_event = EVENTS[host][event]
    if host == "cursor":
        entry: Dict[str, Any] = {
            "command": 'python3 "${CURSOR_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py" hook %s --host cursor || true' % event,
            "timeout": 10,
        }
        if event == "stop":
            entry["loop_limit"] = 1
    else:
        entry = {"hooks": [{
            "type": "command",
            "command": 'python3 "${CLAUDE_PROJECT_DIR:-.}/.agents/skills/agx-goal-flow/scripts/agx_flow.py" hook %s --host claude || true' % event,
            "timeout": 10,
        }]}
    return {host_event: entry}


def all_entries(host: str) -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    for event in ("session-start", "stop"):
        result.update(entries(host, event))
    return result


def _is_owned(host: str, element: Any) -> bool:
    if not isinstance(element, dict):
        return False
    if host == "cursor":
        command = element.get("command")
        return isinstance(command, str) and OWNED.search(command) is not None
    group = element.get("hooks")
    if not isinstance(group, list):
        return False
    return any(
        isinstance(item, dict) and isinstance(item.get("command"), str) and OWNED.search(item["command"])
        for item in group
    )


def _no_duplicates(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise Stop("配置文件有重复键，请先人工修好再接入钩子。")
        result[key] = value
    return result


def _indent_of(old: Optional[str]) -> Any:
    if old:
        match = re.search(r"\n([ \t]+)\S", old)
        if match:
            return match.group(1)
    return 2


def merge(old: Optional[str], host: str, entry: Dict[str, Dict[str, Any]], prior: Dict[str, str],
          requested: bool, remove: bool) -> Tuple[Optional[str], Dict[str, str]]:
    """(新文本；无变化时返回 old，新摘要)。任何拒绝都抛 Stop，由 connect 保证整批不写。"""
    if host not in HOSTS:
        raise Stop("未知宿主：%s。" % host)
    if old is None and remove:
        return None, {}
    if old is None:
        data: Dict[str, Any] = {"version": 1, "hooks": {}} if host == "cursor" else {}
    else:
        try:
            data = json.loads(old, object_pairs_hook=_no_duplicates)
        except Stop:
            raise
        except ValueError:
            raise Stop("钩子配置不是合法 JSON，请先人工修好再接入钩子。")
        if not isinstance(data, dict):
            raise Stop("钩子配置顶层必须是对象，请先人工修好再接入钩子。")
        if host == "cursor" and (type(data.get("version")) is not int or data.get("version") != 1):
            raise Stop("Cursor 钩子配置的 version 必须是整数 1，请先人工修好再接入钩子。")
    hooks = data.get("hooks", {})
    if not isinstance(hooks, dict):
        raise Stop("钩子配置的 hooks 必须是对象，请先人工修好再接入钩子。")
    for value in hooks.values():
        if not isinstance(value, list):
            raise Stop("钩子配置里每个事件的值必须是数组，请先人工修好再接入钩子。")
    if "hooks" not in data:
        data["hooks"] = hooks

    changed = old is None
    new_prior: Dict[str, str] = {}
    for host_event, target in entry.items():
        prior_digest = prior.get(host_event)
        if host_event not in hooks:
            if remove:
                continue
            if prior_digest is not None and not requested:
                raise Stop(
                    "事件 %s 的受管钩子条目被手工删除了，不自动恢复。要恢复用 --hooks %s，要关闭用 --no-hooks。"
                    % (host_event, host)
                )
            hooks[host_event] = [copy.deepcopy(target)]
            changed = True
            new_prior[host_event] = digest(target)
            continue
        array = hooks[host_event]
        owned = [index for index, element in enumerate(array) if _is_owned(host, element)]
        if len(owned) > 1:
            raise Stop("事件 %s 里有多个受管钩子条目，请先人工合并。" % host_event)
        if remove:
            if not owned:
                continue
            element = array[owned[0]]
            if element != target and digest(element) != prior_digest:
                raise Stop("事件 %s 的受管钩子条目已被手工改过，拒绝删除。" % host_event)
            del array[owned[0]]
            changed = True
            if not array:
                del hooks[host_event]
            continue
        if owned:
            element = array[owned[0]]
            if element == target:
                new_prior[host_event] = digest(target)
                continue
            if prior_digest is not None and digest(element) == prior_digest:
                array[owned[0]] = copy.deepcopy(target)
                changed = True
                new_prior[host_event] = digest(target)
                continue
            raise Stop("事件 %s 的受管钩子条目已被手工改过，拒绝覆盖。" % host_event)
        if prior_digest is not None and not requested:
            raise Stop(
                "事件 %s 的受管钩子条目被手工删除了，不自动恢复。要恢复用 --hooks %s，要关闭用 --no-hooks。"
                % (host_event, host)
            )
        array.append(copy.deepcopy(target))
        changed = True
        new_prior[host_event] = digest(target)

    if not changed:
        return old, new_prior
    indent = _indent_of(old)
    newline = "\r\n" if old and "\r\n" in old else "\n"
    text = json.dumps(data, ensure_ascii=False, indent=indent).replace("\n", newline) + newline
    return text, new_prior


def read_payload(stream: Any) -> Optional[Dict[str, Any]]:
    if stream is None:
        return None
    try:
        if stream.isatty():
            return None
    except Exception:  # noqa: BLE001 - stdin 形态由宿主决定，探不到就当管道读
        pass
    try:
        raw = stream.read(MAX_PAYLOAD + 1)
    except Exception:  # noqa: BLE001
        return None
    if raw is None:
        return None
    if isinstance(raw, bytes):
        if len(raw) > MAX_PAYLOAD:
            return None
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
    else:
        text = str(raw)
        if len(text.encode("utf-8", "replace")) > MAX_PAYLOAD:
            return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def reply(host: str, event: str, text: str) -> Dict[str, Any]:
    if not text:
        return {}
    if host == "cursor":
        if event == "session-start":
            return {"additional_context": text}
        if event == "stop":
            return {"followup_message": text}
        raise Stop("未知钩子事件：%s。" % event)
    if host == "claude":
        if event not in EVENTS["claude"]:
            raise Stop("未知钩子事件：%s。" % event)
        return {"hookSpecificOutput": {"hookEventName": EVENTS["claude"][event], "additionalContext": text}}
    raise Stop("未知宿主：%s。" % host)


def _empty_record() -> Dict[str, Any]:
    return {"v": 1, "sessions": {}, "items": {}}


def _load_record(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _empty_record()
    if not isinstance(data, dict) or data.get("v") != 1:
        return _empty_record()
    sessions, items = data.get("sessions"), data.get("items")
    if not isinstance(sessions, dict) or not isinstance(items, dict):
        return _empty_record()
    def stamps_ok(table: Dict[str, Any]) -> bool:
        return all(isinstance(key, str) and isinstance(value, (int, float)) and not isinstance(value, bool)
                   for key, value in table.items())
    if not stamps_ok(sessions) or not stamps_ok(items):
        return _empty_record()
    return {"v": 1, "sessions": dict(sessions), "items": dict(items)}


def claim(path: Path, session: str, keys: List[str], now: float, limit: Optional[int] = 3) -> List[str]:
    record = _load_record(path)
    sessions: Dict[str, Any] = record["sessions"]
    items: Dict[str, Any] = record["items"]
    if session in sessions:
        return []
    remaining: List[str] = []
    for key in keys:
        if key in remaining:
            continue
        stamp = items.get(key)
        if stamp is not None and now - stamp < COOLDOWN_SECONDS:
            continue
        remaining.append(key)
    if not remaining:
        return []
    # 只登记真正会列出的键；没列出的下次还能提醒，不因一次列满 3 个而被冷却。
    limited = remaining if limit is None else remaining[:limit]
    if not limited:
        return []
    cutoff = now - RECORD_TTL_SECONDS
    record["sessions"] = {key: value for key, value in sessions.items() if value >= cutoff}
    record["items"] = {key: value for key, value in items.items() if value >= cutoff}
    record["sessions"][session] = int(now)
    for key in limited:
        record["items"][key] = int(now)
    write_json(path, record)
    return limited
