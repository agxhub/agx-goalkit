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


def _cells(line: str) -> List[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [cell.strip().replace("\\|", "|") for cell in _CELL_RE.split(body)]


def _table_rows(text: str, name: str) -> List[Tuple[int, List[str]]]:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.lstrip().startswith("|") and tuple(_cells(line)) == HEADER:
            rows = []
            for number in range(index + 2, len(lines)):
                if not lines[number].lstrip().startswith("|"):
                    break
                rows.append((number + 1, _cells(lines[number])))
            return rows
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
    rows = _table_rows(path.read_text(encoding="utf-8"), name)
    problems = find_problems(root, rows)
    if as_json:
        print(json.dumps({"v": 1, "file": name, "rows": len(rows), "problems": problems}, ensure_ascii=False))
    elif problems:
        print("规则表有 %d 处问题：" % len(problems))
        for problem in problems:
            print("- %s" % problem)
    else:
        print("规则表：%d 条，执行物都在。" % len(rows))
    return 1 if problems else 0
