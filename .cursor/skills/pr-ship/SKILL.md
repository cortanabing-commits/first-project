---
name: pr-ship
description: Use when committing, pushing, or opening or updating a pull request for completed work.
---

# PR ship

Ship changes cleanly: focused commits, repo checks passing, no secrets staged, and a PR summary a reviewer can trust.

## When to use

- After implementation is ready to commit
- Before `git push` and before opening or updating a PR
- When asked to ship, publish, or land a branch

Run **qa-review** first. Do not ship on a FIX verdict.

## Steps

1. Inspect `git status`, `git diff`, and recent `git log`. Keep commits focused on one purpose. Use conventional prefixes: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`.
2. Run the repo checks:
   ```bash
   python -m pip install -e ".[dev]"
   pytest
   node tests/engine.test.mjs
   python scripts/build_site.py
   python budget.py summary samples/sydney.csv
   ```
   Fix failures caused by this change before shipping.
3. Confirm nothing secret is staged:
   - No `.env`, `.env.*`, credentials, API keys, tokens, or private keys
   - `git diff --cached` and `git status` show only intended files
   - `.gitignore` still covers local env and cache files
4. Commit with a clear message. Do not commit unrelated cleanup.
5. Push the working branch with `git push -u origin <branch-name>`.
6. Open or update the PR with a concise summary:
   - **What changed** — user-visible and technical
   - **How it was verified** — commands run and results
   - **Follow-up risks** — anything unverified, env-specific, or left for a later change
7. After the PR exists, watch required checks. Fix CI failures this change caused. Keep the PR description accurate if behaviour changes.

## Do not ship if

- Tests, the engine check, or the site build fail
- Secrets or `.env` files are staged
- QA verdict is FIX
- The PR summary omits verification or known risks
