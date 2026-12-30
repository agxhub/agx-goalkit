"""Review findings are recorded into the local failure ledger with stable categories."""

import importlib.util
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "skills/agx-goal-flow/scripts/agx_flow.py"
SPEC = importlib.util.spec_from_file_location("flow_for_review_ledger_tests", FLOW)
flow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(flow)

REVIEW_REF = ROOT / "skills/agx-goal-review/references/review.md"
REVIEW_SKILL = ROOT / "skills/agx-goal-review/SKILL.md"
GITIGNORE = ROOT / ".gitignore"
CHANGELOG = ROOT / "CHANGELOG.md"

CATEGORIES = (
    "缺少测试",
    "边界情况遗漏",
    "实现偏离规格",
    "错误处理缺失",
    "安全问题",
    "文档与实现不符",
    "改动超出范围",
)


def read(path):
    return path.read_text(encoding="utf-8")


def call(repo, *args, expected=0):
    code, out = flow._call([*args, "--repo", str(repo)])
    assert code == expected, out
    return out


def git(repo, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=str(repo), check=True, capture_output=True)


def make_repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Tester")
    git(tmp_path, "config", "user.email", "tester@example.org")
    (tmp_path / "README.md").write_text("seed\n", encoding="utf-8")
    git(tmp_path, "add", "README.md")
    git(tmp_path, "commit", "-q", "-m", "chore: seed")
    call(tmp_path, "init", "--signer", "Tester")
    return tmp_path


def retro_clusters(repo):
    out = call(repo, "retro", "summary", "--window", "0", "--json")
    return json.loads(out)["clusters"]


# --- 文档契约 ----------------------------------------------------------------

def test_review_doc_contains_record_command_and_categories():
    text = read(REVIEW_REF)
    assert "## 审查发现记账（错题本）" in text
    assert "events record --code review_finding" in text
    assert "--detail" in text
    assert "--file" in text
    assert "退出码" in text and "3" in text
    for category in CATEGORIES:
        assert category in text, category
    # 没有合适类别时选最接近的、细节进 --detail、建议由用户决定，审查中不改技能文件
    assert "最接近" in text
    assert "由用户决定" in text
    assert "不修改技能文件" in text or "不自行扩充清单" in text
    assert "追加到本清单" not in text
    # 摘要只写类别，文件名与细节走独立字段
    assert "文件名" in text and "摘要" in text
    assert "不填 `--stage`" in text or "不要填 `--stage`" in text
    # stage 参与指纹的原因要写明
    assert "指纹" in text and "stage" in text


def test_review_doc_states_trigger_rules():
    text = read(REVIEW_REF)
    section = text.split("## 审查发现记账（错题本）", 1)[1]
    section = section.split("\n## ", 1)[0]
    assert "高" in section and "中" in section
    assert "重复" in section
    assert "低严重度" in section
    assert "复审通过不补记" in section


def test_external_pr_doc_keeps_read_only_boundary():
    text = read(REVIEW_REF)
    marker = "外部合并请求（只读）"
    assert marker in text
    section = text.split(marker, 1)[1]
    # 本地记账、不提交与原有只读红线同时存在
    assert ".rdflow/events.jsonl" in section
    assert "不提交" in section or "不要提交" in section
    assert "不 approve" in section or "不approve" in section
    assert "不发评论" in section or "不评论" in section
    assert "不改对方分支" in section or "不修改对方分支" in section
    # 不能假设其他项目也有本仓的忽略规则：提交前 check-ignore，未初始化则跳过且不 init
    assert "git check-ignore .rdflow/events.jsonl" in section
    assert "跳过记账" in section
    assert "init" in section
    assert "已被根" not in section and "已被 `.gitignore` 忽略" not in section


def test_skill_index_links_ledger_section():
    text = read(REVIEW_SKILL)
    assert "references/review.md" in text
    assert "review_finding" in text
    assert "错题本" in text or "记账" in text


def test_changelog_has_unreleased_entry():
    text = read(CHANGELOG)
    assert "## 未发布" in text
    assert text.index("## 未发布") < text.index("## 2.7.3")
    assert "review_finding" in text


# --- 聚类行为（临时仓库 CLI 冒烟）-------------------------------------------

def test_same_category_different_files_cluster(tmp_path):
    repo = make_repo(tmp_path)
    call(repo, "events", "record", "--code", "review_finding",
         "--summary", "缺少测试", "--file", "src/a.py",
         "--detail", "src/a.py 边界分支没有测试")
    call(repo, "events", "record", "--code", "review_finding",
         "--summary", "缺少测试", "--file", "src/b.py",
         "--detail", "src/b.py 错误路径没有测试")
    clusters = [c for c in retro_clusters(repo) if c["code"] == "review_finding"]
    assert len(clusters) == 1, clusters
    assert clusters[0]["count"] == 2


def test_filename_summaries_do_not_cluster(tmp_path):
    repo = make_repo(tmp_path)
    call(repo, "events", "record", "--code", "review_finding",
         "--summary", "缺少边界测试：src/a.py", "--file", "src/a.py",
         "--detail", "a 文件缺少边界测试")
    call(repo, "events", "record", "--code", "review_finding",
         "--summary", "缺少边界测试：src/b.py", "--file", "src/b.py",
         "--detail", "b 文件缺少边界测试")
    clusters = [c for c in retro_clusters(repo) if c["code"] == "review_finding"]
    assert clusters == []


# --- 忽略规则 ----------------------------------------------------------------

def test_gitignore_ignores_events_jsonl():
    text = read(GITIGNORE)
    assert "/.rdflow/events.jsonl" in text
    result = subprocess.run(
        ["git", "check-ignore", "--", ".rdflow/events.jsonl"],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
