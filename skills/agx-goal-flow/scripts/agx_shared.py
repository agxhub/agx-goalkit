"""Small primitives shared by the flow, project adapters and evidence checks."""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import os
import re
import stat
import tempfile
from pathlib import Path
from typing import Any, List, Sequence


SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_.\-]*$")
# A keyword followed by a literal value: a quoted one, or a bare one that contains a digit and ends at
# whitespace, a quote or the end of the line. A bare word without a digit is prose or a variable name, and a
# value that continues with a dot or a bracket is a read from a variable or a function call.
SECRET_LITERAL = (
    r"[\"']?\b(?:password|passwd|pwd|api[_-]?key|secret|token|authorization)[\"']?\s*[:=]\s*"
    r"(?:[\"'][A-Za-z0-9_\-+/=]{8,}[\"']|[\"']?(?=[A-Za-z_\-+/=]*[0-9])[A-Za-z0-9_\-+/=]{8,}(?=[\s'\"]|$))"
)
SECRET_PATTERNS = [
    ("私钥", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("sk- 开头的密钥", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("SkillHub 令牌", re.compile(r"\bskh_[A-Za-z0-9]{8,}")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub 令牌", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("Slack 令牌", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}")),
    ("GitHub 细粒度令牌", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("GitLab 令牌", re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}")),
    ("Slack Webhook", re.compile(r"https://hooks\.slack\.com/services/T[A-Za-z0-9_]+/B[A-Za-z0-9_]+/[A-Za-z0-9]+")),
    ("Stripe 密钥", re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    ("Google API 密钥", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}")),
    ("字面量的口令或令牌", re.compile(SECRET_LITERAL, re.IGNORECASE)),
]


class Stop(Exception):
    """A gate refused the request. Carries the next step for the user."""

    def __init__(self, message: str, next_step: str = "", code: int = 2) -> None:
        super().__init__(message)
        self.message = message
        self.next_step = next_step
        self.code = code


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, tmp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        if not path.is_symlink() and path.is_file():
            os.chmod(tmp_name, stat.S_IMODE(path.stat().st_mode))
        os.replace(tmp_name, str(path))
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def write_json(path: Path, data: Any) -> None:
    write_text_atomic(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Stop("读不了 %s：%s" % (path, exc), "请核对文件内容后重试。")


def scan_secrets(text: str) -> List[str]:
    """Return findings as 'line N: kind'. The secret itself is never echoed."""
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                found.append("第 %d 行：%s" % (number, kind))
    return found


def check_public(text: str, banned: Sequence[str] = ()) -> None:
    """Do not quote user input: output may itself be stored as evidence."""
    if scan_secrets(text) or any(word and word in text for word in banned) or re.search(
        r"(?i)\b(?:password|passwd|api[_-]?key|secret|token|authorization)\s*[:=]\s*['\"]?[^\s$<]+", text
    ):
        raise Stop("含疑似密钥或项目禁用信息。请脱敏后重试。", code=3)


def relative_name(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise Stop("路径必须是非空的仓库相对路径。")
    name = value.replace("\\", "/")
    if ":" in name or any(part.lower() in ("", ".", "..", ".git") for part in name.split("/")):
        raise Stop("路径必须留在仓库内，使用相对路径，不含 .git 或 ..。")
    return name


def project_file(root: Path, value: str) -> Path:
    """Check each component including dangling links before reading or replacing files."""
    path = root
    parts = relative_name(value).split("/")
    for i, part in enumerate(parts):
        path = path / part
        if path.is_symlink():
            raise Stop("项目文件路径含符号链接，拒绝访问。")
        if path.exists() and not (path.is_file() if i == len(parts) - 1 else path.is_dir()):
            raise Stop("项目文件路径与现有文件或目录冲突。")
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        raise Stop("路径越过了仓库边界。")
    return path


def glob_to_regex(pattern: str) -> "re.Pattern[str]":
    """Path glob: * and ? do not cross '/', ** does, a trailing '/' means the whole folder."""
    pattern = pattern.strip().replace("\\", "/")
    if pattern.endswith("/"):
        pattern += "**"
    pieces = []
    index = 0
    while index < len(pattern):
        if pattern.startswith("**", index):
            if pattern.startswith("**/", index):
                pieces.append("(?:.*/)?")
                index += 3
            else:
                pieces.append(".*")
                index += 2
        elif pattern[index] == "*":
            pieces.append("[^/]*")
            index += 1
        elif pattern[index] == "?":
            pieces.append("[^/]")
            index += 1
        else:
            pieces.append(re.escape(pattern[index]))
            index += 1
    return re.compile("^" + "".join(pieces) + "$")


def checked_scope(raw: Any) -> List[str]:
    if not isinstance(raw, list) or not raw or not all(isinstance(g, str) for g in raw):
        raise Stop("scope 必须是非空路径通配符数组。")
    result = []
    for value in raw:
        pattern = value.strip().replace("\\", "/")
        relative_name(pattern.rstrip("/"))
        if pattern not in result:
            result.append(pattern)
    return result


def matches(scope: Sequence[str], paths: Sequence[str]) -> bool:
    return any(regex.match(path) for regex in map(glob_to_regex, scope) for path in paths)
