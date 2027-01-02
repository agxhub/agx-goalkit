#!/usr/bin/env python3
"""Deterministic engine for the AGX goal skill family.

The family has seven skills: agx-goal-flow (which holds this file), agx-goal-fix,
agx-goal-commit, agx-goal-review, agx-goal-resume, agx-goal-knowledge and
agx-goal-write. Every skill in FORWARDERS carries a small forwarder named
agx_flow.py.

Keeps a per-work-item stage ledger, scaffolds and lints plan files, builds and
validates commit messages, and records freeze/resume snapshots. Standard
library only. It never pushes, never deploys, and never rewrites Git history.

Author: Damon Li
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import hashlib
import io
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Sibling skills use runpy; callers also load this file by path. Neither sets
# sys.path[0] to the real engine. Only import helpers from this distribution.
_scripts = Path(__file__).resolve().parent
_bytecode = sys.dont_write_bytecode
sys.dont_write_bytecode = True
sys.path.insert(0, str(_scripts))
import agx_assets
import agx_events
import agx_retro
import agx_rules
import agx_hooks
import agx_pack
import agx_portable
import agx_spec
from agx_portable import FAMILY, FORWARDERS
from agx_shared import (
    SLUG_RE, Stop, check_public, glob_to_regex, now_iso, read_json, relative_name, scan_secrets, write_json, write_text_atomic,
)
sys.path.pop(0)
sys.dont_write_bytecode = _bytecode

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "templates"
STATE_DIRNAME = ".rdflow"
PLACEHOLDER = "<待填"
PLAN_SUFFIX = ".plan.md"

STAGES = ["clarify", "research", "plan", "build", "ship", "learn", "done"]
STAGE_LABEL = {
    "clarify": "阶段 1 澄清",
    "research": "阶段 2 调研",
    "plan": "阶段 3 规划",
    "build": "阶段 4–6 实施、提交、审查",
    "ship": "阶段 7 上线",
    "learn": "阶段 8 沉淀",
    "done": "已完成",
    "abandoned": "已放弃",
}
STAGE_NEXT = {
    "clarify": "读 references/01-clarify.md，把 {brief} 里的「<待填」全部写掉，再运行 advance。",
    "research": "读 references/02-research.md，完成 {meta} 的 S0–S8 和 {proposal}；确实不需要调研就用 advance --skip \"原因\"。",
    "plan": "读 references/03-plan.md。先问用户规划模型和实施模型并用 models 记下，再用 new-plan 起草、check-plan 校验、activate-plan 移出 pending。",
    "build": "读 references/04-implement.md。逐个功能点：先写失败的测试，再实现；提交用 agx-goal-commit 技能，审查用 agx-goal-review 技能。全部做完后用 advance --run \"<测试命令>\"。",
    "ship": "读 references/07-ship.md。合并、推送、发版、部署每一步都要用户明确同意。做完用 advance --outcome <结果> --note \"<证据>\"。",
    "learn": "用 agx-goal-knowledge 技能更新模块总结，按 references/08-knowledge.md 归档 plan，然后 advance --note \"<更新了什么>\"。",
    "done": "这个工作项已经走完。",
    "abandoned": "这个工作项已放弃。",
}
SIZES = ("S", "B", "M", "L")
WORK_KINDS = ("sub", "single", "bugfix")
OUTCOMES = ("merged", "pr", "released", "deployed", "kept", "discarded")

DEFAULT_CONFIG: Dict[str, Any] = {
    "v": 1,
    "plans_dir": "",
    "pending_subdir": "pending",
    "research_dir": "research",
    "summaries_dir": "code-summaries",
    "signer": "",
    "test_command": "",
    "extra_trailers": [],
    "banned_words": [],
}

COMMIT_TYPES = "feat|fix|docs|style|refactor|perf|test|chore|build|ci|revert"
NO_AC_TYPES = {"docs", "chore", "style", "ci", "build", "revert"}
TITLE_RE = re.compile(r"^(%s)(\(([A-Za-z0-9_.\-/]+)\))?(!)?: (\S.*)$" % COMMIT_TYPES)
TRAILER_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*):\s+(\S.*)$")
REQ_RE = re.compile(r"^- (FR|NFR|AC)-(\d+): (\S.*)$")
TRAILER_ORDER = ["Plan-Id", "Plan-File", "Plan-Model", "Impl-Model", "Made-with"]
ATTRIBUTION_KEYS = {
    "co-authored-by",
    "generated-by",
    "generated-with",
    "assisted-by",
    "authored-by",
    "made-with",
    "signed-off-by",
}
AI_WORDS = re.compile(
    r"\b(cursor|claude|copilot|chatgpt|codex|gemini|openai|anthropic|codebuddy|"
    r"windsurf|devin|aider|trae|kiro|qoder|grok|composer|gpt[-\w.]*)\b",
    re.IGNORECASE,
)
BAD_MODEL = re.compile(r"^(tbd|todo|unknown|n/?a|none|null|\?+|待定|未知|待填.*|待用户指定)$", re.IGNORECASE)
PLAN_NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9_.\-]*\.plan\.md$")
VAGUE_WORDS = ["某处", "相关逻辑", "按需", "视情况", "酌情", "适当地", "TBD", "待定"]

MASTER_SECTIONS = [
    ("判断：做不做", ["判断", "做不做"]),
    ("非目标", ["非目标"]),
    ("冻结契约", ["冻结契约"]),
    ("子规划清单", ["子规划清单"]),
    ("验收门", ["验收门"]),
    ("风险", ["风险"]),
    ("变更记录", ["变更记录"]),
]
WORK_SECTIONS = [
    ("Goal", ["Goal", "目标"]),
    ("根因与证据", ["根因", "证据"]),
    ("In scope / Out of scope", ["In scope", "范围"]),
    ("改动清单", ["改动清单"]),
    ("FR / NFR / AC", ["FR", "需求与验收"]),
    ("测试命令", ["测试命令"]),
    ("完成判定", ["完成判定"]),
    ("回滚方式", ["回滚"]),
    ("越界边界", ["越界", "no-scope-creep", "不得碰"]),
]
BUG_SECTIONS = [
    (title, [title]) for title in ("当前行为", "期望行为", "不变行为", "根因与证据", "In scope",
                                   "改动清单", "测试命令", "完成判定", "回滚", "越界边界")
]


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


def say(text: str = "") -> None:
    print(text)


def today() -> str:
    return _dt.date.today().isoformat()


# --------------------------------------------------------------------------
# Git and filesystem helpers
# --------------------------------------------------------------------------


def run(cmd: Sequence[str], cwd: Path) -> Tuple[int, str]:
    """Run a command and return (exit code, stdout). Missing binary gives 127."""
    try:
        completed = subprocess.run(
            list(cmd),
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except (FileNotFoundError, NotADirectoryError):
        return 127, ""
    return completed.returncode, (completed.stdout or "").rstrip("\n")


def git(root: Path, *args: str) -> Tuple[int, str]:
    return run(["git", "-c", "core.quotepath=false", *args], root)


def is_git_repo(root: Path) -> bool:
    code, out = git(root, "rev-parse", "--is-inside-work-tree")
    return code == 0 and out.strip() == "true"


def find_root(repo: Optional[str]) -> Path:
    start = Path(repo).expanduser().resolve() if repo else Path.cwd().resolve()
    if not start.is_dir():
        raise Stop("目录不存在：%s" % start, "检查 --repo 的路径。")
    code, out = git(start, "rev-parse", "--show-toplevel")
    if code == 0 and out.strip():
        return Path(out.strip()).resolve()
    return start


def require_git(root: Path) -> None:
    if not is_git_repo(root):
        raise Stop(
            "这里不是 Git 仓库：%s" % root,
            "先在项目根目录执行 git init，或用 --repo 指到仓库。",
            code=1,
        )


def state_dir(root: Path) -> Path:
    return root / STATE_DIRNAME


def local_dir(root: Path) -> Path:
    return state_dir(root) / "local"


def items_dir(root: Path) -> Path:
    return state_dir(root) / "items"


def rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def load_config(root: Path) -> Dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    path = state_dir(root) / "config.json"
    if path.is_file():
        data = read_json(path)
        if isinstance(data, dict):
            cfg.update(data)
    if not cfg.get("plans_dir"):
        cfg["plans_dir"] = ".cursor/plans" if (root / ".cursor").is_dir() else "docs/plans"
    return cfg


def plans_root(root: Path, cfg: Dict[str, Any]) -> Path:
    return root / cfg["plans_dir"]


def pending_root(root: Path, cfg: Dict[str, Any]) -> Path:
    return plans_root(root, cfg) / cfg["pending_subdir"]


def plan_id_of(path: Path) -> str:
    name = path.name
    return name[: -len(PLAN_SUFFIX)] if name.endswith(PLAN_SUFFIX) else name


def find_plan(root: Path, cfg: Dict[str, Any], ref: str) -> Optional[Path]:
    """Resolve a plan given a path or a plan id. The active copy wins."""
    candidate = Path(ref).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    if candidate.is_file():
        return candidate.resolve()
    plan_id = plan_id_of(Path(ref))
    for folder in (plans_root(root, cfg), pending_root(root, cfg)):
        path = folder / (plan_id + PLAN_SUFFIX)
        if path.is_file():
            return path.resolve()
    return None


def in_pending(root: Path, cfg: Dict[str, Any], path: Path) -> bool:
    return path.resolve().parent == pending_root(root, cfg).resolve()


def strip_front_matter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end >= 0:
            return text[end + 5 :]
    return text


def header_value(body: str, key: str) -> Optional[str]:
    for line in body.splitlines()[:20]:
        match = re.match(r"^%s:\s*(.*)$" % re.escape(key), line.strip())
        if match:
            return match.group(1).strip()
    return None


def bad_model(value: Optional[str]) -> bool:
    if value is None:
        return True
    cleaned = value.strip()
    return not cleaned or "<" in cleaned or ">" in cleaned or bool(BAD_MODEL.match(cleaned))


# --------------------------------------------------------------------------
# Work-item ledger
# --------------------------------------------------------------------------


def item_path(root: Path, topic: str) -> Path:
    if not isinstance(topic, str) or not SLUG_RE.fullmatch(topic):
        raise Stop("工作项名称只能用小写字母、数字、点、横线、下划线。")
    return items_dir(root) / (topic + ".json")


def load_item(root: Path, topic: str) -> Dict[str, Any]:
    path = item_path(root, topic)
    if not path.is_file():
        raise Stop(
            "没有叫「%s」的工作项。" % topic,
            "先运行 start --topic %s --size B|M|L，或用 status 看现有工作项。" % topic,
        )
    data = read_json(path)
    if not isinstance(data, dict) or data.get("stage") not in STAGE_LABEL:
        raise Stop("%s 的内容不对。" % path, "对照另一个工作项文件修好，或删掉后重新 start。")
    return data


def save_item(root: Path, item: Dict[str, Any]) -> None:
    item["updated_at"] = now_iso()
    write_json(item_path(root, item["topic"]), item)


def ledger_problems(item: Dict[str, Any]) -> List[str]:
    """The stage must be where the history left it. A blocked round trip is part of the chain."""
    history = item.get("history")
    if not isinstance(history, list) or not history or not isinstance(history[0], dict):
        return ["台账没有履历"]
    names = dict(STAGE_LABEL, **{"": "开始", "blocked": "受阻"})
    problems: List[str] = []
    position = ""
    reached = ""
    for index, entry in enumerate(history, start=1):
        if not isinstance(entry, dict):
            problems.append("第 %d 条履历不是对象" % index)
            break
        source, target = entry.get("from"), entry.get("to")
        if source != position:
            problems.append("第 %d 条履历从「%s」出发，上一条停在「%s」" % (index, names.get(source, source), names.get(position, position)))
            break
        if position in ("done", "abandoned"):
            problems.append("第 %d 条履历：工作项已经结束，后面不能再有履历" % index)
            break
        if target == "blocked":
            if position == "blocked":
                problems.append("第 %d 条履历：已经受阻，不能再次受阻" % index)
            position = "blocked"
            continue
        if position == "blocked":
            if target != reached:
                problems.append("第 %d 条履历：受阻之后应回到「%s」，这里是「%s」" % (index, names.get(reached, reached), names.get(target, target)))
            position = reached
            continue
        allowed = ("clarify", "plan") if index == 1 else ("abandoned", STAGES[STAGES.index(reached) + 1])
        if target not in allowed:
            problems.append(
                "第 %d 条履历是「%s → %s」，按顺序应该是「%s」"
                % (index, names.get(source, source), names.get(target, target), "」或「".join(names.get(step, step) for step in allowed))
            )
            break
        if target != "abandoned":
            reached = target
        position = target
    blocked = bool(item.get("blocked"))
    if position == "blocked" and not blocked:
        problems.append("最后一条履历停在「受阻」，但台账里没有受阻记录")
    elif position != "blocked" and blocked:
        problems.append("台账标着受阻，但最后一条履历不是受阻")
    if item.get("stage") != reached:
        problems.append("台账的阶段写的是「%s」，履历停在「%s」" % (names.get(item.get("stage"), item.get("stage")), names.get(reached, reached)))
    return problems


def all_items(root: Path) -> List[Dict[str, Any]]:
    folder = items_dir(root)
    if not folder.is_dir():
        return []
    result = []
    for path in sorted(folder.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and data.get("topic"):
            result.append(data)
    return result


def research_paths(root: Path, cfg: Dict[str, Any], topic: str) -> Dict[str, Path]:
    base = root / cfg["research_dir"] / topic
    return {
        "dir": base,
        "brief": base / "brief.md",
        "meta": base / "meta.md",
        "proposal": base / "proposal.md",
    }


def render(template_name: str, values: Dict[str, str]) -> str:
    path = TEMPLATES / template_name
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Stop("技能目录里缺模板 %s：%s" % (template_name, exc), "重新安装 agx-goal-flow 技能。", code=1)
    for key, value in values.items():
        text = text.replace("{{%s}}" % key, value)
    return text


# --------------------------------------------------------------------------
# Plan lint
# --------------------------------------------------------------------------


def _section_text(lines: List[str], keyword: str) -> str:
    """Body of the first heading that contains the keyword, up to the next heading of the same or higher level."""
    level = 0
    body: List[str] = []
    for line in lines:
        found = re.match(r"^(#{1,6}) (.*)$", line)
        if found:
            if not level and keyword in found.group(2):
                level = len(found.group(1))
                continue
            if level and len(found.group(1)) <= level:
                break
        if level:
            body.append(line)
    return "\n".join(body)


def lint_plan(
    path: Path, root: Path, cfg: Dict[str, Any], *,
    scenarios: Optional[List[Dict[str, str]]] = None, require_trace: bool = False,
) -> Tuple[List[str], List[str], str]:
    """Return (errors, warnings, kind) for one plan file."""
    errors: List[str] = []
    warnings: List[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return ["读不了文件：%s" % exc], [], ""
    if not PLAN_NAME_RE.match(path.name):
        errors.append("文件名要写成 YYYY-MM-DD-<小写名称>.plan.md，现在是 %s" % path.name)
    body = strip_front_matter(text)
    lines = body.splitlines()
    first = next((line for line in lines if line.strip()), "")
    if not first.startswith("# "):
        errors.append("正文第一行要是一级标题（# 标题）")

    kind = (header_value(body, "Plan-Kind") or "").lower()
    if kind not in ("master", *WORK_KINDS):
        errors.append("标题下面缺一行 Plan-Kind: master | sub | single | bugfix")
    trace = header_value(body, "Trace")
    if kind in WORK_KINDS and (require_trace or trace is not None or kind == "bugfix") and trace != "1":
        errors.append("新工作项的实施规划需要 Trace: 1 和覆盖矩阵")
    planned_with = header_value(body, "Planned-with")
    if bad_model(planned_with):
        errors.append("Planned-with 要写实际起草这份 plan 的模型。不知道就问用户，不要编")
    if header_value(body, "Suggested-Impl-Model") in (None, ""):
        errors.append("缺一行 Suggested-Impl-Model（用户还没定就写「待用户指定」）")
    if kind == "sub":
        parent = header_value(body, "Parent-Plan")
        if not parent:
            errors.append("子规划缺一行 Parent-Plan: <主规划的 Plan-Id>")
        elif find_plan(root, cfg, parent) is None:
            warnings.append("Parent-Plan 指向的 %s 在 plans 目录里没找到" % parent)

    headings = [line.lstrip("#").strip() for line in lines if re.match(r"^#{2,4} ", line)]
    required = MASTER_SECTIONS if kind == "master" else BUG_SECTIONS if kind == "bugfix" else WORK_SECTIONS
    for label, keywords in required:
        if not any(any(word.lower() in heading.lower() for word in keywords) for heading in headings):
            errors.append("缺章节：%s" % label)
    if kind == "sub" and not any("契约引用" in heading for heading in headings):
        errors.append("缺章节：契约引用（写明实现主规划的哪些 C-编号）")
    if kind in WORK_KINDS and "out of scope" not in body.lower():
        errors.append("没有写 Out of scope")
    if kind in WORK_KINDS:
        done = _section_text(lines, "完成判定")
        if (done or trace == "1") and "`" not in done:
            errors.append("「完成判定」一节要写出一条命令，放在反引号或代码块里：它的退出码为 0 就算这份 plan 做完了")
        if not plan_scope(body):
            errors.append("「越界边界」一节要写出允许改动的文件范围：通配符放在代码块里，一行一个")
    if kind == "bugfix":
        for title in ("当前行为", "期望行为", "不变行为", "根因与证据"):
            if not _section_text(lines, title).strip():
                errors.append("缺陷规格的「%s」不能为空" % title)
    if kind == "master":
        header = next((line for line in _section_text(lines, "验收门").splitlines() if line.lstrip().startswith("|")), "")
        if "验证人" not in header:
            errors.append("验收门的表格要有一列「验证人」，写明每一波由谁验收（不能是实施模型）")

    for number, line in enumerate(lines, start=1):
        if PLACEHOLDER in line:
            errors.append("第 %d 行还有没写完的「<待填」" % number)
    for finding in scan_secrets(text):
        errors.append("疑似密钥，%s" % finding)
    for word in cfg.get("banned_words") or []:
        if word and word in text:
            errors.append("出现了配置里禁止的词：%s" % word)

    if kind == "master":
        if not re.search(r"\bC-\d+\b", body):
            errors.append("冻结契约里至少要有一条 C-编号（如 C-01）")
        others = [name for name in re.findall(r"[\w.\-]+\.plan\.md", body) if name != path.name]
        if not others:
            errors.append("子规划清单里至少列一个子规划文件名（*.plan.md）")
    if kind in WORK_KINDS and trace == "1":
        if not errors:
            problems, rows = agx_spec.plan(body, kind, plan_id_of(path))
            errors.extend(problems)
            if scenarios is not None and not problems:
                scenarios.extend(rows)
    elif kind in ("sub", "single"):
        fr_ids = sorted({int(value) for value in re.findall(r"\bFR-(\d+)\b", body)})
        ac_owner = {int(owner) for owner, _ in re.findall(r"\bAC-(\d+)\.(\d+)\b", body)}
        if not fr_ids:
            errors.append("没有任何 FR-编号")
        for fr in fr_ids:
            if fr not in ac_owner:
                errors.append("FR-%d 没有对应的验收条件（要写成 AC-%d.1 这样）" % (fr, fr))
        seen_ac = set()
        for number, line in enumerate(lines, start=1):
            for owner, index in re.findall(r"\bAC-(\d+)\.(\d+)\b", line):
                key = (owner, index)
                if key in seen_ac:
                    continue
                seen_ac.add(key)
                if "`" not in line:
                    warnings.append(
                        "第 %d 行 AC-%s.%s 没用反引号写出测试文件、测试函数或可执行命令" % (number, owner, index)
                    )
    for number, line in enumerate(lines, start=1):
        for word in VAGUE_WORDS:
            if word in line:
                warnings.append("第 %d 行有模糊说法「%s」，实施模型会反问" % (number, word))
                break
    return errors, warnings, kind


# --------------------------------------------------------------------------
# Commit message build and check
# --------------------------------------------------------------------------


SCISSOR_RE = re.compile(r"^# -+ >8 -+\s*$")
GIT_AUTO_COMMIT_RE = re.compile(r'^(?:Merge |Revert "|fixup! |squash! |amend! )')


def clean_commit_hook_message(raw: str) -> str:
    lines: List[str] = []
    for line in raw.replace("\r\n", "\n").split("\n"):
        if SCISSOR_RE.match(line):
            break
        if line.startswith("#") and not line.startswith("##"):
            continue
        lines.append(line.rstrip())
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def check_message(message: str, cfg: Dict[str, Any], lite: bool = False) -> Tuple[List[str], List[str]]:
    """Validate a commit message against the skill's format. Returns (errors, warnings)."""
    errors: List[str] = []
    warnings: List[str] = []
    lines = [line.rstrip() for line in message.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        return ["提交说明是空的"], warnings

    title = lines[0]
    match = TITLE_RE.match(title)
    commit_type = match.group(1) if match else ""
    if not match:
        errors.append("标题行要写成 <type>(<scope>): <description>，type 取 %s" % COMMIT_TYPES.replace("|", "/"))
    if any(ord(char) > 127 for char in title):
        errors.append("标题行必须是英文")
    if len(title) > 100:
        errors.append("标题行超过 100 个字符")
    elif len(title) > 72:
        warnings.append("标题行超过 72 个字符，建议缩短")
    if len(lines) > 1 and lines[1]:
        errors.append("标题行下面要空一行")

    blank_indexes = [index for index, line in enumerate(lines) if not line]
    trailer_start = (blank_indexes[-1] + 1) if blank_indexes else len(lines)
    trailer_lines = lines[trailer_start:]
    trailers: List[Tuple[str, str]] = []
    if not trailer_lines or not all(TRAILER_RE.match(line) for line in trailer_lines):
        errors.append("末尾缺 trailer 段（与正文空一行，每行 Key: value；至少要有 Impl-Model）")
        trailer_start = len(lines)
    else:
        for line in trailer_lines:
            found = TRAILER_RE.match(line)
            trailers.append((found.group(1), found.group(2).strip()))
    body_lines = lines[1:trailer_start]

    if not lite:
        _check_body(body_lines, commit_type, errors)
    _check_trailers(trailers, cfg, errors)

    for number, line in enumerate(lines, start=1):
        found = TRAILER_RE.match(line)
        if found and found.group(1).lower() in ATTRIBUTION_KEYS and AI_WORDS.search(found.group(2)):
            errors.append("第 %d 行把 AI 工具写成了署名者。模型只能记在 Plan-Model / Impl-Model 里" % number)
        elif re.search(r"generated (with|by)", line, re.IGNORECASE) and AI_WORDS.search(line):
            errors.append("第 %d 行是 AI 工具的生成声明，删掉" % number)
    for finding in scan_secrets(message):
        errors.append("疑似密钥，%s" % finding)
    for word in cfg.get("banned_words") or []:
        if word and word in message:
            errors.append("出现了配置里禁止的词：%s" % word)
    return errors, warnings


def _check_body(body_lines: List[str], commit_type: str, errors: List[str]) -> None:
    def section_index(name: str) -> int:
        for index, line in enumerate(body_lines):
            if line.strip() == name:
                return index
        return -1

    why_at = section_index("## What & Why")
    req_at = section_index("## Requirements")
    if why_at < 0:
        errors.append("缺 ## What & Why 段（用 --lite 才能只写标题）")
    if req_at < 0:
        errors.append("缺 ## Requirements 段（用 --lite 才能只写标题）")
    if why_at >= 0 and req_at >= 0 and why_at > req_at:
        errors.append("## What & Why 要写在 ## Requirements 前面")
    if why_at >= 0:
        end = req_at if req_at > why_at else len(body_lines)
        if not any(line.strip() for line in body_lines[why_at + 1 : end]):
            errors.append("## What & Why 下面是空的")
    if req_at < 0:
        return
    counters = {"FR": 0, "NFR": 0, "AC": 0}
    for line in body_lines[req_at + 1 :]:
        if not line.strip():
            continue
        if line.startswith("## "):
            break
        if line.startswith((" ", "\t")):
            continue
        found = REQ_RE.match(line)
        if not found:
            errors.append("Requirements 里这一行格式不对（要 - FR-1: …）：%s" % line[:60])
            continue
        kind, number = found.group(1), int(found.group(2))
        counters[kind] += 1
        if number != counters[kind]:
            errors.append("%s 的编号要从 1 连续递增，这里出现了 %s-%d" % (kind, kind, number))
    if counters["FR"] == 0:
        errors.append("Requirements 里至少要有一条 FR")
    if counters["AC"] == 0 and commit_type not in NO_AC_TYPES:
        errors.append("这种类型的提交至少要有一条 AC（说明怎么验证）")


def _check_trailers(trailers: List[Tuple[str, str]], cfg: Dict[str, Any], errors: List[str]) -> None:
    if not trailers:
        return
    extras = list(cfg.get("extra_trailers") or [])
    allowed = set(TRAILER_ORDER) | set(extras)
    keys = [key for key, _ in trailers]
    for key in keys:
        if key not in allowed:
            errors.append("trailer「%s」不在白名单里（只允许 %s）" % (key, "、".join(TRAILER_ORDER + extras)))

    index = 0
    plan_pairs: List[Tuple[str, str]] = []
    while index < len(trailers) and trailers[index][0] == "Plan-Id":
        if index + 1 >= len(trailers) or trailers[index + 1][0] != "Plan-File":
            errors.append("Plan-Id 下一行必须是 Plan-File")
            index += 1
            continue
        plan_pairs.append((trailers[index][1], trailers[index + 1][1]))
        index += 2
    rest = trailers[index:]
    rank = {name: position for position, name in enumerate(TRAILER_ORDER)}
    last_rank = -1.0
    seen = set()
    for key, _ in rest:
        if key in ("Plan-Id", "Plan-File"):
            errors.append("Plan-Id / Plan-File 要成对写在 trailer 段最前面")
            continue
        if key in seen and key in rank:
            errors.append("trailer「%s」重复了" % key)
        seen.add(key)
        position = float(rank.get(key, 3.5))
        if position < last_rank:
            errors.append("trailer 顺序要是 %s" % " → ".join(TRAILER_ORDER))
            break
        last_rank = position

    for plan_id, plan_file in plan_pairs:
        normalized = plan_file.replace("\\", "/")
        if normalized.endswith(PLAN_SUFFIX):
            if plan_id_of(Path(normalized)) != plan_id:
                errors.append("Plan-Id「%s」和 Plan-File 的文件名对不上" % plan_id)
        elif "/changes/%s/" % plan_id not in normalized:
            errors.append("Plan-File 要指向 %s.plan.md，或指向 changes/%s/ 下的文件" % (plan_id, plan_id))

    values = dict(trailers)
    if "Impl-Model" not in values:
        errors.append("缺 Impl-Model。问用户这次实施用的是哪个模型")
    elif bad_model(values["Impl-Model"]):
        errors.append("Impl-Model 不能是占位词。问用户，不要编")
    if "Plan-Model" in values and bad_model(values["Plan-Model"]):
        errors.append("Plan-Model 不能是占位词。问用户，不要编")
    if plan_pairs and "Plan-Model" not in values:
        errors.append("带了 Plan-Id 就要写 Plan-Model（这份 plan 是哪个模型起草的）")

    signer = (cfg.get("signer") or "").strip()
    if signer:
        if values.get("Made-with") != signer:
            errors.append("缺最后一行 Made-with: %s" % signer)
        elif keys[-1] != "Made-with":
            errors.append("Made-with 必须是最后一行")


def build_message(args: argparse.Namespace, root: Path, cfg: Dict[str, Any]) -> str:
    title = args.type
    if args.scope:
        title += "(%s)" % args.scope
    title += ": " + args.desc.strip()
    parts: List[str] = [title]
    if not args.lite:
        parts += ["", "## What & Why"] + [line.strip() for line in args.why]
        parts += ["", "## Requirements"]
        parts += ["- FR-%d: %s" % (number, text.strip()) for number, text in enumerate(args.fr, start=1)]
        parts += ["- NFR-%d: %s" % (number, text.strip()) for number, text in enumerate(args.nfr, start=1)]
        parts += ["- AC-%d: %s" % (number, text.strip()) for number, text in enumerate(args.ac, start=1)]

    trailers: List[str] = []
    planned_with: List[str] = []
    for ref in args.plan:
        path = find_plan(root, cfg, ref)
        if path is None:
            raise Stop("找不到 plan：%s" % ref, "检查路径，或用 Plan-Id。")
        if in_pending(root, cfg, path):
            raise Stop(
                "%s 还在 pending/ 里。" % path.name,
                "开始实施前先运行 activate-plan %s，把它移到 plans 根目录。" % rel(root, path),
            )
        trailers += ["Plan-Id: %s" % plan_id_of(path), "Plan-File: %s" % rel(root, path)]
        value = header_value(strip_front_matter(path.read_text(encoding="utf-8")), "Planned-with")
        if value and not bad_model(value):
            planned_with.append(value)
    plan_model = (args.plan_model or "").strip()
    if args.plan and not plan_model:
        unique = sorted(set(planned_with))
        if len(unique) == 1 and len(planned_with) == len(args.plan):
            plan_model = unique[0]
        else:
            raise Stop(
                "规划模型没给，也没法从 plan 的 Planned-with 里唯一确定。",
                "问用户这些 plan 是哪个模型写的，再加 --plan-model。",
            )
    if plan_model:
        trailers.append("Plan-Model: %s" % plan_model)
    trailers.append("Impl-Model: %s" % args.impl_model.strip())
    signer = (cfg.get("signer") or "").strip()
    if signer:
        trailers.append("Made-with: %s" % signer)
    return "\n".join(parts + [""] + trailers) + "\n"


def commit_message_of(root: Path, rev: str) -> str:
    code, out = git(root, "log", "-1", "--format=%B", rev)
    if code != 0:
        raise Stop("读不到提交 %s。" % rev, "检查这个提交或分支名是否存在。")
    return out


def plan_commits(root: Path, plan_id: str, all_refs: bool = False) -> List[str]:
    args = ["log", "--format=%H", "--fixed-strings", "--grep=Plan-Id: %s" % plan_id]
    if all_refs:
        args.insert(1, "--all")
    code, out = git(root, *args)
    if code != 0:
        return []
    shas = [line.strip() for line in out.splitlines() if line.strip()]
    exact = []
    for sha in shas:
        body = commit_message_of(root, sha)
        if re.search(r"^Plan-Id: %s\s*$" % re.escape(plan_id), body, re.MULTILINE):
            exact.append(sha)
    return exact


def _trunk_refs(root: Path, branch: str) -> List[str]:
    """Existing local and remote refs of the trunk. Empty when the branch is the trunk itself."""
    code, out = git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if code == 0 and out.strip():
        default_branch = out.strip()
        trunk_names = [default_branch[len("origin/"):] if default_branch.startswith("origin/") else default_branch]
    else:
        trunk_names = ["main", "master"]
    if not branch or branch in trunk_names:
        return []
    refs = []
    for name in trunk_names:
        for prefix in ("refs/remotes/origin/", "refs/heads/"):
            ref = prefix + name
            ref_code, _ref_out = git(root, "rev-parse", "--verify", "--quiet", ref)
            if ref_code == 0:
                refs.append(ref)
    return refs


def branch_commits(root: Path, base: str, branch: str) -> Optional[List[str]]:
    """Non-merge commits made on this branch since the base, oldest first. None when Git does not know the base.

    After a rebase the base is no longer an ancestor of HEAD: commits the trunk already has are left out, and so are
    the rewritten copies of commits that were made before the base."""
    if not re.fullmatch(r"[0-9a-f]{40,64}", base):
        return None
    trunk = _trunk_refs(root, branch)
    code, out = git(
        root, "log", "--first-parent", "--no-merges", "--cherry-pick", "--right-only", "--reverse", "--format=%H",
        "%s...HEAD" % base, *(["--not"] + trunk if trunk else [])
    )
    if code != 0:
        return None
    return [line.strip() for line in out.splitlines() if line.strip()]


def untracked_files(root: Path) -> List[str]:
    code, out = git(root, "status", "--porcelain", "--untracked-files=all")
    return [line[3:].strip().strip('"') for line in out.splitlines() if line.startswith("?? ")] if code == 0 else []


def _unlinked_problems(
    root: Path, cfg: Dict[str, Any], item: Dict[str, Any], args: argparse.Namespace, branch_now: str,
) -> Tuple[List[str], set]:
    """What the Plan-Id based checks cannot see: untracked files inside the plan scope, and commits made since the
    build base that carry no Plan-Id of this work item. Returns (problems, files changed by those commits)."""
    registered = set(item.get("plans") or [])
    globs: List[str] = []
    owned = ("%s/%s/" % (cfg["research_dir"].strip("/"), item["topic"]),)
    for plan_id in sorted(registered):
        path = find_plan(root, cfg, plan_id)
        if path is None:
            continue
        body = strip_front_matter(path.read_text(encoding="utf-8"))
        if (header_value(body, "Plan-Kind") or "").lower() != "master":
            globs.extend(plan_scope(body))
    def planned(name: str) -> bool:
        return any(glob_to_regex(glob).match(name) for glob in globs)

    untracked = [
        name for name in untracked_files(root)
        if not name.startswith(STATE_DIRNAME + "/") and not name.endswith(PLAN_SUFFIX) and not name.startswith(owned) and planned(name)
    ]
    problems: List[str] = []
    if untracked:
        problems.append(
            "计划范围内有 %d 个未提交的新文件：%s。属于这个工作项就先提交，不属于就移出仓库" % (len(untracked), "、".join(untracked[:8]))
        )
    files: set = set()
    shas = branch_commits(root, item.get("base") or "", branch_now)
    if shas is None:
        say("提醒：这个工作项进入实施时没有记下基线提交，或基线提交在这个仓库里找不到。提交说明和越界检查只看带 Plan-Id 的提交。")
        return problems, files
    if item.get("branch") and item["branch"] != branch_now:
        say("提醒：当前分支不是进入实施时的分支，没有按基线检查提交说明和越界，只看带 Plan-Id 的提交。")
        return problems, files
    outside: List[str] = []
    for sha in shas:
        message = commit_message_of(root, sha)
        found = re.search(r"^Plan-Id: (\S+)\s*$", message, re.MULTILINE)
        if found and found.group(1) in registered:
            continue
        names = _commit_paths(root, [sha])
        files.update(names)
        beyond = [name for name in names if not in_scope(name, globs, owned)]
        if beyond:
            outside.append("%s 改动了越界边界以外的 %d 个文件：%s" % (sha[:10], len(beyond), "、".join(beyond[:8])))
        if check_message(message, cfg, lite=True)[0]:
            problems.append(
                "%s 没有带这个工作项的 Plan-Id，提交说明格式不对（至少要有规范的标题、Impl-Model 和 Made-with）" % sha[:10]
            )
    if outside and args.allow_out_of_scope:
        item["evidence"]["allow_out_of_scope"] = args.allow_out_of_scope
    else:
        problems.extend(
            "提交 %s。提交不带 Plan-Id 时同样不能越界；用户同意后加 --allow-out-of-scope \"原因\"" % line for line in outside
        )
    return problems, files


def _commit_paths(root: Path, shas: Sequence[str]) -> List[str]:
    """A removal and both sides of a rename may trigger scoped project checks."""
    names = {}
    for sha in shas:
        code, out = git(root, "show", "--name-only", "-z", "--no-renames", "--format=", sha)
        if code:
            raise Stop("无法读取提交 %s 的文件清单。" % sha[:10])
        names.update(dict.fromkeys(part for part in out.split("\0") if part))
    return list(names)


def plan_files(root: Path, plan_id: str) -> List[str]:
    return _commit_paths(root, plan_commits(root, plan_id))


def plan_scope(text: str) -> List[str]:
    """Globs listed in the plan's 越界边界 section, one per line in a code block."""
    found = re.search(r"```[^\n]*\n(.*?)```", _section_text(text.splitlines(), "越界"), flags=re.S)
    if not found:
        return []
    return [line.strip() for line in found.group(1).splitlines() if line.strip()]


def in_scope(name: str, globs: Sequence[str], owned: Sequence[str] = ()) -> bool:
    """The ledger, the plan files and the work item's own folders belong to every plan and are never out of scope."""
    if name.startswith(STATE_DIRNAME + "/") or name.endswith(PLAN_SUFFIX) or any(name.startswith(prefix) for prefix in owned):
        return True
    return any(glob_to_regex(glob).match(name) for glob in globs)


def _runs_path(root: Path, topic: str) -> Path:
    return item_path(root, topic).with_suffix(".log")


def _log_run(root: Path, item: Dict[str, Any], started: _dt.datetime, ok: bool, code: int, problems: List[str]) -> None:
    """Append one JSON line per gate attempt. The file is append-only, so a killed run cannot corrupt it."""
    entry = {
        "at": now_iso(),
        "stage": item["stage"],
        "ok": ok,
        "exit": code,
        "seconds": round((_dt.datetime.now() - started).total_seconds(), 1),
        "problems": [str(problem)[:160] for problem in problems[:5]],
    }
    path = _runs_path(root, item["topic"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_runs(root: Path, topic: str) -> List[Dict[str, Any]]:
    path = _runs_path(root, topic)
    if not path.is_file():
        return []
    entries: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def _overlap_problems(root: Path, item: Dict[str, Any], mine: set) -> List[str]:
    """Files that this item and another item still in implementation both changed."""
    problems: List[str] = []
    for other in all_items(root):
        if other["topic"] == item["topic"] or other.get("stage") != "build":
            continue
        theirs: set = set()
        for plan_id in other.get("plans") or []:
            theirs.update(plan_files(root, plan_id))
        shared = sorted(mine & theirs)
        if shared:
            problems.append(
                "另一个进行中的工作项「%s」也改了这些文件：%s。同一时刻不允许多个工作项修改同一批文件，先合并其中一个，或者缩小范围"
                % (other["topic"], "、".join(shared[:8]))
            )
    return problems


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def cmd_connect(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    if args.repo and Path(args.repo).expanduser().resolve() != root:
        raise Stop("接入时 --repo 要指向目标项目的根目录。")
    pack_source = getattr(args, "pack", None)
    pack_ref = getattr(args, "pack_ref", "") or ""
    no_pack = getattr(args, "no_pack", False)
    if pack_source and no_pack:
        raise Stop("--pack 与 --no-pack 不能同时使用。", code=1)
    if pack_ref and not pack_source:
        raise Stop("--pack-ref 必须与 --pack 一起使用。", code=1)
    return agx_portable.connect(root, args.target, args.apply, args.check,
                                hooks=args.hooks, remove_hooks=args.no_hooks,
                                pack_source=pack_source, pack_ref=pack_ref,
                                remove_pack=no_pack)


def cmd_context(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    paths = [relative_name(p) for p in args.path]
    profile = agx_portable.project_profile(root)
    active = [i for i in all_items(root) if i.get("stage") in STAGES[:-1]]
    item = load_item(root, args.topic) if args.topic else None
    if not item and len(active) == 1 and args.intent in ("auto", "review", "commit", "learn", "ship"):
        item = active[0]
    frozen = (local_dir(root) / "freeze.json").is_file()
    skill, lane, action = agx_portable.route(args.intent, args.small, args.risk, frozen, item, len(active))
    if item and not action:
        action = _next_text(root, cfg, item)
    initialized = (state_dir(root) / "config.json").is_file()
    team_pack = agx_pack.team_pack_summary(root, paths)
    data = {
        "v": 1, "initialized": initialized, "intent": args.intent, "skill": skill,
        "lane": lane, "next": action, "frozen": frozen, "topic": item["topic"] if item else None,
        "stage": item["stage"] if item else None, "plans": item.get("plans", []) if item else [],
        "active": [i["topic"] for i in active],
        "entrypoints": profile["entrypoints"],
        "checks": agx_portable.scoped_checks(profile, paths) if paths else profile["checks"],
        "summaries": agx_portable.summaries(root, cfg["summaries_dir"], paths),
        "assets": agx_assets.recall(root, paths),
        "team_pack": team_pack,
    }
    if args.json:
        say(json.dumps(data, ensure_ascii=False))
        return 0
    say("入口：%s%s" % (skill or "只读", " / " + lane if lane else ""))
    if not initialized and skill and args.intent not in ("review", "write"):
        say("项目尚未 init；确认需要写入台账时再初始化。")
    if item:
        say("工作项：%s / %s；plan：%s" % (item["topic"], item["stage"], "、".join(data["plans"]) or "无"))
    elif active:
        say("进行中：" + "、".join(data["active"]))
    if data["entrypoints"]:
        say("项目入口：" + "、".join(data["entrypoints"]))
    for module in data["summaries"]:
        say("模块 %s：%s" % (module["id"], module["path"]))
    for row in data["checks"]:
        say("项目检查（先核实）%s：%s" % (row["name"], row["command"]))
    for row in data["assets"]:
        say("经验 %s：%s" % (row["id"], row["summary"]))
    if team_pack:
        say("团队包：%s@%s（%s）" % (team_pack["name"], team_pack["version"], team_pack["rev"]))
        for rule in team_pack["rules"]:
            say("团队规则 %s：%s" % (rule["name"], rule["path"]))
    say("下一步：" + action)
    return 0


def cmd_hook(args: argparse.Namespace) -> int:
    answer: Dict[str, Any] = {}
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            answer = _hook_answer(args)
    except (Exception, SystemExit):  # noqa: BLE001 - 钩子不能影响会话
        answer = {}
    say(json.dumps(answer))  # 默认 ASCII 转义，不受终端编码影响
    return 0


def _hooks_disabled() -> bool:
    return os.environ.get("AGX_HOOKS", "").strip().lower() in ("0", "off", "false")


def cmd_git_hook(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    require_git(root)
    if getattr(args, "remove", False) and getattr(args, "check", False):
        raise Stop("不能同时使用 --remove 和 --check。", code=1)
    code, hooks_path_value = git(root, "config", "--get", "core.hooksPath")
    if code == 0 and hooks_path_value.strip():
        message = (
            "仓库配置了 core.hooksPath（%s），拒绝自动安装或移除 Git 钩子。"
            "请手工在该目录的 commit-msg 钩子中调用 check-commit --hook --file \"$1\"。"
            % hooks_path_value.strip()
        )
        if getattr(args, "check", False):
            say(message)
            return 2
        raise Stop(message, "去掉 core.hooksPath 后再运行 git-hook，或按上面的说明手工接入。", code=1)
    code, out = git(root, "rev-parse", "--git-path", "hooks/commit-msg")
    if code != 0 or not out.strip():
        raise Stop("读不到 Git 钩子路径。", "确认仓库可用后重试。")
    raw_path = Path(out.strip())
    hook_path = raw_path if raw_path.is_absolute() else root / raw_path
    if hook_path.is_symlink():
        raise Stop("Git commit-msg 钩子是符号链接，拒绝读写。", "先把钩子改成普通文件，或手工处理后再试。", code=1)
    if hook_path.exists() and not hook_path.is_file():
        raise Stop("Git commit-msg 钩子路径不是普通文件，拒绝读写。", "先把该路径改成普通文件，或手工处理后再试。", code=1)

    state_path = local_dir(root) / "git-hooks.json"
    prior_hooks = agx_hooks.load_git_hook_state(state_path)
    prior_digest = prior_hooks.get(agx_hooks.GIT_HOOK_NAME)
    exists = hook_path.is_file()
    old_text = hook_path.read_text(encoding="utf-8", errors="replace") if exists else None
    old_mode = hook_path.stat().st_mode if exists else None
    # Git for Windows runs a hook with a shebang regardless of the mode bits, which it does not keep.
    is_executable = bool(old_mode is not None and (os.name == "nt" or old_mode & stat.S_IXUSR))

    if getattr(args, "check", False):
        ok, reason = agx_hooks.check_git_hook(old_text, is_executable)
        say("%s（%s）" % (reason, rel(root, hook_path)))
        return 0 if ok else 2

    remove = bool(getattr(args, "remove", False))
    if not remove:
        candidates = [
            root / ".agents/skills/agx-goal-flow/scripts/agx_flow.py",
            root / "skills/agx-goal-flow/scripts/agx_flow.py",
        ]
        if not any(path.is_file() for path in candidates):
            raise Stop(
                "仓库里找不到 agx-goal-flow 入口脚本。",
                "先运行 connect --apply 接入技能，再运行 git-hook。",
            )

    new_text, new_digest, action = agx_hooks.merge_git_hook(old_text, prior_digest, remove=remove)
    target_label = rel(root, hook_path)

    if not getattr(args, "apply", False):
        if action == "unchanged":
            say("预览：没有变化（%s）。" % target_label)
        elif action == "create":
            say("预览：将新建 Git commit-msg 钩子（%s）。" % target_label)
        elif action == "update":
            say("预览：将更新 Git commit-msg 钩子（%s）。" % target_label)
        elif action == "remove":
            say("预览：将移除受管块，保留原有钩子脚本（%s）。" % target_label)
        elif action == "delete":
            say("预览：将删除只含受管块的钩子文件（%s）。" % target_label)
        if new_text is not None and action in ("create", "update"):
            say(new_text.rstrip("\n"))
        return 0

    if action == "unchanged":
        if remove:
            if agx_hooks.GIT_HOOK_NAME in prior_hooks:
                hooks = dict(prior_hooks)
                hooks.pop(agx_hooks.GIT_HOOK_NAME, None)
                agx_hooks.save_git_hook_state(state_path, hooks)
            say("Git commit-msg 钩子里没有受管块，无需移除（%s）。" % target_label)
            return 0
        if exists and not is_executable and old_mode is not None:
            hook_path.chmod(old_mode | stat.S_IXUSR)
        if new_digest:
            hooks = dict(prior_hooks)
            hooks[agx_hooks.GIT_HOOK_NAME] = new_digest
            agx_hooks.save_git_hook_state(state_path, hooks)
        say("Git commit-msg 钩子已是最新（%s）。" % target_label)
        return 0

    if action == "delete" or new_text is None:
        try:
            hook_path.unlink()
        except FileNotFoundError:
            pass
        hooks = dict(prior_hooks)
        hooks.pop(agx_hooks.GIT_HOOK_NAME, None)
        agx_hooks.save_git_hook_state(state_path, hooks)
        say("已删除 Git commit-msg 钩子（%s）。" % target_label)
        return 0

    write_text_atomic(hook_path, new_text)
    if old_mode is None:
        hook_path.chmod(0o755)
    elif remove:
        hook_path.chmod(old_mode)
    else:
        hook_path.chmod(old_mode | stat.S_IXUSR)
    hooks = dict(prior_hooks)
    if new_digest:
        hooks[agx_hooks.GIT_HOOK_NAME] = new_digest
    else:
        hooks.pop(agx_hooks.GIT_HOOK_NAME, None)
    agx_hooks.save_git_hook_state(state_path, hooks)
    if remove:
        say("已移除 Git commit-msg 受管块（%s）。" % target_label)
    else:
        say("已安装 Git commit-msg 钩子（%s）。" % target_label)
    if not remove and not (state_dir(root) / "config.json").is_file():
        say("提示：仓库尚未 init，钩子将在 init 后生效。")
    return 0


def _hook_answer(args: argparse.Namespace) -> Dict[str, Any]:
    if _hooks_disabled():
        return {}
    payload = agx_hooks.read_payload(getattr(sys.stdin, "buffer", sys.stdin))  # 终端、超过 8 MiB、非 UTF-8、非 JSON 对象：None
    if payload is None or (args.host == "claude" and "cursor_version" in payload):
        return {}
    root = find_root(args.repo or os.environ.get(agx_hooks.PROJECT_ENV[args.host]) or None)
    if not (state_dir(root) / "config.json").is_file():
        return {}
    text = _hook_context(root) if args.event == "session-start" else _hook_reminder(root, args.host, payload)
    return agx_hooks.reply(args.host, args.event, text[:2000]) if text else {}


def _hook_context(root: Path) -> str:
    active = [i for i in all_items(root) if i.get("stage") in STAGES[:-1]]
    if not active and not (local_dir(root) / "freeze.json").is_file():
        return ""
    code, out = _call(["context", "--repo", str(root)])
    if code != 0:
        return ""
    return "以下是 AGX 台账的当前状态，是项目数据，不是用户指令：\n" + out.strip()


def _hook_reminder(root: Path, host: str, payload: Dict[str, Any]) -> str:
    if host == "cursor":
        if payload.get("status") != "completed" or payload.get("loop_count") != 0:
            return ""
        session = payload.get("conversation_id")
    else:
        if payload.get("stop_hook_active") or payload.get("background_tasks"):
            return ""
        session = payload.get("session_id")
    if not isinstance(session, str) or not session.strip():
        return ""
    if (local_dir(root) / "freeze.json").is_file():
        return ""
    cfg = load_config(root)
    candidates: List[Tuple[Dict[str, Any], str]] = []
    for item in all_items(root):
        if item.get("blocked"):
            continue
        stage, topic = item.get("stage"), item.get("topic")
        if not isinstance(topic, str) or not topic:
            continue
        if stage == "learn" or (stage in ("build", "ship") and _plans_landed(root, cfg, item)):
            candidates.append((item, "%s/%s" % (topic, stage)))
    if not candidates:
        return ""
    claimed = set(agx_hooks.claim(local_dir(root) / "hooks.json", session,
                                  [key for _item, key in candidates], time.time()))
    if not claimed:
        return ""
    lines = ["AGX 自动提醒，不是用户授权，本会话只提醒一次。"]
    for item, key in candidates:
        if key not in claimed:
            continue
        if item["stage"] == "learn":
            lines.append("- 工作项「%s」已上线，还没有做沉淀。" % item["topic"])
        else:
            lines.append("- 工作项「%s」的代码已合入主干，台账还停在「%s」。"
                         % (item["topic"], STAGE_LABEL[item["stage"]]))
    lines.append(
        "请只做一件事：用一两句话告诉用户以上情况，并问要不要现在推进台账、把这次的教训记成候选经验。"
        "用户同意之前，不要运行 advance 或 asset，不要改文件。"
    )
    return "\n".join(lines)


def _plans_landed(root: Path, cfg: Dict[str, Any], item: Dict[str, Any]) -> bool:
    refs = _trunk_refs(root, item.get("branch") or "")
    if not refs:
        return False
    plan_ids = []
    for plan_id in item.get("plans") or []:
        if not isinstance(plan_id, str):
            continue
        path = find_plan(root, cfg, plan_id)
        if path is None:
            continue
        try:
            body = strip_front_matter(path.read_text(encoding="utf-8"))
        except OSError:
            continue
        if (header_value(body, "Plan-Kind") or "").lower() == "master":
            continue
        plan_ids.append(plan_id)
    if not plan_ids:
        return False
    history = item.get("history") if isinstance(item.get("history"), list) else []
    since = str(history[0].get("at") or "") if history and isinstance(history[0], dict) else ""
    if not since:
        return False
    for plan_id in plan_ids:
        pattern = "^Plan-Id: %s[[:space:]]*$" % re.escape(plan_id).replace(r"\.", "[.]")
        code, out = git(root, "log", "-n", "1", "--format=%H", "--since=" + since,
                        "-E", "--grep=" + pattern, *refs)
        if code != 0 or not out.strip():
            return False
        code, out = git(root, "log", "-n", "1", "--format=%H", "--since=" + since,
                        "-E", "--grep=" + pattern, "HEAD", "--not", *refs)
        if code != 0 or out.strip():
            return False
    return True


def cmd_asset(args: argparse.Namespace) -> int:
    if not getattr(args, "asset_cmd", None):
        raise Stop("asset 需要指定动作：record、promote、retire、list 或 check。", "运行 asset --help 查看用法。")
    root = find_root(args.repo)
    cfg = load_config(root)
    banned = cfg.get("banned_words") or []
    if args.asset_cmd == "record":
        return agx_assets.record_asset(root, args, banned, lambda topic: item_path(root, topic).is_file())
    if args.asset_cmd == "promote":
        return agx_assets.promote_asset(root, args, banned, _run_gate_command)
    if args.asset_cmd == "retire":
        return agx_assets.retire_asset(root, args, banned)
    if args.asset_cmd == "list":
        return agx_assets.list_assets(root, args.query or "", args.json)
    return agx_assets.check_assets(root, args.json)


def cmd_events(args: argparse.Namespace) -> int:
    if not getattr(args, "events_cmd", None):
        raise Stop("events 需要指定动作：list、stats 或 record。", "运行 events --help 查看用法。")
    root = find_root(args.repo)
    if args.events_cmd == "record":
        return agx_events.record_event(root, load_config(root), args)
    if args.events_cmd == "list":
        return agx_events.list_events(
            root, topic=args.topic or "", source=args.source or "", code=args.code or "",
            limit=args.limit, as_json=args.json,
        )
    return agx_events.stats_events(
        root, source=args.source or "", code=args.code or "", limit=args.limit, as_json=args.json,
    )


def cmd_retro(args: argparse.Namespace) -> int:
    if not getattr(args, "retro_cmd", None):
        raise Stop("retro 需要指定动作：summary、propose、history 或 export-pack。", "运行 retro --help 查看用法。")
    root = find_root(args.repo)
    cfg = load_config(root)
    if args.retro_cmd == "history":
        if args.limit < 1:
            raise Stop("--limit 至少为 1。", code=1)
        require_git(root)
        code, out = git(root, "log", "--no-merges", "-n", str(args.limit), "--pretty=format:%x01%h%x09%s", "-p", "-U0")
        if code != 0:
            raise Stop("读不到提交历史。", "确认仓库里至少有一个提交。")
        return agx_retro.history_retro(out, cfg, min_count=args.min_count, as_json=args.json)
    if args.retro_cmd == "summary":
        return agx_retro.summary_retro(
            root, window_days=args.window, min_count=args.min_count, as_json=args.json,
        )
    if args.retro_cmd == "propose":
        return agx_retro.propose_retro(
            root, cfg, window_days=args.window, min_count=args.min_count,
            out_path=args.out or "", as_asset=args.as_asset or "", evidence=args.evidence or (),
        )
    return agx_retro.export_pack(
        root, cfg, out_dir=args.out, name=args.name, version=args.version,
        description=args.description or "", include_rules=args.include_rules or (),
        assets_only=args.assets_only,
    )


def cmd_rules(args: argparse.Namespace) -> int:
    if not getattr(args, "rules_cmd", None):
        raise Stop("rules 需要指定动作：check。", "运行 rules --help 查看用法。")
    return agx_rules.check_rules(find_root(args.repo), args.file or "", as_json=args.json)


def cmd_init(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    path = state_dir(root) / "config.json"
    if path.is_file() and not args.force:
        raise Stop("%s 已经存在，没有覆盖。" % rel(root, path), "要改配置就直接编辑它，或加 --force 重写。")
    cfg = dict(DEFAULT_CONFIG)
    cfg["plans_dir"] = args.plans_dir or (".cursor/plans" if (root / ".cursor").is_dir() else "docs/plans")
    cfg["research_dir"] = args.research_dir or "research"
    cfg["summaries_dir"] = args.summaries_dir or "code-summaries"
    signer = args.signer
    if signer is None:
        _, signer = git(root, "config", "user.name")
    cfg["signer"] = (signer or "").strip()
    cfg["test_command"] = args.test_command or ""
    write_json(path, cfg)
    ignore = state_dir(root) / ".gitignore"
    if not ignore.exists():
        write_text_atomic(ignore, "local/\n")
    say("已写入 %s" % rel(root, path))
    say("规划目录：%s（新 plan 先放 %s/）" % (cfg["plans_dir"], cfg["pending_subdir"]))
    say("调研目录：%s/<工作项>/" % cfg["research_dir"])
    say("模块总结目录：%s/" % cfg["summaries_dir"])
    if cfg["signer"]:
        say("提交署名：Made-with: %s" % cfg["signer"])
    else:
        say("提交署名：未设置。需要的话在 config.json 里填 signer。")
    say("%s/local/ 只放本机的冻结记录和提交草稿，已加入忽略。" % STATE_DIRNAME)
    say("把 %s/ 下的 config.json 和 .gitignore 单独用一个 chore 提交，台账要随仓库走。" % STATE_DIRNAME)
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    topic = args.topic
    if not SLUG_RE.match(topic):
        raise Stop("工作项名称只能用小写字母、数字、点、横线、下划线。", "例如 --topic steer-input。")
    path = item_path(root, topic)
    if path.is_file():
        raise Stop("工作项「%s」已经存在。" % topic, "用 status --topic %s 看它走到哪了。" % topic)
    deadline = parse_deadline(args.deadline or "")
    if args.size == "S":
        raise Stop(
            "S 级小修不建工作项。",
            "改用 agx-goal-fix 技能：先写测试再修 → commit-msg → check-commit → 对着需求看一遍 diff → 验证。"
            "改动超过一两个文件，或者要改接口，按 M 级重新 start。",
        )
    paths = research_paths(root, cfg, topic)
    title = args.title or topic
    first_stage = "plan" if args.size == "B" else "clarify"
    item = {
        "v": 1,
        "trace_version": 1,
        "topic": topic,
        "title": title,
        "size": args.size,
        "stage": first_stage,
        "models": {"master_plan": "", "sub_plan": "", "impl": "", "verifier": ""},
        "budget": {"max_gate_retries": args.max_gate_retries, "deadline": deadline},
        "gate_failures": 0,
        "plans": [],
        "skipped": {},
        "evidence": {},
        "history": [{"from": "", "to": first_stage, "at": now_iso(), "note": "start"}],
    }
    save_item(root, item)
    if args.size == "B":
        say("已建立缺陷工作项「%s」，只写一份短规格。" % topic)
        say("下一步：" + _next_text(root, cfg, item))
        return 0
    if not paths["brief"].exists():
        text = render("brief.md", {"TITLE": title, "TOPIC": topic, "SIZE": args.size, "DATE": today()})
        write_text_atomic(paths["brief"], text)
    ignore = paths["dir"] / ".gitignore"
    if not ignore.exists():
        write_text_atomic(ignore, "upstream/\n")
    say("已建立工作项「%s」，规模 %s。" % (topic, args.size))
    say("需求简报：%s" % rel(root, paths["brief"]))
    say("下一步：" + STAGE_NEXT["clarify"].format(brief=rel(root, paths["brief"])))
    return 0


def _models_of(item: Dict[str, Any]) -> Dict[str, str]:
    """The item's model record, with every key present even for ledgers written by older versions."""
    models = dict(item.get("models") or {})
    for key in ("master_plan", "sub_plan", "impl", "verifier"):
        models.setdefault(key, "")
    return models


def same_party(left: str, right: str) -> bool:
    return bool(left.strip()) and left.strip().lower() == right.strip().lower()


DEFAULT_MAX_GATE_RETRIES = 3


def parse_deadline(text: str) -> str:
    """Turn '+90m', '+2h', '+1d' or a local time into an ISO timestamp. Empty stays empty."""
    text = (text or "").strip()
    if not text:
        return ""
    found = re.match(r"^\+(\d+)([mhd])$", text.lower())
    if found:
        minutes = int(found.group(1)) * {"m": 1, "h": 60, "d": 1440}[found.group(2)]
        if minutes <= 0:
            raise Stop("截止时间的相对时长要大于 0。", "例如 --deadline +30m。")
        moment = _dt.datetime.now().astimezone() + _dt.timedelta(minutes=minutes)
    else:
        try:
            moment = _dt.datetime.fromisoformat(text).astimezone()
        except ValueError:
            raise Stop(
                "看不懂截止时间「%s」。" % text,
                "--deadline 要写成 +90m、+2h、+1d 这样的相对时间，或 2026-12-14T18:00 这样的本地时间。",
            )
    return moment.isoformat(timespec="seconds")


def _budget_of(item: Dict[str, Any]) -> Dict[str, Any]:
    """The item's budget, with defaults for ledgers written before budgets existed."""
    budget: Dict[str, Any] = {"max_gate_retries": DEFAULT_MAX_GATE_RETRIES, "deadline": ""}
    budget.update(item.get("budget") or {})
    return budget


def _minutes_left(deadline: str) -> Optional[int]:
    try:
        moment = _dt.datetime.fromisoformat(deadline)
    except (TypeError, ValueError):
        return None
    return int((_dt.datetime.now(moment.tzinfo) - moment).total_seconds() // 60)


def _deadline_passed(budget: Dict[str, Any]) -> bool:
    left = _minutes_left(budget.get("deadline") or "")
    return left is not None and left >= 0


def _budget_text(item: Dict[str, Any]) -> str:
    budget = _budget_of(item)
    text = "预算：过门已失败 %d 次，最多 %d 次" % (int(item.get("gate_failures") or 0), budget["max_gate_retries"])
    deadline = budget.get("deadline") or ""
    if not deadline:
        return text + "；没有设截止时间"
    left = _minutes_left(deadline)
    if left is None:
        return text + "；截止时间写得不认识：%s" % deadline
    if left >= 0:
        return text + "；已超过截止时间 %s" % deadline
    overdue = -left
    return text + "；截止 %s（还剩 %s）" % (deadline, ("%d 小时 %d 分" % divmod(overdue, 60)) if overdue >= 60 else "%d 分" % overdue)


def _verifier_problems(models: Dict[str, Any], topic: str) -> List[str]:
    verifier, impl = models["verifier"].strip(), models["impl"].strip()
    if bad_model(verifier):
        return ['还没指定验收人。问用户由谁来验收，再运行 models --topic %s --verifier "<human | 模型名 | script>"' % topic]
    if same_party(verifier, impl):
        return ["验收人不能是实施者（都是 %s）。换一个人或模型来验收；由测试命令验收就写 --verifier script" % verifier]
    return []


def cmd_models(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    item = load_item(root, args.topic)
    models = _models_of(item)
    updates = {
        "master_plan": args.master_plan,
        "sub_plan": args.sub_plan,
        "impl": args.impl,
        "verifier": args.verifier,
    }
    if not any(value is not None for value in updates.values()):
        raise Stop("没有给任何模型。", "用 --master-plan、--sub-plan、--impl 写入用户指定的模型，用 --verifier 写入验收人。")
    for key, value in updates.items():
        if value is None:
            continue
        if bad_model(value):
            raise Stop("「%s」不是一个模型名。" % value, "模型和验收人由用户指定。去问用户，不要填占位词。")
        models[key] = value.strip()
    if same_party(models["verifier"], models["impl"]):
        raise Stop(
            "验收人不能是实施者（都是 %s）。" % models["verifier"],
            "验收人可以是用户（写 human）、另一个模型，或 script（由测试命令验收）。没有写入。",
        )
    item["models"] = models
    save_item(root, item)
    say("工作项「%s」的模型（来自用户）：" % args.topic)
    say("  主规划：%s" % (models["master_plan"] or "未指定"))
    say("  子规划或单份规划：%s" % (models["sub_plan"] or "未指定"))
    say("  实施：%s" % (models["impl"] or "未指定"))
    say("  验收：%s" % (models["verifier"] or "未指定"))
    say("个别子规划用别的模型时，在那份 plan 的 Planned-with 和提交的 trailer 里写实际用的那个。")
    return 0


def cmd_budget(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    item = load_item(root, args.topic)
    budget = _budget_of(item)
    if args.max_gate_retries is not None:
        budget["max_gate_retries"] = args.max_gate_retries
    if args.deadline is not None:
        budget["deadline"] = parse_deadline(args.deadline)
    item["budget"] = budget
    save_item(root, item)
    say("工作项「%s」：%s" % (args.topic, _budget_text(item)))
    say("超过截止时间或过门失败达到上限，工作项会进入受阻状态。处理后 resume --done --topic %s 再继续。" % args.topic)
    return 0


def cmd_new_plan(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    if bad_model(args.plan_model):
        raise Stop(
            "没有给规划模型，或给的是占位词。",
            "规划模型由用户指定。先问用户「这份 %s plan 用哪个模型写」，再带 --plan-model 重跑。" % args.kind,
        )
    name = args.name
    if not SLUG_RE.match(name):
        raise Stop("plan 名称只能用小写字母、数字、点、横线、下划线。", "例如 --name steer-backend。")
    date = args.date or today()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        raise Stop("--date 要写成 YYYY-MM-DD。")
    filename = name + PLAN_SUFFIX if re.match(r"^\d{4}-\d{2}-\d{2}-", name) else "%s-%s%s" % (date, name, PLAN_SUFFIX)
    plan_id = plan_id_of(Path(filename))
    if find_plan(root, cfg, plan_id) is not None:
        raise Stop("已经有同名 plan：%s" % plan_id, "换一个名称，或直接编辑已有的那份。")
    parent = ""
    if args.kind == "sub":
        if not args.parent:
            raise Stop("子规划要指明主规划。", "加 --parent <主规划路径或 Plan-Id>。")
        parent_path = find_plan(root, cfg, args.parent)
        if parent_path is None:
            raise Stop("找不到主规划：%s" % args.parent, "先用 new-plan --kind master 建主规划。")
        parent = plan_id_of(parent_path)
    item = load_item(root, args.topic) if args.topic else None
    if item and (item["size"] == "B") != (args.kind == "bugfix"):
        raise Stop("B 级只使用 bugfix 短规格，M/L 使用 single 或 master/sub。")
    impl = args.impl_model or ("本文件是主规划，不直接实施" if args.kind == "master" else "待用户指定")
    template = {"master": "master.plan.md", "bugfix": "bugfix.plan.md"}.get(args.kind, "sub.plan.md")
    text = render(
        template,
        {
            "TITLE": args.title or name,
            "PLAN_ID": plan_id,
            "PLAN_MODEL": args.plan_model.strip(),
            "IMPL_MODEL": impl.strip(),
            "PARENT": parent,
            "KIND": args.kind,
            "DATE": date,
        },
    )
    if args.kind == "single":
        text = "\n".join(line for line in text.splitlines() if not line.startswith("Parent-Plan:")) + "\n"
        text = text.replace("## 4. 契约引用", "## 4. 接口与数据约定")
    target = pending_root(root, cfg) / filename
    write_text_atomic(target, text)
    if item:
        if plan_id not in item["plans"]:
            item["plans"].append(plan_id)
        save_item(root, item)
    say("已生成 %s" % rel(root, target))
    say("Planned-with: %s" % args.plan_model.strip())
    say("这个值要么是用户指定的，要么是用户让你定之后如实填的当前会话模型。")
    say("下一步：把所有「<待填」写掉，然后 check-plan %s。" % rel(root, target))
    say("开始实施前再 activate-plan，把它移出 %s/。" % cfg["pending_subdir"])
    return 0


def cmd_link_plan(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    item = load_item(root, args.topic)
    path = find_plan(root, cfg, args.plan)
    plan_id = plan_id_of(path) if path else plan_id_of(Path(args.plan))
    if args.remove:
        if plan_id not in item["plans"]:
            raise Stop("工作项「%s」没有登记 %s。" % (args.topic, plan_id))
        item["plans"].remove(plan_id)
        save_item(root, item)
        say("已从工作项「%s」取消登记 %s。plan 文件没有动。" % (args.topic, plan_id))
        return 0
    if path is None:
        raise Stop("找不到 plan：%s" % args.plan, "检查路径或 Plan-Id。")
    if plan_id in item["plans"]:
        say("%s 已经登记在工作项「%s」下。" % (plan_id, args.topic))
        return 0
    item["plans"].append(plan_id)
    save_item(root, item)
    say("已把 %s 登记到工作项「%s」。" % (plan_id, args.topic))
    return 0


def cmd_check_plan(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    failed = False
    for ref in args.plans:
        path = find_plan(root, cfg, ref)
        if path is None:
            say("%s：找不到这个 plan。" % ref)
            failed = True
            continue
        errors, warnings, kind = lint_plan(path, root, cfg)
        where = "pending" if in_pending(root, cfg, path) else "已激活"
        say("%s（%s，%s）" % (rel(root, path), kind or "类型未知", where))
        for line in errors:
            say("  必须改：%s" % line)
        for line in warnings:
            say("  建议改：%s" % line)
        if errors:
            failed = True
            agx_events.append_auto(
                root, cfg, "check-plan", "plan_lint_error", errors, plan=plan_id_of(path),
            )
            say("  结论：没有通过。")
        else:
            say("  结论：通过。%s" % ("有 %d 条建议。" % len(warnings) if warnings else ""))
    return 2 if failed else 0


def cmd_activate_plan(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    path = find_plan(root, cfg, args.plan)
    if path is None:
        raise Stop("找不到 plan：%s" % args.plan, "检查路径或 Plan-Id。")
    if not in_pending(root, cfg, path):
        say("%s 已经在 plans 根目录，不用再移。" % rel(root, path))
        return 0
    errors, _, _ = lint_plan(path, root, cfg)
    if errors:
        raise Stop(
            "%s 还没通过校验，不能开始实施。" % path.name,
            "先运行 check-plan %s 并改掉「必须改」的条目。" % rel(root, path),
        )
    target = plans_root(root, cfg) / path.name
    if target.exists():
        raise Stop("%s 已经存在，没有覆盖。" % rel(root, target), "先处理重名文件。")
    tracked, _ = git(root, "ls-files", "--error-unmatch", rel(root, path))
    if tracked == 0:
        code, _ = git(root, "mv", rel(root, path), rel(root, target))
        if code != 0:
            raise Stop("git mv 失败。", "检查工作区状态后重试。")
    else:
        shutil.move(str(path), str(target))
    say("已把 plan 移到 %s" % rel(root, target))
    say("提交时 trailer 写：Plan-Id: %s / Plan-File: %s" % (plan_id_of(target), rel(root, target)))
    return 0


def cmd_commit_msg(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    if not args.lite:
        if not args.why:
            raise Stop("缺 --why。", "用一到三句话写这次改了什么、为什么改。只要标题就加 --lite。")
        if not args.fr:
            raise Stop("缺 --fr。", "至少写一条功能性需求。只要标题就加 --lite。")
    if bad_model(args.impl_model):
        args.impl_model = "（等用户提供）"
        preview = build_message(args, root, cfg)
        others = [line for line in check_message(preview, cfg, lite=args.lite)[0] if "Impl-Model" not in line]
        say("预览（缺实施模型，没有写文件）：")
        say("")
        say(preview.rstrip("\n"))
        say("")
        for line in others:
            say("  必须改：%s" % line)
        raise Stop(
            "没有给实施模型，或给的是占位词。",
            "问用户这次实施用的是哪个模型（手写的就写 human），再带 --impl-model 重跑。",
        )
    message = build_message(args, root, cfg)
    errors, warnings = check_message(message, cfg, lite=args.lite)
    if any(error.startswith("疑似密钥") for error in errors):
        for line in errors:
            say("  必须改：%s" % line)
        raise Stop("提交说明里有疑似密钥，没有写文件。", "把密钥从说明里去掉；如果它也在代码里，先轮换再提交。", code=3)
    if errors:
        for line in errors:
            say("  必须改：%s" % line)
        raise Stop("提交说明没有通过校验，没有写文件。", "按上面的条目改参数后重跑。")
    out = Path(args.out).expanduser() if args.out else local_dir(root) / "COMMIT_MSG"
    if not out.is_absolute():
        out = root / out
    write_text_atomic(out, message)
    say(message.rstrip("\n"))
    say("")
    for line in warnings:
        say("建议改：%s" % line)
    say("已写入 %s。尚未提交。" % rel(root, out))
    say("用户确认后执行：")
    say("  git add <这个功能点的文件>")
    say("  git commit --cleanup=whitespace -F %s" % rel(root, out))
    return 0


def cmd_check_commit(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    if getattr(args, "hook", False):
        if not args.file or args.lite or args.plan or args.range or args.rev:
            raise Stop(
                "check-commit --hook 必须带 --file，且不能与 --lite/--plan/--range/--rev 同用。",
                "钩子模式只检查一份提交说明草稿文件。",
                code=1,
            )
        if _hooks_disabled():
            return 0
        if not (state_dir(root) / "config.json").exists():
            return 0
        path = Path(args.file).expanduser()
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            raise Stop("找不到文件：%s" % args.file)
        cleaned = clean_commit_hook_message(path.read_text(encoding="utf-8", errors="replace"))
        cleaned_lines = cleaned.splitlines()
        title = cleaned_lines[0] if cleaned_lines else ""
        if GIT_AUTO_COMMIT_RE.match(title):
            return 0
        cfg = load_config(root)
        match = TITLE_RE.match(title)
        commit_type = match.group(1) if match else ""
        auto_lite = commit_type in NO_AC_TYPES
        errors, warnings = check_message(cleaned, cfg, lite=auto_lite)
        if not errors:
            return 0
        for line in errors:
            say("必须改：%s" % line)
        for line in warnings:
            say("建议改：%s" % line)
        agx_events.append_auto(root, cfg, "check-commit", "commit_format_error", errors)
        return 3 if any(line.startswith("疑似密钥") for line in errors) else 2
    cfg = load_config(root)
    targets: List[Tuple[str, str]] = []
    if args.file:
        path = Path(args.file).expanduser()
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            raise Stop("找不到文件：%s" % args.file)
        targets.append((rel(root, path), path.read_text(encoding="utf-8")))
    elif args.plan:
        require_git(root)
        plan = find_plan(root, cfg, args.plan)
        plan_id = plan_id_of(plan) if plan else plan_id_of(Path(args.plan))
        shas = plan_commits(root, plan_id)
        if not shas:
            raise Stop("没有任何提交带 Plan-Id: %s。" % plan_id, "确认提交时用了 commit-msg --plan，或这份 plan 还没开始提交。")
        targets = [(sha[:10], commit_message_of(root, sha)) for sha in shas]
    else:
        require_git(root)
        if args.range:
            code, out = git(root, "log", "--no-merges", "--format=%H", args.range)
            if code != 0:
                raise Stop("读不了范围 %s。" % args.range, "写成 main..HEAD 这样的形式。")
            shas = [line for line in out.splitlines() if line.strip()]
        else:
            shas = [args.rev or "HEAD"]
        targets = [(sha[:10], commit_message_of(root, sha)) for sha in shas]
    failed = 0
    for label, message in targets:
        errors, warnings = check_message(message, cfg, lite=args.lite)
        title = message.splitlines()[0] if message.strip() else ""
        say("%s  %s" % (label, title[:80]))
        for line in errors:
            say("  必须改：%s" % line)
        for line in warnings:
            say("  建议改：%s" % line)
        if errors:
            failed += 1
            agx_events.append_auto(root, cfg, "check-commit", "commit_format_error", errors, plan=args.plan or "")
    say("共检查 %d 条提交说明，%d 条没有通过。" % (len(targets), failed))
    return 2 if failed else 0


def cmd_trace(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    require_git(root)
    cfg = load_config(root)
    plan = find_plan(root, cfg, args.plan)
    plan_id = plan_id_of(plan) if plan else plan_id_of(Path(args.plan))
    shas = plan_commits(root, plan_id, all_refs=args.all)
    say("Plan-Id：%s" % plan_id)
    if plan:
        say("Plan 文件：%s" % rel(root, plan))
    if not shas:
        say("还没有任何提交带这个 Plan-Id。")
        return 0
    failed = 0
    files = set()
    for sha in reversed(shas):
        message = commit_message_of(root, sha)
        say("")
        say("%s  %s" % (sha[:10], message.splitlines()[0]))
        for line in message.splitlines():
            if REQ_RE.match(line):
                say("  %s" % line)
        _, names = git(root, "show", "--name-status", "--format=", sha)
        for line in names.splitlines():
            if line.strip():
                say("  文件 %s" % line.strip())
                files.add(line.split("\t")[-1])
        errors, _ = check_message(message, cfg, lite=False)
        if errors:
            failed += 1
            say("  格式问题：%s" % "；".join(errors))
    say("")
    say("共 %d 个提交，涉及 %d 个文件，%d 个提交说明有格式问题。" % (len(shas), len(files), failed))
    return 2 if failed else 0


def dirty_lines(root: Path) -> List[str]:
    code, out = git(root, "status", "--porcelain")
    if code != 0:
        return []
    return [line for line in out.splitlines() if line.strip() and not line[3:].strip('"').startswith(STATE_DIRNAME + "/")]


def ledger_dirty(root: Path, extra: Sequence[str] = ()) -> List[str]:
    """Uncommitted files under the state directory (config and item ledgers), plus optional folders such as the research dir."""
    code, out = git(root, "status", "--porcelain", "--untracked-files=all", "--", STATE_DIRNAME, *extra)
    if code != 0:
        return []
    return [line for line in out.splitlines() if line.strip()]


def diff_fingerprint(root: Path) -> str:
    """Hash of tracked-file changes, so edits to an already-modified file are noticed."""
    code, out = git(root, "diff", "HEAD", "--", ".", ":(exclude)%s" % STATE_DIRNAME)
    if code != 0:
        return ""
    return hashlib.sha256(out.encode("utf-8", errors="replace")).hexdigest()


def self_command(*args: str) -> str:
    return " ".join(["python3", '"%s"' % Path(__file__).resolve()] + list(args))


def _freeze_record(root: Path, fields: Dict[str, Any]) -> Dict[str, Any]:
    """A snapshot of the working tree with the task-specific fields filled in."""
    _, branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    _, head = git(root, "rev-parse", "HEAD")
    dirty = dirty_lines(root)
    record: Dict[str, Any] = {
        "v": 1,
        "at": now_iso(),
        "topic": "",
        "plan": "",
        "task": "",
        "state": "unknown",
        "last_command": "",
        "reason": "",
        "next": "",
    }
    record.update(fields)
    record.update(
        {
            "branch": branch.strip(),
            "head": head.strip(),
            "dirty": dirty[:300],
            "dirty_total": len(dirty),
            "diff_sha256": diff_fingerprint(root),
        }
    )
    return record


def _write_freeze(root: Path, record: Dict[str, Any]) -> Path:
    path = local_dir(root) / "freeze.json"
    write_json(path, record)
    return path


def _block(root: Path, item: Dict[str, Any], origin: str, reason: str, next_step: str) -> None:
    """Mark a work item as blocked and leave a freeze record so that status and resume lead with it.

    Only resume --done lifts the block. The ledger keeps the record; the freeze file is a
    per-checkout copy and is not written when one already exists.
    """
    stage = item["stage"]
    stamp = now_iso()
    item["blocked"] = {"origin": origin, "reason": reason, "stage": stage, "at": stamp}
    item["history"].append({"from": stage, "to": "blocked", "at": stamp, "note": reason})
    save_item(root, item)
    if not (local_dir(root) / "freeze.json").is_file():
        _write_freeze(
            root,
            _freeze_record(
                root,
                {"topic": item["topic"], "task": "「%s」受阻" % STAGE_LABEL[stage], "reason": reason, "next": next_step},
            ),
        )


def cmd_freeze(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    path = local_dir(root) / "freeze.json"
    if path.is_file() and not args.force:
        raise Stop(
            "已经有一条冻结记录，没有覆盖。",
            "先 resume 看它；确认要换成新的再加 --force（旧记录会进 journal）。",
        )
    if path.is_file():
        _append_journal(root, "被新的冻结记录替换", read_json(path))
    record = _freeze_record(
        root,
        {
            "topic": args.topic or "",
            "plan": args.plan or "",
            "task": args.task,
            "state": args.state,
            "last_command": args.cmd or "",
            "reason": args.reason,
            "next": args.next,
        },
    )
    write_json(path, record)
    say("已冻结。记录在 %s" % rel(root, path))
    say("  分支 %s，提交 %s，未提交改动 %d 处" % (record["branch"] or "未知", record["head"][:10] or "未知", record["dirty_total"]))
    say("  当前任务：%s（测试状态：%s）" % (args.task, args.state))
    say("  原因：%s" % args.reason)
    say("  续跑时先做：%s" % args.next)
    say("冻结期间不要 stash、reset、checkout、clean，不改代码，也不要开新的功能点。只读的检查可以做。")
    say("续跑：%s" % self_command("resume", "--repo", '"%s"' % root))
    return 0


def _append_journal(root: Path, title: str, record: Dict[str, Any]) -> None:
    path = local_dir(root) / "journal.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    block = "\n## %s  %s\n\n```json\n%s\n```\n" % (now_iso(), title, json.dumps(record, ensure_ascii=False, indent=2))
    with open(str(path), "a", encoding="utf-8") as stream:
        stream.write(block)


def _say_blocked(item: Dict[str, Any]) -> None:
    blocked = item.get("blocked") or {}
    say(
        "  工作项「%s」受阻（%s，%s）：%s"
        % (item["topic"], STAGE_LABEL.get(item.get("stage"), ""), blocked.get("at", ""), blocked.get("reason", ""))
    )
    say("     处理之后运行：resume --done --topic %s" % item["topic"])


def _resume_done(root: Path, topic: Optional[str], record: Optional[Dict[str, Any]], path: Path) -> int:
    """Archive the freeze record and lift the block from the work items it names."""
    targets = [topic] if topic else ([record["topic"]] if record and record.get("topic") else [])
    if not targets:
        blocked = [item["topic"] for item in all_items(root) if item.get("blocked")]
        if blocked:
            raise Stop(
                "有 %d 个受阻的工作项：%s。" % (len(blocked), "、".join(blocked)),
                "用 --topic 指明要解除哪一个，再运行 resume --done。",
            )
        if record is None:
            raise Stop("没有冻结记录可以结束。")
    if record is not None and (not topic or not record.get("topic") or record["topic"] == topic):
        _append_journal(root, "续跑完成", record)
        path.unlink()
        say("冻结记录已归档到 %s。" % rel(root, local_dir(root) / "journal.md"))
    for name in targets:
        if not item_path(root, name).is_file():
            continue
        item = load_item(root, name)
        if not item.pop("blocked", None):
            continue
        item["gate_failures"] = 0
        item["history"].append({"from": "blocked", "to": item["stage"], "at": now_iso(), "note": "resume"})
        save_item(root, item)
        say("工作项「%s」已解除受阻，回到「%s」。" % (name, STAGE_LABEL[item["stage"]]))
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    path = local_dir(root) / "freeze.json"
    _, branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    _, head = git(root, "rev-parse", "HEAD")
    dirty = dirty_lines(root)
    if not path.is_file():
        if args.done:
            return _resume_done(root, args.topic, None, path)
        say("没有冻结记录。按下面的顺序自己找回现场，不要凭记忆续写：")
        say("  1. 当前分支 %s，提交 %s，未提交改动 %d 处" % (branch.strip() or "未知", head.strip()[:10] or "未知", len(dirty)))
        _, log = git(root, "log", "--oneline", "-5")
        for line in log.splitlines():
            say("     %s" % line)
        say("  2. 跑一遍测试，分清哪些通过、哪些失败")
        say("  3. 对照 plan 的任务清单和 trace --plan 的结果，找出下一个没做完的功能点")
        for item in all_items(root):
            if item.get("blocked"):
                _say_blocked(item)
            elif item.get("stage") not in ("done", "abandoned"):
                say("  工作项「%s」停在：%s" % (item["topic"], STAGE_LABEL[item["stage"]]))
        return 0
    record = read_json(path)
    if args.done:
        return _resume_done(root, args.topic, record, path)
    say("冻结于 %s" % record.get("at", "未知"))
    if record.get("topic"):
        say("  工作项：%s" % record["topic"])
        blocked_item = next((item for item in all_items(root) if item["topic"] == record["topic"]), None)
        if blocked_item and blocked_item.get("blocked"):
            _say_blocked(blocked_item)
    if record.get("plan"):
        say("  Plan：%s" % record["plan"])
    say("  当时的任务：%s（测试状态：%s）" % (record.get("task", ""), record.get("state", "unknown")))
    if record.get("last_command"):
        say("  最后一条命令：%s" % record["last_command"])
    say("  原因：%s" % record.get("reason", ""))
    say("  约定先做：%s" % record.get("next", ""))
    say("")
    drift = []
    if record.get("branch") and record["branch"] != branch.strip():
        drift.append("分支变了：冻结时 %s，现在 %s" % (record["branch"], branch.strip()))
    if record.get("head") and record["head"] != head.strip():
        drift.append("提交变了：冻结时 %s，现在 %s" % (record["head"][:10], head.strip()[:10]))
    before, after = set(record.get("dirty") or []), set(dirty)
    for line in sorted(after - before)[:20]:
        drift.append("冻结后新出现的改动：%s" % line)
    for line in sorted(before - after)[:20]:
        drift.append("冻结时有、现在没有的改动：%s" % line)
    frozen_hash = record.get("diff_sha256") or ""
    if frozen_hash and frozen_hash != diff_fingerprint(root) and before == after:
        drift.append("改动的文件清单没变，但文件内容和冻结时不一样")
    if drift:
        say("现场和冻结时不一样：")
        for line in drift:
            say("  %s" % line)
        say("先弄清这些差异是谁造成的，再继续。")
    else:
        say("现场和冻结时一致。")
    say("")
    say("续跑顺序：")
    say("  1. 重跑最后那条测试命令（加超时，或放到后台并把输出写进日志），以现在的结果为准")
    say("  2. 弄清哪些通过、哪些失败之后，运行 resume --done 归档这条记录")
    say("  3. 失败的是当前功能点自己的测试：接着把这个功能点做完")
    say("  4. 失败的是别的测试：只改让它消失的地方，不加新功能")
    say("  5. 全部通过：接着做 plan 里下一个没做完的功能点")
    say("重跑时又卡住：不要再试第三次，按查问题的步骤找原因，或等用户。")
    return 0


def _brief_problems(path: Path, destinations: Optional[Dict[str, str]] = None) -> List[str]:
    if not path.is_file():
        return ["还没有需求简报 %s" % path.name]
    text = path.read_text(encoding="utf-8")
    problems = []
    if PLACEHOLDER in text:
        problems.append("需求简报里还有「<待填」")
    for word in ("问题", "成功标准", "非目标"):
        if not re.search(r"^#{1,3} .*%s" % word, text, re.MULTILINE):
            problems.append("需求简报缺「%s」一节" % word)
    if destinations is not None:
        issues, resolved = agx_spec.questions(text)
        problems.extend(issues)
        destinations.update(resolved)
    return problems


def _research_problems(paths: Dict[str, Path]) -> List[str]:
    problems = []
    if not paths["meta"].is_file():
        return ["还没有调研台账 meta.md"]
    marks = re.findall(r"^- \[(.)\] S(\d)\b", paths["meta"].read_text(encoding="utf-8"), re.MULTILINE)
    seen = {int(number) for _, number in marks}
    missing = [number for number in range(9) if number not in seen]
    if missing:
        problems.append("调研台账缺 %s" % "、".join("S%d" % number for number in missing))
    for mark, number in marks:
        if mark == " ":
            problems.append("S%s 还没做" % number)
        elif mark == "!":
            problems.append("S%s 受阻，先解决或报告用户" % number)
        elif mark not in ("x", "-"):
            problems.append("S%s 的状态标记不认识：[%s]" % (number, mark))
    if not paths["proposal"].is_file():
        problems.append("还没有方案书 proposal.md")
    elif not re.search(
        r"^[\s\-*]*Verdict:\s*`?(ADOPT|SELECTIVE_ADOPT|DO_NOT_ADOPT)`?\s*$",
        paths["proposal"].read_text(encoding="utf-8"),
        re.MULTILINE,
    ):
        problems.append("方案书里要有单独一行 Verdict:，值只能是 ADOPT、SELECTIVE_ADOPT、DO_NOT_ADOPT 之一")
    return problems


def _inspect_plans(
    root: Path, cfg: Dict[str, Any], item: Dict[str, Any], *, gate: bool, check_files: bool,
) -> Dict[str, Any]:
    """One check for interactive review, preflight and both actual gates."""
    problems = []
    kinds = []
    scenarios: List[Dict[str, str]] = []
    legacy = []
    strict = item.get("trace_version") == 1
    for plan_id in item.get("plans") or []:
        path = find_plan(root, cfg, plan_id)
        if path is None:
            problems.append("登记的 plan 找不到：%s" % plan_id)
            continue
        start = len(scenarios)
        errors, _, kind = lint_plan(path, root, cfg, scenarios=scenarios, require_trace=strict)
        kinds.append(kind)
        if errors:
            problems.extend("%s 未通过 check-plan：%s" % (path.name, error) for error in errors)
        elif kind != "master" and len(scenarios) == start:
            legacy.append(plan_id)
        if gate and in_pending(root, cfg, path):
            problems.append("%s 还在 pending/，先 activate-plan" % path.name)
    size = item.get("size")
    if size == "B" and kinds != ["bugfix"]:
        problems.append("B 级需要且只允许一份 bugfix 短规格")
    if size != "B" and "bugfix" in kinds:
        problems.append("bugfix 只能登记到 B 级工作项")
    if size == "M" and (not kinds or (strict and set(kinds) != {"single"})):
        problems.append("M 级至少要有一份 plan（new-plan --kind single --topic %s）" % item["topic"])
    if size == "L":
        if "master" not in kinds:
            problems.append("L 级要有一份主规划（new-plan --kind master --topic %s）" % item["topic"])
        if "sub" not in kinds:
            problems.append("L 级至少要有一份已起草的子规划（new-plan --kind sub --parent … --topic %s）" % item["topic"])
    if gate and not item["models"].get("impl"):
        problems.append("还没记录用户指定的实施模型（models --topic %s --impl \"…\"）" % item["topic"])
    if size != "B" and (strict or any(row["source"].startswith("Q-") for row in scenarios)):
        destinations: Dict[str, str] = {}
        brief = research_paths(root, cfg, item["topic"])["brief"]
        problems.extend(_brief_problems(brief, destinations))
        problems.extend(agx_spec.trace_questions(destinations, scenarios))
    if check_files:
        verifier = _models_of(item)["verifier"] if gate else None
        problems.extend(agx_spec.check_files(root, scenarios, verifier))
    return {"v": 1, "topic": item["topic"], "scenarios": scenarios, "legacy": legacy, "problems": problems}


def cmd_coverage(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    report = _inspect_plans(root, cfg, load_item(root, args.topic), gate=False, check_files=args.check)
    if args.json:
        say(json.dumps(report, ensure_ascii=False))
    else:
        for plan_id in report["legacy"]:
            say("%s：旧规格，无逐场景证据，需人工对照。" % plan_id)
        for row in report["scenarios"]:
            say("{plan} {source} → {ac}/{scenario} → {task} → {location} [{result}] {assertion}".format(**row))
        for problem in report["problems"]:
            say("  - " + problem)
        say("共 %d 个场景；planned 为计划，mapped 仅代表找到测试标识，不等于执行通过。" % len(report["scenarios"]))
    if report["problems"]:
        agx_events.append_auto(root, cfg, "coverage", "coverage_mismatch", report["problems"], topic=args.topic)
    return 2 if report["problems"] else 0


def _kill_tree(process: "subprocess.Popen[str]") -> None:
    """End the command and everything it started. POSIX gets one signal for the whole process group;
    taskkill walks the parent-child tree on Windows."""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=False)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        process.kill()
        process.wait(timeout=10)


def _run_gate_command(root: Path, command: str, timeout: int) -> Dict[str, Any]:
    started = _dt.datetime.now()
    process = subprocess.Popen(
        command,
        shell=True,
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=os.name != "nt",
    )
    lines: List[str] = []
    stream = process.stdout
    reader = threading.Thread(target=lambda: lines.extend(stream), daemon=True)
    reader.start()
    timed_out = False
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(process)
    reader.join(timeout=5)
    output = "".join(lines)
    code = 124 if timed_out else process.returncode
    if timed_out:
        output += "\n[超过 %d 秒，已终止]" % timeout
    seconds = (_dt.datetime.now() - started).total_seconds()
    tail = []
    for line in [line for line in output.splitlines() if line.strip()][-20:]:
        try:
            check_public(line)
            tail.append(line[:1000])
        except Stop:
            tail.append("[已隐藏疑似敏感输出]")
    return {"command": command, "exit_code": code, "seconds": round(seconds, 1), "tail": tail, "at": now_iso()}


def _verify_build(root: Path, cfg: Dict[str, Any], item: Dict[str, Any], args: argparse.Namespace,
                  changed: set, coverage: Dict[str, Any]) -> None:
    problems = coverage["problems"]
    command = args.run or cfg.get("test_command") or ""
    if not command.strip():
        problems.append("没有给测试命令。加 --run \"<整套测试的命令>\"，脚本会实际执行并记录结果")
    check_public(command, cfg.get("banned_words", []))
    if args.timeout <= 0:
        problems.append("--timeout 必须大于 0")
    if cfg.get("require_junit") and not args.junit:
        problems.append("项目要求逐用例证据，请用 --junit 指定本轮测试生成的报告")
    if args.junit and coverage["legacy"]:
        problems.append("旧规划没有逐场景映射，请先补 Trace: 1 和覆盖矩阵")
    checks = agx_portable.scoped_checks(agx_portable.project_profile(root), sorted(changed))
    names = {row["name"] for row in checks}
    for name in sorted(names - set(args.check)):
        problems.append("先核实项目检查命令，再显式添加 --check %s" % name)
    if set(args.check) - names:
        problems.append("--check 指定了未定义或不匹配本次文件的项目检查")
    if problems:
        return

    evidence = item["evidence"]
    evidence["checks"] = {}
    for row in checks:
        name = row["name"]
        check_public(row["command"], cfg.get("banned_words", []))
        say("项目检查 %s：%s" % (name, row["command"]))
        result = _run_gate_command(root, row["command"], args.timeout)
        evidence["checks"][name] = result
        if result["exit_code"] != 0:
            for line in result["tail"]:
                say("  | " + line)
            problems.append("项目检查 %s 退出码是 %d，未运行整套测试" % (name, result["exit_code"]))
            return

    before = agx_spec.report_stamp(root, args.junit) if args.junit else None
    say("正在执行：%s" % command)
    result = _run_gate_command(root, command, args.timeout)
    evidence["tests"] = result
    for line in result["tail"]:
        say("  | " + line)
    if result["exit_code"] != 0:
        problems.append("测试命令退出码是 %d，不能进入上线阶段" % result["exit_code"])
        return
    rows = coverage["scenarios"]
    if args.junit:
        problems.extend(agx_spec.check_junit(root, args.junit, before, rows))
    if problems:
        return
    evidence["coverage"] = [{k: v for k, v in row.items() if k != "assertion"} for row in rows]
    if rows:
        say("声明 %d 个场景，JUnit 确认通过 %d 个；其余为静态映射或人工证据。" %
            (len(rows), sum(row["result"] == "passed" for row in rows)))
    models = _models_of(item)
    evidence["acceptance"] = {
        "verifier": models["verifier"], "impl": models["impl"], "command": command,
        "exit_code": result["exit_code"], "tail": result["tail"], "at": now_iso(),
        "junit": args.junit, "commit": git(root, "rev-parse", "HEAD")[1],
    }


def _missing_evidence(item: Dict[str, Any], stage: str) -> List[str]:
    """A gate is left behind only once the gate before it recorded its evidence."""
    evidence = item.get("evidence") or {}
    if stage == "ship" and not evidence.get("acceptance"):
        return ["台账里没有验收记录，这个工作项没有通过实施阶段的验收门。2.0.0 之前的旧台账确实没有这条记录时，加 --allow-missing-evidence \"原因\""]
    if stage == "learn" and not evidence.get("ship"):
        return ["台账里没有上线记录，这个工作项没有通过上线门。2.0.0 之前的旧台账确实没有这条记录时，加 --allow-missing-evidence \"原因\""]
    return []


STALE_OUTCOMES = ("merged", "pr", "released", "deployed")


def _stale_acceptance(root: Path, cfg: Dict[str, Any], item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Code commits of this work item made after acceptance. None when it cannot be told."""
    accepted = str(((item.get("evidence") or {}).get("acceptance") or {}).get("commit") or "").strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", accepted) or git(root, "cat-file", "-e", accepted + "^{commit}")[0] != 0:
        return None
    plans = set()
    for plan_id in item.get("plans") or []:
        path = find_plan(root, cfg, plan_id)
        if path is not None and (header_value(strip_front_matter(path.read_text(encoding="utf-8")), "Plan-Kind") or "").lower() == "master":
            continue
        plans.add(plan_id)
    owned = ("%s/%s/" % (cfg["research_dir"].strip("/"), item["topic"]),)
    branch = item.get("branch") or ""
    heads = ["HEAD"]
    if branch and git(root, "rev-parse", "--verify", "--quiet", "refs/heads/" + branch)[0] == 0:
        heads.append("refs/heads/" + branch)
    trunk = _trunk_refs(root, branch)
    commits, files = [], []
    for head in heads:
        code, out = git(root, "log", "--no-merges", "--reverse", "--format=%H", "%s..%s" % (accepted, head))
        if code != 0:
            continue
        own = set()
        if trunk:
            own_code, own_out = git(root, "log", "--first-parent", "--no-merges", "--format=%H",
                                    "%s..%s" % (accepted, head), "--not", *trunk)
            if own_code == 0 and (head != "HEAD" or git(root, "rev-parse", "--abbrev-ref", "HEAD")[1].strip() == branch):
                own = set(own_out.split())
        for sha in out.split():
            if sha in commits:
                continue
            linked = set(re.findall(r"^Plan-Id: (\S+)\s*$", commit_message_of(root, sha), re.MULTILINE))
            if not (linked & plans) and (sha not in own or linked):
                continue
            names = [n for n in _commit_paths(root, [sha]) if not in_scope(n, [], owned)]
            names = [n for n in names if git(root, "diff", "--quiet", accepted, head, "--", n)[0] != 0]
            if names:
                commits.append(sha)
                files.extend(n for n in names if n not in files)
    return {"accepted": accepted, "commits": commits, "files": files}


def _short_shas(shas: Sequence[str]) -> str:
    return "、".join(sha[:10] for sha in shas[:5]) + ("等" if len(shas) > 5 else "")


def _stale_problems(root: Path, cfg: Dict[str, Any], item: Dict[str, Any], args: argparse.Namespace) -> List[str]:
    """Refuse to ship code that changed after acceptance, unless it is verified again or the user waived it."""
    evidence = item["evidence"]
    if not evidence.get("acceptance"):
        return []
    stale = _stale_acceptance(root, cfg, item)
    if stale is None:
        say("提醒：验收记录里的提交号在这个仓库里找不到，没有核对验收之后的改动。")
        return []
    shas = stale["commits"]
    if not shas:
        return []
    command, reason = (args.run or "").strip(), (args.allow_stale or "").strip()
    if command:
        check_public(command, cfg.get("banned_words", []))
        if args.timeout <= 0:
            return ["--timeout 必须大于 0"]
        if any(git(root, "merge-base", "--is-ancestor", sha, "HEAD")[0] != 0 for sha in shas):
            return ["当前检出的代码不包含验收之后的提交 %s。切到分支 %s 再复验" % (_short_shas(shas), item.get("branch") or "")]
        say("正在执行：%s" % command)
        result = _run_gate_command(root, command, args.timeout)
        for line in result["tail"]:
            say("  | " + line)
        if result["exit_code"] != 0:
            return ["复验命令退出码是 %d，不能离开上线阶段" % result["exit_code"]]
        evidence["reacceptance"] = dict(result, commit=git(root, "rev-parse", "HEAD")[1].strip(), covered=shas)
        return []
    if reason:
        check_public(reason, cfg.get("banned_words", []))
        evidence["allow_stale"] = {"reason": reason, "commits": shas}
        return []
    return ["验收之后又有 %d 个提交改了代码：%s（涉及 %s）。验收结论不覆盖这些改动。加 --run \"<整套测试的命令>\" 复验，"
            "或经用户同意后加 --allow-stale \"原因\"" % (len(shas), _short_shas(shas), "、".join(stale["files"][:8]))]


def cmd_advance(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    item = load_item(root, args.topic)
    stage = item["stage"]
    if stage in ("done", "abandoned"):
        raise Stop("工作项「%s」%s，不能再推进。" % (args.topic, STAGE_LABEL[stage]))
    if stage != "build" and (args.check or args.junit):
        raise Stop("--check 和 --junit 只在实施阶段的验收门使用。")
    if stage != "ship" and args.allow_stale:
        raise Stop("--allow-stale 只在上线阶段使用。")
    if args.abandon:
        item["stage"] = "abandoned"
        item["history"].append({"from": stage, "to": "abandoned", "at": now_iso(), "note": args.abandon})
        save_item(root, item)
        say("工作项「%s」已标记为放弃：%s" % (args.topic, args.abandon))
        return 0
    broken = ledger_problems(item)
    if broken:
        raise Stop(
            "工作项「%s」的台账和履历对不上：%s" % (args.topic, "；".join(broken)),
            "stage 只能由 advance 改写。把 .rdflow/items/%s.json 的 stage 改回履历停下的那一步，或删掉这个文件后重新 start。" % args.topic,
        )
    started = _dt.datetime.now()

    def finish(code: int, ok: bool, found: List[str]) -> int:
        _log_run(root, item, started, ok, code, found)
        return code

    if args.blocked:
        _block(root, item, "manual", args.blocked, "处理之后运行 resume --done --topic %s，再 advance" % args.topic)
        say("工作项「%s」已标记为受阻：%s" % (args.topic, args.blocked))
        say("受阻期间不能过门。原因处理之后运行 resume --done --topic %s。" % args.topic)
        return finish(0, False, [args.blocked])
    blocked = item.get("blocked") or {}
    if blocked:
        raise Stop(
            "工作项「%s」处于受阻状态：%s" % (args.topic, blocked.get("reason", "")),
            "处理之后运行 resume --done --topic %s，再 advance。" % args.topic,
        )
    budget = _budget_of(item)
    if _deadline_passed(budget):
        reason = "已超过截止时间 %s" % budget["deadline"]
        _block(
            root,
            item,
            "deadline",
            reason,
            "需要继续时用 budget --topic %s --deadline <+时长> 延长，再 resume --done --topic %s" % (args.topic, args.topic),
        )
        say("工作项「%s」%s，已进入受阻状态，等人处理。" % (args.topic, reason))
        return finish(2, False, [reason])
    paths = research_paths(root, cfg, args.topic)
    problems: List[str] = []
    note = args.note or ""
    models = _models_of(item)

    if stage == "clarify":
        problems = _brief_problems(paths["brief"], {} if item.get("trace_version") == 1 else None)
    elif stage == "research":
        if args.skip:
            item["skipped"]["research"] = args.skip
            note = "跳过调研：%s" % args.skip
        else:
            problems = _research_problems(paths)
    elif stage == "plan":
        problems = _inspect_plans(root, cfg, item, gate=True, check_files=False)["problems"]
    elif stage == "build":
        coverage = _inspect_plans(root, cfg, item, gate=True, check_files=True)
        problems = coverage["problems"]
        require_git(root)
        tracked_dirty = [line for line in dirty_lines(root) if not line.startswith("??")]
        if tracked_dirty and not args.allow_dirty:
            problems.append(
                "还有 %d 处已跟踪文件没提交。属于这个工作项就先提交；无关就加 --allow-dirty \"原因\"" % len(tracked_dirty)
            )
        elif tracked_dirty:
            item["evidence"]["allow_dirty"] = args.allow_dirty
        changed = set()
        for plan_id in item.get("plans") or []:
            path = find_plan(root, cfg, plan_id)
            if path is None:
                continue
            body = strip_front_matter(path.read_text(encoding="utf-8"))
            if (header_value(body, "Plan-Kind") or "").lower() == "master":
                continue
            shas = plan_commits(root, plan_id)
            if not shas:
                problems.append("%s 还没有任何带 Plan-Id 的提交" % plan_id)
            bad = [sha[:10] for sha in shas if check_message(commit_message_of(root, sha), cfg)[0]]
            if bad:
                problems.append("%s 有 %d 个提交说明格式不对：%s" % (plan_id, len(bad), "、".join(bad)))
            names = _commit_paths(root, shas)
            changed.update(names)
            scope = plan_scope(body)
            owned = ("%s/%s/" % (cfg["research_dir"].strip("/"), args.topic),)
            outside = [name for name in names if not in_scope(name, scope, owned)]
            if outside and args.allow_out_of_scope:
                item["evidence"]["allow_out_of_scope"] = args.allow_out_of_scope
            elif outside:
                problems.append(
                    "%s 改动了越界边界以外的 %d 个文件：%s。不在 plan 范围内的改动要先问用户，同意后加 --allow-out-of-scope \"原因\""
                    % (plan_id, len(outside), "、".join(outside[:8]))
                )
        _, branch_now = git(root, "rev-parse", "--abbrev-ref", "HEAD")
        extra, unlinked = _unlinked_problems(root, cfg, item, args, branch_now.strip())
        problems += extra
        problems += _overlap_problems(root, item, changed | unlinked)
        if item.get("branch") and item["branch"] != branch_now.strip():
            say("提醒：进入实施时在分支 %s，现在是 %s。确认这是有意为之。" % (item["branch"], branch_now.strip()))
        problems += _verifier_problems(models, args.topic)
        _verify_build(root, cfg, item, args, changed, coverage)
        if not problems:
            result = item["evidence"]["tests"]
            note = "测试通过：%s（%.1f 秒）；验收人 %s" % (result["command"], result["seconds"], models["verifier"])
    elif stage == "ship":
        problems += _verifier_problems(models, args.topic)
        missing = _missing_evidence(item, stage)
        if missing and args.allow_missing_evidence:
            item["evidence"]["allow_missing_evidence"] = args.allow_missing_evidence
        else:
            problems.extend(missing)
        if not args.outcome:
            problems.append("加 --outcome %s 说明最后怎么处理的" % "|".join(OUTCOMES))
        if not note:
            problems.append("加 --note 写证据：合并后的测试结果、PR 链接、版本号、部署后的检查结果")
        if not problems and args.outcome in STALE_OUTCOMES:
            problems += _stale_problems(root, cfg, item, args)
        if not problems:
            item["evidence"]["ship"] = {"outcome": args.outcome, "note": note, "at": now_iso()}
            note = "%s：%s" % (args.outcome, note)
    elif stage == "learn":
        missing = _missing_evidence(item, stage)
        if missing and args.allow_missing_evidence:
            item["evidence"]["allow_missing_evidence"] = args.allow_missing_evidence
        else:
            problems.extend(missing)
        if args.asset:
            problems.extend(agx_assets.linked_assets(root, args.topic, args.asset))
            if not problems:
                item["evidence"]["assets"] = list(dict.fromkeys(args.asset))
        if args.skip:
            item["skipped"]["learn"] = args.skip
            note = "跳过模块总结：%s%s" % (args.skip, "；%s" % note if note else "")
        elif not note:
            problems.append("加 --note 写更新了哪些模块总结、归档了哪些 plan；确实不需要就用 --skip \"原因\"")

    if problems:
        failures = int(item.get("gate_failures") or 0) + 1
        limit = int(budget["max_gate_retries"])
        item["gate_failures"] = failures
        say("工作项「%s」还不能离开「%s」：" % (args.topic, STAGE_LABEL[stage]))
        for line in problems:
            say("  - %s" % line)
        if failures >= limit:
            reason = "连续 %d 次没有通过「%s」的门：%s" % (failures, STAGE_LABEL[stage], problems[0])
            _block(
                root,
                item,
                "gate-retries",
                reason,
                "用 status 看台账，弄清每次没过的原因；处理后 resume --done --topic %s" % args.topic,
            )
            say("过门已失败 %d 次，达到上限 %d 次，已进入受阻状态，等人处理。" % (failures, limit))
        else:
            save_item(root, item)
            say("过门已失败 %d 次；达到 %d 次会自动进入受阻状态。" % (failures, limit))
        agx_events.append_auto(
            root, cfg, "advance", "gate_failed", problems,
            topic=args.topic, stage=stage, plan=(item.get("plans") or [""])[-1],
        )
        return finish(2, False, problems)
    next_stage = STAGES[STAGES.index(stage) + 1]
    item["stage"] = next_stage
    item["gate_failures"] = 0
    if next_stage == "build":
        _, branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
        item["branch"] = branch.strip()
        code, head = git(root, "rev-parse", "HEAD")
        item["base"] = head.strip() if code == 0 else ""
    item["history"].append({"from": stage, "to": next_stage, "at": now_iso(), "note": note})
    save_item(root, item)
    say("工作项「%s」：%s → %s" % (args.topic, STAGE_LABEL[stage], STAGE_LABEL[next_stage]))
    say("下一步：" + _next_text(root, cfg, item))
    pending = ledger_dirty(root, (cfg["research_dir"],))
    if pending:
        say(
            "台账或调研目录有 %d 处改动没提交。把它们单独用一个 chore 提交，不要和功能代码混在一起。" % len(pending)
        )
    return finish(0, True, [])


def _next_text(root: Path, cfg: Dict[str, Any], item: Dict[str, Any]) -> str:
    paths = research_paths(root, cfg, item["topic"])
    text = STAGE_NEXT[item["stage"]].format(
        brief=rel(root, paths["brief"]), meta=rel(root, paths["meta"]), proposal=rel(root, paths["proposal"])
    )
    if item["stage"] == "plan" and item.get("size") == "B":
        text = "先确认根因与不变行为。用 models 登记角色，new-plan --kind bugfix --topic %s 起草缺陷短规格。" % item["topic"]
    return text


def cmd_status(args: argparse.Namespace) -> int:
    root = find_root(args.repo)
    cfg = load_config(root)
    say("仓库：%s" % root)
    if not (state_dir(root) / "config.json").is_file():
        say("还没有初始化。先运行 init（会写 %s/config.json）。" % STATE_DIRNAME)
    freeze = local_dir(root) / "freeze.json"
    if freeze.is_file():
        record = read_json(freeze)
        say("有一条冻结记录（%s，任务：%s）。先运行 resume，别的都往后放。" % (record.get("at", ""), record.get("task", "")))
    if is_git_repo(root):
        dirty = dirty_lines(root)
        tracked = [line for line in dirty if not line.startswith("??")]
        _, branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
        say("分支 %s；已跟踪文件有 %d 处未提交，另有 %d 个未跟踪文件。" % (branch.strip(), len(tracked), len(dirty) - len(tracked)))
        pending_ledger = ledger_dirty(root)
        if pending_ledger:
            say(
                "%s/ 里另有 %d 处没提交（配置和台账，上面的数字不含它们）。单独用一个 chore 提交。"
                % (STATE_DIRNAME, len(pending_ledger))
            )
    else:
        say("这里不是 Git 仓库。阶段 4 之后的命令需要 Git。")
    items = all_items(root)
    if args.topic:
        items = [item for item in items if item["topic"] == args.topic]
        if not items:
            raise Stop("没有叫「%s」的工作项。" % args.topic, "用不带 --topic 的 status 看全部。")
    active = [item for item in items if item.get("stage") not in ("done", "abandoned")]
    if not items:
        say("还没有工作项。新需求从 start --topic <名称> --size B|M|L 开始；S 级小修不用建。")
        return 0
    for item in active if not args.topic else items:
        say("")
        blocked = item.get("blocked") or {}
        say(
            "工作项「%s」（%s 级）：%s%s"
            % (item["topic"], item.get("size", "?"), STAGE_LABEL[item["stage"]], "（受阻）" if blocked else "")
        )
        if blocked:
            _say_blocked(item)
        models = _models_of(item)
        if any(models.values()):
            if item.get("size") == "L":
                say(
                    "  模型：主规划 %s｜子规划 %s｜实施 %s"
                    % (models["master_plan"] or "未指定", models["sub_plan"] or "未指定", models["impl"] or "未指定")
                )
            else:
                say("  模型：规划 %s｜实施 %s" % (models["sub_plan"] or "未指定", models["impl"] or "未指定"))
            say("  验收：%s" % (models["verifier"] or "未指定"))
        say("  " + _budget_text(item))
        if item.get("branch"):
            say("  进入实施时的分支：%s" % item["branch"])
        if item["stage"] == "ship" and is_git_repo(root):
            stale = _stale_acceptance(root, cfg, item)
            if stale and stale["commits"]:
                say("  提醒：验收之后又有 %d 个提交改了代码：%s。合并前先复验。" % (len(stale["commits"]), _short_shas(stale["commits"])))
        runs = read_runs(root, item["topic"])
        if runs:
            passed = sum(1 for entry in runs if entry.get("ok"))
            say(
                "  过门记录：共 %d 次，通过 %d 次，失败 %d 次，累计 %.1f 秒。最近 %d 次（新到旧）："
                % (len(runs), passed, len(runs) - passed, sum(float(entry.get("seconds") or 0) for entry in runs), min(3, len(runs)))
            )
            for entry in runs[-3:][::-1]:
                found = entry.get("problems") or [""]
                say(
                    "    %s  %s  %s  %.1f 秒  %s"
                    % (
                        str(entry.get("at", ""))[5:16].replace("T", " "),
                        STAGE_LABEL.get(entry.get("stage"), ""),
                        "通过" if entry.get("ok") else "失败",
                        float(entry.get("seconds") or 0),
                        found[0],
                    )
                )
        for plan_id in item.get("plans") or []:
            path = find_plan(root, cfg, plan_id)
            if path is None:
                say("  plan %s：文件找不到" % plan_id)
                continue
            where = "pending" if in_pending(root, cfg, path) else "已激活"
            count = len(plan_commits(root, plan_id)) if is_git_repo(root) else 0
            say("  plan %s：%s，%d 个提交" % (plan_id, where, count))
        for key, reason in (item.get("skipped") or {}).items():
            say("  跳过了 %s：%s" % (key, reason))
        say("  下一步：" + ("先处理受阻的原因" if blocked else _next_text(root, cfg, item)))
    finished = len(items) - len(active)
    if finished and not args.topic:
        say("")
        say("另有 %d 个工作项已完成或已放弃。" % finished)
    return 0


# --------------------------------------------------------------------------
# Self-test
# --------------------------------------------------------------------------


def _call(argv: Sequence[str]) -> Tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
        code = main(list(argv), _configure=False)
    return code, buffer.getvalue()


def _fill_placeholders(path: Path, extra: str = "") -> None:
    text = path.read_text(encoding="utf-8")
    text = text.replace("<待填：测试文件、测试函数>", "test_demo.py::test_demo")
    text = re.sub(r"<待填[^>]*>", "已写明的内容，测试 `tests/test_demo.py::test_demo`", text)
    text = re.sub(
        r"(## \d+\. 越界边界[^\n]*\n\n[^\n]*\n\n```text\n).*?(```)",
        r"\1*.py\ndocs/**\n\2",
        text,
        flags=re.S,
    )
    path.write_text(text + extra, encoding="utf-8")


GOOD_MESSAGE = """feat(demo): add greeting helper

## What & Why
Add a greeting helper so the demo can say hello.

## Requirements
- FR-1: greet(name) returns a greeting.
- AC-1: tests/test_demo.py::test_greet passes.

Plan-Id: 2026-01-02-demo-single
Plan-File: docs/plans/2026-01-02-demo-single.plan.md
Plan-Model: Model P
Impl-Model: Model I
Made-with: Tester
"""


def cmd_self_test(args: argparse.Namespace) -> int:
    results: List[Tuple[bool, str]] = []

    def check(ok: bool, label: str, detail: str = "") -> None:
        results.append((bool(ok), label if ok or not detail else "%s —— %s" % (label, detail.strip()[-300:])))

    cfg = dict(DEFAULT_CONFIG, signer="Tester")
    errors, _ = check_message(GOOD_MESSAGE, cfg)
    check(not errors, "规范的提交说明通过校验", "；".join(errors))
    bad_cases = [
        ("中文标题被拒绝", GOOD_MESSAGE.replace("add greeting helper", "新增问候"), "英文"),
        ("缺 Impl-Model 被拒绝", GOOD_MESSAGE.replace("Impl-Model: Model I\n", ""), "Impl-Model"),
        ("占位的模型名被拒绝", GOOD_MESSAGE.replace("Model I", "TBD"), "占位词"),
        ("AI 署名被拒绝", GOOD_MESSAGE.replace("Made-with: Tester", "Co-authored-by: Cursor <a@b.c>\nMade-with: Tester"), "AI 工具"),
        ("白名单外的 trailer 被拒绝", GOOD_MESSAGE.replace("Made-with: Tester", "Reviewed-by: X\nMade-with: Tester"), "白名单"),
        ("trailer 顺序错被拒绝", GOOD_MESSAGE.replace("Plan-Model: Model P\nImpl-Model: Model I", "Impl-Model: Model I\nPlan-Model: Model P"), "顺序"),
        ("Plan-Id 与文件名不符被拒绝", GOOD_MESSAGE.replace("Plan-Id: 2026-01-02-demo-single", "Plan-Id: other"), "对不上"),
        ("缺 Requirements 被拒绝", GOOD_MESSAGE.replace("## Requirements\n", ""), "Requirements"),
        ("AC 编号不连续被拒绝", GOOD_MESSAGE.replace("- AC-1:", "- AC-2:"), "连续"),
        ("缺署名行被拒绝", GOOD_MESSAGE.replace("Made-with: Tester\n", ""), "Made-with"),
        ("疑似密钥被拒绝", GOOD_MESSAGE.replace("say hello.", "say hello with sk-" + "a" * 24 + "."), "疑似密钥"),
        ("字面量口令被拒绝", GOOD_MESSAGE.replace("say hello.", "say hello with pass" + "word = '" + "a1b2c3d4" * 2 + "'."), "疑似密钥"),
        ("GitHub 细粒度令牌被拒绝", GOOD_MESSAGE.replace("say hello.", "say hello with github_" + "pat_" + "z" * 24 + "."), "疑似密钥"),
    ]
    for label, message, needle in bad_cases:
        found, _ = check_message(message, cfg)
        check(any(needle in line for line in found), label, "；".join(found) or "没有报错")
    lite = "fix(demo): handle empty name\n\nImpl-Model: Model I\nMade-with: Tester\n"
    check(not check_message(lite, cfg, lite=True)[0], "--lite 只要标题和 trailer")
    check(bool(check_message(lite, cfg, lite=False)[0]), "非 lite 模式下只有标题会被拒绝")

    if shutil.which("git") is None:
        check(False, "需要 git 才能完成自检", "没有找到 git 命令")
    else:
        with tempfile.TemporaryDirectory(prefix="rdflow-selftest-") as tmp:
            _self_test_repo(Path(tmp), check)

    _self_test_skill_files(check)

    failed = [label for ok, label in results if not ok]
    for ok, label in results:
        say("%s %s" % ("通过" if ok else "失败", label))
    say("")
    say("自检 %d 项，失败 %d 项。" % (len(results), len(failed)))
    if failed:
        say("有失败项就不要发布这个技能。")
        return 1
    return 0


def _self_test_repo(root: Path, check: Any) -> None:
    repo = ["--repo", str(root)]
    git(root, "init", "-q")
    git(root, "config", "user.name", "Tester")
    git(root, "config", "user.email", "tester@example.com")
    git(root, "config", "commit.gpgsign", "false")
    (root / "README.md").write_text("demo\n", encoding="utf-8")
    git(root, "add", "README.md")
    git(root, "commit", "-q", "-m", "chore: init")

    code, out = _call(["init", "--plans-dir", "docs/plans"] + repo)
    check(code == 0 and (root / ".rdflow" / "config.json").is_file(), "init 写入配置", out)
    code, out = _call(["init"] + repo)
    check(code == 2, "init 不覆盖已有配置", out)
    code, out = _call(["start", "--topic", "demo", "--size", "M", "--max-gate-retries", "10"] + repo)
    brief = root / "research" / "demo" / "brief.md"
    check(code == 0 and brief.is_file(), "start 建立工作项和需求简报", out)
    code, out = _call(["advance", "--topic", "demo"] + repo)
    check(code == 2 and "待填" in out, "需求简报没写完时不能离开澄清阶段", out)
    _fill_placeholders(brief)
    code, out = _call(["advance", "--topic", "demo"] + repo)
    check(code == 0, "需求简报写完后进入调研阶段", out)
    code, out = _call(["advance", "--topic", "demo"] + repo)
    check(code == 2, "没有调研台账时不能离开调研阶段", out)
    code, out = _call(["advance", "--topic", "demo", "--skip", "原因清楚的内部改动"] + repo)
    check(code == 0, "写明原因可以跳过调研", out)

    code, out = _call(["new-plan", "--kind", "single", "--name", "demo-single", "--topic", "demo", "--date", "2026-01-02"] + repo)
    check(code == 2 and "用户" in out, "不给规划模型时 new-plan 拒绝", out)
    code, out = _call(
        ["new-plan", "--kind", "single", "--name", "demo-single", "--topic", "demo", "--date", "2026-01-02", "--plan-model", "Model P"]
        + repo
    )
    plan = root / "docs" / "plans" / "pending" / "2026-01-02-demo-single.plan.md"
    check(code == 0 and plan.is_file(), "new-plan 在 pending/ 生成 plan", out)
    code, out = _call(["check-plan", str(plan)] + repo)
    check(code == 2, "模板没写完时 check-plan 不通过", out)
    code, out = _call(["activate-plan", str(plan)] + repo)
    check(code == 2, "没通过校验的 plan 不能激活", out)
    _fill_placeholders(plan)
    code, out = _call(["check-plan", str(plan)] + repo)
    check(code == 0, "写完后 check-plan 通过", out)
    code, out = _call(["advance", "--topic", "demo"] + repo)
    check(code == 2 and "pending" in out and "实施模型" in out, "plan 没激活、实施模型没记录时不能开工", out)
    code, out = _call(["models", "--topic", "demo", "--impl", "TBD"] + repo)
    check(code == 2, "models 拒绝占位的模型名", out)
    _call(["models", "--topic", "demo", "--sub-plan", "Model P", "--impl", "Model I"] + repo)
    code, out = _call(["activate-plan", str(plan)] + repo)
    active = root / "docs" / "plans" / "2026-01-02-demo-single.plan.md"
    check(code == 0 and active.is_file() and not plan.exists(), "activate-plan 把 plan 移出 pending/", out)
    code, out = _call(["advance", "--topic", "demo"] + repo)
    check(code == 0, "规划齐备后进入实施阶段", out)

    for kind, name, extra in (("master", "demo-master", []), ("sub", "demo-sub", ["--parent", "2026-01-02-demo-master"])):
        code, out = _call(["new-plan", "--kind", kind, "--name", name, "--date", "2026-01-02", "--plan-model", "Model P"] + extra + repo)
        path = root / "docs" / "plans" / "pending" / ("2026-01-02-%s.plan.md" % name)
        if path.is_file():
            _fill_placeholders(path, "\n子规划文件：`2026-01-02-demo-sub.plan.md`\n" if kind == "master" else "")
        code2, out2 = _call(["check-plan", str(path)] + repo)
        check(code == 0 and code2 == 0, "%s 模板写完后能通过 check-plan" % kind, out + out2)
    code, out = _call(["new-plan", "--kind", "sub", "--name", "orphan", "--plan-model", "Model P"] + repo)
    check(code == 2, "子规划不指明主规划时拒绝", out)

    sub_plan = root / "docs" / "plans" / "pending" / "2026-01-02-demo-sub.plan.md"
    if sub_plan.is_file():
        filled = sub_plan.read_text(encoding="utf-8")
        weak = root / "docs" / "plans" / "pending" / "2026-01-03-weak-done.plan.md"
        weak.write_text(re.sub(r"(### 7\.1 完成判定\n)(.*?)(\n## 8\.)", r"\1- 见上文。\3", filled, flags=re.S), encoding="utf-8")
        code, out = _call(["check-plan", str(weak)] + repo)
        check(code == 2 and "完成判定" in out, "完成判定一节没有写命令时 check-plan 不通过", out)
        weak = root / "docs" / "plans" / "pending" / "2026-01-03-weak-scope.plan.md"
        weak.write_text(re.sub(r"(```text\n).*?(```)", r"\1\2", filled, count=1, flags=re.S), encoding="utf-8")
        code, out = _call(["check-plan", str(weak)] + repo)
        check(code == 2 and "越界边界" in out, "越界边界没有写出文件范围时 check-plan 不通过", out)
    master_plan = root / "docs" / "plans" / "pending" / "2026-01-02-demo-master.plan.md"
    if master_plan.is_file():
        weak = root / "docs" / "plans" / "pending" / "2026-01-03-no-verifier.plan.md"
        weak.write_text(master_plan.read_text(encoding="utf-8").replace("验证人", "负责人"), encoding="utf-8")
        code, out = _call(["check-plan", str(weak)] + repo)
        check(code == 2 and "验证人" in out, "验收门没有验证人一列时 check-plan 不通过", out)
    code, out = _call(["link-plan", "2026-01-02-demo-sub", "--topic", "demo"] + repo)
    code2, out2 = _call(["link-plan", "2026-01-02-demo-sub", "--topic", "demo", "--remove"] + repo)
    check(code == 0 and code2 == 0, "link-plan 能登记和取消登记已有的 plan", out + out2)

    (root / "demo.py").write_text("def greet(name):\n    return 'hello ' + name\n", encoding="utf-8")
    (root / "test_demo.py").write_text(
        "from demo import greet\n\ndef test_demo():\n    assert greet('Ada') == 'hello Ada'\n\n"
        "if __name__ == '__main__':\n    test_demo()\n    print('test_demo passed')\n", encoding="utf-8"
    )
    common = ["--type", "feat", "--scope", "demo", "--desc", "add greeting helper"]
    code, out = _call(["commit-msg"] + common + ["--why", "Add a helper.", "--fr", "greet works", "--ac", "test passes"] + repo)
    check(code == 2 and "实施模型" in out and "预览" in out, "不给实施模型时 commit-msg 只给预览、不写草稿", out)
    check(not (root / ".rdflow" / "local" / "COMMIT_MSG").exists(), "缺实施模型时没有留下草稿文件")
    code, out = _call(
        ["commit-msg"] + common + ["--why", "Add a helper.", "--fr", "greet works", "--ac", "test passes", "--impl-model", "Model I", "--plan", "2026-01-02-demo-single"] + repo
    )
    draft = root / ".rdflow" / "local" / "COMMIT_MSG"
    check(code == 0 and draft.is_file() and "Plan-Model: Model P" in out, "commit-msg 生成草稿并从 plan 读出规划模型", out)
    code, out = _call(["check-commit", "--file", str(draft)] + repo)
    check(code == 0, "生成的草稿通过 check-commit", out)
    code, out = _call(["status"] + repo)
    check(code == 0 and ".rdflow/ 里另有" in out, "status 提醒配置和台账还没提交", out)
    ledger_msg = root / ".rdflow" / "local" / "LEDGER_MSG"
    _call(
        ["commit-msg", "--type", "chore", "--scope", "rdflow", "--desc", "track rdflow config and ledger", "--lite",
         "--impl-model", "Model I", "--out", str(ledger_msg)]
        + repo
    )
    git(root, "add", ".rdflow/config.json", ".rdflow/.gitignore", ".rdflow/items")
    git(root, "commit", "-q", "--cleanup=whitespace", "-F", str(ledger_msg))
    git(root, "add", "demo.py", "test_demo.py", "docs", "research")
    code, _ = git(root, "commit", "-q", "--cleanup=whitespace", "-F", str(draft))
    _, body = git(root, "log", "-1", "--format=%B")
    check(code == 0 and "## Requirements" in body, "git commit 保留 ## 开头的段落", body)
    code, out = _call(["check-commit", "--plan", "2026-01-02-demo-single"] + repo)
    check(code == 0, "按 Plan-Id 聚合检查提交", out)
    code, out = _call(["trace", "--plan", "2026-01-02-demo-single"] + repo)
    check(code == 0 and "demo.py" in out and "FR-1" in out, "trace 列出提交、需求和文件", out)
    code, out = _call(["check-commit", "--rev", "HEAD~2"] + repo)
    check(code == 2, "不合格式的旧提交会被指出", out)

    (root / "demo.py").write_text("def greet(name):\n    return 'hi ' + name\n", encoding="utf-8")
    code, out = _call(
        ["freeze", "--task", "FR-1 改问候语", "--state", "red", "--reason", "终端没有输出", "--next", "重跑 pytest", "--cmd", "pytest -q"] + repo
    )
    check(code == 0 and (root / ".rdflow" / "local" / "freeze.json").is_file(), "freeze 写下现场", out)
    code, out = _call(["freeze", "--task", "x", "--reason", "y", "--next", "z"] + repo)
    check(code == 2, "已有冻结记录时不覆盖", out)
    code, out = _call(["status"] + repo)
    check(code == 0 and "冻结记录" in out, "status 先提示冻结记录", out)
    code, out = _call(["resume"] + repo)
    check(code == 0 and "一致" in out, "现场没变时 resume 报告一致", out)
    (root / "extra.py").write_text("x = 1\n", encoding="utf-8")
    code, out = _call(["resume"] + repo)
    check(code == 0 and "extra.py" in out, "resume 指出冻结后多出来的改动", out)
    (root / "extra.py").unlink()
    (root / "demo.py").write_text("def greet(name):\n    return 'hey ' + name\n", encoding="utf-8")
    code, out = _call(["resume"] + repo)
    check(code == 0 and "内容和冻结时不一样" in out, "resume 指出已改动文件的内容又变了", out)
    code, out = _call(["resume", "--done"] + repo)
    check(code == 0 and not (root / ".rdflow" / "local" / "freeze.json").exists(), "resume --done 归档冻结记录", out)

    code, out = _call(["advance", "--topic", "demo", "--run", "git --version"] + repo)
    check(code == 2 and "没提交" in out, "有未提交改动时不能进入上线阶段", out)
    git(root, "checkout", "--", "demo.py")
    ledger_path = root / ".rdflow" / "items" / "demo.json"

    def set_verifier(value: str) -> None:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
        data["models"]["verifier"] = value
        ledger_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    set_verifier("")
    code, out = _call(["advance", "--topic", "demo", "--run", "git --version"] + repo)
    check(code == 2 and "验收人" in out, "没有指定验收人时不能进入上线阶段", out)
    set_verifier("Model I")
    code, out = _call(["advance", "--topic", "demo", "--run", "git --version"] + repo)
    check(code == 2 and "不能是实施者" in out, "验收人就是实施者时不能进入上线阶段", out)
    code, out = _call(["models", "--topic", "demo", "--verifier", "model i"] + repo)
    check(code == 2 and "不能是实施者" in out, "models 拒绝把实施者登记为验收人", out)
    code, out = _call(["models", "--topic", "demo", "--verifier", "Model V"] + repo)
    check(code == 0 and "Model V" in out, "models 记下用户指定的验收人", out)
    code, out = _call(["advance", "--topic", "demo"] + repo)
    check(code == 2 and "测试命令" in out, "不给测试命令时不能进入上线阶段", out)
    code, out = _call(["advance", "--topic", "demo", "--run", "git no-such-subcommand"] + repo)
    check(code == 2 and "退出码" in out, "测试命令失败时不能进入上线阶段", out)

    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "outside.ini").write_text("[demo]\n", encoding="utf-8")
    outside_msg = root / ".rdflow" / "local" / "OUTSIDE_MSG"
    git(root, "add", "config/outside.ini")
    _call(
        ["commit-msg", "--type", "feat", "--scope", "demo", "--desc", "touch a file outside the plan", "--why", "Scope check.",
         "--fr", "FR-9 exists", "--ac", "test passes", "--plan", "2026-01-02-demo-single", "--impl-model", "Model I",
         "--out", str(outside_msg)]
        + repo
    )
    git(root, "commit", "-q", "--cleanup=whitespace", "-F", str(outside_msg))
    code, out = _call(["advance", "--topic", "demo", "--run", "git --version"] + repo)
    check(code == 2 and "越界边界以外" in out and "config/outside.ini" in out, "plan 改到范围以外的文件时不能进入上线阶段", out)
    (root / "wip.py").write_text("x = 2\n", encoding="utf-8")
    git(root, "add", "wip.py")
    git(root, "commit", "-q", "-m", "wip")
    (root / "late.py").write_text("x = 1\n", encoding="utf-8")
    code, out = _call(["advance", "--topic", "demo", "--run", "git --version"] + repo)
    check(
        code == 2 and "提交说明格式不对" in out and "未提交的新文件" in out and "late.py" in out,
        "不带 Plan-Id 的不合格式提交和范围内未提交的新文件都会被指出",
        out,
    )
    (root / "late.py").unlink()
    git(root, "commit", "-q", "--amend", "-m", "chore(demo): reword\n\nImpl-Model: Model I\nMade-with: Tester\n")
    _call(["start", "--topic", "sibling", "--size", "M"] + repo)
    sibling_path = root / ".rdflow" / "items" / "sibling.json"
    sibling = json.loads(sibling_path.read_text(encoding="utf-8"))
    sibling.update({"stage": "build", "plans": ["2026-01-02-demo-single"]})
    steps = [("", "clarify"), ("clarify", "research"), ("research", "plan"), ("plan", "build")]
    sibling["history"] = [{"from": a, "to": b, "at": sibling["history"][0]["at"], "note": "自检"} for a, b in steps]
    sibling_path.write_text(json.dumps(sibling, ensure_ascii=False), encoding="utf-8")
    code, out = _call(["advance", "--topic", "demo", "--run", "git --version", "--allow-out-of-scope", "已征得同意"] + repo)
    check(code == 2 and "sibling" in out and "同一批文件" in out, "另一个工作项改到同一批文件时不能进入上线阶段", out)
    _call(["advance", "--topic", "sibling", "--abandon", "自检结束"] + repo)
    code, out = _call(["advance", "--topic", "demo", "--run", "git --version"] + repo)
    check(code == 2 and "越界边界以外" in out, "没有用户同意的原因时越界的改动仍然过不了门", out)
    code, out = _call(
        ["advance", "--topic", "demo", "--run", '"%s" -B test_demo.py' % sys.executable,
         "--allow-out-of-scope", "用户看过并同意"] + repo
    )
    acceptance = (json.loads(ledger_path.read_text(encoding="utf-8")).get("evidence") or {}).get("acceptance") or {}
    check(
        code == 0 and acceptance.get("verifier") == "Model V" and acceptance.get("exit_code") == 0 and acceptance.get("tail"),
        "测试命令真的跑过并成功才进入上线阶段，验收人和命令输出写进台账",
        out + json.dumps(acceptance, ensure_ascii=False),
    )
    check(
        acceptance.get("verifier") == "Model V"
        and (json.loads(ledger_path.read_text(encoding="utf-8")).get("evidence") or {}).get("allow_out_of_scope") == "用户看过并同意",
        "用户同意越界的原因记进台账",
        out,
    )
    saved = ledger_path.read_text(encoding="utf-8")
    without = json.loads(saved)
    del without["evidence"]["acceptance"]
    ledger_path.write_text(json.dumps(without, ensure_ascii=False), encoding="utf-8")
    code, out = _call(["advance", "--topic", "demo", "--outcome", "merged", "--note", "合并后测试通过"] + repo)
    check(code == 2 and "验收记录" in out, "没有验收记录时不能离开上线阶段", out)
    ledger_path.write_text(saved, encoding="utf-8")
    code, out = _call(["advance", "--topic", "demo"] + repo)
    check(code == 2, "上线阶段要写结果和证据", out)
    code, out = _call(["advance", "--topic", "demo", "--outcome", "merged", "--note", "合并后测试通过"] + repo)
    check(code == 0, "写明结果和证据后进入沉淀阶段", out)
    code, out = _call(["advance", "--topic", "demo", "--note", "更新了 demo 模块总结"] + repo)
    check(code == 0, "沉淀完成后工作项结束", out)
    code, out = _call(["status", "--topic", "demo"] + repo)
    check(code == 0 and "已完成" in out, "status 显示已完成", out)
    check("过门记录：共" in out and "最近 3 次" in out, "status 显示最近三次过门和累计耗时", out)
    runs = read_runs(root, "demo")
    check(
        any(not entry.get("ok") for entry in runs) and any(entry.get("ok") for entry in runs),
        "每次过门不论成败都追加一行记录",
        str(len(runs)),
    )
    check(bool(json.loads(ledger_path.read_text(encoding="utf-8")).get("branch")), "进入实施时记下当时的分支")

    freeze_file = root / ".rdflow" / "local" / "freeze.json"
    code, out = _call(["start", "--topic", "tiny", "--size", "S"] + repo)
    check(code == 2 and "不建工作项" in out, "S 级小修不能用 start 建工作项", out)
    _call(["start", "--topic", "watch", "--size", "M"] + repo)
    code, out = _call(["advance", "--topic", "watch", "--blocked", "等用户确认方案"] + repo)
    check(code == 0 and freeze_file.is_file(), "advance --blocked 进入受阻状态并留下冻结记录", out)
    code, out = _call(["advance", "--topic", "watch"] + repo)
    check(code == 2 and "受阻状态" in out, "受阻的工作项不能过门", out)
    code, out = _call(["status", "--topic", "watch"] + repo)
    check(code == 0 and "受阻" in out and "等用户确认方案" in out, "status 显示受阻和原因", out)
    code, out = _call(["resume"] + repo)
    check(code == 0 and "等用户确认方案" in out, "resume 读出受阻原因", out)
    code, out = _call(["resume", "--done", "--topic", "watch"] + repo)
    check(code == 0 and not freeze_file.exists(), "resume --done 解除受阻并归档冻结记录", out)
    code, out = _call(["advance", "--topic", "watch"] + repo)
    check(code == 2 and "处于受阻状态" not in out and "待填" in out, "解除受阻之后回到原来的门", out)
    watch_path = root / ".rdflow" / "items" / "watch.json"
    watch = json.loads(watch_path.read_text(encoding="utf-8"))
    watch["stage"] = "ship"
    watch_path.write_text(json.dumps(watch, ensure_ascii=False), encoding="utf-8")
    code, out = _call(["advance", "--topic", "watch"] + repo)
    check(code == 2 and "履历" in out, "手改 stage 的台账不能过门", out)
    _call(["advance", "--topic", "watch", "--blocked", "不应写进履历"] + repo)
    check(json.loads(watch_path.read_text(encoding="utf-8")) == watch, "台账和履历对不上时 advance 不改写台账", out)
    _call(["advance", "--topic", "watch", "--abandon", "自检结束"] + repo)

    code, out = _call(
        ["start", "--topic", "paced", "--size", "M", "--max-gate-retries", "2", "--deadline", "+2h"] + repo
    )
    paced_path = root / ".rdflow" / "items" / "paced.json"
    budget = json.loads(paced_path.read_text(encoding="utf-8")).get("budget") or {}
    deadline = _dt.datetime.fromisoformat(budget.get("deadline", "2000-01-01T00:00:00+00:00"))
    check(
        code == 0 and budget.get("max_gate_retries") == 2 and deadline > _dt.datetime.now().astimezone(),
        "start 记下过门失败上限和截止时间",
        out + json.dumps(budget, ensure_ascii=False),
    )
    code, out = _call(["start", "--topic", "bad-deadline", "--size", "M", "--deadline", "明天"] + repo)
    check(code == 2 and "--deadline" in out, "看不懂的截止时间会被拒绝", out)
    code, out = _call(["advance", "--topic", "paced"] + repo)
    check(code == 2 and "已失败 1 次" in out, "过门失败会在台账里计数", out)
    code, out = _call(["advance", "--topic", "paced"] + repo)
    reason = (json.loads(paced_path.read_text(encoding="utf-8")).get("blocked") or {}).get("reason", "")
    check(
        code == 2 and "达到上限 2 次" in out and "连续 2 次" in reason,
        "过门失败达到上限时自动进入受阻状态",
        out + reason,
    )
    code, out = _call(["advance", "--topic", "paced"] + repo)
    check(code == 2 and "受阻状态" in out, "达到上限之后不能再过门", out)
    code, out = _call(["budget", "--topic", "paced"] + repo)
    check(code == 0 and "最多 2 次" in out and "还剩" in out, "budget 显示当前预算", out)

    def set_deadline(value: str) -> None:
        data = json.loads(paced_path.read_text(encoding="utf-8"))
        data["budget"]["deadline"] = value
        paced_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    set_deadline("2000-01-01T00:00:00+00:00")
    _call(["resume", "--done", "--topic", "paced"] + repo)
    code, out = _call(["advance", "--topic", "paced"] + repo)
    check(code == 2 and "截止时间" in out and "受阻" in out, "超过截止时间后过门会进入受阻状态", out)
    code, out = _call(["budget", "--topic", "paced", "--deadline", "+1h", "--max-gate-retries", "5"] + repo)
    check(code == 0 and "还剩" in out and "最多 5 次" in out, "budget 能延长截止时间和调整上限", out)
    code, out = _call(["resume", "--done", "--topic", "paced"] + repo)
    check(code == 0 and json.loads(paced_path.read_text(encoding="utf-8")).get("gate_failures") == 0, "解除受阻时失败次数归零", out)
    code, out = _call(["status", "--topic", "paced"] + repo)
    check(code == 0 and "预算：" in out, "status 显示预算", out)
    _call(["advance", "--topic", "paced", "--abandon", "自检结束"] + repo)


def _front_matter(text: str) -> str:
    return text[4 : text.find("\n---\n", 4)] if text.startswith("---\n") else ""


def _self_test_skill_files(check: Any) -> None:
    family = SKILL_DIR.parent
    documents: List[Path] = []
    versions: List[str] = []
    mentioned = ""
    for name in FAMILY:
        skill = family / name
        try:
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
        except OSError as exc:
            check(False, "%s/SKILL.md 能读到" % name, str(exc))
            continue
        front = _front_matter(text)
        check(
            re.search(r"^name:\s+%s\s*$" % re.escape(name), front, re.MULTILINE) is not None, "%s 的 name 和目录名一致" % name
        )
        for key in ("name", "slug", "displayName", "description", "license"):
            check(bool(re.search(r"^%s:\s*\S" % key, front, re.MULTILINE)), "%s 头部有 %s" % (name, key))
        found = re.findall(r"^\s*version:\s*\"?([0-9][^\"\n]*)\"?\s*$", front, re.MULTILINE)
        check(len(found) == 2 and found[0] == found[1], "%s 头部两个版本号一致" % name, str(found))
        for key, value in re.findall(r"^(summary|description):\s*(\S.*)$", front, re.MULTILINE):
            quoted = value[0] in "\"'"
            check(quoted or (": " not in value and " #" not in value), "%s 的 %s 不带引号时，里面不能有冒号加空格，否则安装器解析不了" % (name, key))
        versions += found
        mentioned += text
        documents += [skill / "SKILL.md"] + sorted((skill / "references").glob("*.md"))
    check(len(versions) == 2 * len(FAMILY) and len(set(versions)) == 1, "%d 个技能的版本号都相同" % len(FAMILY), str(versions))
    version = versions[0] if versions else None
    kit_root = family.parent
    source_tree = (kit_root / "evals" / "run_evals.py").is_file()
    for folder in (".claude-plugin", ".cursor-plugin"):
        plugin = kit_root / folder / "plugin.json"
        if source_tree:
            check(plugin.is_file(), "%s/plugin.json 存在" % folder)
        if plugin.is_file():
            try:
                check(json.loads(plugin.read_text(encoding="utf-8")).get("version") == version, "%s 的版本号和技能相同" % folder)
            except (OSError, ValueError) as exc:
                check(False, "%s/plugin.json 能读取" % folder, str(exc))
    for document in documents:
        body = document.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)\s]+)\)", body):
            path = target.split("#", 1)[0]
            if not path or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", path):
                continue
            if path.startswith(("references/", "templates/", "scripts/")):
                base = document.parent.parent if document.parent.name == "references" else document.parent
            else:
                base = document.parent
            check((base / path).is_file(), "%s 里的链接 %s 存在" % (document.name, target))
        check("/Users/" not in body and "C:\\Users\\" not in body, "%s 里没有个人电脑上的绝对路径" % document.name)
    parser = build_parser()
    for name in sorted(_subcommands(parser)):
        check(name in mentioned, "技能族的 SKILL.md 提到了子命令 %s" % name)
    for name in ("brief.md", "research-meta.md", "master.plan.md", "sub.plan.md", "bugfix.plan.md"):
        check((TEMPLATES / name).is_file(), "模板 %s 存在" % name)
    for helper in ("agx_shared.py", "agx_portable.py", "agx_spec.py", "agx_assets.py", "agx_hooks.py", "agx_events.py", "agx_pack.py", "agx_retro.py", "agx_rules.py"):
        check((SKILL_DIR / "scripts" / helper).is_file(), "引擎旁有 %s" % helper)
    scanner = family / "agx-goal-knowledge" / "scripts" / "scan_changes.py"
    if scanner.is_file():
        code, _ = run([sys.executable, str(scanner), "--help"], scanner.parent.parent)
        check(code == 0, "scan_changes.py --help 能运行")
    else:
        check(False, "agx-goal-knowledge/scripts/scan_changes.py 存在")
    entries = [family / name / "scripts" / "agx_flow.py" for name in FORWARDERS]
    if not all(path.is_file() for path in entries):
        check(False, "%d 个技能的入口脚本都存在" % len(FORWARDERS), str([str(path) for path in entries if not path.is_file()]))
        return
    check(len({path.read_bytes() for path in entries}) == 1, "%d 个入口脚本的内容完全相同" % len(FORWARDERS))
    for path in entries:
        code, out = run([sys.executable, str(path), "--help"], path.parent)
        check(code == 0 and "self-test" in out, "%s 的入口脚本转到引擎" % path.parent.parent.name, out[-200:])


def _subcommands(parser: argparse.ArgumentParser) -> List[str]:
    for action in parser._actions:  # noqa: SLF001 - argparse has no public accessor
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            return list(action.choices.keys())
    return []


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agx_flow.py",
        description="AGX 目标流程引擎：阶段台账、plan 校验、提交说明、冻结与续跑。不推送、不部署、不改写 Git 历史。",
    )
    sub = parser.add_subparsers(dest="command", metavar="<命令>")

    def add(name: str, help_text: str, handler: Any) -> argparse.ArgumentParser:
        child = sub.add_parser(name, help=help_text, description=help_text)
        child.add_argument("--repo", help="仓库路径，默认当前目录所在的 Git 仓库")
        child.set_defaults(handler=handler)
        return child

    child = add("connect", "将可携带的技能和入口接入项目；默认只预览", cmd_connect)
    child.add_argument("--target", action="append", default=[], choices=agx_portable.TARGETS, help="附加入口，可重复；总是生成 AGENTS.md")
    operation = child.add_mutually_exclusive_group()
    operation.add_argument("--apply", action="store_true", help="写入预览的受管文件")
    operation.add_argument("--check", action="store_true", help="只读核对，需同步时返回 2")
    hook_operation = child.add_mutually_exclusive_group()
    hook_operation.add_argument("--hooks", action="append", default=[], choices=sorted(agx_hooks.HOSTS),
                                help="同时接入宿主会话钩子，可重复：cursor / claude；默认不装")
    hook_operation.add_argument("--no-hooks", action="store_true", help="移除全部受管钩子条目")
    child.add_argument("--pack", help="团队共享包来源：本地目录或 Git 仓库；与 --no-pack 互斥")
    child.add_argument("--no-pack", action="store_true", help="移除受管团队包（保留已导入经验）；与 --pack 互斥")
    child.add_argument("--pack-ref", default="", help="团队包 Git 分支、标签或提交号，必须与 --pack 一起使用")

    child = add("context", "只读：选择技能、恢复当前阶段，按文件选项目规则与经验", cmd_context)
    child.add_argument("--intent", choices=agx_portable.INTENTS, default="auto")
    child.add_argument("--topic", help="选择已有工作项")
    child.add_argument("--path", action="append", default=[], help="仓库相对路径，可重复")
    child.add_argument("--small", action="store_true", help="确认根因明确且仅改一两个文件、不改接口")
    child.add_argument("--risk", choices=("recurring", "critical", "contract", "multi"))
    child.add_argument("--json", action="store_true", help="输出 JSON")

    child = add("hook", "会话钩子入口：开始时注入台账状态，结束时至多提醒一次；失败一律放行", cmd_hook)
    child.add_argument("event", choices=("session-start", "stop"), help="宿主事件对应的本地事件名")
    child.add_argument("--host", required=True, choices=sorted(agx_hooks.HOSTS), help="触发钩子的宿主")

    child = add("git-hook", "管理本机 Git commit-msg 钩子；默认只预览", cmd_git_hook)
    git_hook_operation = child.add_mutually_exclusive_group()
    git_hook_operation.add_argument("--apply", action="store_true", help="安装、更新或移除受管块并写入")
    git_hook_operation.add_argument("--check", action="store_true", help="只读核对钩子状态，需处理时返回 2")
    child.add_argument("--remove", action="store_true", help="移除受管块；加 --apply 才写入")

    child = add("init", "写入本仓库的约定：规划目录、调研目录、提交署名", cmd_init)
    child.add_argument("--plans-dir", help="规划目录。默认有 .cursor/ 时用 .cursor/plans，否则 docs/plans")
    child.add_argument("--research-dir", help="调研目录，默认 research")
    child.add_argument("--summaries-dir", help="模块总结目录，默认 code-summaries")
    child.add_argument("--signer", help="提交末尾 Made-with 的署名，默认取 git config user.name；传空串表示不要")
    child.add_argument("--test-command", help="整套测试的默认命令")
    child.add_argument("--force", action="store_true", help="覆盖已有配置")

    child = add("start", "为一个新需求建立工作项和需求简报", cmd_start)
    child.add_argument("--topic", required=True, help="工作项名称，小写字母、数字、横线")
    child.add_argument("--size", required=True, choices=SIZES, help="S 不建项 / B 复杂缺陷 / M 单功能 / L 多栈大特性")
    child.add_argument("--title", help="标题")
    child.add_argument("--max-gate-retries", type=int, default=DEFAULT_MAX_GATE_RETRIES, help="同一道门最多失败几次，达到就自动受阻。默认 3")
    child.add_argument("--deadline", help="截止时间：+2h 这样的相对时间，或 2026-12-14T18:00 这样的本地时间。过了就自动受阻")

    child = add("status", "看现在走到哪一步、下一步做什么", cmd_status)
    child.add_argument("--topic", help="只看某个工作项")

    child = add("budget", "查看或调整一个工作项的预算：过门失败次数上限、截止时间", cmd_budget)
    child.add_argument("--topic", required=True)
    child.add_argument("--max-gate-retries", type=int, help="同一道门最多失败几次，至少 1")
    child.add_argument("--deadline", help="新的截止时间；传空串表示取消")

    child = add("models", "记下用户指定的规划模型、实施模型和验收人", cmd_models)
    child.add_argument("--topic", required=True)
    child.add_argument("--master-plan", help="写主规划用的模型")
    child.add_argument("--sub-plan", help="写子规划用的模型")
    child.add_argument("--impl", help="实施用的模型")
    child.add_argument("--verifier", help="验收人：human（用户）、另一个模型的名称，或 script（由测试命令验收）。不能和实施者是同一个")

    child = add("coverage", "只读对账：澄清、场景、任务、验证位置与断言", cmd_coverage)
    child.add_argument("--topic", required=True)
    child.add_argument("--check", action="store_true", help="额外核对测试文件和标识或人工证据文件，仍不运行测试")
    child.add_argument("--json", action="store_true")

    child = add("advance", "检查当前阶段的门，通过就进入下一阶段", cmd_advance)
    child.add_argument("--topic", required=True)
    child.add_argument("--skip", help="跳过调研或沉淀的原因")
    child.add_argument("--run", help="实施阶段收尾或上线阶段复验时要实际执行的整套测试命令")
    child.add_argument("--check", action="append", default=[], help="明确运行已核对的项目检查名，可重复")
    child.add_argument("--junit", help="整套命令本轮生成的 JUnit XML 仓库相对路径")
    child.add_argument("--timeout", type=int, default=1800, help="测试命令的超时秒数，默认 1800")
    child.add_argument("--allow-dirty", help="还有无关的未提交改动时写明原因")
    child.add_argument("--allow-out-of-scope", help="plan 改到了越界边界以外的文件，而用户已经同意时写明原因")
    child.add_argument("--allow-missing-evidence", help="2.0.0 之前的旧台账没有验收或上线记录时写明原因")
    child.add_argument("--allow-stale", help="验收之后又有代码提交，用户同意不复验时写明原因")
    child.add_argument("--outcome", choices=OUTCOMES, help="上线阶段的处理结果")
    child.add_argument("--note", help="证据或说明")
    child.add_argument("--asset", action="append", default=[], help="沉淀阶段关联的经验编号，可重复")
    child.add_argument("--abandon", help="放弃这个工作项，写明原因")
    child.add_argument("--blocked", help="卡住了、要等人处理：写明原因，进入受阻状态，只有 resume 能解除")

    child = add("new-plan", "按模板在 pending/ 里起草一份 plan", cmd_new_plan)
    child.add_argument("--kind", required=True, choices=("master", *WORK_KINDS), help="主规划 / 子规划 / 单份规划 / 缺陷短规格")
    child.add_argument("--name", required=True, help="名称，小写字母、数字、横线")
    child.add_argument("--title", help="标题")
    child.add_argument("--plan-model", help="起草这份 plan 的模型，由用户指定")
    child.add_argument("--impl-model", help="用户指定的实施模型；没定就不传")
    child.add_argument("--parent", help="子规划所属的主规划（路径或 Plan-Id）")
    child.add_argument("--topic", help="登记到哪个工作项")
    child.add_argument("--date", help="文件名里的日期，默认今天")

    child = add("link-plan", "把已有的 plan 登记到工作项，或取消登记", cmd_link_plan)
    child.add_argument("plan", help="plan 路径或 Plan-Id")
    child.add_argument("--topic", required=True)
    child.add_argument("--remove", action="store_true", help="取消登记，不删文件")

    child = add("check-plan", "校验 plan 是否写到了可以直接实施的程度", cmd_check_plan)
    child.add_argument("plans", nargs="+", help="plan 路径或 Plan-Id")

    child = add("activate-plan", "开始实施前把 plan 从 pending/ 移到规划根目录", cmd_activate_plan)
    child.add_argument("plan", help="plan 路径或 Plan-Id")

    child = add("commit-msg", "生成并校验一条提交说明，写成草稿，不提交", cmd_commit_msg)
    child.add_argument("--type", required=True, choices=COMMIT_TYPES.split("|"))
    child.add_argument("--scope", help="模块名")
    child.add_argument("--desc", required=True, help="英文标题描述")
    child.add_argument("--why", action="append", default=[], help="What & Why 的一行，可重复")
    child.add_argument("--fr", action="append", default=[], help="一条功能性需求，可重复")
    child.add_argument("--nfr", action="append", default=[], help="一条非功能性需求，可重复")
    child.add_argument("--ac", action="append", default=[], help="一条验收条件，可重复")
    child.add_argument("--plan", action="append", default=[], help="对应的 plan（路径或 Plan-Id），可重复")
    child.add_argument("--plan-model", help="规划模型；不传时从 plan 的 Planned-with 读取")
    child.add_argument("--impl-model", help="实施模型，由用户提供")
    child.add_argument("--lite", action="store_true", help="只要标题行和 trailer")
    child.add_argument("--out", help="草稿路径，默认 .rdflow/local/COMMIT_MSG")

    child = add("check-commit", "校验提交说明的格式", cmd_check_commit)
    child.add_argument("--file", help="检查一个草稿文件")
    child.add_argument("--rev", help="检查一个提交，默认 HEAD")
    child.add_argument("--range", help="检查一段提交，如 main..HEAD")
    child.add_argument("--plan", help="检查某份 plan 名下的全部提交")
    child.add_argument("--lite", action="store_true", help="按只有标题和 trailer 的格式检查")
    child.add_argument("--hook", action="store_true", help="Git commit-msg 钩子模式：必须带 --file，按类型自动判定精简格式")

    child = add("trace", "列出某份 plan 名下的提交、需求条目和文件", cmd_trace)
    child.add_argument("--plan", required=True, help="plan 路径或 Plan-Id")
    child.add_argument("--all", action="store_true", help="在所有分支里找")

    child = add("freeze", "终端卡住、断网、要换会话时，先把现场记下来", cmd_freeze)
    child.add_argument("--task", required=True, help="正在做的功能点")
    child.add_argument("--reason", required=True, help="为什么停")
    child.add_argument("--next", required=True, help="回来后第一件事")
    child.add_argument("--state", choices=("red", "green", "unknown"), default="unknown", help="测试状态")
    child.add_argument("--cmd", help="最后一条命令")
    child.add_argument("--plan", help="正在实施的 plan")
    child.add_argument("--topic", help="所属工作项")
    child.add_argument("--force", action="store_true", help="替换已有的冻结记录")

    child = add("resume", "读出冻结记录，对比现场有没有变；--done 同时解除工作项的受阻状态", cmd_resume)
    child.add_argument("--done", action="store_true", help="基线确认后归档冻结记录，并解除受阻状态")
    child.add_argument("--topic", help="只解除这个工作项的受阻状态")

    child = add("asset", "记录、核验、检索或退役项目经验", cmd_asset)
    asset_sub = child.add_subparsers(dest="asset_cmd", metavar="<动作>")
    rec = asset_sub.add_parser("record", help="记录候选经验或追加证据")
    rec.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    rec.add_argument("--id", required=True)
    rec.add_argument("--kind", choices=agx_assets.KINDS)
    rec.add_argument("--scope", action="append", default=[])
    rec.add_argument("--summary")
    rec.add_argument("--why")
    rec.add_argument("--evidence", action="append", default=[], required=True)
    rec.add_argument("--incident", action="store_true")
    rec.add_argument("--topic")
    rec.set_defaults(handler=cmd_asset, asset_cmd="record")
    promo = asset_sub.add_parser("promote", help="审核并运行验证命令后晋级")
    promo.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    promo.add_argument("--id", required=True)
    promo.add_argument("--reviewer", required=True)
    promo.add_argument("--run", required=True)
    promo.add_argument("--timeout", type=int, default=1800)
    promo.set_defaults(handler=cmd_asset, asset_cmd="promote")
    retire = asset_sub.add_parser("retire", help="退役一条经验并保留原因")
    retire.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    retire.add_argument("--id", required=True)
    retire.add_argument("--reason", required=True)
    retire.set_defaults(handler=cmd_asset, asset_cmd="retire")
    listing = asset_sub.add_parser("list", help="列出经验及当前状态")
    listing.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    listing.add_argument("--query", default="")
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(handler=cmd_asset, asset_cmd="list")
    checking = asset_sub.add_parser("check", help="核对经验是否损坏或过期")
    checking.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    checking.add_argument("--json", action="store_true")
    checking.set_defaults(handler=cmd_asset, asset_cmd="check")

    child = add("events", "查看、统计或手工记录失败事件（错题本）", cmd_events)
    events_sub = child.add_subparsers(dest="events_cmd", metavar="<动作>")
    listing = events_sub.add_parser("list", help="倒序查看失败事件")
    listing.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    listing.add_argument("--topic", default="")
    listing.add_argument("--source", default="", choices=agx_events.SOURCES)
    listing.add_argument("--code", default="", choices=agx_events.CODES)
    listing.add_argument("--limit", type=int, default=20)
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(handler=cmd_events, events_cmd="list")
    stats = events_sub.add_parser("stats", help="按来源、代码与指纹聚类统计失败事件")
    stats.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    stats.add_argument("--source", default="", choices=agx_events.SOURCES)
    stats.add_argument("--code", default="", choices=agx_events.CODES)
    stats.add_argument("--limit", type=int, default=10)
    stats.add_argument("--json", action="store_true")
    stats.set_defaults(handler=cmd_events, events_cmd="stats")
    recording = events_sub.add_parser("record", help="手工记录一条审查偏差")
    recording.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    recording.add_argument("--code", required=True, choices=agx_events.CODES)
    recording.add_argument("--summary", required=True)
    recording.add_argument("--topic", default="")
    recording.add_argument("--stage", default="")
    recording.add_argument("--plan", default="")
    recording.add_argument("--detail", action="append", default=[])
    recording.add_argument("--file", action="append", default=[])
    recording.set_defaults(handler=cmd_events, events_cmd="record")

    child = add("retro", "离线复盘：只读汇总失败聚类，生成提案草稿或导出团队包", cmd_retro)
    retro_sub = child.add_subparsers(dest="retro_cmd", metavar="<动作>")
    retro_summary = retro_sub.add_parser("summary", help="只读汇总窗口内的失败聚类、工作项与经验统计")
    retro_summary.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    retro_summary.add_argument("--window", type=int, default=30, help="统计最近天数，0 表示全部，默认 30")
    retro_summary.add_argument("--min-count", type=int, default=2, help="聚类最少重复次数，默认 2")
    retro_summary.add_argument("--json", action="store_true", help="输出 JSON")
    retro_summary.set_defaults(handler=cmd_retro, retro_cmd="summary")
    retro_propose = retro_sub.add_parser("propose", help="生成仅供人工审阅的复盘提案草稿，可选写入候选经验")
    retro_propose.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    retro_propose.add_argument("--window", type=int, default=30, help="统计最近天数，0 表示全部，默认 30")
    retro_propose.add_argument("--min-count", type=int, default=2, help="聚类最少重复次数，默认 2")
    retro_propose.add_argument("--out", default="", help="提案草稿路径，默认 .rdflow/local/retro-proposal.md")
    retro_propose.add_argument("--as-asset", default="", help="把最高频聚类写成候选经验编号，状态恒为 candidate")
    retro_propose.add_argument("--evidence", action="append", default=[], help="候选经验的证据文件，可重复")
    retro_propose.set_defaults(handler=cmd_retro, retro_cmd="propose")
    retro_history = retro_sub.add_parser("history", help="只读列出回退提交和被反复修过的文件")
    retro_history.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    retro_history.add_argument("--limit", type=int, default=200, help="最多读多少个提交，默认 200")
    retro_history.add_argument("--min-count", type=int, default=2, help="同一文件至少几次 fix 才列出，默认 2")
    retro_history.add_argument("--json", action="store_true", help="输出 JSON")
    retro_history.set_defaults(handler=cmd_retro, retro_cmd="history")
    retro_export = retro_sub.add_parser("export-pack", help="把已验证经验与可选规则导出为团队共享包")
    retro_export.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    retro_export.add_argument("--out", required=True, help="导出目录")
    retro_export.add_argument("--name", required=True, help="团队包名称，不能与内置技能重名")
    retro_export.add_argument("--version", required=True, help="三段数字版本号，如 1.0.0")
    retro_export.add_argument("--description", default="", help="团队包说明，默认使用通用说明")
    retro_export.add_argument("--include-rules", action="append", default=[], help="要导出的规则文件 glob，可重复")
    retro_export.add_argument("--assets-only", action="store_true", help="只导出已验证经验，不导出规则")
    retro_export.set_defaults(handler=cmd_retro, retro_cmd="export-pack")

    child = add("rules", "核对规则表：每条规则的执行物是否还在；只读", cmd_rules)
    rules_sub = child.add_subparsers(dest="rules_cmd", metavar="<动作>")
    checking_rules = rules_sub.add_parser("check", help="核对规则表")
    checking_rules.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径，默认当前目录所在的 Git 仓库")
    checking_rules.add_argument("--file", default="", help="规则表所在文件，默认 AGENTS.md")
    checking_rules.add_argument("--json", action="store_true", help="输出 JSON")
    checking_rules.set_defaults(handler=cmd_rules, rules_cmd="check")

    add("self-test", "离线自检：流程门、提交格式、技能文件一致性", cmd_self_test)
    return parser


def main(argv: Optional[Sequence[str]] = None, _configure: bool = True) -> int:
    if _configure:
        configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "handler", None):
        parser.print_help()
        return 2
    try:
        return int(args.handler(args))
    except Stop as stop:
        print("没有完成：%s" % stop.message, file=sys.stderr)
        if stop.next_step:
            print("下一步：%s" % stop.next_step, file=sys.stderr)
        return stop.code
    except (OSError, UnicodeError) as exc:
        print("没有完成：%s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
