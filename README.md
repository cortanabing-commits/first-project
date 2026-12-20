# Budget

Import an Australian bank statement, categorise the transactions, and compare spending with a monthly budget. Amounts are in **AUD**. Dates are read day-first (`05/10/2026` is 5 October).

The same analysis runs in the browser and on the command line. A CSV is processed on your machine. Nothing in the app uploads it.

The files in `samples/` are fictional Sydney transactions, not a real account.

## Browser

```bash
python scripts/build_site.py
python -m http.server -d site 8765
```

Open http://127.0.0.1:8765. Import a CSV, or look at the Sydney and Westpac samples. Monthly budgets and keyword rules stay in this browser until you press Clear.

After the site is published it will be at:

https://cortanabing-commits.github.io/first-project/

## Command line

```bash
python -m pip install -e ".[dev]"
python budget.py summary samples/sydney.csv
python budget.py check samples/westpac.csv
python budget.py set-budget Groceries 250
python budget.py add-rule Pets petbarn
```

`set-budget` and `add-rule` are saved for your user account, under `BUDGET_APP_HOME` if that is set, otherwise `~/.budget_app`. They are not written into the repository.

Other commands: `categories`, `monthly`, `merchants`, `largest`, `transactions`.

## What it treats as spending

- Debits in ordinary categories count as spending. A refund in the same category reduces that spend.
- Income is money in that looks like salary, Centrelink, cashback, and similar credits.
- Transfers and savings (for example `TRANSFER TO SAVER`) are set aside. They change the account balance, and they are not purchases.
- The savings rate is unspent income, including money moved to savings.
- A monthly budget is multiplied by the number of calendar months in the statement. One month uses the monthly figure as-is.

The starter budget is a single person's Sydney plan. Change it. It is not advice.

## CSV formats

The parser looks for a header row and skips any preamble above it. It understands:

- A single signed `Amount` column (CommBank-style), including `A$`, `$`, `£`, thousands separators, `(12.50)`, `45.67-`, and `54.20 DR` / `CR`
- Separate debit and credit columns (Westpac, St George, Bank of Melbourne, ING, Bendigo)
- NAB-style `Transaction Details`
- ANZ rows that split the description across Details, Particulars, and Reference
- Comma, semicolon, and tab separators
- Dates such as `31/03/2026`, `31/03/26`, `2026-03-31`, and `01-Mar-2026`

## Tests

```bash
pytest
node tests/engine.test.mjs
```

The browser engine is checked against the Python report for both sample statements.

## Publishing

The repo is public, and the page is a static site, so GitHub Pages can host it. `.github/workflows/pages.yml` builds `site/` and deploys it with GitHub Actions when `main` changes.

Pages is not turned on for this repository yet, and the workflow only runs from the default branch. To make the URL live:

1. Merge the pull request into `main`.
2. On GitHub, open **Settings → Pages → Build and deployment** and set **Source** to **GitHub Actions**.
3. Open the **Actions** tab and wait for **Deploy GitHub Pages** to finish. If GitHub asks you to approve the `github-pages` environment the first time, approve it.
4. The site is then at https://cortanabing-commits.github.io/first-project/

No Hostinger account, server, or API key is required.
