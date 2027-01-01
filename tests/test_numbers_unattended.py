"""Performance numbers, diagnosis evidence, PR body, and unattended decision records."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IMPLEMENT = ROOT / "skills/agx-goal-flow/references/04-implement.md"


def read(path):
    return path.read_text(encoding="utf-8")


def section_between(text, start, end):
    start_idx = text.index(start)
    end_idx = text.index(end, start_idx + len(start))
    return text[start_idx:end_idx]


def test_perf_numbers_baseline_rule():
    text = read(IMPLEMENT)
    assert "## 性能数字核对" in text
    section = section_between(text, "## 性能数字核对", "## 说「做完了」之前")
    assert "基线先行" in section
    assert "留或退" in section


def test_diagnosis_evidence_required():
    text = read(IMPLEMENT)
    section = section_between(text, "## 查问题：先找根因", "## 不越界")
    assert "只诊断不修时" in section
