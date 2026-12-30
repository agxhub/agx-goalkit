"""Rule table check: every recorded rule names what enforces it. Reads only, runs nothing."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Tuple

from agx_shared import Stop, project_file


HEADER = ("编号", "规则", "层级", "执行物", "来源", "为什么不能更高")
LEVELS = ("structure", "check", "test", "text")
DEFAULT_FILE = "AGENTS.md"

_ID_RE = re.compile(r"^R-\d{2,}$")
_CELL_RE = re.compile(r"(?<!\\)\|")
_SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")
_OUTSIDE_ROW_RE = re.compile(r"^\s*\|\s*(R-\d+)\s*\|")
_FENCE_RE = re.compile(r"^(`{3,}|~{3,})")


def _cells(line: str) -> List[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [cell.strip().replace("\\|", "|") for cell in _CELL_RE.split(body)]


def _fenced_mask(lines: List[str]) -> List[bool]:
    mask: List[bool] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in lines:
        match = _FENCE_RE.match(line.lstrip())
        if match:
            marker = match.group(1)
            if not in_fence:
                in_fence, fence_char, fence_len = True, marker[0], len(marker)
                mask.append(True)
                continue
            if marker[0] == fence_char and len(marker) >= fence_len:
                in_fence, fence_char, fence_len = False, "", 0
                mask.append(True)
                continue
        mask.append(in_fence)
    return mask


def _is_separator(cells: List[str]) -> bool:
    return bool(cells) and all(_SEPARATOR_CELL_RE.match(cell) for cell in cells)


def _table_rows(text: str, name: str) -> Tuple[List[Tuple[int, List[str]]], List[str]]:
    lines = text.splitlines()
    fenced = _fenced_mask(lines)
    for index, line in enumerate(lines):
        if fenced[index]:
            continue
        if line.lstrip().startswith("|") and tuple(_cells(line)) == HEADER:
            problems: List[str] = []
            sep_index = index + 1
            has_separator = (
                sep_index < len(lines)
                and not fenced[sep_index]
                and lines[sep_index].lstrip().startswith("|")
                and _is_separator(_cells(lines[sep_index]))
            )
            if has_separator:
                start = sep_index + 1
            else:
                start = sep_index
                ident = ""
                if sep_index < len(lines) and not fenced[sep_index] and lines[sep_index].lstrip().startswith("|"):
                    first = _cells(lines[sep_index])
                    ident = first[0] if first else ""
                label = "（%s）" % ident if ident else ""
                problems.append(
                    "第 %d 行%s：表头下缺少分隔行，该行仍按数据行核对" % (sep_index + 1, label)
                )
            rows: List[Tuple[int, List[str]]] = []
            number = start
            while number < len(lines) and not fenced[number] and lines[number].lstrip().startswith("|"):
                rows.append((number + 1, _cells(lines[number])))
                number += 1
            for after in range(number, len(lines)):
                if fenced[after]:
                    continue
                outside = _OUTSIDE_ROW_RE.match(lines[after])
                if outside:
                    problems.append(
                        "第 %d 行（%s）：在规则表外，不会被核对" % (after + 1, outside.group(1))
                    )
            return rows, problems
    raise Stop("%s 里没有规则表。" % name, "表头应为：| %s |" % " | ".join(HEADER))


def _target_problem(root: Path, target: str) -> str:
    parts = target.split("::")
    try:
        path = project_file(root, parts[0])
    except Stop as error:
        return "执行物 %s：%s" % (parts[0], error.message)
    if not path.is_file():
        return "执行物不存在：%s" % parts[0]
    if len(parts) > 1 and parts[-1] not in path.read_text(encoding="utf-8", errors="replace"):
        return "%s 里找不到 %s" % (parts[0], parts[-1])
    return ""


def find_problems(root: Path, rows: List[Tuple[int, List[str]]]) -> List[str]:
    problems: List[str] = []
    seen = set()
    for number, cells in rows:
        if len(cells) != len(HEADER):
            problems.append("第 %d 行：应有 %d 列，实际 %d 列" % (number, len(HEADER), len(cells)))
            continue
        ident, rule, level, target, source, reason = cells
        level = level.strip("`")
        target = target.strip("`")
        label = ident or "第 %d 行" % number
        if not _ID_RE.match(ident):
            problems.append("%s：编号应写成 R-01 这样的形式" % label)
        elif ident in seen:
            problems.append("%s：编号重复" % label)
        seen.add(ident)
        if not rule:
            problems.append("%s：规则为空" % label)
        if not source:
            problems.append("%s：来源为空" % label)
        if level not in LEVELS:
            problems.append("%s：层级只能是 %s" % (label, "、".join(LEVELS)))
        elif level == "text":
            if target != "-":
                problems.append("%s：text 层级的执行物写 -" % label)
            if reason in ("", "-"):
                problems.append("%s：text 层级要写为什么不能更高" % label)
        else:
            problem = _target_problem(root, target)
            if problem:
                problems.append("%s：%s" % (label, problem))
    return problems


def check_rules(root: Path, file_name: str = "", as_json: bool = False) -> int:
    name = file_name or DEFAULT_FILE
    path = project_file(root, name)
    if not path.is_file():
        raise Stop("没有找到规则文件：%s。" % name, "在 %s 里加一张规则表，或用 --file 指定。" % name)
    rows, structural = _table_rows(path.read_text(encoding="utf-8"), name)
    problems = structural + find_problems(root, rows)
    if as_json:
        print(json.dumps({"v": 1, "file": name, "rows": len(rows), "problems": problems}, ensure_ascii=False))
    elif problems:
        print("规则表有 %d 处问题：" % len(problems))
        for problem in problems:
            print("- %s" % problem)
    else:
        print("规则表：%d 条，执行物都在。" % len(rows))
    return 1 if problems else 0
