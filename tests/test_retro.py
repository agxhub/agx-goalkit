"""Offline retro: read-only clustering, reviewable proposals and verified-only pack export."""

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
SUCCESS = '"%s" -c "assert 6 + 1 == 7"' % sys.executable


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


def git(repo, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=str(repo), check=True, capture_output=True)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo(tmp_path, name="repo"):
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Tester")
    git(repo, "config", "user.email", "tester@example.org")
    write(repo / "README.md", "seed\n")
    git(repo, "add", "README.md")
    git(repo, "commit", "-q", "-m", "chore: seed")
    cli(repo, "init", "--signer", "Tester")
    return repo


def record_events(repo, count, summary="gate keeps failing on missing evidence", **extra):
    for _ in range(count):
        args = ["events", "record", "--code", "gate_failed", "--summary", summary]
        for key, value in extra.items():
            args.extend(["--" + key.replace("_", "-"), value])
        cli(repo, *args)


def make_evidence(repo, name="case.md", text="evidence v1\n"):
    write(repo / name, text)
    return name


def record_asset(repo, asset_id, summary="Use the shared api recipe", evidence="case.md", scope="src/api/**"):
    cli(
        repo, "asset", "record", "--id", asset_id, "--kind", "rule",
        "--scope", scope, "--summary", summary, "--why", "Learned from a repeated failure.",
        "--evidence", evidence, "--incident",
    )


def promote_asset(repo, asset_id):
    cli(repo, "asset", "promote", "--id", asset_id, "--reviewer", "human", "--run", SUCCESS)


def verified_asset(repo, asset_id, summary="Use the shared api recipe", evidence="case.md"):
    make_evidence(repo, evidence)
    record_asset(repo, asset_id, summary=summary, evidence=evidence)
    promote_asset(repo, asset_id)


def snapshot_rdflow(repo):
    base = repo / ".rdflow"
    if not base.is_dir():
        return {}
    return {
        str(path.relative_to(repo)): path.read_bytes()
        for path in sorted(base.rglob("*")) if path.is_file()
    }


def write_event(repo, at, fingerprint, summary, source="manual", code="gate_failed"):
    row = {
        "v": 1, "at": at, "source": source, "code": code, "topic": "demo",
        "stage": "build", "plan": "", "summary": summary,
        "details": [], "files": ["src/api/a.py"], "fingerprint": fingerprint,
    }
    path = repo / ".rdflow/events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def test_retro_summary_clusters_and_counts(tmp_path):
    repo = make_repo(tmp_path)
    cli(repo, "start", "--topic", "demo", "--size", "M")
    record_events(repo, 3, topic="demo", stage="build")
    record_events(repo, 1, summary="a different one-off failure", topic="demo", stage="build")
    make_evidence(repo, "case-a.md")
    record_asset(repo, "candidate-lesson", evidence="case-a.md")
    make_evidence(repo, "case-b.md")
    record_asset(repo, "verified-lesson", evidence="case-b.md")
    promote_asset(repo, "verified-lesson")
    make_evidence(repo, "case-c.md")
    record_asset(repo, "retired-lesson", evidence="case-c.md")
    cli(repo, "asset", "retire", "--id", "retired-lesson", "--reason", "superseded")
    before = snapshot_rdflow(repo)
    data = json.loads(cli(repo, "retro", "summary", "--json"))
    assert before == snapshot_rdflow(repo)
    assert data["v"] == 1 and data["window_days"] == 30 and data["min_count"] == 2
    assert data["events_total"] == 4
    assert len(data["clusters"]) == 1
    cluster = data["clusters"][0]
    assert cluster["count"] == 3 and cluster["code"] == "gate_failed"
    assert cluster["topics"] == ["demo"] and cluster["stages"] == ["build"]
    assert cluster["sample_summary"] == "gate keeps failing on missing evidence"
    assert data["items"] == {"total": 1, "done": 0, "blocked": 0, "gate_failures": 0}
    assert data["assets"] == {"total": 3, "verified": 1, "candidate": 1, "stale": 0, "retired": 1}
    human = cli(repo, "retro", "summary")
    assert "count=3" in human
    assert before == snapshot_rdflow(repo)


def test_retro_summary_window_and_min_count(tmp_path):
    repo = make_repo(tmp_path)
    now = dt.datetime.now(dt.timezone.utc)
    recent = now.isoformat()
    old = (now - dt.timedelta(days=10)).isoformat().replace("+00:00", "Z")
    for _ in range(3):
        write_event(repo, recent, "a" * 16, "recent repeating failure")
    for _ in range(2):
        write_event(repo, old, "b" * 16, "old repeating failure")
    data = json.loads(cli(repo, "retro", "summary", "--window", "1", "--min-count", "2", "--json"))
    assert data["events_total"] == 3
    assert [row["fingerprint"] for row in data["clusters"]] == ["a" * 16]
    assert data["clusters"][0]["files"] == ["src/api/a.py"]
    data = json.loads(cli(repo, "retro", "summary", "--window", "0", "--min-count", "3", "--json"))
    assert data["events_total"] == 5
    assert [row["count"] for row in data["clusters"]] == [3]
    data = json.loads(cli(repo, "retro", "summary", "--window", "0", "--min-count", "4", "--json"))
    assert data["events_total"] == 5 and data["clusters"] == []
    cli(repo, "retro", "summary", "--min-count", "0", expected=2)
    cli(repo, "retro", "summary", "--window", "-1", expected=2)


def test_retro_propose_draft_and_rejects_protected_paths(tmp_path):
    repo = make_repo(tmp_path)
    record_events(repo, 2, topic="demo", stage="build")
    cli(repo, "retro", "propose")
    draft = repo / ".rdflow/local/retro-proposal.md"
    assert draft.is_file()
    text = draft.read_text(encoding="utf-8")
    assert "仅供人工审阅" in text
    assert "未自动修改源码、技能正文或流程门校验逻辑" in text
    assert "不得弱化过门校验" in text
    assert "gate_failed" in text and "count" not in text.lower().split("gate_failed")[0]
    assert "asset promote" in text
    cli(repo, "retro", "propose", "--out", "docs/retro-proposal.md")
    assert "gate keeps failing" in (repo / "docs/retro-proposal.md").read_text(encoding="utf-8")
    cli(repo, "retro", "propose", "--out", "skills/evil.md", expected=2)
    assert not (repo / "skills/evil.md").exists()
    cli(repo, "retro", "propose", "--out", ".rdflow/config.json", expected=2)
    cli(repo, "retro", "propose", "--out", ".rdflow/items/demo.json", expected=2)
    cli(repo, "retro", "propose", "--out", ".rdflow/assets/x.json", expected=2)
    cli(repo, "retro", "propose", "--out", "../outside.md", expected=2)


def test_retro_propose_as_asset_stays_candidate(tmp_path):
    repo = make_repo(tmp_path)
    record_events(repo, 2, topic="demo", stage="build")
    out = cli(repo, "retro", "propose", "--as-asset", "retro-lesson")
    assert "candidate" in out
    asset_path = repo / ".rdflow/assets/retro-lesson.json"
    asset = json.loads(asset_path.read_text(encoding="utf-8"))
    assert asset["status"] == "candidate"
    assert asset["kind"] == "rule" and asset["incident"] is True
    assert asset["evidence"] and asset["evidence"][0]["ref"] == ".rdflow/events.jsonl"
    assert "fingerprint" not in asset and "verification" not in asset
    draft = (repo / ".rdflow/local/retro-proposal.md").read_text(encoding="utf-8")
    assert "retro-lesson" in draft and "不会自动晋级" in draft
    lone = make_repo(tmp_path, "lone")
    record_events(lone, 1)
    cli(lone, "retro", "propose", "--as-asset", "too-thin", expected=2)
    assert not (lone / ".rdflow/assets/too-thin.json").exists()


def test_retro_export_pack_only_verified_assets(tmp_path):
    repo = make_repo(tmp_path)
    verified_asset(repo, "good-lesson", evidence="good.md")
    make_evidence(repo, "cand.md")
    record_asset(repo, "candidate-lesson", evidence="cand.md")
    make_evidence(repo, "old.md")
    record_asset(repo, "retired-lesson", evidence="old.md")
    cli(repo, "asset", "retire", "--id", "retired-lesson", "--reason", "superseded")
    make_evidence(repo, "stale.md", "before\n")
    record_asset(repo, "stale-lesson", evidence="stale.md")
    promote_asset(repo, "stale-lesson")
    write(repo / "stale.md", "changed after promotion\n")
    out_dir = tmp_path / "exported"
    cli(
        repo, "retro", "export-pack", "--out", str(out_dir), "--name", "acme-team",
        "--version", "1.0.0", "--assets-only",
    )
    pack = json.loads((out_dir / "pack.json").read_text(encoding="utf-8"))
    assert pack == {
        "v": 1, "name": "acme-team", "version": "1.0.0",
        "description": "Shared team pack exported by agx-goalkit",
        "skills": [], "rules": [], "assets": ["good-lesson"],
    }
    assert (out_dir / "assets/good-lesson.json").is_file()
    for skipped in ("candidate-lesson", "retired-lesson", "stale-lesson"):
        assert not (out_dir / ("assets/%s.json" % skipped)).exists()
    template = json.loads((out_dir / "assets/good-lesson.json").read_text(encoding="utf-8"))
    assert template["id"] == "good-lesson" and template["kind"] == "rule"
    assert "status" not in template and "evidence" not in template


def test_retro_export_pack_roundtrip_into_second_repo(tmp_path):
    repo = make_repo(tmp_path)
    verified_asset(repo, "shared-lesson", summary="Use the shared api recipe", evidence="shared.md")
    write(
        repo / "rules-src/api.md",
        "---\nscope:\n  - src/api/**\n---\n# API rules\nshared api rules v1\n",
    )
    out_dir = tmp_path / "pack-out"
    cli(
        repo, "retro", "export-pack", "--out", str(out_dir), "--name", "acme-team",
        "--version", "1.2.3", "--description", "Shared api assets",
        "--include-rules", "rules-src/*.md",
    )
    pack = json.loads((out_dir / "pack.json").read_text(encoding="utf-8"))
    assert pack["rules"] == ["api.md"] and pack["assets"] == ["shared-lesson"]
    assert "# API rules" in (out_dir / "rules/api.md").read_text(encoding="utf-8")

    second = tmp_path / "second"
    second.mkdir()
    cli(second, "connect", "--pack", str(out_dir), "--apply")
    imported = json.loads((second / ".rdflow/assets/shared-lesson.json").read_text(encoding="utf-8"))
    assert imported["status"] == "candidate"
    assert (second / ".agents/team-packs/acme-team/assets/shared-lesson.json").is_file()
    assert (second / ".agents/rules/team/acme-team/api.md").is_file()
    assert context(second, "--path", "src/api/a.py")["assets"] == []
    matched = context(second, "--path", "src/api/a.py")["team_pack"]
    assert matched["name"] == "acme-team" and matched["version"] == "1.2.3"
    assert [row["name"] for row in matched["rules"]] == ["api.md"]
    assert matched["rules"][0]["scope"] == ["src/api/**"]


def test_retro_export_pack_blocks_secrets_and_banned_words(tmp_path):
    repo = make_repo(tmp_path)
    verified_asset(repo, "clean-lesson", evidence="clean.md")
    write(repo / "rules-src/bad.md", "# Rules\nleaked token \"%s\"\n" % ("sk-" + "z" * 32))
    secret_out = tmp_path / "secret-out"
    out = cli(
        repo, "retro", "export-pack", "--out", str(secret_out), "--name", "acme-team",
        "--version", "1.0.0", "--include-rules", "rules-src/*.md", expected=3,
    )
    assert "sk-" + "z" * 8 not in out
    assert not (secret_out / "pack.json").exists()

    banned_repo = make_repo(tmp_path, "banned")
    verified_asset(banned_repo, "wordy-lesson", summary="Use BannedWord carefully", evidence="wordy.md")
    config_path = banned_repo / ".rdflow/config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["banned_words"] = ["BannedWord"]
    config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    banned_out = tmp_path / "banned-out"
    cli(
        banned_repo, "retro", "export-pack", "--out", str(banned_out), "--name", "acme-team",
        "--version", "1.0.0", "--assets-only", expected=3,
    )
    assert not (banned_out / "pack.json").exists()
    assert not banned_out.exists()
