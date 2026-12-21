---
name: qa-review
description: Use when about to open or update a pull request, or when asked for an independent QA pass on implemented work.
---

# QA review

Run a read-only QA pass before opening or updating a PR. Compare the request to the actual code and data. Do not edit files during this pass. End with **PASS** or **FIX**.

## When to use

- Before `ManagePullRequest` create or update
- After a feature, bugfix, or content change that will be shipped
- When asked to review, verify, or sign off work

## Steps

1. Restate the requirements from the user request and any linked issue. List them as checkable items.
2. Read the diff and the surrounding code. Confirm each requirement is implemented in real files, not only described in comments or the PR body.
3. Check data paths: sample CSVs, JSON budgets/rules, generated documents, and UI copy. Confirm figures, dates, currency, and names match the source data.
4. Probe edge cases that the change can hit: empty input, bad CSV rows, missing files, refunds, transfers, long text, mobile layout, and error states.
5. Run the repo checks and record the commands and results:
   ```bash
   python -m pip install -e ".[dev]"
   pytest
   node tests/engine.test.mjs
   python scripts/build_site.py
   python budget.py summary samples/sydney.csv
   ```
   If the change touches IWS packs, also rebuild or inspect `iws-welcome-packs/` output when the environment can do so.
6. Search the diff for hardcoded secrets, tokens, `.env` contents, private keys, and stray debug (`print(`, `console.log`, `debugger`, leftover TODOs that hide unfinished work).
7. Confirm no unrelated files were changed and no existing behaviour in neighbouring flows was broken.
8. Write the verdict in this shape:

```
## QA verdict: PASS | FIX

### Requirements
- [x] or [ ] each requirement, with file path evidence

### Checks
- command → pass/fail

### Findings
- path:line — issue (only if FIX)

### Residual risk
- anything not verified
```

**PASS** only when requirements match the code, checks succeed, and no secrets or debug leftovers remain. Otherwise **FIX**, with exact file paths. Do not open or update the PR on a FIX verdict until the issues are resolved and QA is re-run.
