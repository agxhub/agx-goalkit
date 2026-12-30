"""版本号以清单为准：发版只改清单和技能头，别处不写死当前版本。"""

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = (".cursor-plugin/plugin.json", ".claude-plugin/plugin.json")


def current_version() -> str:
    return json.loads((ROOT / MANIFESTS[0]).read_text(encoding="utf-8"))["version"]


def test_manifests_and_skill_headers_share_one_version():
    version = current_version()
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
    for manifest in MANIFESTS:
        assert json.loads((ROOT / manifest).read_text(encoding="utf-8"))["version"] == version, manifest
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 7
    for skill in skills:
        assert skill.read_text(encoding="utf-8").count('version: "%s"' % version) == 2, skill


def test_no_test_or_eval_hardcodes_the_current_version():
    version = current_version()
    hits = []
    for path in sorted(list((ROOT / "tests").glob("*.py")) + list((ROOT / "evals").glob("*.py"))):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if version in line and "version" in line.lower():
                hits.append("%s:%d" % (path.relative_to(ROOT).as_posix(), number))
    assert hits == [], "改为读取清单里的版本号，见 tests/test_version_consistency.py：%s" % hits
