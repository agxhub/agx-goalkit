# Quick start (English)

Start in a connected repo with `python3 .agents/skills/agx-goal-flow/scripts/agx_flow.py context`. Use `--size B` for a recurring or high-risk bug.

This skill takes one requirement from a sentence to a release, then writes the result back into the project's knowledge. Eight stages, each with an artifact and a gate. `scripts/agx_flow.py` decides whether a gate passes. It uses only the Python standard library (3.8+). It never pushes, deploys, or rewrites Git history.

## Six rules

1. **Spec before code.** Behaviour is written into a plan first. To change behaviour, change the plan first.
2. **Test before implementation.** Write a failing test, watch it fail, then write the minimal code.
3. **Evidence before claims.** Run the proving command and read its output before saying "passes", "fixed", or "shipped".
4. **The user picks the models.** Ask which model writes the master plan, which writes sub plans, which implements, and who accepts the work. Record them. Never choose or invent one.
5. **No scope creep.** Change only what the requirement and the plan name. Ask before touching anything else.
6. **The implementer does not accept its own work.** The verifier is chosen by the user and cannot be the implementer. The acceptance record carries the verifier and the command output.

## Stages

| Stage | Artifact | Gate | Details |
| --- | --- | --- | --- |
| 1 Clarify | `brief.md` | brief complete: problem, success criteria, non-goals | [01-clarify.md](01-clarify.md) |
| 2 Research | research ledger, gap analysis, proposal | ledger S0–S8 done and a verdict, or skipped with a reason | [02-research.md](02-research.md) |
| 3 Plan | `*.plan.md` | plans pass lint and leave `pending/`; models recorded | [03-plan.md](03-plan.md) |
| 4 Implement | code and tests | tests for the current item pass | [04-implement.md](04-implement.md) |
| 5 Commit | commits with requirements and trailers | message passes `check-commit` | [agx-goal-commit](../../agx-goal-commit/SKILL.md) |
| 6 Review | review report | no must-fix findings | [agx-goal-review](../../agx-goal-review/SKILL.md) |
| 7 Ship | ship record | the full test command really ran and exited 0 | [07-ship.md](07-ship.md) |
| 8 Learn | module summaries | what was updated is recorded | [08-knowledge.md](08-knowledge.md) |

Stages 4–6 loop once per work item. The detail files are written in Chinese.

## Skill family

This skill, agx-goal-flow, holds the engine. Six sibling skills each own one job and forward the same `scripts/agx_flow.py` command to it. Install all seven into the same skills directory.

| Skill | Owns |
| --- | --- |
| [agx-goal-fix](../../agx-goal-fix/SKILL.md) | the shortest path for a small, well-understood fix |
| [agx-goal-commit](../../agx-goal-commit/SKILL.md) | commits and commit messages |
| [agx-goal-review](../../agx-goal-review/SKILL.md) | code review and the gate that leaves implementation |
| [agx-goal-resume](../../agx-goal-resume/SKILL.md) | freeze, resume, blocked, unattended budgets |
| [agx-goal-knowledge](../../agx-goal-knowledge/SKILL.md) | per-module summaries (`scan_changes.py`) |
| [agx-goal-write](../../agx-goal-write/SKILL.md) | documents: decide whether people or AI agents will read it, then write it that way |

## Size first

| Size | When | Path |
| --- | --- | --- |
| S | cause is clear, one or two files, no interface change | use agx-goal-fix: one-paragraph requirement, failing test, fix, formatted commit, verify. No research, no plan |
| B | a bug with an unclear cause, a recurring one, or one on a critical path such as money or concurrency | all stages, one short `bugfix` spec with current, expected and unchanged behaviour, a reproduction and regression tests |
| M | one feature inside one stack | all stages, a single plan |
| L | two or more stacks, or several delivery waves, or external designs to compare | all stages, a master plan plus sub plans |

## Commands

```bash
python3 scripts/agx_flow.py init                          # once per repository
python3 scripts/agx_flow.py status                        # where am I, what is next
python3 scripts/agx_flow.py start --topic <name> --size B|M|L [--max-gate-retries 3] [--deadline "+2h"]
python3 scripts/agx_flow.py advance --topic <name>        # check the gate, move on
python3 scripts/agx_flow.py budget --topic <name> [--max-gate-retries 5] [--deadline "+1h"]   # view or change the budget

# planning: models and the verifier come from the user
python3 scripts/agx_flow.py models --topic <name> --master-plan "<model>" --sub-plan "<model>" --impl "<model>" \
  --verifier "<human | model | script>"
python3 scripts/agx_flow.py new-plan --kind master|sub|single --name <name> --plan-model "<model>" --topic <name>
python3 scripts/agx_flow.py check-plan <plan>
python3 scripts/agx_flow.py activate-plan <plan>          # right before implementation
python3 scripts/agx_flow.py link-plan <plan> --topic <name>

# evidence and verified experience
python3 scripts/agx_flow.py coverage --topic <name> [--check] [--json]   # declared scenarios and their tests
python3 scripts/agx_flow.py asset record --id <id> --kind rule --evidence <file>
python3 scripts/agx_flow.py asset promote --id <id> --reviewer human --run "<command>"
python3 scripts/agx_flow.py git-hook [--apply | --check] [--remove]       # local commit-msg hook

# commits: flexible cadence, fixed format
python3 scripts/agx_flow.py commit-msg --type feat --scope <module> --desc "<title>" \
  --why "<what and why>" --fr "<requirement>" --ac "<how to verify>" \
  --plan <plan-id> --impl-model "<model>"
git commit --cleanup=whitespace -F .rdflow/local/COMMIT_MSG
python3 scripts/agx_flow.py check-commit [--rev REV | --range A..B | --plan <plan-id>]
python3 scripts/agx_flow.py trace --plan <plan-id>

# interrupted work
python3 scripts/agx_flow.py freeze --task "<item>" --state red|green|unknown --reason "<why>" --next "<first thing to do>"
python3 scripts/agx_flow.py resume
python3 scripts/agx_flow.py resume --done

# blocked: someone must decide or provide something before work can continue
python3 scripts/agx_flow.py advance --topic <name> --blocked "<what or who you are waiting for>"
python3 scripts/agx_flow.py resume --done --topic <name>   # once it is resolved

# leaving implementation: the script runs the command and requires exit code 0
# the gate also requires a ledger whose stage matches its history,
# a verifier that is not the implementer,
# every commit made on the branch since the build base to be well-formed and inside the plan's scope globs,
# no uncommitted new file inside that scope,
# and no file shared with another work item that is still in implementation
# the ship gate then requires the acceptance record this gate writes
python3 scripts/agx_flow.py advance --topic <name> --run "<full test command>"
python3 scripts/agx_flow.py advance --topic <name> --outcome merged|pr|released|deployed|kept|discarded --note "<evidence>"

python3 scripts/agx_flow.py self-test                     # before publishing this skill
```

On Windows use `py -3` instead of `python3`.

## Commit format

```text
<type>(<scope>): <english description>

## What & Why
<one to three sentences>

## Requirements
- FR-1: <functional requirement>
- NFR-1: <non-functional requirement, optional>
- AC-1: <acceptance criterion>

Plan-Id: <plan file name without .plan.md>
Plan-File: <plans dir>/<plan file name>
Plan-Model: <model that wrote the plan>
Impl-Model: <model that implemented this change>
Made-with: <signer>
```

Only these five trailers are allowed, in this order. `Impl-Model` is always required. `Plan-Model` is required when `Plan-Id` is present. AI tools are never listed as authors or co-authors.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Step complete. `commit-msg` only writes a draft; nothing is committed |
| 1 | Environment problem: not a Git repository, or `self-test` failed |
| 2 | Bad arguments or a gate refused. The output lists what is missing |
| 3 | A suspected secret in the commit message. Nothing was written |

## Outward actions

Pushing, opening a merge request, tagging, publishing, deploying, and data migrations each need the user's explicit consent. When one of them did not succeed, say "not yet" and show the original error.
