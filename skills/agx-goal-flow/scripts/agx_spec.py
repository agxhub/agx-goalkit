"""Trace: 1 — validate declared scenarios separately from their execution."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from agx_shared import Stop, project_file, relative_name


QUESTIONS = ("编号", "类型", "原文", "问题与选项", "影响", "状态", "结论", "确认人", "落点")
MATRIX = ("AC", "场景", "来源", "任务", "验证位置", "断言")
AC = re.compile(r"^-\s+(AC-\d+\.\d+)\s+\[([a-z0-9_, -]+)\]\s*[：:]\s*(\S.*)$")
SCENARIO = re.compile(r"[a-z0-9][a-z0-9_-]*")


def _prose(text: str) -> List[str]:
    """Never turn a fenced example or an HTML comment into a declaration."""
    result = []
    fence = ""
    for raw in re.sub(r"<!--.*?-->", "", text, flags=re.S).splitlines():
        line = raw.strip()
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), line):
                fence = ""
        elif line.startswith(("```", "~~~")):
            fence = re.match(r"^(`+|~+)", line).group(1)
        elif line:
            result.append(line)
    return result


def _table(lines: Sequence[str], title: str, columns: Sequence[str], errors: List[str]) -> List[List[str]]:
    heading = re.compile(r"^#{2,4}\s+(?:[\d.]+\s*)?%s$" % title)
    starts = [i for i, line in enumerate(lines) if heading.match(line)]
    if len(starts) != 1:
        errors.append("必须有且只有一个「%s」章节" % title)
        return []
    rows = []
    for line in lines[starts[0] + 1:]:
        if line.startswith("#"):
            break
        if not (line.startswith("|") and line.endswith("|")):
            errors.append("「%s」内只写表格，说明放在表外" % title)
            continue
        cells = [s.strip().strip("`").strip() for s in re.split(r"(?<!\\)\|", line[1:-1])]
        if len(cells) != len(columns):
            errors.append("「%s」第 %d 行列数不对" % (title, len(rows) + 1))
            continue
        rows.append(cells)
    if len(rows) < 2 or rows[0] != list(columns) or not all(re.fullmatch(r":?-+:?", c) for c in rows[1]):
        errors.append("「%s」需要表头和分隔行：%s" % (title, " | ".join(columns)))
        return []
    return rows[2:]


def questions(text: str) -> Tuple[List[str], Dict[str, str]]:
    """Return resolved destinations, never a guessed answer."""
    errors = []
    destinations = {}
    for row in _table(_prose(text), "澄清清单", QUESTIONS, errors):
        key, category, origin, options, impact, status, answer, owner, target = row
        if not re.fullmatch(r"Q-\d+", key):
            errors.append("澄清编号应为 Q-数字")
            continue
        if key in destinations:
            errors.append("%s 重复" % key)
        if not all((category, origin, options)) or impact not in ("critical", "normal"):
            errors.append("%s 缺少类型、原文、问题与选项，或影响不是 critical/normal" % key)
        if status not in ("pending", "confirmed") or target not in ("ac", "scope", "out"):
            errors.append("%s 状态或落点不合法" % key)
        if status == "confirmed":
            if any(v.lower() in ("", "-", "待确认", "pending", "tbd") for v in (answer, owner)):
                errors.append("%s 已确认但缺少结论或确认人" % key)
            destinations[key] = target
        else:
            destinations[key] = "pending"
            if impact == "critical":
                errors.append("%s 影响架构、数据或验收，尚未确认" % key)
    return errors, destinations


def _locator(value: str) -> Tuple[str, List[str]]:
    if value.startswith("manual:"):
        return relative_name(value[7:]), []
    path, *names = value.split("::")
    if not names or any(not n.strip() for n in names):
        raise Stop("验证位置应为 文件::测试名 或 manual:证据文件")
    return relative_name(path), names


def _module_of(path: str) -> str:
    name = path.replace("\\", "/")
    if "." in Path(name).name:
        name = name.rsplit(".", 1)[0]
    return name.replace("/", ".")


def _file_matches(reported: str, declared: str) -> bool:
    left = reported.replace("\\", "/")
    right = declared.replace("\\", "/")
    return left == right or left.endswith("/" + right) or right.endswith("/" + left)


def _classname_matches(classname: str, file_path: str, owners: Sequence[str], strict: bool) -> bool:
    if not classname:
        return False
    expected = _module_of(file_path) + (("." + ".".join(owners)) if owners else "")
    if classname == expected or classname.endswith("." + expected):
        return True
    if strict:
        return False
    stem = Path(file_path.replace("\\", "/")).stem
    tail = ".".join((stem,) + tuple(owners)) if owners else stem
    return classname == tail or classname.endswith("." + tail)


def _junit_belongs(case: ET.Element, file_path: str, owners: Sequence[str], strict: bool) -> bool:
    reported = case.get("file") or ""
    if reported and not _file_matches(reported, file_path):
        return False
    classname = case.get("classname") or ""
    if reported and _file_matches(reported, file_path) and (not classname or not strict):
        return True
    return _classname_matches(classname, file_path, owners, strict)


def plan(text: str, kind: str, plan_id: str) -> Tuple[List[str], List[Dict[str, str]]]:
    lines = _prose(text)
    errors = []
    tasks, features, invariants = set(), set(), set()
    declarations = {}
    for line in lines:
        clean = line.replace("**", "")
        for pattern, ids in ((r"^###\s+(T-\d+)\s+\S", tasks),
                             (r"^-\s+(FR-\d+)\s*[：:]\s*\S", features),
                             (r"^-\s+(INV-\d+)\s*[：:]\s*\S", invariants)):
            found = re.match(pattern, clean)
            if found:
                if found[1] in ids:
                    errors.append("%s 重复定义" % found[1])
                ids.add(found[1])
        if not re.match(r"^-\s+AC-", clean):
            continue
        match = AC.fullmatch(clean)
        if not match:
            errors.append("验收条件应写成 - AC-1.1 [month,year]：可观察行为")
            continue
        ac, cases, _ = match.groups()
        names = [name.strip() for name in cases.split(",")]
        if ac in declarations or len(set(names)) != len(names) or not all(map(SCENARIO.fullmatch, names)):
            errors.append("%s 重复定义或场景 ID 不合法" % ac)
        declarations[ac] = names

    owners = {"FR-" + ac[3:].split(".")[0] for ac in declarations}
    if not features or not declarations:
        errors.append("缺少 FR 或 AC 声明")
    for key in sorted(features ^ owners):
        errors.append("%s 没有定义或没有对应 AC" % key)
    expected = {(ac, case) for ac, names in declarations.items() for case in names}
    seen, assigned, sources, locators = set(), set(), set(), set()
    rows = []
    for ac, case, source, task, location, assertion in _table(lines, "覆盖矩阵", MATRIX, errors):
        key = (ac, case)
        if key not in expected or key in seen:
            errors.append("覆盖矩阵含重复或未声明的 AC/场景")
            continue
        seen.add(key)
        label = "%s/%s" % key
        if task not in tasks or assertion in ("", "-"):
            errors.append("%s 需要已定义的 T-任务和具体断言" % label)
        assigned.add(task)
        if kind == "bugfix":
            if source != "REPRO" and source not in invariants:
                errors.append("%s 需要 REPRO 或已声明的 INV 编号" % label)
        elif source != "REQ" and not re.fullmatch(r"Q-\d+(?:,Q-\d+)*", source):
            errors.append("%s 需要 REQ 或 Q-编号来源" % label)
        sources.update(source.split(","))
        try:
            _, tests = _locator(location)
            if kind == "bugfix" and not tests:
                errors.append("%s 缺陷复现与不变行为必须用回归测试" % label)
        except Stop as exc:
            errors.append("%s %s" % (label, exc.message))
        identity = ("" if kind == "bugfix" else ac, location)
        if identity in locators:
            errors.append("%s 重复使用同一验证位置；请区分场景或参数化用例" % label)
        locators.add(identity)
        rows.append({"plan": plan_id, "ac": ac, "scenario": case, "source": source,
                     "task": task, "location": location, "assertion": assertion, "result": "planned"})
    for ac, case in sorted(expected - seen):
        errors.append("覆盖矩阵遗漏 %s/%s" % (ac, case))
    for task in sorted(tasks - assigned):
        errors.append("%s 没有关联验收场景" % task)
    if kind == "bugfix":
        if not invariants:
            errors.append("至少声明一条不变行为 INV-1")
        for missing in sorted((invariants | {"REPRO"}) - sources):
            errors.append("%s 没有关联回归测试" % missing)
    return errors, rows


def trace_questions(destinations: Dict[str, str], rows: List[Dict[str, str]]) -> List[str]:
    required = {key for key, dest in destinations.items() if dest == "ac"}
    used = {key for row in rows for key in row["source"].split(",") if re.fullmatch(r"Q-\d+", key)}
    return (["%s 没有落到验收场景" % key for key in sorted(required - used)]
            + ["%s 不存在、未确认或落点不是 ac" % key for key in sorted(used - required)])


def check_files(root: Path, rows: List[Dict[str, str]], verifier: Optional[str] = None) -> List[str]:
    """A source anchor is a mapping, not a pass. Execution requires a fresh report."""
    errors = []
    cache = {}
    for row in rows:
        label = "{plan} {ac}/{scenario}".format(**row)
        try:
            name, parts = _locator(row["location"])
            path = project_file(root, name)
            if not path.is_file() or not path.stat().st_size:
                raise Stop("找不到验证文件 %s" % name)
            if not parts:
                if verifier is not None and verifier != "human":
                    raise Stop("人工证据必须由 human 验收")
                row["result"] = "manual"
                continue
            if name not in cache:
                cache[name] = path.read_text(encoding="utf-8")
            symbol = parts[-1].split("[", 1)[0]
            if not symbol or not re.search(r"(?<!\w)" + re.escape(symbol) + r"(?!\w)", cache[name]):
                raise Stop("找不到测试标识 %s" % row["location"])
            row["result"] = "mapped"
        except (Stop, OSError, UnicodeError) as exc:
            errors.append("%s：%s" % (label, exc))
    return errors


def report_stamp(root: Path, name: str) -> Optional[Tuple[int, int, int]]:
    path = project_file(root, name)
    if not path.exists():
        return None
    info = path.stat()
    return info.st_ino, info.st_mtime_ns, info.st_size


def check_junit(root: Path, name: str, before: Optional[Tuple[int, int, int]],
                rows: List[Dict[str, str]]) -> List[str]:
    """Accept one successful testcase of the declared name, or every instance of it when it is parametrized."""
    after = report_stamp(root, name)
    if not after or after == before:
        return ["JUnit 报告未由本轮测试更新"]
    if after[2] > 32 * 1024 * 1024:
        return ["JUnit 报告超过 32 MiB，请只汇总本次测试"]
    try:
        raw = project_file(root, name).read_text(encoding="utf-8-sig")
        if "<!DOCTYPE" in raw or "<!ENTITY" in raw or "\0" in raw:
            return ["JUnit 报告不能含 DTD、实体声明或空字节"]
        tree = ET.fromstring(raw)
    except (ET.ParseError, OSError, UnicodeError):
        return ["JUnit 报告不是有效 UTF-8 XML"]
    if tree.tag not in ("testsuite", "testsuites"):
        return ["JUnit 根节点必须是 testsuite 或 testsuites"]
    cases = {}
    errors = []
    for case in tree.iter("testcase"):
        cases.setdefault(case.get("name"), []).append(case)
    for row in rows:
        location = row["location"]
        file_path, parts = _locator(location)
        if not parts:
            continue
        declared = parts[-1]
        exact = cases.get(declared, [])
        candidates = exact or [case for name, group in cases.items() if name.startswith(declared + "[") for case in group]
        matches = [case for case in candidates if _junit_belongs(case, file_path, parts[:-1], True)]
        if not matches:
            matches = [case for case in candidates if _junit_belongs(case, file_path, parts[:-1], False)]
        if not matches or (exact and len(matches) != 1):
            errors.append("JUnit 中缺失或重名：%s" % location)
        elif any(child.tag in ("failure", "error", "skipped") for case in matches for child in case):
            errors.append("JUnit 中失败或跳过：%s" % location)
        else:
            row["result"] = "passed"
    if not errors and any(el.tag in ("failure", "error") for el in tree.iter()):
        errors.append("JUnit 仍有失败或错误，不能用退出码 0 代替。")
    return errors
