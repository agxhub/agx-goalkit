"""Host session hooks: config merge, hook replies and the remind-once record."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agx_shared import Stop, write_json, write_text_atomic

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


# --------------------------------------------------------------------------
# Git commit-msg hook: managed block merge / remove / state
# --------------------------------------------------------------------------

GIT_HOOK_NAME = "commit-msg"
GIT_HOOK_START = "# agx-goalkit:commit-msg:start"
GIT_HOOK_END = "# agx-goalkit:commit-msg:end"
SHELL_SHEBANG_RE = re.compile(
    r"^#!\s*(?:/usr/bin/env\s+(?:sh|bash|zsh|dash|ksh)|/(?:usr/)?bin/(?:sh|bash|zsh|dash|ksh))(?:\s|$)"
)


def git_hook_block() -> str:
    return "\n".join([
        GIT_HOOK_START,
        '_agx_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"',
        '_agx_entry="$_agx_root/.agents/skills/agx-goal-flow/scripts/agx_flow.py"',
        'if [ ! -f "$_agx_entry" ] && [ -f "$_agx_root/skills/agx-goal-flow/scripts/agx_flow.py" ]; then',
        '  _agx_entry="$_agx_root/skills/agx-goal-flow/scripts/agx_flow.py"',
        "fi",
        'if [ -f "$_agx_entry" ]; then',
        '  python3 "$_agx_entry" check-commit --repo "$_agx_root" --hook --file "$1" || exit $?',
        "fi",
        GIT_HOOK_END,
    ])


def git_hook_digest(block: str) -> str:
    return hashlib.sha256(block.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def load_git_hook_state(path: Path) -> Dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    hooks = data.get("hooks")
    if not isinstance(hooks, dict):
        return {}
    return {str(key): value for key, value in hooks.items() if isinstance(value, str)}


def save_git_hook_state(path: Path, hooks: Dict[str, str]) -> None:
    if not hooks:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    write_text_atomic(path, json.dumps({"v": 1, "hooks": dict(hooks)}, ensure_ascii=False, indent=2) + "\n")


def _git_hook_lines(text: str) -> List[str]:
    return text.replace("\r\n", "\n").split("\n")


def _locate_git_hook_block(lines: List[str]) -> Tuple[Optional[int], Optional[int]]:
    starts = [index for index, line in enumerate(lines) if line.strip() == GIT_HOOK_START]
    ends = [index for index, line in enumerate(lines) if line.strip() == GIT_HOOK_END]
    if not starts and not ends:
        return None, None
    if len(starts) != 1 or len(ends) != 1:
        raise Stop("Git 钩子受管块标记不完整或重复，请先人工修好再操作。")
    if starts[0] > ends[0]:
        raise Stop("Git 钩子受管块结束标记在开始标记之前，请先人工修好再操作。")
    return starts[0], ends[0]


def merge_git_hook(
    old: Optional[str], prior_digest: Optional[str], remove: bool = False
) -> Tuple[Optional[str], Optional[str], str]:
    """返回 (new_text, new_digest, action)。new_text 为 None 表示删除钩子文件。"""
    block = git_hook_block()
    block_digest = git_hook_digest(block)
    if old is None:
        if remove:
            return None, None, "unchanged"
        return "#!/bin/sh\n" + block + "\n", block_digest, "create"

    newline = "\r\n" if "\r\n" in old else "\n"

    def convert(text: str) -> str:
        return text.replace("\n", newline) if newline == "\r\n" else text

    lines = _git_hook_lines(old)
    first_line = lines[0] if lines else ""
    if first_line.startswith("#!") and not SHELL_SHEBANG_RE.match(first_line.rstrip()):
        raise Stop("已有 Git 钩子不是 POSIX shell 脚本，拒绝自动合并。")

    start, end = _locate_git_hook_block(lines)
    if start is None or end is None:
        if remove:
            return old, None, "unchanged"
        if not old.strip():
            return convert("#!/bin/sh\n" + block + "\n"), block_digest, "update"
        base = old if old.endswith("\n") else old + newline
        return base + convert(block) + newline, block_digest, "update"

    existing_block = "\n".join(lines[start:end + 1])
    existing_digest = git_hook_digest(existing_block)
    if existing_digest != block_digest and existing_digest != prior_digest:
        raise Stop("Git 钩子受管块已被手工改过，拒绝覆盖或删除。")

    if remove:
        remaining = lines[:start] + lines[end + 1:]
        remaining_text = "\n".join(remaining)
        stripped_lines = [line for line in remaining_text.split("\n") if line.strip()]
        if not stripped_lines or stripped_lines == ["#!/bin/sh"]:
            return None, None, "delete"
        return convert(remaining_text), None, "remove"

    if existing_digest == block_digest:
        return old, block_digest, "unchanged"
    new_lines = lines[:start] + block.split("\n") + lines[end + 1:]
    return convert("\n".join(new_lines)), block_digest, "update"


def check_git_hook(old: Optional[str], is_executable: bool) -> Tuple[bool, str]:
    if old is None:
        return False, "未安装 Git commit-msg 钩子。"
    if not is_executable:
        return False, "Git commit-msg 钩子缺少可执行权限。"
    try:
        lines = _git_hook_lines(old)
        start, end = _locate_git_hook_block(lines)
    except Stop as exc:
        return False, exc.message
    if start is None or end is None:
        return False, "未安装 Git commit-msg 受管块。"
    existing_block = "\n".join(lines[start:end + 1])
    if git_hook_digest(existing_block) != git_hook_digest(git_hook_block()):
        return False, "Git commit-msg 受管块与当前版本不一致，请重新运行 git-hook --apply。"
    return True, "Git commit-msg 钩子已安装且为当前版本。"
