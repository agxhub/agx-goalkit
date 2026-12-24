"""Git commit-msg hook contracts; exercise the actual executables in throwaway repos."""

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path("agx-goal-flow/scripts/agx_flow.py")
FLOW = ROOT / "skills" / ENGINE
SCRIPTS_DIR = FLOW.parent

TRAILERS = "Impl-Model: tester-model\nMade-with: Tester\n"
SECRET = "sk-abcdefghijklmnopqrstuvwx"


def clean_env(extra=None):
    env = dict(os.environ)
    for key in ("CURSOR_PROJECT_DIR", "CLAUDE_PROJECT_DIR", "AGX_HOOKS"):
        env.pop(key, None)
    if extra:
        env.update(extra)
    return env


def flow_run(repo, *args, env_extra=None):
    return subprocess.run(
        [sys.executable, str(FLOW), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=clean_env(env_extra),
    )


def cli(repo, *args, expected=0, env_extra=None):
    result = flow_run(repo, *args, env_extra=env_extra)
    assert result.returncode == expected, result.stdout + result.stderr
    assert "Traceback" not in result.stderr, result.stderr
    return result


def git_run(repo, *args, env_extra=None):
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=clean_env(env_extra),
    )


def git(repo, *args, expected=0, env_extra=None):
    result = git_run(repo, *args, env_extra=env_extra)
    assert result.returncode == expected, result.stdout + result.stderr
    return result.stdout


def seed_repo(tmp_path, name="repo"):
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Tester")
    git(repo, "config", "user.email", "tester@example.com")
    git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    git(repo, "add", "README.md")
    git(repo, "commit", "-q", "-m", "seed")
    return repo


def copy_engine(repo):
    dest = repo / ".agents/skills/agx-goal-flow/scripts"
    dest.mkdir(parents=True, exist_ok=True)
    for path in sorted(SCRIPTS_DIR.glob("*.py")):
        shutil.copyfile(path, dest / path.name)
    return dest / "agx_flow.py"


def make_repo(tmp_path, name="repo", seed=True):
    repo = seed_repo(tmp_path, name) if seed else tmp_path / name
    if not seed:
        repo.mkdir(parents=True, exist_ok=True)
        git(repo, "init", "-q")
        git(repo, "config", "user.name", "Tester")
        git(repo, "config", "user.email", "tester@example.com")
        git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    copy_engine(repo)
    cli(repo, "init")
    return repo


def hook_path(repo):
    out = git(repo, "rev-parse", "--git-path", "hooks/commit-msg").strip()
    path = Path(out)
    return path if path.is_absolute() else (repo / path)


def write_msg(repo, name, text):
    path = repo / name
    path.write_text(text, encoding="utf-8")
    return path


def full_message(title="feat(demo): add demo feature"):
    return (
        "%s\n\n## What & Why\nAdd the demo feature for testing.\n\n"
        "## Requirements\n- FR-1: demo feature works\n- AC-1: test_demo passes\n\n%s" % (title, TRAILERS)
    )


def lite_message(title="chore(demo): update demo config"):
    return "%s\n\n%s" % (title, TRAILERS)


def hook_check(repo, message_path, expected=0, env_extra=None):
    return cli(
        repo,
        "check-commit", "--repo", str(repo), "--hook", "--file", str(message_path),
        expected=expected, env_extra=env_extra,
    )


def test_hook_full_types_require_sections(tmp_path):
    repo = make_repo(tmp_path)
    for ctype in ("feat", "fix", "refactor", "perf", "test"):
        bad = write_msg(repo, "msg-bad.txt", "%s(demo): add demo feature\n\n%s" % (ctype, TRAILERS))
        result = hook_check(repo, bad, expected=2)
        assert result.returncode == 2
        good = write_msg(repo, "msg-good.txt", full_message("%s(demo): add demo feature" % ctype))
        result = hook_check(repo, good, expected=0)
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""


def test_hook_no_ac_types_auto_lite(tmp_path):
    repo = make_repo(tmp_path)
    for ctype in ("docs", "chore", "style", "ci", "build", "revert"):
        title = "%s(demo): update demo thing" % ctype
        only_title = write_msg(repo, "msg-lite.txt", lite_message(title))
        assert hook_check(repo, only_title, expected=0).stdout == ""
        with_why = write_msg(
            repo, "msg-why.txt",
            "%s\n\n## What & Why\nUpdate the demo thing.\n\n%s" % (title, TRAILERS),
        )
        assert hook_check(repo, with_why, expected=0).returncode == 0

    title = "chore(demo): update demo thing"
    config_path = repo / ".rdflow/config.json"
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    cfg["banned_words"] = ["bannedword123"]
    config_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cases = [
        # 缺 Impl-Model
        "%s\n\nMade-with: Tester\n" % title,
        # 中文标题
        "chore(demo): 更新演示配置\n\n%s" % TRAILERS,
        # trailer 乱序
        "%s\n\nMade-with: Tester\nImpl-Model: tester-model\n" % title,
        # 禁用词
        "%s\n\n## What & Why\nContains bannedword123 here.\n\n%s" % (title, TRAILERS),
    ]
    for index, text in enumerate(cases):
        path = write_msg(repo, "msg-bad-%d.txt" % index, text)
        assert hook_check(repo, path, expected=2).returncode == 2, text


def test_hook_secret_returns_3(tmp_path):
    repo = make_repo(tmp_path)
    chore = write_msg(
        repo, "msg-secret-chore.txt",
        "chore(demo): update demo config\n\n## What & Why\nSee %s here.\n\n%s" % (SECRET, TRAILERS),
    )
    result = hook_check(repo, chore, expected=3)
    assert "疑似密钥" in result.stdout
    feat = write_msg(
        repo, "msg-secret-feat.txt",
        full_message("feat(demo): add demo feature").replace("test_demo passes", "test_demo passes %s" % SECRET),
    )
    result = hook_check(repo, feat, expected=3)
    assert "疑似密钥" in result.stdout


def test_hook_strips_comments_and_scissor_diff(tmp_path):
    repo = make_repo(tmp_path)
    text = (
        "# please write a commit message\n"
        "feat(demo): add demo feature\n"
        "# another comment line\n"
        "\n"
        "## What & Why\n"
        "# comment inside body\n"
        "Add the demo feature for testing.\n"
        "\n"
        "## Requirements\n"
        "- FR-1: demo feature works\n"
        "- AC-1: test_demo passes\n"
        "\n"
        "%s"
        "# ------------------------ >8 ------------------------\n"
        "diff --git a/demo.txt b/demo.txt\n"
        "+secret %s\n"
        "+## Requirements\n"
        "+- FR-9: fake entry from diff\n" % (TRAILERS, SECRET)
    )
    path = write_msg(repo, "msg-scissor.txt", text)
    result = hook_check(repo, path, expected=0)
    assert result.returncode == 0
    assert result.stdout == ""


def test_hook_skips_git_auto_commits(tmp_path):
    repo = make_repo(tmp_path)
    for title in (
        "Merge branch 'feature/demo'",
        'Revert "feat(demo): add demo feature"',
        "fixup! feat(demo): add demo feature",
        "squash! feat(demo): add demo feature",
        "amend! feat(demo): add demo feature",
    ):
        path = write_msg(repo, "msg-auto.txt", title + "\n\nanything at all\n")
        assert hook_check(repo, path, expected=0).returncode == 0, title
    # 小写 revert(scope): 按 NO_AC_TYPES 走精简校验，缺 trailer 仍失败
    path = write_msg(repo, "msg-revert.txt", "revert(demo): revert demo change\n")
    assert hook_check(repo, path, expected=2).returncode == 2


def test_check_commit_default_compat_and_flag_guards(tmp_path):
    repo = make_repo(tmp_path)
    path = write_msg(repo, "msg-lite.txt", lite_message())
    # 未传 --hook：chore 只写标题+trailer 仍按完整格式失败
    result = cli(repo, "check-commit", "--file", str(path), expected=2)
    assert result.returncode == 2
    # --hook 缺 --file
    assert cli(repo, "check-commit", "--hook", expected=1).returncode == 1
    # --hook 与 --lite 混用
    assert cli(repo, "check-commit", "--hook", "--file", str(path), "--lite", expected=1).returncode == 1
    # --hook 与 --rev 混用
    assert cli(repo, "check-commit", "--hook", "--file", str(path), "--rev", "HEAD", expected=1).returncode == 1
    # --hook 与 --plan / --range 混用同样拒绝
    assert cli(repo, "check-commit", "--hook", "--file", str(path), "--plan", "x", expected=1).returncode == 1
    assert cli(repo, "check-commit", "--hook", "--file", str(path), "--range", "main..HEAD", expected=1).returncode == 1


def test_hook_disabled_by_env(tmp_path):
    repo = make_repo(tmp_path)
    bad = write_msg(repo, "msg-bad.txt", "feat(demo): add demo feature\n")
    for value in ("0", "off", "false", "OFF"):
        result = hook_check(repo, bad, expected=0, env_extra={"AGX_HOOKS": value})
        assert result.returncode == 0
        assert result.stdout == ""


def test_hook_uninitialized_repo_passes(tmp_path):
    repo = seed_repo(tmp_path)
    bad = write_msg(repo, "msg-bad.txt", "feat(demo): add demo feature\n")
    assert not (repo / ".rdflow/config.json").exists()
    result = hook_check(repo, bad, expected=0)
    assert result.returncode == 0
    assert result.stdout == ""


def test_real_git_commit_blocks_and_allows(tmp_path):
    repo = make_repo(tmp_path)
    cli(repo, "git-hook", "--apply")
    assert hook_path(repo).is_file()

    (repo / "feature1.txt").write_text("one\n", encoding="utf-8")
    git(repo, "add", "feature1.txt")
    blocked = git_run(repo, "commit", "-q", "-m", "feat(demo): add feature one")
    assert blocked.returncode != 0, blocked.stdout + blocked.stderr

    # git commit -m 那次失败不应产生提交；改好文件后用合规 chore 说明提交
    chore_msg = write_msg(repo, "chore-msg.txt", lite_message("chore(demo): add feature one"))
    git(repo, "commit", "-q", "--cleanup=whitespace", "-F", str(chore_msg))

    (repo / "feature2.txt").write_text("two\n", encoding="utf-8")
    git(repo, "add", "feature2.txt")
    feat_msg = write_msg(repo, "feat-msg.txt", full_message("feat(demo): add feature two"))
    git(repo, "commit", "-q", "--cleanup=whitespace", "-F", str(feat_msg))

    (repo / "feature3.txt").write_text("three\n", encoding="utf-8")
    git(repo, "add", "feature3.txt")
    bypass = git_run(
        repo, "commit", "-q", "-m", "feat(demo): add feature three",
        env_extra={"AGX_HOOKS": "off"},
    )
    assert bypass.returncode == 0, bypass.stdout + bypass.stderr

    # git commit --fixup 生成的 fixup! 提交说明直接放行
    (repo / "feature4.txt").write_text("four\n", encoding="utf-8")
    git(repo, "add", "feature4.txt")
    fixup = git_run(repo, "commit", "-q", "--fixup", "HEAD")
    assert fixup.returncode == 0, fixup.stdout + fixup.stderr


def test_missing_entry_script_fails_open(tmp_path):
    repo = make_repo(tmp_path)
    cli(repo, "git-hook", "--apply")
    # 切到缺少入口脚本的工作树等价于删除工作树里的两处入口
    shutil.rmtree(repo / ".agents/skills/agx-goal-flow", ignore_errors=True)
    assert not (repo / "skills/agx-goal-flow/scripts/agx_flow.py").exists()
    (repo / "feature.txt").write_text("open\n", encoding="utf-8")
    git(repo, "add", "feature.txt")
    result = git_run(repo, "commit", "-q", "-m", "feat(demo): anything goes")
    assert result.returncode == 0, result.stdout + result.stderr


def test_git_hook_preview_apply_check_and_no_portable_touch(tmp_path):
    repo = make_repo(tmp_path)
    cli(repo, "connect", "--apply")
    portable_path = repo / ".rdflow/portable.json"
    assert portable_path.is_file()
    portable_before = portable_path.read_bytes()
    target = hook_path(repo)
    assert not target.exists()

    preview = cli(repo, "git-hook")
    assert preview.returncode == 0
    assert not target.exists()

    cli(repo, "git-hook", "--apply")
    assert target.is_file()
    assert os.access(str(target), os.X_OK)
    assert portable_path.read_bytes() == portable_before

    assert cli(repo, "git-hook", "--check").returncode == 0

    first_bytes = target.read_bytes()
    cli(repo, "git-hook", "--apply")
    assert target.read_bytes() == first_bytes
    assert portable_path.read_bytes() == portable_before

    if os.name != "nt":  # Windows keeps no mode bits for Git to honour
        target.chmod(target.stat().st_mode & ~stat.S_IXUSR)
        assert cli(repo, "git-hook", "--check", expected=2).returncode == 2


def test_git_hook_remove_cleans_empty_hook_and_state(tmp_path):
    repo = make_repo(tmp_path)
    cli(repo, "git-hook", "--apply")
    target = hook_path(repo)
    state_path = repo / ".rdflow/local/git-hooks.json"
    assert target.is_file()
    assert state_path.is_file()

    preview = cli(repo, "git-hook", "--remove")
    assert preview.returncode == 0
    assert target.exists()
    assert state_path.exists()

    cli(repo, "git-hook", "--remove", "--apply")
    assert not target.exists()
    assert not state_path.exists()
    assert cli(repo, "git-hook", "--check", expected=2).returncode == 2

    # 钩子文件被手动删掉但本机状态仍有残留时，--remove --apply 只清理残留状态
    cli(repo, "git-hook", "--apply")
    assert target.is_file()
    assert state_path.is_file()
    target.unlink()
    removed = cli(repo, "git-hook", "--remove", "--apply")
    removed_output = removed.stdout + removed.stderr
    assert "已是最新" not in removed_output
    assert "没有受管块" in removed_output
    assert not state_path.exists()

    # 没有受管块的不可执行用户钩子在 --remove --apply 后权限与内容都不变
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("#!/bin/sh\necho user-only\n", encoding="utf-8")
    target.chmod(0o644)
    before_bytes = target.read_bytes()
    before_mode = stat.S_IMODE(target.stat().st_mode)
    removed = cli(repo, "git-hook", "--remove", "--apply")
    removed_output = removed.stdout + removed.stderr
    assert "已是最新" not in removed_output
    assert "没有受管块" in removed_output
    assert target.read_bytes() == before_bytes
    assert stat.S_IMODE(target.stat().st_mode) == before_mode


def test_git_hook_works_in_git_worktree(tmp_path):
    repo = make_repo(tmp_path)
    worktree = tmp_path / "linked"
    git(repo, "worktree", "add", "-q", "-b", "wt-feature", str(worktree))
    # 工作树里补齐入口与 init 配置（未提交文件直接落在工作树即可）
    copy_engine(worktree)
    cli(worktree, "init")
    cli(worktree, "git-hook", "--apply")
    expected = hook_path(worktree)
    assert expected.is_file()
    assert os.access(str(expected), os.X_OK)
    assert cli(worktree, "git-hook", "--check").returncode == 0

    (worktree / "wt.txt").write_text("wt\n", encoding="utf-8")
    git(worktree, "add", "wt.txt")
    blocked = git_run(worktree, "commit", "-q", "-m", "feat(demo): add wt file")
    assert blocked.returncode != 0, blocked.stdout + blocked.stderr
    chore_msg = write_msg(worktree, "wt-msg.txt", lite_message("chore(demo): add wt file"))
    git(worktree, "commit", "-q", "--cleanup=whitespace", "-F", str(chore_msg))


def test_git_hook_preserves_existing_shell_hook(tmp_path):
    repo = make_repo(tmp_path)
    target = hook_path(repo)
    target.parent.mkdir(parents=True, exist_ok=True)
    original = "#!/bin/sh\necho user-hook-ran >> hook-ran.txt\n"
    target.write_text(original, encoding="utf-8")
    target.chmod(0o755)

    cli(repo, "git-hook", "--apply")
    merged = target.read_text(encoding="utf-8")
    assert merged.startswith(original)
    assert "# agx-goalkit:commit-msg:start" in merged
    assert "# agx-goalkit:commit-msg:end" in merged

    (repo / "feature.txt").write_text("feature\n", encoding="utf-8")
    git(repo, "add", "feature.txt")
    blocked = git_run(repo, "commit", "-q", "-m", "feat(demo): add feature")
    assert blocked.returncode != 0, blocked.stdout + blocked.stderr
    assert (repo / "hook-ran.txt").is_file()

    chore_msg = write_msg(repo, "chore-msg.txt", lite_message("chore(demo): add feature"))
    git(repo, "commit", "-q", "--cleanup=whitespace", "-F", str(chore_msg))
    assert "user-hook-ran" in (repo / "hook-ran.txt").read_text(encoding="utf-8")

    cli(repo, "git-hook", "--remove", "--apply")
    assert target.read_text(encoding="utf-8") == original


def test_git_hook_rejects_non_shell_and_symlink(tmp_path):
    repo = make_repo(tmp_path)
    target = hook_path(repo)
    target.parent.mkdir(parents=True, exist_ok=True)
    python_hook = "#!/usr/bin/env python3\nprint('user hook')\n"
    target.write_text(python_hook, encoding="utf-8")
    target.chmod(0o755)
    before = target.read_bytes()
    result = flow_run(repo, "git-hook", "--apply")
    assert result.returncode in (1, 2), result.stdout + result.stderr
    assert target.read_bytes() == before

    # 符号链接钩子同样拒绝
    target.unlink()
    real_target = repo / "real-hook.sh"
    real_target.write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
    target.symlink_to(real_target)
    real_before = real_target.read_bytes()
    result = flow_run(repo, "git-hook", "--apply")
    assert result.returncode in (1, 2), result.stdout + result.stderr
    assert target.is_symlink()
    assert real_target.read_bytes() == real_before


def test_git_hook_rejects_core_hooks_path(tmp_path):
    repo = make_repo(tmp_path)
    git(repo, "config", "core.hooksPath", ".githooks")
    target = hook_path(repo)

    assert cli(repo, "git-hook", expected=1).returncode == 1
    assert cli(repo, "git-hook", "--apply", expected=1).returncode == 1
    assert cli(repo, "git-hook", "--remove", expected=1).returncode == 1
    assert cli(repo, "git-hook", "--check", expected=2).returncode == 2
    assert not target.exists()
    assert git(repo, "config", "--get", "core.hooksPath").strip() == ".githooks"


def test_git_hook_rejects_hand_edit_and_upgrades_prior(tmp_path):
    repo = make_repo(tmp_path)
    cli(repo, "git-hook", "--apply")
    target = hook_path(repo)
    applied = target.read_text(encoding="utf-8")
    assert "# agx-goalkit:commit-msg:start" in applied

    # 手工改坏受管块：安装与移除都拒绝，原文件不变
    hand_edited = applied.replace("python3", "pythonX", 1)
    target.write_text(hand_edited, encoding="utf-8")
    target.chmod(0o755)
    before = target.read_bytes()
    assert flow_run(repo, "git-hook", "--apply").returncode in (1, 2)
    assert target.read_bytes() == before
    assert flow_run(repo, "git-hook", "--remove", "--apply").returncode in (1, 2)
    assert target.read_bytes() == before

    # 旧版受管块摘要与本机记录一致时可原地升级
    old_block_text = applied.replace("python3", "pythonX", 1)
    target.write_text(old_block_text, encoding="utf-8")
    target.chmod(0o755)
    lines = old_block_text.splitlines()
    start = lines.index("# agx-goalkit:commit-msg:start")
    end = lines.index("# agx-goalkit:commit-msg:end")
    old_block = "\n".join(lines[start:end + 1])
    old_digest = hashlib.sha256(old_block.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    state_path = repo / ".rdflow/local/git-hooks.json"
    state_path.write_text(
        json.dumps({"v": 1, "hooks": {"commit-msg": old_digest}}) + "\n", encoding="utf-8"
    )
    cli(repo, "git-hook", "--apply")
    upgraded = target.read_text(encoding="utf-8")
    assert "pythonX" not in upgraded
    assert "python3" in upgraded
    assert cli(repo, "git-hook", "--check").returncode == 0


def test_release_metadata_2_3_0():
    for folder in (".cursor-plugin", ".claude-plugin"):
        plugin = json.loads((ROOT / folder / "plugin.json").read_text(encoding="utf-8"))
        assert plugin["version"] == "2.4.0"
        assert "hooks" not in plugin
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 6
    for skill in skills:
        assert skill.read_text(encoding="utf-8").count('version: "2.4.0"') == 2, skill
    flow_skill = ROOT / "skills/agx-goal-flow/SKILL.md"
    assert len(flow_skill.read_text(encoding="utf-8").splitlines()) < 180
    assert "## 2.4.0" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
