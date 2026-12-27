"""Team pack one-way sync: local dirs and bare git repos, fully offline."""

import ast
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
SUCCESS = '"%s" -c "assert 6 + 1 == 7"' % sys.executable
PACK_NAME = "acme-team"
SKILL_NAME = "team-helper"
ASSET_ID = "api-recipe"


def cli(repo, *args, expected=0):
    result = subprocess.run(
        [sys.executable, str(FLOW), *args], cwd=str(repo), capture_output=True, text=True, encoding="utf-8"
    )
    out = result.stdout + result.stderr
    assert result.returncode == expected, out
    assert "Traceback" not in result.stderr
    return out


def context(repo, *args):
    return json.loads(cli(repo, "context", "--json", *args))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_pack(base, version="1.0.0", asset_summary="Use the shared api recipe", api_marker="api rules v1"):
    write(base / "pack.json", json.dumps({
        "v": 1, "name": PACK_NAME, "version": version,
        "description": "Shared team assets for tests",
        "skills": [SKILL_NAME], "rules": ["global.md", "api.md"], "assets": [ASSET_ID],
    }, indent=2) + "\n")
    write(base / "skills" / SKILL_NAME / "SKILL.md", "# Team helper\nUse the shared helper.\n")
    write(base / "skills" / SKILL_NAME / "references" / "note.md", "# Note\nShared note.\n")
    write(base / "rules" / "global.md", "# Global rules\nAlways be careful.\n")
    write(base / "rules" / "api.md", "---\nscope:\n  - src/api/**\n---\n# API rules\n%s\n" % api_marker)
    write(base / "assets" / ("%s.json" % ASSET_ID), json.dumps({
        "v": 1, "id": ASSET_ID, "kind": "recipe", "scope": ["src/api/**"],
        "summary": asset_summary, "why": "The team learned this the hard way.",
        "incident": False,
    }, indent=2) + "\n")
    return base


def git(cwd, *args):
    env = {"GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True, encoding="utf-8")


def make_bare_pack(tmp_path):
    work = tmp_path / "pack-work"
    make_pack(work, version="1.0.0", api_marker="api rules v1")
    git(work, "init", "-q")
    git(work, "config", "user.name", "Tester")
    git(work, "config", "user.email", "test@example.org")
    git(work, "add", ".")
    git(work, "commit", "-q", "-m", "v1")
    git(work, "tag", "v1.0.0")
    sha1 = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=str(work), text=True, encoding="utf-8").strip()
    make_pack(work, version="1.1.0", asset_summary="Use the updated api recipe", api_marker="api rules v2")
    git(work, "add", ".")
    git(work, "commit", "-q", "-m", "v2")
    git(work, "tag", "v1.1.0")
    sha2 = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=str(work), text=True, encoding="utf-8").strip()
    bare = tmp_path / "pack.git"
    git(tmp_path, "clone", "-q", "--bare", str(work), str(bare))
    return bare, sha1, sha2


def portable(repo):
    return json.loads((repo / ".rdflow/portable.json").read_text(encoding="utf-8"))


def test_local_pack_preview_and_apply(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    pack = make_pack(tmp_path / "packsrc")
    cli(repo, "connect", "--pack-ref", "v1.0.0", expected=1)
    cli(repo, "connect", "--pack", str(pack), "--no-pack", expected=1)
    cli(repo, "connect", "--pack", str(pack))
    assert not (repo / ".agents/skills/team").exists()
    assert not (repo / ".rdflow/portable.json").exists()
    cli(repo, "connect", "--pack", str(pack), "--apply")
    skill = repo / ".agents/skills/team/acme-team/team-helper/SKILL.md"
    assert skill.is_file()
    assert (repo / ".agents/skills/team/acme-team/team-helper/references/note.md").is_file()
    assert (repo / ".agents/rules/team/acme-team/global.md").is_file()
    assert (repo / ".agents/rules/team/acme-team/api.md").is_file()
    source_copy = repo / ".agents/team-packs/acme-team/assets/api-recipe.json"
    assert source_copy.is_file()
    record = portable(repo)
    assert record["pack"]["name"] == PACK_NAME
    assert record["pack"]["version"] == "1.0.0"
    assert record["pack"]["rev"] == "local"
    assert record["pack"]["source"] == str(pack)
    for dest, digest in record["pack"]["files"].items():
        assert hashlib.sha256((repo / dest).read_bytes()).hexdigest() == digest, dest
    agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
    assert "### Team pack / 团队共享包" in agents
    assert "acme-team" in agents and "1.0.0" in agents
    before = {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    cli(repo, "connect", "--apply")
    assert before == {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file()}


def test_git_bare_pack_pins_tag_and_commit(tmp_path):
    bare, sha1, sha2 = make_bare_pack(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    url = "file://" + str(bare)
    cli(repo, "connect", "--pack", url, "--pack-ref", "v1.0.0", "--apply")
    assert portable(repo)["pack"]["rev"] == sha1
    assert portable(repo)["pack"]["version"] == "1.0.0"
    rule = repo / ".agents/rules/team/acme-team/api.md"
    assert "api rules v1" in rule.read_text(encoding="utf-8")
    cli(repo, "connect", "--pack", url, "--pack-ref", sha2, "--apply")
    assert portable(repo)["pack"]["rev"] == sha2
    assert portable(repo)["pack"]["version"] == "1.1.0"
    assert "api rules v2" in rule.read_text(encoding="utf-8")


def test_pack_asset_imports_as_candidate_until_promoted(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    pack = make_pack(tmp_path / "packsrc")
    cli(repo, "connect", "--pack", str(pack), "--apply")
    asset_path = repo / ".rdflow/assets/api-recipe.json"
    asset = json.loads(asset_path.read_text(encoding="utf-8"))
    source_copy = repo / ".agents/team-packs/acme-team/assets/api-recipe.json"
    assert asset["status"] == "candidate"
    assert asset["topic"] == ""
    assert "fingerprint" not in asset and "verification" not in asset
    assert asset["evidence"] == [{
        "ref": ".agents/team-packs/acme-team/assets/api-recipe.json",
        "sha256": hashlib.sha256(source_copy.read_bytes()).hexdigest(),
    }]
    assert context(repo, "--path", "src/api/a.py")["assets"] == []
    cli(repo, "asset", "promote", "--id", ASSET_ID, "--reviewer", "human", "--run", SUCCESS)
    promoted = json.loads(asset_path.read_text(encoding="utf-8"))
    assert promoted["status"] == "verified"
    assert promoted["verification"]["reviewer"] == "human"
    assert [row["id"] for row in context(repo, "--path", "src/api/a.py")["assets"]] == [ASSET_ID]
    cli(repo, "asset", "check")


def test_pack_asset_update_marks_verified_asset_stale(tmp_path):
    bare, _sha1, _sha2 = make_bare_pack(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    url = "file://" + str(bare)
    cli(repo, "connect", "--pack", url, "--pack-ref", "v1.0.0", "--apply")
    cli(repo, "asset", "promote", "--id", ASSET_ID, "--reviewer", "human", "--run", SUCCESS)
    assert [r["id"] for r in context(repo, "--path", "src/api/a.py")["assets"]] == [ASSET_ID]
    cli(repo, "connect", "--pack", url, "--pack-ref", "v1.1.0", "--apply")
    source = json.loads(
        (repo / ".agents/team-packs/acme-team/assets/api-recipe.json").read_text(encoding="utf-8"))
    assert source["summary"] == "Use the updated api recipe"
    out = cli(repo, "asset", "check", expected=2)
    assert "stale" in out
    listing = json.loads(cli(repo, "asset", "list", "--json"))
    assert listing["assets"][0]["status"] == "stale"
    assert context(repo, "--path", "src/api/a.py")["assets"] == []


def test_existing_local_asset_is_not_overwritten(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    local = {
        "v": 1, "id": ASSET_ID, "kind": "recipe", "scope": ["src/api/**"],
        "summary": "Local only summary", "why": "Recorded here first.", "topic": "",
        "incident": False,
        "evidence": [{"ref": "case.md", "sha256": "a" * 64}], "status": "candidate",
    }
    asset_path = repo / ".rdflow/assets/api-recipe.json"
    write(asset_path, json.dumps(local, indent=2) + "\n")
    before = asset_path.read_bytes()
    pack = make_pack(tmp_path / "packsrc")
    out = cli(repo, "connect", "--pack", str(pack), "--apply")
    assert "api-recipe" in out
    assert asset_path.read_bytes() == before
    assert json.loads(asset_path.read_text(encoding="utf-8"))["summary"] == "Local only summary"
    assert (repo / ".agents/team-packs/acme-team/assets/api-recipe.json").is_file()


def test_reject_builtin_skill_name_collision(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    pack = make_pack(tmp_path / "packsrc")
    meta = json.loads((pack / "pack.json").read_text(encoding="utf-8"))
    meta["skills"] = ["agx-goal-flow"]
    write(pack / "pack.json", json.dumps(meta, indent=2) + "\n")
    write(pack / "skills/agx-goal-flow/SKILL.md", "# Clash\n")
    cli(repo, "connect", "--pack", str(pack), "--apply", expected=2)
    assert not (repo / ".agents/skills/team").exists()
    assert not (repo / ".rdflow/portable.json").exists()
    meta["name"] = "agx-goal-flow"
    meta["skills"] = [SKILL_NAME]
    write(pack / "pack.json", json.dumps(meta, indent=2) + "\n")
    cli(repo, "connect", "--pack", str(pack), "--apply", expected=2)
    assert not (repo / ".rdflow/portable.json").exists()


def test_reject_symlink_and_secret_in_pack(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    pack = make_pack(tmp_path / "linksrc")
    outside = tmp_path / "outside.md"
    outside.write_text("# outside\n", encoding="utf-8")
    target = pack / "rules/global.md"
    target.unlink()
    target.symlink_to(outside)
    cli(repo, "connect", "--pack", str(pack), "--apply", expected=2)
    assert not (repo / ".agents/skills/team").exists()
    assert not (repo / ".rdflow/portable.json").exists()

    secret_pack = make_pack(tmp_path / "secretsrc")
    secret = "sk-" + "z" * 32
    with (secret_pack / "rules/global.md").open("a", encoding="utf-8") as stream:
        stream.write("token = \"%s\"\n" % secret)
    out = cli(repo, "connect", "--pack", str(secret_pack), "--apply", expected=3)
    assert secret not in out
    assert not (repo / ".agents/skills/team").exists()
    assert not (repo / ".rdflow/portable.json").exists()


def test_local_edit_blocks_pack_update_and_removal(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    pack = make_pack(tmp_path / "packsrc")
    cli(repo, "connect", "--pack", str(pack), "--apply")
    rule = repo / ".agents/rules/team/acme-team/api.md"
    with rule.open("a", encoding="utf-8") as stream:
        stream.write("my hand edit\n")
    edited = rule.read_bytes()
    lock_before = (repo / ".rdflow/portable.json").read_bytes()
    pack_v2 = make_pack(tmp_path / "packsrc2", version="1.1.0", api_marker="api rules v2")
    cli(repo, "connect", "--pack", str(pack_v2), "--apply", expected=2)
    assert rule.read_bytes() == edited
    cli(repo, "connect", "--no-pack", "--apply", expected=2)
    assert rule.read_bytes() == edited
    assert (repo / ".rdflow/portable.json").read_bytes() == lock_before
    assert portable(repo)["pack"]["version"] == "1.0.0"


def test_context_filters_team_rules_by_path(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    pack = make_pack(tmp_path / "packsrc")
    cli(repo, "connect", "--pack", str(pack), "--apply")
    matched = context(repo, "--path", "src/api/a.py")["team_pack"]
    assert matched["name"] == PACK_NAME and matched["version"] == "1.0.0"
    assert matched["skills"] == [SKILL_NAME]
    assert {row["name"] for row in matched["rules"]} == {"global.md", "api.md"}
    by_name = {row["name"]: row for row in matched["rules"]}
    assert by_name["api.md"]["path"] == ".agents/rules/team/acme-team/api.md"
    assert by_name["api.md"]["scope"] == ["src/api/**"]
    assert by_name["global.md"]["scope"] == []
    unmatched = context(repo, "--path", "src/web/a.py")["team_pack"]
    assert [row["name"] for row in unmatched["rules"]] == ["global.md"]
    assert {row["name"] for row in context(repo)["team_pack"]["rules"]} == {"global.md", "api.md"}


def test_no_pack_removes_managed_files_and_keeps_assets(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    pack = make_pack(tmp_path / "packsrc")
    cli(repo, "connect", "--pack", str(pack), "--apply")
    asset_path = repo / ".rdflow/assets/api-recipe.json"
    asset_before = asset_path.read_bytes()
    cli(repo, "connect", "--no-pack", "--apply")
    assert not (repo / ".agents/skills/team/acme-team/team-helper/SKILL.md").exists()
    assert not (repo / ".agents/rules/team/acme-team/api.md").exists()
    assert not (repo / ".agents/team-packs/acme-team/assets/api-recipe.json").exists()
    assert "pack" not in portable(repo)
    agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
    assert "Team pack" not in agents
    assert "<!-- agx-goalkit:start -->" in agents
    assert asset_path.read_bytes() == asset_before
    assert context(repo)["team_pack"] is None


def rmtree_force(path: Path) -> None:
    for item in [path, *path.rglob("*")]:
        try:
            os.chmod(item, stat.S_IRUSR | stat.S_IWUSR | (stat.S_IXUSR if item.is_dir() else 0))
        except OSError:
            pass
    shutil.rmtree(path)


def test_connect_check_works_offline_after_source_removed(tmp_path):
    bare, _sha1, _sha2 = make_bare_pack(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    url = "file://" + str(bare)
    cli(repo, "connect", "--pack", url, "--pack-ref", "v1.0.0", "--apply")
    rmtree_force(bare)
    cli(repo, "connect", "--check")
    cli(repo, "connect", "--apply")
    rule = repo / ".agents/rules/team/acme-team/api.md"
    original = rule.read_bytes()
    with rule.open("a", encoding="utf-8") as stream:
        stream.write("tampered\n")
    cli(repo, "connect", "--check", expected=2)
    rule.write_bytes(original)
    cli(repo, "connect", "--check")
    rule.unlink()
    cli(repo, "connect", "--check", expected=2)


def test_pack_module_is_offline_and_in_selftest(tmp_path):
    banned = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "requests", "httpx", "aiohttp"}
    pack_path = ROOT / "skills/agx-goal-flow/scripts/agx_pack.py"
    tree = ast.parse(pack_path.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(item.name.split(".")[0] for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert not imported & banned
    assert '"agx_pack.py"' in FLOW.read_text(encoding="utf-8")
    out = cli(tmp_path, "connect", "--pack-ref", "v1.0.0", expected=1)
    assert "--pack-ref" in out
    out = cli(tmp_path, "connect", "--pack", "somewhere", "--no-pack", expected=1)
    assert "--pack" in out
    assert context(tmp_path)["team_pack"] is None
    selftest = cli(tmp_path, "self-test")
    assert "失败 0 项" in selftest
