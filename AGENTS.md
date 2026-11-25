# AGENTS.md — Rules for AI Coding Agents

Read this before doing any work in this repository. You must also follow everything in [CONTRIBUTING.md](CONTRIBUTING.md). Where the two differ, the stricter rule wins.

Several humans **and** several agents work in this repo at the same time. Your job is to make progress on your assigned issue without stepping on anyone else's work.

---

## Before you start

1. **Sync:** `git fetch origin && git checkout main && git pull --rebase origin main`.
2. **Have an issue.** Work only on an issue you were given. If none was given, ask the human who launched you — don't pick one yourself.
3. **Check it isn't claimed** by someone else (`gh issue view <n>`). If it's assigned to another person or agent, stop and report back.
4. **Claim it:** comment `Claimed by agent (launched by <name>) — branch agent/<n>-<slug>`.
5. **Branch:** `git checkout -b agent/<issue#>-<short-slug>`. Never work directly on `main` or on another person's branch.
6. **Read before writing:** `README.md`, `docs/architecture.md`, relevant ADRs in `docs/decisions/`, and the code you're about to change.

## While working

- **Stay in scope.** Change only what the issue needs. Unrelated bugs or ideas → note them in your final report (or open an issue if asked); don't fix them in this branch.
- **Touch as few files as possible.** Shared/hot files (config, schemas, core modules, lockfiles) — mention in the issue that you're editing them.
- **Commit small and often** with Conventional Commit messages referencing the issue: `feat(ui): add export button (#42)`.
- **Stage deliberately:** `git add <specific files>` — never `git add .` / `git add -A` without reviewing `git status`.
- **Match existing style and structure.** Follow the patterns already in the codebase; don't introduce new frameworks, libraries, or folder layouts without an ADR approved by a human.
- **Run the formatter, linter and tests** before every push. Don't push red builds.
- **Rebase on `origin/main`** before opening a PR; resolve conflicts only in your own changes. If a conflict involves someone else's code, stop and ask.

## Never

- Push to `main`, force-push to any branch you didn't create, or merge your own PR.
- Run `git reset --hard`, `git clean -fd`, `git push --force` (use `--force-with-lease` on your own branch only), or delete branches you didn't create.
- Commit secrets, `.env` files, credentials, real patient/participant data, or large binaries.
- Paste confidential sponsor or patient data into prompts, logs, or external services.
- Disable tests, linters, CI checks, or pre-commit hooks to make something pass.
- Modify `CONTRIBUTING.md`, `AGENTS.md`, CI config, or repository settings unless the issue is explicitly about that.

## Finishing

1. Push your branch and open a **Draft PR** using the template, with `Closes #<n>`, a summary, how you tested it, and `🤖 AI-assisted` in the description.
2. A **human must review and merge**. Mark the PR ready for review only once CI is green.
3. Leave a final comment on the issue: what changed, what's left, any risks or follow-ups.
4. If you get stuck or blocked, **stop and report** what you tried — don't guess at requirements.

## Multiple agents at once

- **One agent per issue, one branch per agent.** Two agents never share a branch.
- Prefer **separate git worktrees** (`git worktree add ../wt-42 agent/42-slug`) so parallel agents don't overwrite each other's working files.
- Split parallel work by **file/module boundaries** so branches don't overlap; if two issues need the same file, do them sequentially.
- Before editing, check for open PRs touching the same files: `gh pr list --search "<filename>"`.
