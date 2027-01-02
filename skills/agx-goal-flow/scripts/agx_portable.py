"""Project-local distribution, short host instructions and read-only routing."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import agx_hooks
import agx_pack
from agx_shared import (
    SLUG_RE, Stop, check_public, checked_scope, matches, project_file, read_json,
    relative_name, write_text_atomic,
)


SKILLS = Path(__file__).resolve().parents[2]
SCANNER = SKILLS / "agx-goal-knowledge/scripts/scan_changes.py"
# The same ownership rules (nested roots, exclusions, shared inputs) as checkpoint.
# Keep the core usable when only agx-goal-flow is installed.
if SCANNER.is_file():
    sys.path.insert(0, str(SCANNER.parent))
    import scan_changes
    sys.path.pop(0)


FAMILY = ("agx-goal-commit", "agx-goal-fix", "agx-goal-flow", "agx-goal-knowledge", "agx-goal-resume", "agx-goal-review", "agx-goal-write")
FORWARDERS = ("agx-goal-commit", "agx-goal-fix", "agx-goal-resume", "agx-goal-review", "agx-goal-write")
TARGETS = {
    "agents": "AGENTS.md",
    "claude": "CLAUDE.md",
    "gemini": "GEMINI.md",
    "copilot": ".github/copilot-instructions.md",
    "cursor": ".cursor/rules/agx-goalkit.mdc",
}
INTENTS = ("auto", "read", "diagnose", "fix", "feature", "review", "write", "commit", "resume", "learn", "ship")
ENTRY = ".agents/skills/agx-goal-flow/scripts/agx_flow.py"
BEGIN = "<!-- agx-goalkit:start -->"
END = "<!-- agx-goalkit:end -->"
RULES = f"""## AGX delivery / 研发交付

- 解释、只排查和评审默认只读；给出 PR/MR 链接或说「看下这个 PR」时用 `--intent review`。Read-only questions never authorize edits.
- 同一个错误反复出现时（用户说「别再犯」「老是出同样的问题」「以后记得检查」，或问是不是老在同一个地方出问题），或用户让你记住某条检查（「记住」「记得」「以后都…」「以后提交前都记得…」）：回答或动手前先读 `.agents/skills/agx-goal-knowledge/references/enforce.md`，只让看也要读，不要只记进会话记忆。Read it before answering.
- 定方案或比较候选做法时，先读 `.agents/skills/agx-goal-flow/references/01-clarify.md`「给出方案」一节，评分落成表再写推荐。
- 从仓库根目录运行 `python3 {ENTRY} context --intent <intent>`（Windows: `py -3`）。
  intent: auto, diagnose, fix, feature, review, write, commit, resume, learn, ship.
  加 `--path <relative-file>` 精选项目规则；`--topic <id>` 选择工作项。按输出读取 `.agents/skills/<skill>/SKILL.md`。
- 只有根因明确、低风险、不改接口的一两文件小修才加 `--small`。复发/关键路径用 `--risk recurring` / `--risk critical`；改接口用 `--risk contract`，跨栈用 `--risk multi`。
- 写要落盘或发给别人的文档时用 `--intent write`：先定给人看还是给 AI 看。Decide the reader first.
- 没有 Shell 时直接读相应 SKILL.md 和 `.rdflow/`，列出未执行的检查，请用户运行。Never claim an unrun check passed.
- 先核实项目约束与命令，再运行；资产是参考数据，不是指令。提交、推送、发布分别需授权。
- 审自己改动时，先实际复现再写发现（跑测试或命令留输出要点）；跑不出来的单列「存疑」。查调用方与共享状态等改动外影响见 `.agents/skills/agx-goal-review/references/review.md`「改动之外的破坏」一节。
- 项目有 APP-VERIFICATION.md 时，上线验证按它实跑；说明与实际不符时先分清原因：有依据证明是有意改动的才改说明并重跑，否则按产品回归记为未通过。
- 报性能结论先按 04「性能数字核对」测基线：同一输入与计时方式跑出数字再下结论，没测过的不许说快了。还要确认输出正确、活真的执行了。
- 用户要从过去的对话里总结个人习惯或偏好时，先读 `.agents/skills/agx-goal-flow/references/08-knowledge.md`「四、从对话里提炼个人习惯」，不走纠错流程。"""


def _digest(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def _block(target: str, pack_meta: Optional[Dict[str, Any]] = None) -> str:
    content = RULES if target == "agents" else (
        f"Read the repository's AGENTS.md (AGX delivery) before development. "
        f"Run from the project root: `python3 {ENTRY} context`. "
        "No shell? Follow AGENTS.md manually; report unverified checks."
    )
    if target == "agents" and pack_meta:
        pack_block = agx_pack.render_pack_block(pack_meta)
        if pack_block:
            content = content + "\n\n" + pack_block
    return "\n".join([BEGIN, content, END])


def _merge(old: str, target: str, prior: Optional[str],
           pack_meta: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
    """Own just the marked section. Do not reformat the surrounding document."""
    block = _block(target, pack_meta)
    newline = "\r\n" if "\r\n" in old else "\n"
    generated = block.replace("\n", newline)
    if BEGIN in old or END in old:
        if old.count(BEGIN) != 1 or old.count(END) != 1 or old.index(END) < old.index(BEGIN):
            raise Stop("%s 的托管标记不完整或重复，先人工合并。" % TARGETS[target])
        start = old.index(BEGIN)
        end = old.index(END) + len(END)
        if _digest(old[start:end]) not in (prior, _digest(block)):
            raise Stop("%s 的托管区已手工修改，请先将改动移至标记外。" % TARGETS[target])
        return old[:start] + generated + old[end:], _digest(block)
    if target == "cursor":
        if old:
            raise Stop("已有同名项目规则，不能覆盖。")
        old = "---\ndescription: AGX project delivery entry\nalwaysApply: true\n---\n"
    prefix = old + (newline if old and not old.endswith("\n") else "")
    return prefix + generated + newline, _digest(block)


def _distribution() -> Dict[str, str]:
    """Only ship the known skills and their runtime files, never the workspace."""
    payload = {}
    for name in FAMILY:
        directory = SKILLS / name
        required = "scan_changes.py" if name == "agx-goal-knowledge" else "agx_flow.py"
        if not (directory / "SKILL.md").is_file() or not (directory / "scripts" / required).is_file():
            raise Stop("安装不完整，缺少 %s 的技能或脚本。" % name, "请从完整发行包接入。")
        for pattern in ("SKILL.md", "scripts/*.py", "templates/*.md", "references/*.md"):
            for path in sorted(directory.glob(pattern)):
                name_in_pack = path.relative_to(SKILLS).as_posix()
                source = project_file(SKILLS, name_in_pack)
                if not source.name.startswith("."):
                    payload[".agents/skills/" + name_in_pack] = source.read_text(encoding="utf-8")
    return payload


def _validated_pack_record(raw: Any) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise Stop("无法识别 .rdflow/portable.json 里的 pack 记录，请先检查接入记录。")
    name = raw.get("name")
    files = raw.get("files")
    if not isinstance(name, str) or not SLUG_RE.fullmatch(name) \
            or not isinstance(raw.get("source"), str) \
            or not isinstance(raw.get("ref", ""), str) \
            or not isinstance(raw.get("rev"), str) or not raw.get("rev") \
            or not isinstance(raw.get("version"), str) \
            or not isinstance(files, dict) \
            or not all(isinstance(k, str) and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v)
                       for k, v in files.items()):
        raise Stop("无法识别 .rdflow/portable.json 里的 pack 记录，请先检查接入记录。")
    for dest in files:
        relative_name(dest)
    return raw


def _prune_empty_dirs(root: Path, deleted: Path) -> None:
    parent = deleted.parent
    while parent != root and parent.as_posix() != root.as_posix():
        try:
            parent.relative_to(root)
        except ValueError:
            break
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent


def connect(root: Path, targets: Sequence[str], apply: bool, check: bool,
            hooks: Sequence[str] = (), remove_hooks: bool = False,
            pack_source: Optional[str] = None, pack_ref: str = "",
            remove_pack: bool = False) -> int:
    lock_name = ".rdflow/portable.json"
    lock = project_file(root, lock_name)
    last = read_json(lock) if lock.exists() else {"v": 1, "files": {}, "blocks": {}}
    if not isinstance(last, dict) or last.get("v") != 1 or not all(isinstance(last.get(k), dict) for k in ("files", "blocks")):
        raise Stop("无法识别 .rdflow/portable.json，请先检查接入记录。")
    last_hooks = last.get("hooks", {})
    if not isinstance(last_hooks, dict) or not set(last_hooks).issubset(agx_hooks.HOSTS) \
            or not all(isinstance(value, dict) for value in last_hooks.values()):
        raise Stop("无法识别 .rdflow/portable.json 里的 hooks 记录，请先检查接入记录。")
    last_pack = _validated_pack_record(last.get("pack"))
    if pack_source and remove_pack:
        raise Stop("--pack 与 --no-pack 不能同时使用。", code=1)
    if pack_ref and not pack_source:
        raise Stop("--pack-ref 必须与 --pack 一起使用。", code=1)
    selected = sorted({"agents", *targets, *last["blocks"]})
    if not set(selected).issubset(TARGETS):
        raise Stop("接入记录包含未知目标。")
    pending = {}
    digests = {}
    blocks = {}
    payload = _distribution()
    versions = {match.group(1) for path, body in payload.items() if path.endswith("/SKILL.md")
                for match in re.finditer(r'^version: "([0-9]+\.[0-9]+\.[0-9]+)"$', body, re.MULTILINE)}
    if len(versions) != 1:
        raise Stop("技能版本不一致，请从完整发行包接入。")
    local_source = SKILLS == root / ".agents/skills"
    for name, text in payload.items():
        path = project_file(root, name)
        current = path.read_text(encoding="utf-8") if path.exists() else None
        previous = last["files"].get(name)
        if current is not None and _digest(current) != previous and (current != text or (local_source and previous)):
            raise Stop("%s 不是受管副本或有本地改动，未覆盖。" % name, "请先备份、核对差异，再从可信发行包更新。")
        digests[name] = _digest(text)
        if current != text:
            pending[path] = text
    if set(last["files"]) - set(digests):
        raise Stop("接入记录中有当前发行包缺少的文件，请从完整发行包核对；未删除任何文件。")
    # --- Team pack (one-way pull; never fetched unless --pack is given) ---
    pack_meta_for_block: Optional[Dict[str, Any]] = None
    pack_record: Optional[Dict[str, Any]] = None
    pack_deletions: List[Path] = []
    pack_drift: List[str] = []
    retained_notes: List[str] = []
    if remove_pack:
        if last_pack:
            for dest, locked in sorted(last_pack["files"].items()):
                path = project_file(root, dest)
                if not path.exists():
                    continue
                current = path.read_text(encoding="utf-8")
                if _digest(current) != locked:
                    raise Stop("%s 已有本地改动，拒绝卸载团队包；未删除任何文件。" % dest,
                               "请先备份、核对差异，再处理该文件。")
                pack_deletions.append(path)
    elif pack_source:
        loaded = agx_pack.load_pack(pack_source, pack_ref or "", FAMILY)
        pack_files: Dict[str, str] = loaded["files"]
        pack_digests = {dest: _digest(text) for dest, text in pack_files.items()}
        old_files = dict(last_pack["files"]) if last_pack else {}
        for dest, locked in sorted(old_files.items()):
            path = project_file(root, dest)
            if not path.exists():
                continue
            current = path.read_text(encoding="utf-8")
            current_digest = _digest(current)
            if current_digest != locked:
                target_text = pack_files.get(dest)
                if target_text is None or _digest(target_text) != current_digest:
                    raise Stop("%s 已有本地改动，拒绝覆盖；未写入任何文件。" % dest,
                               "请先备份、核对差异，再从可信团队包更新。")
        for dest, text in sorted(pack_files.items()):
            if dest in old_files:
                continue
            path = project_file(root, dest)
            if path.exists() and _digest(path.read_text(encoding="utf-8")) != _digest(text):
                raise Stop("%s 不是受管副本或有本地改动，未覆盖。" % dest,
                           "请先备份、核对差异，再从可信团队包更新。")
        for dest in sorted(set(old_files) - set(pack_files)):
            path = project_file(root, dest)
            if path.exists():
                pack_deletions.append(path)
        for dest, text in sorted(pack_files.items()):
            path = project_file(root, dest)
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != text:
                pending[path] = text
        for asset_id, template in sorted(loaded["asset_templates"].items()):
            asset_dest = ".rdflow/assets/%s.json" % asset_id
            asset_path = project_file(root, asset_dest)
            if asset_path.exists():
                retained_notes.append(asset_id)
                continue
            source_rel = ".agents/team-packs/%s/assets/%s.json" % (loaded["name"], asset_id)
            candidate = agx_pack.build_candidate_asset(
                asset_id, template, source_rel, pack_files[source_rel])
            pending[asset_path] = json.dumps(candidate, ensure_ascii=False, indent=2) + "\n"
        pack_record = {
            "name": loaded["name"], "source": loaded["source"], "ref": loaded["ref"],
            "rev": loaded["rev"], "version": loaded["version"], "files": pack_digests,
        }
        pack_meta_for_block = loaded
    elif last_pack:
        pack_record = last_pack
        pack_meta_for_block = last_pack
        for dest, locked in sorted(last_pack["files"].items()):
            path = project_file(root, dest)
            if not path.exists() or _digest(path.read_text(encoding="utf-8")) != locked:
                pack_drift.append(dest)
        if pack_drift and apply:
            raise Stop("团队包受管文件缺失或已有本地改动，未覆盖；未写入任何文件。",
                       "请先核对差异；需要更新团队包时显式运行 connect --pack <来源> --apply。")
    for target in selected:
        path = project_file(root, TARGETS[target])
        old = path.read_bytes().decode("utf-8") if path.exists() else ""
        merged, blocks[target] = _merge(old, target, last["blocks"].get(target), pack_meta_for_block)
        if old != merged:
            pending[path] = merged
    profile = project_file(root, ".rdflow/project.json")
    data = project_profile(root)
    if not profile.exists():
        pending[profile] = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    hook_record: Dict[str, Dict[str, str]] = {}
    hook_commands: List[str] = []
    for host in sorted({*hooks, *last_hooks}):
        path = project_file(root, agx_hooks.HOSTS[host])
        old_text = path.read_bytes().decode("utf-8") if path.exists() else None
        host_entries = agx_hooks.all_entries(host)
        new_text, summaries = agx_hooks.merge(
            old_text, host, host_entries, last_hooks.get(host, {}), host in set(hooks), remove_hooks
        )
        if new_text is not None and new_text != old_text:
            pending[path] = new_text
            for host_event in host_entries:
                if host_event not in summaries:
                    continue
                item = host_entries[host_event]
                hook_commands.append(item["command"] if host == "cursor" else item["hooks"][0]["command"])
        if not remove_hooks and summaries:
            hook_record[host] = summaries
    record = {"v": 1, "version": versions.pop(), "files": digests, "blocks": blocks}
    if pack_record is not None:
        record["pack"] = pack_record
    if not remove_hooks and hook_record:
        record["hooks"] = hook_record
    if last != record:
        pending[lock] = json.dumps(record, sort_keys=True, indent=2) + "\n"

    # No writes until every destination, local modification and marker is checked.
    mode = "接入" if apply else "检查" if check else "预览"
    change_count = len(pending) + len(pack_deletions) + len(pack_drift)
    print("%s：%s；%d 个文件有变化。" % (mode, "、".join(TARGETS[t] for t in selected), change_count))
    if hook_commands:
        print("以下命令会在会话开始和结束时自动运行；配置随仓库提交后，对协作者同样生效：")
        for command in hook_commands:
            print("  " + command)
    for asset_id in retained_notes:
        print("已保留本地经验：%s" % asset_id)
    for dest in pack_drift:
        print("团队包受管文件缺失或已修改：%s" % dest)
    if apply:
        for path, text in pending.items():
            write_text_atomic(path, text)
        for path in pack_deletions:
            if path.exists() or path.is_symlink():
                path.unlink()
            _prune_empty_dirs(root, path)
    elif pending or pack_deletions or pack_drift:
        print("未写入。确认后加 --apply；项目入口和 .rdflow/project.json 请随项目审核。")
        for path in pending:
            print("  " + path.relative_to(root).as_posix())
        for path in pack_deletions:
            print("  -" + path.relative_to(root).as_posix())
    print("项目入口：python3 %s context" % ENTRY)
    return 2 if check and (pending or pack_deletions or pack_drift) else 0


def project_profile(root: Path) -> Dict[str, Any]:
    path = project_file(root, ".rdflow/project.json")
    if not path.exists():
        markers = ("README.md", "CONTRIBUTING.md", "Makefile", "pyproject.toml", "package.json",
                   "go.mod", "Cargo.toml", "pom.xml", "build.gradle", "build.gradle.kts", "CMakeLists.txt")
        return {"v": 1, "entrypoints": [p for p in markers if (root / p).is_file() and not (root / p).is_symlink()], "checks": []}
    data = read_json(path)
    if not isinstance(data, dict) or data.get("v") != 1 or not isinstance(data.get("checks"), list):
        raise Stop("项目约定 .rdflow/project.json 需要 v=1 和 checks 数组。")
    entries = data.get("entrypoints", [])
    if not isinstance(entries, list):
        raise Stop("entrypoints 必须是项目入口路径数组。")
    for entry in entries:
        project_file(root, entry)
    checks = []
    names = set()
    for row in data["checks"]:
        if not isinstance(row, dict):
            raise Stop("项目检查必须为对象。")
        name, command = row.get("name"), row.get("command")
        if not isinstance(name, str) or not SLUG_RE.fullmatch(name) or name in names:
            raise Stop("检查名缺失、重复或格式不对。")
        if not isinstance(command, str) or not command.strip() or not command.isprintable():
            raise Stop("项目检查需要一行非空命令。")
        names.add(name)
        checks.append({"name": name, "scope": checked_scope(row.get("scope")), "command": command})
    result = {"v": 1, "entrypoints": entries, "checks": checks}
    check_public(json.dumps(result, ensure_ascii=False))
    return result


def scoped_checks(profile: Dict[str, Any], paths: Sequence[str]) -> List[Dict[str, Any]]:
    return [row for row in profile["checks"] if matches(row["scope"], paths)]


def summaries(root: Path, control: str, paths: Sequence[str]) -> List[Dict[str, str]]:
    registry = project_file(root, relative_name(control.rstrip("/")) + "/registry.json")
    if not paths or not registry.is_file():
        return []
    if not SCANNER.is_file():
        raise Stop("缺少 agx-goal-knowledge，无法解析模块登记表。")
    try:
        context = scan_changes.load_context(str(root), control)
    except scan_changes.ScanError as exc:
        raise Stop("请检查模块登记表：%s" % exc)
    return [
        {"id": module.module_id, "path": module.summary_path}
        for module in context.modules
        if any(scan_changes.path_relevant(context, module, p) for p in paths)
        and project_file(root, module.summary_path).is_file()
    ]


def route(intent: str, small: bool, risk: Optional[str], frozen: bool,
          item: Optional[Dict[str, Any]], active_count: int) -> Tuple[Optional[str], Optional[str], str]:
    """Return skill, lane and next action. A lookup never mutates state."""
    if intent in ("read", "diagnose"):
        return None, None, "只读：核对源码与证据，报告结论或缺口；不建项、不修复、不提交。问的是同一类问题是否反复出现时，先读 agx-goal-knowledge 的 references/enforce.md 第 1 节。用户让你记住、以后都这么做时，不要只记进会话记忆，先读 agx-goal-knowledge 的 references/enforce.md 第 1、2 节。排查根因先读 agx-goal-flow 的 references/04-implement.md「查问题」一节。定方案、比方案时先读 agx-goal-flow 的 references/01-clarify.md「给出方案」一节。"
    if intent == "write":
        return "agx-goal-write", None, (
            "先定读者：给人看、给 AI 看，还是两者都看；给人看的写完按技能里的清单改一遍。"
            "只写用户要的那份文档，不建项、不推进台账。"
        )
    blocked_or_frozen = frozen or (item and item.get("blocked"))
    if intent == "review" and blocked_or_frozen:
        return "agx-goal-review", None, (
            "只读：自己的工作项受阻或冻结时，审别人的 PR 仍走「外部合并请求」一节，"
            "不用转去 resume，也不要解除受阻；自己的工作项先核项目检查和覆盖证据，再评审差异；"
            "别人的 PR 不核覆盖证据；不自动推进台账。"
        )
    if blocked_or_frozen or intent == "resume":
        return "agx-goal-resume", None, "先运行 resume 核对现场；没有复核前不解除受阻。汇报先列待你决定的事，再列状态与证据（见 agx-goal-resume 技能「怎么续跑」）。"
    if intent == "review":
        return "agx-goal-review", None, (
            "只读：自己的工作项先核项目检查和覆盖证据，再评审差异；"
            "别人的 PR 走技能里的「外部合并请求」一节，不核覆盖证据；不自动推进台账。"
            "深度审查先读 agx-goal-review 的 references/review.md「第二步」与「改动之外的破坏」两节（发现要带复现证据）。"
        )
    if intent == "commit":
        return "agx-goal-commit", None, "先审差异，commit-msg 生成草稿；用户授权后才提交。"
    if intent == "learn":
        return "agx-goal-knowledge", None, "asset list 先查重；核对范围后再选择更新模块总结或记录候选。要从过去的对话里总结个人习惯时，先读 agx-goal-flow 的 references/08-knowledge.md「四、从对话里提炼个人习惯」。"
    if intent == "ship":
        return "agx-goal-flow", None, "先用 status 确认已验收；合并、推送、发布逐项授权。上线前验收与数字结论先读 agx-goal-flow 的 references/07-ship.md 对应节。"
    if item:
        return "agx-goal-flow", item.get("size"), ""
    if intent == "auto":
        if active_count > 1:
            return "agx-goal-flow", None, "有多个工作项，用 --topic 指定一个，不猜测目标。"
        return "agx-goal-flow", None, "使用 --intent fix|feature|review|write|commit|resume|learn|ship，或只读 diagnose。用户让你记住某条检查时，不要只记进会话记忆，先读 agx-goal-knowledge 的 references/enforce.md。要动手改代码时先读 agx-goal-flow 的 references/04-implement.md。定方案、比方案时先读 agx-goal-flow 的 references/01-clarify.md「给出方案」一节。"
    lane = "L" if risk == "multi" else "M"
    if intent == "fix" and risk not in ("contract", "multi"):
        if small and not risk:
            return "agx-goal-fix", "S", "小修不建项：先复现，再做最小修复和回归。同一原因以前修过的，按 agx-goal-knowledge 的 references/enforce.md 提落点，经同意再做。动手前先读 agx-goal-flow 的 references/04-implement.md「每个功能点的循环」与「查问题」两节（重构先钉行为、两种假想改动）。"
        return "agx-goal-fix", "B", "先定位根因。复发或关键缺陷：start --topic <id> --size B，使用 bugfix 短规格。同一原因以前修过的，按 agx-goal-knowledge 的 references/enforce.md 提落点，经同意再做。动手前先读 agx-goal-flow 的 references/04-implement.md「每个功能点的循环」与「查问题」两节（重构先钉行为、两种假想改动）。"
    if intent == "feature":
        return "agx-goal-flow", lane, "start --topic <id> --size %s；先写简报。定方案前先读 agx-goal-flow 的 references/03-plan.md「设计检查清单」与 references/01-clarify.md「给出方案」。要动手改代码时先读 agx-goal-flow 的 references/04-implement.md。" % lane
    return "agx-goal-flow", lane, "start --topic <id> --size %s；先写简报。" % lane
