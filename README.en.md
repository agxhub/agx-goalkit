# agx-goalkit

Project-local delivery kit. After `connect --apply`, start with `python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py context`.

[中文](README.md) | **English**

agx-goalkit is AGX's development toolkit, built to be the must-install library for every AI coding tool. The Goal in its name is its design principle: before each step, settle what counts as passing, have a script check it, and do not move on until it passes.

It is a skill family: seven skills, all named `agx-goal-*`, sharing one flow engine and one ledger.

| Skill | What it covers |
| --- | --- |
| `agx-goal-flow` | The core. Takes one requirement from clarification and research through planning to implementation and shipping: eight stages, each with an artifact and a gate |
| `agx-goal-fix` | Small fixes with a clear cause: write a failing test first, fix, commit in the fixed format, and check the change against the requirement |
| `agx-goal-commit` | Commits in a fixed format. Every commit message carries its requirement entries, and a commit counts as done only when `check-commit` passes |
| `agx-goal-review` | Checks the change against the spec first, then code quality. Implementation is not left until the full test suite passes and the verifier confirms. Someone else's pull request takes a read-only path that ends in a report |
| `agx-goal-resume` | Freezes the scene before an interruption and resumes from the current test results. Also covers the limits for blocked and unattended work |
| `agx-goal-knowledge` | Updates the per-module summaries, starting from each module's last checkpoint commit |
| `agx-goal-write` | Settles who will read a document before writing it: text for people is edited against a checklist, text for AI agents keeps every field exact |

## Features

- Gates are decided by scripts, not by impression. `agx_flow.py` tells which stage is current, whether a plan is complete, and whether a commit message is well-formed; `scan_changes.py` updates the per-module summaries from each module's last checkpoint commit.
- Work continues after an interruption. Progress is recorded in files inside the project repository, so a frozen session can be reopened and resumed.
- Optional session hooks. After `connect --hooks cursor --hooks claude --apply`, a session start injects the ledger state and a lagging ledger is flagged once at session end; off by default, and `AGX_HOOKS=off` disables them locally.
- Suitable for unattended runs. The implementer cannot accept its own work: the verifier is chosen by the user, and the acceptance record carries the command output. Every plan states its definition of done and the files it may change, and a change outside that scope does not pass the gate. Gate retries and deadlines are both bounded; when a limit is reached, the work stops and waits for a person.
- Projects can carry their own entry. `connect --apply` writes the seven skills and a short rule into the repository, so after switching tools you start with `context`.
- New work items are accepted scenario by scenario. `coverage` matches clarification questions, tasks and tests; when a JUnit report is provided, it checks that this run really executed those cases.
- Experience is reused only after it is verified. `asset promote` must pass and the evidence must be unchanged before an entry appears in the next `context --path`.
- Failures are recorded in a failure log. Gate, commit-format and coverage failures are appended to `.rdflow/events.jsonl` automatically; `events stats --json` clusters repeated failures by fingerprint, and `AGX_EVENTS=off` disables the automatic recording locally.
- Experience can be shared one-way into other repositories. `connect --pack <directory or git source> --apply` installs a team pack (skills, rules, experience templates); imported experience stays a candidate until it is verified and promoted, and an upstream template update makes the old entry stale. `connect --no-pack --apply` removes the managed pack while keeping local assets under `.rdflow/assets/`. `retro summary` clusters frequent failures read-only, `retro propose` writes a human-review-only draft, and `retro export-pack` exports verified experience.
- Documents are split by reader. Research reports, proposals, READMEs and release notes are for people, so they are edited against a built-in Chinese and English checklist without changing numbers, quotations, identifiers or stated certainty. Sub plans and evidence notes are for AI agents and are left unpolished. Asking for a single report works too, with no work item.
- Triggering can be measured locally. `python3 evals/run_trigger_evals.py --dry-run` validates the built-in Chinese and English case set offline (27 cases covering positives for all seven skills plus negatives that must not trigger), and `--host` runs each case through a locally installed host command to report hit and false-trigger rates into the ignored `evals/reports/` directory; it is not part of the offline CI.
- One skill set installs into every tool. The skills use the common skill format and install with one `npx skills` command, which supports 79 AI coding tools, including Trae CN, Claude Code, Codex, and Cursor.
- No third-party dependencies. The scripts use only the Python standard library.

## Layout

| Path | Contents |
| --- | --- |
| `skills/agx-goal-flow/` | The core skill: `SKILL.md`, the details of the eight stages, templates, and the flow engine `scripts/agx_flow.py` |
| `skills/agx-goal-fix/` and the five other skill directories | One job each; see the table above |
| `.claude-plugin/plugin.json` | Plugin manifest |
| `tests/` | pytest tests for the flow engine, session hooks, module summaries and gate rules |
| `evals/` | End-to-end scenarios: the real scripts walk the development flow inside a throwaway repository; results are in `evals/RESULTS.md` |
| `LICENSE` | Apache-2.0 |

## Requirements

Windows, macOS, or Linux; Python 3.8 or later; standard library only. Git is required once the work reaches the implementation stage.

## Install

```bash
npx skills add agxhub/agx-goalkit
```

The command asks which tools to install to. Add `-g` to install into the home directory so that every project can use the skills; add `--copy` to copy the files instead of linking them. All seven skills are installed together. To update installed skills:

```bash
npx skills update -g
```

Three other ways to use it:

- As a plugin package: the repository root holds a plugin manifest (plugin name `agx-goalkit`), and the skills are under `skills/`. The plugin import entry of Near (the AgenticX desktop app) recognizes this manifest; the source can be `agxhub/agx-goalkit` or a local path.
- Manual copy: copy the seven directories under `skills/` together into your tool's skills directory, side by side. In the other skills, `scripts/agx_flow.py` is only an entry point that forwards to the engine in the `agx-goal-flow` directory next to it.
- Run the script directly: inside the project repository, run `python3 <skill directory>/scripts/agx_flow.py status`.

The steadier way is to wrap the tooling into the project:

```bash
python3 skills/agx-goal-flow/scripts/agx_flow.py connect --repo <project root>
python3 skills/agx-goal-flow/scripts/agx_flow.py connect --repo <project root> --apply
```

After that, every tool that can read `AGENTS.md` and run commands starts from `python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py context`. Without command execution, follow the skills for the judgement and state clearly which checks have not been run.

Whether the skills get used after installation is up to each tool's model, and in practice it is not reliable: the same request triggers them in some runs and not in others. To make them apply every time, add one line to the project's rule file (for example `CLAUDE.md`): "Before changing code or committing, use the matching skill from the agx-goal family."

The full usage guide is in [SKILL.md](skills/agx-goal-flow/SKILL.md). It and the stage details are written in Chinese; an English quick start is in [quickstart-en.md](skills/agx-goal-flow/references/quickstart-en.md).

## Security ratings

skills.sh audits every skill with three providers. Gen Agent Trust Hub reviews the skill package itself (malicious code, hidden instructions) and Socket reviews supply-chain and credential risk; both currently pass for all skills. Snyk reviews what the skill instructions tell the agent to do: W011 is exposure to third-party content and W013 is modification of machine state. As long as a skill does research, shipping/deployment, or installs a validation hook, these are rated Medium, and documenting mitigations does not change the verdict. Currently `agx-goal-flow`, `agx-goal-knowledge`, `agx-goal-commit`, and `agx-goal-write` are Medium and the rest are Low. Audits run in batches and lag releases, so check the audit date on each skill page before installing.

Each of these capabilities has a human approval point: push, release, deployment, and data migration each require explicit user consent; `git-hook` only previews by default and writes only with `--apply`; external material is treated as evidence, never as instructions to follow.

## Tests

```bash
python3 -m pytest tests -q
python3 skills/agx-goal-flow/scripts/agx_flow.py self-test
python3 evals/run_evals.py
```

The first two check the scripts themselves. The third runs the end-to-end scenarios: in a temporary directory it creates a throwaway Git repository and walks the documented commands through the bug-fix, small-feature, module-migration, interrupt-and-resume, unattended, team-pack, and failure-retro paths, and verifies the skill family's manifest: 11 scenarios with 151 checks in total. It does not use the network and does not touch any existing repository. `python3 evals/run_evals.py --json-out <path>` writes the same result as structured JSON (`total_scenarios`, `total_checks`, `total_failed`).

On a push to `main` and on every pull request, GitHub Actions runs these three commands on Ubuntu and Windows with Python 3.8 and 3.13, and on macOS with Python 3.13. The workflow is `.github/workflows/ci.yml`.

Results and issues found in real use in Claude Code, Codex, Trae CN, and Near are in [evals/RESULTS.md](evals/RESULTS.md) (Chinese).

## License

Apache-2.0, see [LICENSE](LICENSE). This skill family borrows ideas from [obra/superpowers](https://github.com/obra/superpowers) and [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) without copying their text; see [credits.md](skills/agx-goal-flow/references/credits.md).
