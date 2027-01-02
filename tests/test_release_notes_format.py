"""Public release notes have a fixed reading skeleton; the changelog stays the single fact source."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHIP = ROOT / "skills/agx-goal-flow/references/07-ship.md"
CHANGELOG = ROOT / "CHANGELOG.md"


def read(path):
    return path.read_text(encoding="utf-8")


def test_ship_release_notes_skeleton():
    text = read(SHIP)
    anchors = [
        "## <版本号>",
        "### 升级须知",
        "### 验证记录",
        "## English",
        "## What's Changed",
        "**Full Changelog**",
    ]
    positions = [text.index(anchor) for anchor in anchors]
    assert positions == sorted(positions), anchors
    assert "以本版 `CHANGELOG.md` 节为底稿" in text
    assert "上一稳定 tag" in text and "预览" in text
    assert "标题行用纯版本号" in text


def test_changelog_unreleased_above_272():
    changelog = read(CHANGELOG)
    section_291 = changelog.split("## 2.9.0", 1)[0]
    assert "## 2.9.1" in section_291 and "--allow-stale" in section_291
    section_290 = changelog.split("## 2.8.0", 1)[0]
    assert "## 2.9.0" in section_290 and "个人习惯" in section_290
    section_280 = changelog.split("## 2.7.3", 1)[0]
    assert "## 2.8.0" in section_280 and "纠错细则" in section_280
    section_273 = changelog.split("## 2.7.3", 1)[1].split("## 2.7.2", 1)[0]
    assert "发布说明" in section_273
    section_272 = changelog.split("## 2.7.2", 1)[1].split("## 2.7.1", 1)[0]
    assert "中英并列" in section_272
