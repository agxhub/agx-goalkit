"""Team pack loading: one-way pull of shared skills, rules and candidate lessons.

Standard library only. Git sources are cloned with the local ``git``
executable into a temporary directory; this module never imports a network
library and never pushes anywhere.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import agx_assets
from agx_shared import (
    SLUG_RE, Stop, checked_scope, matches, now_iso, project_file, read_json,
    relative_name, scan_secrets,
)


SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
RULE_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9_.\-]*\.md$")
GIT_URL_PREFIXES = ("https://", "http://", "ssh://", "git@", "file://")


def is_git_source(source: str) -> bool:
    text = (source or "").strip()
    return bool(text) and (text.startswith(GIT_URL_PREFIXES) or text.endswith(".git"))


def _run_git(args: Sequence[str], cwd: Optional[Path] = None) -> Any:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        done = subprocess.run(
            ["git", *args], cwd=str(cwd) if cwd else None,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            check=False, env=env,
        )
    except (FileNotFoundError, NotADirectoryError):
        raise Stop("找不到本机 git，无法读取 Git 团队包。", "请安装 git 后重试，或改用本地目录。")
    return done


def _git_rev(directory: Path) -> str:
    done = _run_git(["-C", str(directory), "rev-parse", "HEAD"])
    if done.returncode == 0:
        rev = (done.stdout or "").strip()
        if rev:
            return rev
    return "local"


def _normalize(text: str) -> str:
    return text.replace("\r\n", "\n")


def _check_secret(text: str) -> None:
    if scan_secrets(text):
        raise Stop("团队包内发现疑似密钥，拒绝接入。", code=3)


def _read_text_no_symlink(path: Path, base: Path) -> str:
    # Check every component from base down to the file itself; ancestors
    # above base (e.g. /tmp on some systems) are not the package's concern.
    try:
        rel = path.relative_to(base)
    except ValueError:
        raise Stop("团队包文件路径越界，拒绝接入。")
    current = base
    if current.is_symlink():
        raise Stop("团队包内含符号链接，拒绝接入。")
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            raise Stop("团队包内含符号链接，拒绝接入。")
    if not path.is_file():
        raise Stop("团队包缺少声明的文件。")
    text = _normalize(path.read_text(encoding="utf-8"))
    _check_secret(text)
    return text


def parse_rule_scope(text: str) -> List[str]:
    """Read the optional ``scope`` list from top YAML frontmatter."""
    normalized = _normalize(text)
    if not normalized.startswith("---\n"):
        return []
    rest = normalized[4:]
    end = rest.find("\n---\n")
    if end < 0:
        # Closing marker at EOF without trailing newline.
        if rest.rstrip("\n").endswith("\n---"):
            front = rest.rstrip("\n")[: -len("\n---")]
        else:
            return []
    else:
        front = rest[:end]
    lines = front.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith("scope:"):
            continue
        value = stripped[len("scope:"):].strip()
        if value:
            if value.startswith("["):
                try:
                    parsed = json.loads(value)
                except ValueError:
                    inner = value.strip("[]")
                    parsed = [item.strip().strip("\"'") for item in inner.split(",") if item.strip()]
                if isinstance(parsed, list):
                    return [str(item) for item in parsed if str(item).strip()]
                return []
            return [value.strip("\"'")]
        found: List[str] = []
        for follow in lines[index + 1:]:
            item = follow.strip()
            if item.startswith("-"):
                found.append(item[1:].strip().strip("\"'"))
            elif item and not follow.startswith((" ", "\t")):
                break
        return [item for item in found if item]
    return []


def validate_asset_template(asset_id: str, data: Any) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise Stop("团队经验模板结构不对。")
    if "id" in data and data.get("id") != asset_id:
        raise Stop("团队经验模板的 id 与文件名不一致。")
    kind = data.get("kind")
    if kind not in agx_assets.KINDS:
        raise Stop("团队经验模板的 kind 不对。")
    scope = checked_scope(data.get("scope"))
    summary = data.get("summary")
    why = data.get("why")
    if not isinstance(summary, str) or not summary.strip():
        raise Stop("团队经验模板缺少 summary。")
    if not isinstance(why, str) or not why.strip():
        raise Stop("团队经验模板缺少 why。")
    incident = data.get("incident", False)
    if not isinstance(incident, bool):
        raise Stop("团队经验模板的 incident 必须是布尔值。")
    return {
        "v": 1, "id": asset_id, "kind": kind, "scope": scope,
        "summary": summary.strip(), "why": why.strip(), "incident": incident,
    }


def build_candidate_asset(asset_id: str, template: Dict[str, Any],
                          source_copy_rel: str, source_copy_text: str) -> Dict[str, Any]:
    validated = validate_asset_template(asset_id, template)
    digest = hashlib.sha256(_normalize(source_copy_text).encode("utf-8")).hexdigest()
    return {
        "v": 1, "id": asset_id, "kind": validated["kind"], "scope": validated["scope"],
        "summary": validated["summary"], "why": validated["why"], "topic": "",
        "incident": validated["incident"],
        "evidence": [{"ref": source_copy_rel, "sha256": digest}],
        "status": "candidate", "created_at": now_iso(), "updated_at": now_iso(),
    }


def _is_allowed_skill_file(rel_posix: str) -> bool:
    if rel_posix == "SKILL.md":
        return True
    parts = rel_posix.split("/")
    if len(parts) == 2 and parts[0] in ("references", "templates") and parts[1].endswith(".md"):
        return True
    if len(parts) == 2 and parts[0] == "scripts" and parts[1].endswith(".py"):
        return True
    return False


def _read_pack_dir(base: Path, source: str, ref: str, rev: str,
                     builtin_skills: Sequence[str]) -> Dict[str, Any]:
    if base.is_symlink() or not base.is_dir():
        raise Stop("团队包来源不是可读目录。")
    pack_path = base / "pack.json"
    if pack_path.is_symlink() or not pack_path.is_file():
        raise Stop("团队包缺少 pack.json。")
    pack_text = _read_text_no_symlink(pack_path, base)
    try:
        meta = json.loads(pack_text)
    except ValueError:
        raise Stop("团队包的 pack.json 不是有效 JSON。")
    if not isinstance(meta, dict) or meta.get("v") != 1:
        raise Stop("团队包的 pack.json 需要 v=1。")
    name = meta.get("name")
    if not isinstance(name, str) or not SLUG_RE.fullmatch(name) or name == "agx":
        raise Stop("团队包名称不对。")
    builtin = set(builtin_skills)
    if name in builtin:
        raise Stop("团队包名称与内置技能重名。")
    version = meta.get("version")
    if not isinstance(version, str) or not SEMVER_RE.fullmatch(version):
        raise Stop("团队包版本需要是三段数字版本号。")
    description = meta.get("description")
    if not isinstance(description, str) or not description.strip() or "\n" in description.strip():
        raise Stop("团队包 description 需要是非空单行字符串。")
    skills = meta.get("skills", [])
    rules = meta.get("rules", [])
    assets = meta.get("assets", [])
    for label, value in (("skills", skills), ("rules", rules), ("assets", assets)):
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise Stop("团队包的 %s 必须是字符串数组。" % label)
        if len(set(value)) != len(value):
            raise Stop("团队包的 %s 有重复项。" % label)
    for skill in skills:
        if not SLUG_RE.fullmatch(skill):
            raise Stop("团队包技能名不对：%s" % skill)
        if skill in builtin:
            raise Stop("团队包技能 %s 与内置技能重名。" % skill)
    for rule in rules:
        if not RULE_FILE_RE.fullmatch(rule):
            raise Stop("团队包规则名不对：%s" % rule)
    for asset_id in assets:
        if not SLUG_RE.fullmatch(asset_id):
            raise Stop("团队经验模板名不对：%s" % asset_id)

    files: Dict[str, str] = {}
    asset_templates: Dict[str, Dict[str, Any]] = {}

    for skill in skills:
        skill_dir = base / "skills" / skill
        if skill_dir.is_symlink() or not skill_dir.is_dir():
            raise Stop("团队包缺少技能目录：%s" % skill)
        skill_md = skill_dir / "SKILL.md"
        if skill_md.is_symlink() or not skill_md.is_file():
            raise Stop("团队技能 %s 缺少 SKILL.md。" % skill)
        for path in sorted(skill_dir.rglob("*")):
            rel = path.relative_to(skill_dir).as_posix()
            if any(part.startswith(".") for part in rel.split("/")):
                continue
            if path.is_symlink():
                raise Stop("团队包内含符号链接，拒绝接入。")
            if path.is_dir():
                continue
            if not path.is_file():
                continue
            if not _is_allowed_skill_file(rel):
                continue
            text = _read_text_no_symlink(path, base)
            dest = ".agents/skills/team/%s/%s/%s" % (name, skill, rel)
            relative_name(dest)
            files[dest] = text

    for rule in rules:
        path = base / "rules" / rule
        if path.is_symlink() or not path.is_file():
            raise Stop("团队包缺少规则文件：%s" % rule)
        text = _read_text_no_symlink(path, base)
        dest = ".agents/rules/team/%s/%s" % (name, rule)
        relative_name(dest)
        files[dest] = text

    for asset_id in assets:
        path = base / "assets" / ("%s.json" % asset_id)
        if path.is_symlink() or not path.is_file():
            raise Stop("团队包缺少经验模板：%s" % asset_id)
        text = _read_text_no_symlink(path, base)
        try:
            parsed = json.loads(text)
        except ValueError:
            raise Stop("团队经验模板不是有效 JSON。")
        asset_templates[asset_id] = validate_asset_template(asset_id, parsed)
        dest = ".agents/team-packs/%s/assets/%s.json" % (name, asset_id)
        relative_name(dest)
        files[dest] = text

    return {
        "name": name, "version": version, "description": description.strip(),
        "source": source, "ref": ref or "", "rev": rev,
        "skills": list(skills), "rules": list(rules), "assets": list(assets),
        "files": files, "asset_templates": asset_templates,
    }


def _clone_into(source: str, ref: str, temp_root: Path) -> Path:
    clone_dir = temp_root / "clone"
    if ref:
        done = _run_git(["clone", "--quiet", "--depth", "1", "--branch", ref, "--", source, str(clone_dir)])
        if done.returncode != 0:
            # Branch/tags work with --branch; a full commit SHA needs a full clone.
            done = _run_git(["clone", "--quiet", "--", source, str(clone_dir)])
            if done.returncode != 0:
                raise Stop("无法从团队包来源拉取指定版本。", "请核对来源地址与 --pack-ref 后重试。")
            done = _run_git(["-C", str(clone_dir), "checkout", "--quiet", "--detach", ref])
            if done.returncode != 0:
                raise Stop("无法检出团队包指定的版本。", "请核对 --pack-ref 是分支、标签或提交号。")
    else:
        done = _run_git(["clone", "--quiet", "--depth", "1", "--", source, str(clone_dir)])
        if done.returncode != 0:
            raise Stop("无法从团队包来源拉取。", "请核对来源地址后重试，或改用本地目录。")
    return clone_dir


def _local_path_from_source(source: str) -> Optional[Path]:
    if source.startswith("file://"):
        rest = source[len("file://"):]
        # file:///abs/path -> /abs/path ; file://rel/path -> rel/path
        if rest.startswith("/") and not rest.startswith("//"):
            return Path(rest)
        if rest.startswith("localhost/"):
            return Path("/" + rest[len("localhost/"):])
        return Path(rest)
    candidate = Path(source).expanduser()
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    return candidate


def load_pack(source: str, ref: str, builtin_skills: Sequence[str]) -> Dict[str, Any]:
    """Return validated pack content; file texts are read before any temp clone is removed."""
    ref = (ref or "").strip()
    text_source = (source or "").strip()
    if not text_source:
        raise Stop("团队包来源不能为空。", code=1)
    if text_source.startswith("-") or ref.startswith("-"):
        raise Stop("团队包来源或版本引用不能以横线开头。", code=1)
    local_candidate = _local_path_from_source(text_source)
    local_has_pack = bool(local_candidate and local_candidate.is_dir()
                          and (local_candidate / "pack.json").is_file()
                          and not (local_candidate / "objects").is_dir())
    if not is_git_source(text_source) or local_has_pack:
        base = local_candidate
        assert base is not None
        if base.is_symlink():
            raise Stop("团队包内含符号链接，拒绝接入。")
        if not base.is_dir():
            raise Stop("团队包来源不是可读目录。", "请核对 --pack 路径后重试。")
        if ref:
            # Never move the caller's working tree: clone locally and checkout there.
            if not (base / ".git").exists() and not (base / "objects").is_dir():
                # A bare local repo still clones fine; a plain directory cannot honour a ref.
                if not _run_git(["-C", str(base), "rev-parse", "--git-dir"]).returncode == 0:
                    raise Stop("本地团队包不是 Git 仓库，不能使用 --pack-ref。", "请去掉 --pack-ref 或改用 Git 来源。")
            with tempfile.TemporaryDirectory(prefix="agx-pack-") as temp:
                clone_dir = _clone_into(str(base), ref, Path(temp))
                rev = _git_rev(clone_dir)
                return _read_pack_dir(clone_dir, text_source, ref, rev, builtin_skills)
        rev = _git_rev(base) if (base / ".git").exists() or (base / "objects").is_dir() else "local"
        return _read_pack_dir(base, text_source, ref, rev, builtin_skills)

    with tempfile.TemporaryDirectory(prefix="agx-pack-") as temp:
        clone_dir = _clone_into(text_source, ref, Path(temp))
        rev = _git_rev(clone_dir)
        return _read_pack_dir(clone_dir, text_source, ref, rev, builtin_skills)


def render_pack_block(pack_meta: Dict[str, Any]) -> str:
    if not isinstance(pack_meta, dict):
        return ""
    name = str(pack_meta.get("name") or "")
    if not name:
        return ""
    version = str(pack_meta.get("version") or "")
    rev = str(pack_meta.get("rev") or "")
    file_map = pack_meta.get("files") if isinstance(pack_meta.get("files"), dict) else {}
    skill_names: List[str] = []
    rule_names: List[str] = []
    prefix_skill = ".agents/skills/team/%s/" % name
    prefix_rule = ".agents/rules/team/%s/" % name
    for dest in file_map:
        if dest.startswith(prefix_skill):
            rest = dest[len(prefix_skill):]
            head = rest.split("/", 1)[0]
            if head and head not in skill_names:
                skill_names.append(head)
        elif dest.startswith(prefix_rule):
            tail = dest[len(prefix_rule):]
            if tail and tail not in rule_names:
                rule_names.append(tail)
    if not skill_names and isinstance(pack_meta.get("skills"), list):
        skill_names = [str(item) for item in pack_meta["skills"]]
    if not rule_names and isinstance(pack_meta.get("rules"), list):
        rule_names = [str(item) for item in pack_meta["rules"]]
    skill_names = sorted(set(skill_names))
    rule_names = sorted(set(rule_names))
    lines = [
        "### Team pack / 团队共享包",
        "",
        "- 团队包 `%s` `%s`（`%s`，只读）" % (name, version, rev),
    ]
    if skill_names:
        lines.append("- 团队技能：" + "、".join("`%s`" % item for item in skill_names))
    if rule_names:
        lines.append("- 团队规则：" + "、".join("`%s`" % (prefix_rule + item) for item in rule_names))
    return "\n".join(lines)


def team_pack_summary(root: Path, paths: Sequence[str]) -> Optional[Dict[str, Any]]:
    lock = root / ".rdflow" / "portable.json"
    if lock.is_symlink() or not lock.is_file():
        return None
    try:
        data = read_json(lock)
    except Stop:
        return None
    if not isinstance(data, dict):
        return None
    pack = data.get("pack")
    if not isinstance(pack, dict) or not isinstance(pack.get("name"), str) or not pack.get("name"):
        return None
    if not isinstance(pack.get("files"), dict):
        return None
    name = pack["name"]
    prefix_skill = ".agents/skills/team/%s/" % name
    prefix_rule = ".agents/rules/team/%s/" % name
    skills = set()
    rule_files: List[str] = []
    for dest in pack["files"]:
        if not isinstance(dest, str):
            continue
        if dest.startswith(prefix_skill):
            head = dest[len(prefix_skill):].split("/", 1)[0]
            if head:
                skills.add(head)
        elif dest.startswith(prefix_rule) and "/" not in dest[len(prefix_rule):]:
            rule_files.append(dest[len(prefix_rule):])
    rules: List[Dict[str, Any]] = []
    for rule_name in sorted(rule_files):
        dest = prefix_rule + rule_name
        scope: List[str] = []
        try:
            path = project_file(root, dest)
        except Stop:
            path = root / dest
        if path.is_file() and not path.is_symlink():
            try:
                scope = parse_rule_scope(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError):
                scope = []
        rules.append({"name": rule_name, "path": dest, "scope": scope})
    if paths:
        rules = [row for row in rules if not row["scope"] or matches(row["scope"], list(paths))]
    return {
        "name": name,
        "version": pack.get("version") or "",
        "rev": pack.get("rev") or "",
        "skills": sorted(skills),
        "rules": rules,
    }
