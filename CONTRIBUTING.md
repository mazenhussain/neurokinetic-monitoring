# Team 19 — Collaboration & Coding Practices

This is the working agreement for everyone who touches the codebase: team members **and** AI coding agents (Claude Code, Copilot, Cursor, etc.). Agents follow everything here plus the extra rules in [AGENTS.md](AGENTS.md).

> **The golden rule:** never surprise a teammate. Claim before you start, sync before you code, small PRs, and leave the repo better documented than you found it.

---

## 1. The Daily Loop (TL;DR)

```bash
# 1. Sync
git checkout main
git pull --rebase origin main

# 2. Claim an issue on the board (assign yourself, move to "In Progress")

# 3. Branch
git checkout -b feat/42-sensor-calibration

# 4. Work in small commits
git add -p                      # stage hunks deliberately
git commit -m "feat(sensor): add offset calibration routine (#42)"

# 5. Stay current (at least daily, and always before opening a PR)
git fetch origin
git rebase origin/main

# 6. Push and open a PR
git push -u origin feat/42-sensor-calibration
# Open PR → link "Closes #42" → request a reviewer
```

---

## 2. Issues: Claim Before You Code

All work starts from an issue. No issue, no branch.

1. **Check the board first** (GitHub Projects: `Backlog → Ready → In Progress → In Review → Done`).
2. **Claim it:** assign yourself *and* comment `Claiming this — ETA <date>`. Agents comment `Claimed by agent (<who launched it>)`.
3. **One owner per issue.** If an issue is already assigned, talk to the owner before touching it.
4. **WIP limit:** max **2** issues "In Progress" per person/agent at once.
5. **Stale claims:** no commits or updates for **3 days** → the claim can be released after pinging the owner.
6. **Too big?** If an issue will take > 2 days, split it into sub-issues before starting.
7. **Found something unrelated?** Open a new issue — don't fix it silently in your current branch.

### A good issue contains
- **Goal** — what and why (link the requirement / DHF item if applicable)
- **Acceptance criteria** — checklist of what "done" means
- **Files/areas likely affected** — helps avoid two people editing the same file
- **Labels** — `type:` (feat/bug/docs/chore), `area:` (firmware/ui/ml/…), `priority:`

---

## 3. Branching

- **`main` is always deployable/demo-able.** `main` is not protected on GitHub, so this is a team rule: never push directly to `main`. Every change goes in through a PR with 1 approval and passing CI.
- **One branch per issue**, branched from the latest `main`.
- **Naming:** `<type>/<issue#>-<short-kebab-description>`

| Type | Use for | Example |
|------|---------|---------|
| `feat/` | New functionality | `feat/42-sensor-calibration` |
| `fix/` | Bug fixes | `fix/57-ui-crash-on-empty-data` |
| `docs/` | Documentation only | `docs/12-setup-guide` |
| `refactor/` | No behaviour change | `refactor/63-split-data-module` |
| `test/` | Tests only | `test/70-filter-unit-tests` |
| `chore/` | Tooling, deps, CI | `chore/5-add-linter` |
| `agent/` | Branches created by AI agents | `agent/88-add-logging` |

- **Short-lived branches:** aim to merge within **1–3 days**. Long-running branches = painful merges.
- **Delete branches after merge.**
- **Never** work on someone else's branch without asking. To build on it, branch off it and say so in the PR.

---

## 4. Commits

**Commit often, push at least daily.** Unpushed work is invisible to the team and lost if your laptop dies.

### Rules
- **One logical change per commit.** "Add calibration routine" and "fix typo in README" are two commits.
- **Every commit should build/run.** Don't commit half-broken code to shared branches.
- **Review what you stage:** use `git add -p` or `git status` + `git diff --staged` before committing. Never `git add .` blindly.
- **Never commit:** secrets/API keys, `.env` files, patient/participant data (PHI), large binaries, build outputs, `node_modules/`, `__pycache__/`, IDE settings.

### Message format — [Conventional Commits](https://www.conventionalcommits.org/)

```
<type>(<scope>): <imperative summary, ≤ 72 chars> (#issue)

<optional body: WHY this change was made, not what — the diff shows what>
```

Examples:
```
feat(ui): add live plot of EMG signal (#31)
fix(firmware): debounce start button to prevent double trigger (#57)
docs(readme): add Windows setup instructions (#12)
refactor(ml): extract feature pipeline into its own module (#63)
```

Bad: `update`, `fixed stuff`, `asdf`, `final final v2`.

---

## 5. Staying in Sync & Avoiding Conflicts

- **Pull before you start, every session:** `git pull --rebase origin main`.
- **Rebase your branch on `main`** at least once a day and right before opening a PR:
  ```bash
  git fetch origin && git rebase origin/main
  git push --force-with-lease     # only on YOUR OWN branch
  ```
- **Never `--force` push to `main` or a shared branch.** Use `--force-with-lease` and only on branches you own.
- **Announce edits to hot files** (shared config, schemas, core modules) in the team chat before you start.
- **Resolving conflicts:** if the conflict is in code someone else wrote, ask them before choosing a side. Re-run tests after resolving.
- **Lockfiles** (`package-lock.json`, `poetry.lock`, …): never hand-edit; regenerate with the package manager.

---

## 6. Pull Requests

- **Small PRs:** target < 400 changed lines. Big PRs get skimmed, not reviewed.
- **Title** follows the commit format: `feat(sensor): add offset calibration (#42)`.
- **Description** uses the PR template: what, why, how tested, screenshots for UI, `Closes #42`.
- **Open a Draft PR early** if you want feedback before it's done.
- **Self-review first:** read your own diff on GitHub before requesting review.
- **CI must pass** (lint, tests, build) before review.
- **At least 1 human approval** required. AI-authored PRs always need a human reviewer.
- **Merge strategy:** **Squash and merge** (one clean commit per issue on `main`). The PR author merges after approval.
- After merging: delete the branch, move the issue to Done, pull `main` locally.

### Reviewing
- Review within **24 hours** of being requested (or say when you can).
- Check: correctness, readability, tests, no secrets/PHI, matches acceptance criteria.
- Be kind and specific. Prefix optional comments with `nit:`. Approve when it's good enough, not perfect.
- Use "Request changes" only for real blockers.

---

## 7. Project Structure

Keep a predictable layout so humans and agents can find things without asking:

```
project-root/
├── README.md            # What it is, how to set up & run (keep current!)
├── CONTRIBUTING.md      # This file
├── AGENTS.md            # Rules for AI agents
├── CLAUDE.md            # Points Claude Code at AGENTS.md
├── .gitignore
├── .env.example         # Template of required env vars (no real values)
├── .github/
│   ├── pull_request_template.md
│   ├── ISSUE_TEMPLATE/
│   └── workflows/       # CI
├── docs/
│   ├── architecture.md  # High-level design + diagram
│   ├── decisions/       # ADRs: 0001-use-python-for-backend.md, ...
│   └── setup.md
├── src/                 # Application code, split by module/feature
├── tests/               # Mirrors src/ structure
├── scripts/             # Dev/utility scripts
├── data/                # Small SAMPLE data only — real data stays out of git
└── hardware/            # CAD, schematics, firmware (if applicable)
```

### Conventions
- **One responsibility per file/module.** If a file passes ~400 lines, consider splitting it.
- **Consistent naming:** pick one per language and enforce it (e.g. Python `snake_case.py`, JS/TS `camelCase` variables + `PascalCase` components).
- **Config is not code:** settings live in config files / env vars, never hard-coded.
- **Docs live next to the code** and are updated *in the same PR* as the change.
- **Architecture Decision Records (ADRs):** any significant decision (framework choice, data format, algorithm) gets a short markdown file in `docs/decisions/` — context, decision, consequences. These double as evidence for the **Design History File**.

---

## 8. Code Quality

- **Formatter + linter run automatically** (pre-commit hook and CI). Don't argue about style — let the tool decide.
  - Python: `ruff` + `ruff format` (or `black`) · JS/TS: `eslint` + `prettier` · C/C++: `clang-format`
- **Tests:** new features and bug fixes include tests. A bug fix starts with a test that reproduces the bug.
- **No dead code or commented-out blocks** — git remembers it for you.
- **Comments explain *why*, not *what*.**
- **Dependencies:** add only with a reason stated in the PR; pin versions.
- **Error handling:** fail loudly and clearly; no silent `except: pass`.

---

## 9. Security, Privacy & Data

This is a biomedical project — treat data handling seriously.

- **No secrets in git.** Use `.env` (gitignored) + `.env.example`. If a secret is committed, tell the team immediately and rotate it — deleting the commit is not enough.
- **No real patient or participant data in the repo, issues, PRs, chat logs, or AI prompts.** Use synthetic or de-identified sample data only (see the Personal Health Information lecture).
- **Large files** (datasets, videos, CAD exports) go in the shared drive or Git LFS — not plain git.
- **Don't paste confidential sponsor/IP material into external AI tools** unless the team's IP agreement allows it.

---

## 10. Communication

- **Async first:** decisions go in issues/PRs so there's a written record — not only in DMs.
- **Daily (or per-session) check-in** in the team chat: *yesterday / today / blockers*.
- **Blocked for > 2 hours?** Ask. Tag the issue `blocked` and say what you need.
- **Weekly sync:** review the board, re-prioritize, re-assign stale issues.
- **Traceability:** link issues/PRs to requirements and design reviews so the DHF can cite them.

---

## 11. Definition of Done

An issue is **Done** only when:

- [ ] Acceptance criteria met
- [ ] Code merged to `main` via an approved PR
- [ ] CI green (lint, tests, build)
- [ ] Tests added/updated
- [ ] README/docs updated if behaviour or setup changed
- [ ] No secrets, PHI, or large files committed
- [ ] Issue closed and branch deleted
- [ ] DHF/design records updated if it's a design change

---

## 12. Quick Reference — Recovering From Mistakes

| Situation | Command |
|-----------|---------|
| Undo last commit, keep changes | `git reset --soft HEAD~1` |
| Discard local changes to one file | `git restore <file>` |
| Stash work to switch branches | `git stash push -m "wip"` → `git stash pop` |
| Committed to `main` by accident (not pushed) | `git branch feat/x && git reset --hard origin/main && git checkout feat/x` |
| Rebase went wrong | `git rebase --abort` (or `git reflog` to find the old state) |
| Undo a pushed commit on `main` | `git revert <sha>` via a PR — never rewrite `main` |

When in doubt, **stop and ask** before running anything with `--force`, `reset --hard`, or `clean -fd`.
