"""Offline retro: read-only failure clustering, reviewable proposals and verified-only pack export."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import agx_assets
import agx_events
import agx_pack
from agx_portable import FAMILY
from agx_shared import (
    SLUG_RE, Stop, check_public, glob_to_regex, project_file, relative_name, scan_secrets,
    write_text_atomic,
)


_DEFAULT_DESCRIPTION = "Shared team pack exported by agx-goalkit"
_DEFAULT_OUT = ".rdflow/local/retro-proposal.md"
_DEFAULT_EVIDENCE = ".rdflow/events.jsonl"
_CODE_SUGGESTIONS = {
    "gate_failed": "复盘过门失败的根因，补充澄清或台账证据；不得通过放宽或跳过门校验来消除失败。",
    "plan_lint_error": "按 plan 校验提示补齐文档要素，修正占位与缺失章节，保持规格可直接实施。",
    "commit_format_error": "按提交说明格式逐项修正标题、需求条目与 trailer，再重新校验。",
    "coverage_mismatch": "对齐需求、验收条件、任务与验证位置的映射，补齐缺失的覆盖关系。",
    "asset_stale": "重新核验证据与适用范围，过期经验先记录新证据再申请晋级，不得直接恢复引用。",
    "review_finding": "逐条回应审查意见，明确修复或驳回理由，并留下可复核的证据。",
}


def _parse_at(value: Any) -> Optional[dt.datetime]:
    text = str(value or "").strip()
    if not text:
        return None
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed


def _filter_window(events: List[Dict[str, Any]], window_days: int) -> List[Dict[str, Any]]:
    if window_days == 0:
        return list(events)
    cutoff = dt.datetime.now().astimezone() - dt.timedelta(days=window_days)
    kept: List[Dict[str, Any]] = []
    for event in events:
        parsed = _parse_at(event.get("at"))
        if parsed is None or parsed >= cutoff:
            kept.append(event)
    return kept


def _append_unique(row: List[str], value: str, limit: int = 10) -> None:
    text = str(value or "")
    if text and text not in row and len(row) < limit:
        row.append(text)


def _cluster_events(events: List[Dict[str, Any]], min_count: int) -> List[Dict[str, Any]]:
    groups: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for event in events:
        key = (
            str(event.get("source") or ""),
            str(event.get("code") or ""),
            str(event.get("fingerprint") or ""),
        )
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
                "stages": [],
                "files": [],
            }
            groups[key] = group
        group["count"] += 1
        at = str(event.get("at") or "")
        if at > str(group["last_at"] or ""):
            group["last_at"] = at
        _append_unique(group["topics"], event.get("topic") or "")
        _append_unique(group["stages"], event.get("stage") or "")
        for name in event.get("files") or []:
            if len(group["files"]) >= 10:
                break
            _append_unique(group["files"], name)
    clusters = [group for group in groups.values() if int(group["count"]) >= min_count]
    clusters.sort(key=lambda row: (row["count"], row["last_at"], row["fingerprint"]), reverse=True)
    return clusters


def _items_stat(root: Path) -> Dict[str, int]:
    stat = {"total": 0, "done": 0, "blocked": 0, "gate_failures": 0}
    folder = root / ".rdflow" / "items"
    if folder.is_symlink():
        raise Stop("工作项目录不可用。")
    if not folder.is_dir():
        return stat
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        stat["total"] += 1
        if data.get("stage") == "done":
            stat["done"] += 1
        if data.get("blocked"):
            stat["blocked"] += 1
        try:
            stat["gate_failures"] += int(data.get("gate_failures") or 0)
        except (TypeError, ValueError):
            continue
    return stat


def _read_assets(root: Path) -> List[Dict[str, Any]]:
    folder = agx_assets.assets_dir(root)
    if not folder.is_dir():
        return []
    rows: List[Dict[str, Any]] = []
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            raise Stop("经验目录含有不能读取的文件。")
        try:
            rows.append(agx_assets._load(path))  # noqa: SLF001 - shared read-only loader
        except Stop:
            continue
    return rows


def _assets_stat(root: Path) -> Dict[str, int]:
    stat = {"total": 0, "verified": 0, "candidate": 0, "stale": 0, "retired": 0}
    for record in _read_assets(root):
        status = agx_assets.live_status(root, record)
        stat["total"] += 1
        if status in stat:
            stat[status] += 1
        elif record.get("status") in stat:
            stat[str(record.get("status"))] += 1
    return stat


def _collect(root: Path, window_days: int, min_count: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int], Dict[str, int]]:
    if window_days < 0:
        raise Stop("retro --window 不能小于 0。", "0 表示统计全部事件，正数表示最近天数。")
    if min_count < 1:
        raise Stop("retro --min-count 至少是 1。")
    filtered = _filter_window(agx_events.load_events(root), window_days)
    return filtered, _cluster_events(filtered, min_count), _items_stat(root), _assets_stat(root)


_REVERT_RE = re.compile(r"^(Revert\b|revert(\([^)]*\))?!?:)")
_FIX_RE = re.compile(r"^fix(\([^)]*\))?!?:")
_HISTORY_SKIP_PREFIXES = (".cursor/plans/", ".rdflow/")
_HISTORY_SKIP_FILES = ("CHANGELOG.md",)
_DIFF_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")
_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_TRAJECTORY_SCALES = (1, 1000)


def _literal(text: str) -> Any:
    return float(text) if "." in text else int(text)


def _trajectory_candidates(transitions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group files whose numeric literals follow the same trajectory at some scale.

    Generic heuristic only: two files merge when one file records a change
    a -> b and another records a*s -> b*s (s = 1 or 1000) in some commit.
    """
    by_file: Dict[str, List[int]] = {}
    for index, transition in enumerate(transitions):
        by_file.setdefault(str(transition["file"]), []).append(index)
    parent = {name: name for name in by_file}

    def find(name: str) -> str:
        while parent[name] != name:
            parent[name] = parent[parent[name]]
            name = parent[name]
        return name

    names = sorted(by_file)
    for position, first in enumerate(names):
        for second in names[position + 1:]:
            merged = False
            for left in by_file[first]:
                for right in by_file[second]:
                    a, b = transitions[left], transitions[right]
                    for scale in _TRAJECTORY_SCALES:
                        if b["from"] == a["from"] * scale and b["to"] == a["to"] * scale:
                            merged = True
                            break
                    if merged:
                        break
                if merged:
                    break
            if merged:
                parent[find(second)] = find(first)
    groups: Dict[str, List[str]] = {}
    for name in names:
        groups.setdefault(find(name), []).append(name)
    def _matches(left: Dict[str, Any], right: Dict[str, Any]) -> bool:
        return any(
            (right["from"] == left["from"] * scale and right["to"] == left["to"] * scale)
            or (left["from"] == right["from"] * scale and left["to"] == right["to"] * scale)
            for scale in _TRAJECTORY_SCALES
        )

    candidates: List[Dict[str, Any]] = []
    for members in groups.values():
        if len(members) < 2:
            continue
        member_set = set(members)
        entries = [
            transition for transition in transitions
            if transition["file"] in member_set
            and any(
                other["file"] != transition["file"] and _matches(transition, other)
                for other in transitions
                if other["file"] in member_set
            )
        ]
        if len(entries) < 2:
            continue
        entries.sort(key=lambda row: (row["seq"], str(row["file"])))
        candidates.append({
            "files": sorted(members),
            "commits": [
                {"sha": row["sha"], "file": row["file"], "from": row["from"], "to": row["to"]}
                for row in entries
            ],
        })
    candidates.sort(key=lambda row: (-len(row["commits"]), row["files"]))
    return candidates


def parse_history(log_text: str, min_count: int = 2) -> Dict[str, Any]:
    """Parse `git log --pretty=format:%x01%h%x09%s -p -U0` (or legacy --name-only). Lists leads, judges nothing."""
    scanned = 0
    reverts: List[Dict[str, str]] = []
    files: Dict[str, List[str]] = {}
    transitions: List[Dict[str, Any]] = []
    blocks = log_text.split("\x01")
    for block_index, block in enumerate(blocks):
        lines = [line for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        sha, _, subject = lines[0].partition("\t")
        scanned += 1
        if _REVERT_RE.match(subject):
            reverts.append({"sha": sha, "subject": subject})
        is_fix = bool(_FIX_RE.match(subject))
        touched: Dict[str, Dict[str, set]] = {}
        current = ""
        seen_diff = False
        for line in lines[1:]:
            diff = _DIFF_RE.match(line)
            if diff:
                seen_diff = True
                name = diff.group(2).strip()
                if name.startswith(_HISTORY_SKIP_PREFIXES) or name in _HISTORY_SKIP_FILES:
                    current = ""
                else:
                    current = name
                    touched.setdefault(current, {"old": set(), "new": set()})
                continue
            if current and line.startswith("-") and not line.startswith("--- "):
                touched[current]["old"].update(_literal(v) for v in _NUMBER_RE.findall(line[1:]))
            elif current and line.startswith("+") and not line.startswith("+++ "):
                touched[current]["new"].update(_literal(v) for v in _NUMBER_RE.findall(line[1:]))
            elif not seen_diff and not current and not line.startswith((" ", "@", "index ", "diff --git")):
                # Legacy --name-only output: a bare relative path per line.
                name = line.strip()
                if name and not name.startswith(_HISTORY_SKIP_PREFIXES) and name not in _HISTORY_SKIP_FILES:
                    if not line.startswith(("-", "+", "\\")):
                        touched.setdefault(name, {"old": set(), "new": set()})
        if is_fix:
            for name in touched:
                files.setdefault(name, []).append(sha)
        for name, values in touched.items():
            for before in sorted(values["old"], key=lambda v: (str(type(v)), v)):
                for after in sorted(values["new"], key=lambda v: (str(type(v)), v)):
                    if before != after:
                        transitions.append({
                            "seq": -block_index, "sha": sha, "file": name,
                            "from": before, "to": after,
                        })
    repeated = [
        {"file": name, "count": len(shas), "commits": shas[:10]}
        for name, shas in files.items() if len(shas) >= min_count
    ]
    repeated.sort(key=lambda row: (-row["count"], row["file"]))
    return {
        "v": 1, "commits_scanned": scanned, "reverts": reverts,
        "repeat_fix_files": repeated,
        "trajectory_candidates": _trajectory_candidates(transitions),
    }


def history_retro(log_text: str, cfg: Dict[str, Any], min_count: int = 2, as_json: bool = False) -> int:
    report = parse_history(log_text, min_count)
    banned = cfg.get("banned_words") or []
    for row in report["reverts"]:
        row["subject"] = agx_events.sanitize_line(row["subject"], banned)
    if as_json:
        print(json.dumps(report, ensure_ascii=False))
        return 0
    print("扫描提交：%d 个（不含合并提交）。" % report["commits_scanned"])
    print("回退提交：%d 个。" % len(report["reverts"]))
    for row in report["reverts"]:
        print("  %s %s" % (row["sha"], row["subject"]))
    print("反复修过的文件（至少 %d 次 fix 提交）：%d 个。" % (min_count, len(report["repeat_fix_files"])))
    for row in report["repeat_fix_files"]:
        print("  %s  %d 次  %s" % (row["file"], row["count"], " ".join(row["commits"])))
    print("跨文件数值轨迹候选类（同一数值在不同文件先后出现增减，含 ×1000 缩放对应）：%d 组。" % len(report["trajectory_candidates"]))
    for group in report["trajectory_candidates"]:
        print("  文件：%s" % "、".join(group["files"]))
        for row in group["commits"]:
            print("    %s %s %s -> %s" % (row["sha"], row["file"], row["from"], row["to"]))
    print("这里只是线索。哪些算同一类错误，要读提交正文、审查意见和规则文件后判断。")
    return 0


def summary_retro(root: Path, window_days: int = 30, min_count: int = 2, as_json: bool = False) -> int:
    filtered, clusters, items_stat, assets_stat = _collect(root, window_days, min_count)
    if as_json:
        payload = {
            "v": 1,
            "window_days": window_days,
            "min_count": min_count,
            "events_total": len(filtered),
            "clusters": clusters,
            "items": items_stat,
            "assets": assets_stat,
        }
        print(json.dumps(payload, ensure_ascii=False))
        return 0
    print("复盘窗口：最近 %d 天（0 表示全部），高频聚类最少 %d 次。" % (window_days, min_count))
    print("窗口内事件：%d 条；高频聚类：%d 个。" % (len(filtered), len(clusters)))
    for cluster in clusters:
        print(
            "%s %s %s count=%d last=%s %s"
            % (
                cluster["source"], cluster["code"], cluster["fingerprint"],
                cluster["count"], cluster["last_at"], cluster["sample_summary"],
            )
        )
    if not clusters:
        print("没有达到阈值的失败聚类。")
    print(
        "工作项：总数 %d，已完成 %d，受阻 %d，过门失败共 %d 次。"
        % (items_stat["total"], items_stat["done"], items_stat["blocked"], items_stat["gate_failures"])
    )
    print(
        "经验：总数 %d，已验证 %d，候选 %d，已过期 %d，已退役 %d。"
        % (
            assets_stat["total"], assets_stat["verified"], assets_stat["candidate"],
            assets_stat["stale"], assets_stat["retired"],
        )
    )
    return 0


def _protected_out(root: Path, out_path: str) -> Tuple[Path, str]:
    name = relative_name(out_path)
    lower = name.lower()
    if (
        lower == ".git" or lower.startswith(".git/")
        or lower == "skills" or lower.startswith("skills/")
        or lower == ".rdflow/config.json"
        or lower == ".rdflow/items" or lower.startswith(".rdflow/items/")
        or lower == ".rdflow/assets" or lower.startswith(".rdflow/assets/")
    ):
        raise Stop("复盘提案不能写入受保护的路径：%s。" % name, "请改到仓库内其它可审阅位置，或使用默认的 %s。" % _DEFAULT_OUT)
    return project_file(root, name), name


def _is_local_ref(name: str) -> bool:
    lower = name.lower()
    return lower == ".rdflow/local" or lower.startswith(".rdflow/local/")


def _markdown_table_cell(text: Any) -> str:
    return str(text or "").replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _proposal_text(
    root: Path, cfg: Dict[str, Any], window_days: int, min_count: int,
    filtered: List[Dict[str, Any]], clusters: List[Dict[str, Any]],
    items_stat: Dict[str, int], assets_stat: Dict[str, int], as_asset: str,
) -> str:
    banned = cfg.get("banned_words") or [] if isinstance(cfg, dict) else []
    lines = [
        "# 离线复盘提案草稿",
        "",
        "> 仅供人工审阅，未自动修改源码、技能正文或流程门校验逻辑；任何改写均不得弱化过门校验。",
        "",
        "## 概览",
        "",
        "- 统计窗口：`%s` 天（0 表示全部），最少重复：`%d` 次。" % (window_days, min_count),
        "- 窗口内失败事件：`%d` 条；高频聚类：`%d` 个。" % (len(filtered), len(clusters)),
        "- 工作项：总数 `%d`，已完成 `%d`，受阻 `%d`，过门失败共 `%d` 次。"
        % (items_stat["total"], items_stat["done"], items_stat["blocked"], items_stat["gate_failures"]),
        "- 经验：总数 `%d`，已验证 `%d`，候选 `%d`，已过期 `%d`，已退役 `%d`。"
        % (assets_stat["total"], assets_stat["verified"], assets_stat["candidate"], assets_stat["stale"], assets_stat["retired"]),
        "",
        "## 高频失败聚类",
        "",
    ]
    if clusters:
        lines.append("| 来源 | 代码 | 指纹 | 次数 | 最近时间 | 样例摘要 |")
        lines.append("| --- | --- | --- | ---: | --- | --- |")
        for cluster in clusters:
            sample = agx_events.sanitize_line(str(cluster.get("sample_summary") or ""), banned)
            lines.append(
                "| %s | %s | %s | %d | %s | %s |"
                % (
                    _markdown_table_cell(cluster["source"]), _markdown_table_cell(cluster["code"]),
                    _markdown_table_cell(cluster["fingerprint"]), int(cluster["count"]),
                    _markdown_table_cell(cluster["last_at"]), _markdown_table_cell(sample),
                )
            )
    else:
        lines.append("本次窗口内没有达到阈值的重复失败聚类。")
    lines.extend(["", "## 按代码分类的改进建议草稿", ""])
    if clusters:
        by_code: Dict[str, List[Dict[str, Any]]] = {}
        for cluster in clusters:
            by_code.setdefault(str(cluster["code"]), []).append(cluster)
        for code in sorted(by_code):
            lines.append("### `%s`" % code)
            lines.append("")
            suggestion = _CODE_SUGGESTIONS.get(code, "结合样例摘要与涉及文件定位根因，补测试或证据后再决定改动；不得弱化过门校验。")
            lines.append("- 建议：%s" % suggestion)
            for cluster in by_code[code]:
                sample = agx_events.sanitize_line(str(cluster.get("sample_summary") or ""), banned)
                detail = "- 指纹 `%s`：重复 `%d` 次，最近 `%s`，样例：%s" % (
                    cluster["fingerprint"], int(cluster["count"]), cluster["last_at"] or "-", sample or "-",
                )
                if cluster.get("topics"):
                    detail += "；工作项：" + "、".join("`%s`" % item for item in cluster["topics"])
                if cluster.get("stages"):
                    detail += "；阶段：" + "、".join("`%s`" % item for item in cluster["stages"])
                if cluster.get("files"):
                    detail += "；文件：" + "、".join("`%s`" % item for item in cluster["files"])
                lines.append(detail)
            lines.append("")
    else:
        lines.append("- 暂无建议：没有达到阈值的聚类时，不生成针对性的代码或技能改动建议。")
        lines.append("")
    lines.extend(["## 落点选择", ""])
    if clusters:
        lines.append("按 structure、check、test、text 的顺序选能做到的最高一层，做法见 agx-goal-knowledge 的 references/enforce.md。")
        lines.append("")
        lines.append("| 指纹 | 选定层级 | 执行物 | 为什么不能更高 |")
        lines.append("| --- | --- | --- | --- |")
        for cluster in clusters:
            lines.append("| %s |  |  |  |" % _markdown_table_cell(cluster["fingerprint"]))
    else:
        lines.append("暂无：没有达到阈值的聚类。")
    lines.append("")
    lines.extend([
        "## 建议执行的沉淀命令",
        "",
        "以下命令仅供人工审阅后选择执行；复盘不会自动执行晋级，也不会自动改写源码或技能正文：",
        "",
        "```bash",
        "python3 scripts/agx_flow.py asset record --id <经验编号> --kind rule --scope \"<路径通配符>\" --summary \"<一句话经验>\" --why \"<原因>\" --evidence <证据文件> --incident",
        "python3 scripts/agx_flow.py asset promote --id <经验编号> --reviewer <审核人> --run \"<验证命令>\"  # 人工审核后执行",
        "```",
        "",
    ])
    if as_asset:
        lines.extend([
            "本次已按要求生成候选经验 `%s`（状态保持 `candidate`）。" % as_asset,
            "请人工审核证据与范围后，如需晋级请运行 `asset promote`；复盘不会自动晋级为 `verified`。",
            "",
        ])
    lines.append("再次提醒：任何后续改写都必须保留过门校验强度，并以可复核的测试或证据收口。")
    lines.append("")
    return "\n".join(lines)


def propose_retro(
    root: Path, cfg: Dict[str, Any], window_days: int = 30, min_count: int = 2,
    out_path: str = "", as_asset: str = "", evidence: Sequence[str] = (),
) -> int:
    explicit_out = str(out_path or "").strip()
    if explicit_out:
        dest, out_name = _protected_out(root, explicit_out)
    else:
        dest, out_name = project_file(root, _DEFAULT_OUT), _DEFAULT_OUT
    filtered, clusters, items_stat, assets_stat = _collect(root, window_days, min_count)
    if as_asset and not clusters:
        raise Stop("没有达到阈值的失败聚类，不能据此生成候选经验。", "先运行 retro summary 查看聚类，或降低 --min-count。")
    text = _proposal_text(root, cfg, window_days, min_count, filtered, clusters, items_stat, assets_stat, as_asset)
    write_text_atomic(dest, text)
    print("已写出复盘提案草稿：%s" % out_name)
    if as_asset:
        refs = [str(item) for item in (evidence or ()) if str(item).strip()]
        if not refs:
            if explicit_out and not _is_local_ref(out_name):
                refs = [out_name]
            elif (root / _DEFAULT_EVIDENCE).is_file():
                refs = [_DEFAULT_EVIDENCE]
            else:
                raise Stop("找不到可作为证据的事件台账。", "请先产生失败事件，或显式传入 --evidence <仓库内文件>。")
        top = clusters[0]
        banned = cfg.get("banned_words") or [] if isinstance(cfg, dict) else []
        summary = agx_events.sanitize_line(str(top.get("sample_summary") or ""), banned)
        scope: List[str] = []
        for candidate in top.get("files") or []:
            try:
                scope = agx_assets.checked_scope([str(candidate)])
                break
            except Stop:
                continue
        if not scope:
            scope = ["**"]
        args = argparse.Namespace(
            id=as_asset,
            kind="rule",
            scope=scope,
            summary=("复盘聚类 %s（%s/%s）重复 %d 次：%s" % (
                top.get("fingerprint") or "-", top.get("source") or "-", top.get("code") or "-",
                int(top.get("count") or 0), summary,
            ))[:240],
            why="离线复盘聚类显示该失败重复出现，需人工审阅后决定是否沉淀为规则；本提案未自动修改源码、技能正文或流程门校验逻辑。",
            evidence=refs,
            incident=True,
            topic="",
        )
        agx_assets.record_asset(root, args, banned, lambda topic: (root / ".rdflow" / "items" / ("%s.json" % topic)).is_file())
        print("已生成候选经验：%s（状态 candidate，未自动晋级）。请人工审核后再运行 asset promote。" % as_asset)
    return 0


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _resolved_out(root: Path, out_dir: str) -> Path:
    raw = str(out_dir or "").strip()
    if not raw:
        raise Stop("retro export-pack 需要 --out 指定导出目录。")
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    if candidate.is_symlink():
        raise Stop("导出目录不能是符号链接。")
    resolved = candidate.resolve()
    root_resolved = root.resolve()
    if resolved == root_resolved or resolved == (root_resolved / ".git") or resolved == (root_resolved / "skills"):
        raise Stop("导出目录不能指向仓库自身或受保护目录。")
    if _is_within(resolved, root_resolved / ".git") or _is_within(resolved, root_resolved / "skills"):
        raise Stop("导出目录不能位于仓库的 .git/ 或 skills/ 目录内。")
    ancestor = candidate.absolute()
    prefix = root.absolute()
    if _is_within(ancestor, prefix):
        current = prefix
        try:
            rel = ancestor.relative_to(prefix)
        except ValueError:
            rel = ancestor
        for part in rel.parts:
            current = current / part
            if current.is_symlink():
                raise Stop("导出目录路径含符号链接，拒绝写出。")
    if resolved.exists() and not resolved.is_dir():
        raise Stop("导出目录已存在且不是目录。")
    if resolved.is_dir():
        for path in resolved.rglob("*"):
            if path.is_symlink():
                raise Stop("导出目录已有内容含符号链接，拒绝写出。")
    return resolved


def _check_blocked(text: str, banned: Sequence[str], label: str) -> None:
    if scan_secrets(text):
        raise Stop("导出内容含疑似密钥（%s），拒绝导出。" % label, code=3)
    try:
        check_public(text, banned)
    except Stop as exc:
        raise Stop("导出内容含疑似密钥或禁用信息（%s），拒绝导出。" % label, code=3)


def _collect_rules(root: Path, include_rules: Sequence[str]) -> List[Tuple[str, str]]:
    rules: Dict[str, str] = {}
    for pattern in include_rules or ():
        raw = str(pattern or "").strip()
        if not raw:
            continue
        regex = glob_to_regex(raw)
        for path in sorted(root.rglob("*.md")):
            if any(part.is_symlink() for part in path.parents if _is_within(part, root)):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                continue
            lower = rel.lower()
            if lower.startswith(".git/") or lower.startswith(".rdflow/local/") or lower.startswith(".agents/") or "/.git/" in lower:
                continue
            if not regex.match(rel):
                continue
            name = path.name
            if not agx_pack.RULE_FILE_RE.fullmatch(name):
                raise Stop("规则文件名不符合团队包要求：%s。" % rel)
            if name in rules:
                try:
                    existing = rules[name]
                except KeyError:
                    existing = ""
                if existing != path.read_text(encoding="utf-8"):
                    raise Stop("多个规则文件重名冲突：%s。" % name)
                continue
            rules[name] = path.read_text(encoding="utf-8")
    return [(name, rules[name]) for name in sorted(rules)]


def export_pack(
    root: Path, cfg: Dict[str, Any], out_dir: str, name: str, version: str,
    description: str = "", include_rules: Sequence[str] = (), assets_only: bool = False,
) -> int:
    pack_name = str(name or "").strip()
    if not SLUG_RE.fullmatch(pack_name) or pack_name == "agx" or pack_name in FAMILY:
        raise Stop("团队包名称不对：只能用小写字母、数字、点、横线、下划线，且不能与内置技能重名。")
    pack_version = str(version or "").strip()
    if not agx_pack.SEMVER_RE.fullmatch(pack_version):
        raise Stop("团队包版本需要是三段数字版本号。")
    pack_description = str(description or "").strip()
    if not pack_description:
        pack_description = _DEFAULT_DESCRIPTION
    if "\n" in pack_description or "\r" in pack_description:
        raise Stop("团队包 description 需要是非空单行字符串。")
    dest = _resolved_out(root, out_dir)
    banned = cfg.get("banned_words") or [] if isinstance(cfg, dict) else []

    templates: Dict[str, Dict[str, Any]] = {}
    for record in _read_assets(root):
        if agx_assets.live_status(root, record) != "verified":
            continue
        asset_id = str(record.get("id") or "")
        templates[asset_id] = agx_pack.validate_asset_template(asset_id, record)
    ordered_assets = [templates[asset_id] for asset_id in sorted(templates)]

    rule_rows: List[Tuple[str, str]] = []
    if not assets_only and include_rules:
        rule_rows = _collect_rules(root, include_rules)

    if not ordered_assets and not rule_rows:
        raise Stop("没有可导出的已验证经验或规则。", "先晋级经验为 verified，或传入 --include-rules 匹配仓库内的 Markdown 规则。")

    for template in ordered_assets:
        payload = "\n".join(str(template.get(field) or "") for field in ("summary", "why")) + "\n" + "\n".join(template.get("scope") or [])
        _check_blocked(payload, banned, "经验 %s" % template["id"])
    for rule_name, rule_text in rule_rows:
        _check_blocked(rule_text, banned, "规则 %s" % rule_name)

    dest.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink():
        raise Stop("导出目录不能是符号链接。")
    if ordered_assets:
        assets_folder = dest / "assets"
        assets_folder.mkdir(parents=True, exist_ok=True)
        if assets_folder.is_symlink():
            raise Stop("导出目录路径含符号链接，拒绝写出。")
        for template in ordered_assets:
            target = assets_folder / ("%s.json" % template["id"])
            if target.is_symlink():
                raise Stop("导出目录已有内容含符号链接，拒绝写出。")
            write_text_atomic(target, json.dumps(template, ensure_ascii=False, indent=2) + "\n")
    if rule_rows:
        rules_folder = dest / "rules"
        rules_folder.mkdir(parents=True, exist_ok=True)
        if rules_folder.is_symlink():
            raise Stop("导出目录路径含符号链接，拒绝写出。")
        for rule_name, rule_text in rule_rows:
            target = rules_folder / rule_name
            if target.is_symlink():
                raise Stop("导出目录已有内容含符号链接，拒绝写出。")
            write_text_atomic(target, rule_text)
    pack = {
        "v": 1,
        "name": pack_name,
        "version": pack_version,
        "description": pack_description,
        "skills": [],
        "rules": [rule_name for rule_name, _text in rule_rows],
        "assets": [str(template["id"]) for template in ordered_assets],
    }
    pack_target = dest / "pack.json"
    if pack_target.is_symlink():
        raise Stop("导出目录已有内容含符号链接，拒绝写出。")
    write_text_atomic(pack_target, json.dumps(pack, ensure_ascii=False, indent=2) + "\n")
    print("已导出团队包：%s %s（经验 %d 条，规则 %d 条）→ %s" % (
        pack_name, pack_version, len(ordered_assets), len(rule_rows), dest,
    ))
    return 0
