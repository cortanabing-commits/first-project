import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { analyseCsv, categoriseTransaction, dollarsToCents, parseStatement } from "../docs/engine.js";

const rules = JSON.parse(readFileSync(new URL("../budget/data/rules.json", import.meta.url), "utf8"));
const budget = Object.fromEntries(
  Object.entries(JSON.parse(readFileSync(new URL("../budget/data/default_budget.json", import.meta.url), "utf8")))
    .map(([key, value]) => [key, dollarsToCents(value)]),
);

function tx(description, amount) {
  return { description, amount_cents: amount };
}

const preamble = parseStatement(
  "Exported from NetBank\nAccount,00000000\n\nDate,Description,Amount,Balance\n01/10/2026,NETFLIX,-18.99,100.00\n",
);
assert.equal(preamble.transactions.length, 1);
assert.equal(preamble.transactions[0].amount_cents, -1899);
assert.equal(preamble.transactions[0].date, "2026-10-01");

const amounts = parseStatement(
  "Date,Description,Amount\n01/10/2026,COLES,A$12.50-\n02/10/2026,WOOLWORTHS,54.20 DR\n",
);
assert.deepEqual(amounts.transactions.map((row) => row.amount_cents), [-1250, -5420]);

assert.equal(categoriseTransaction(tx("CORNER COFFEE", -450), rules), "Eating Out");
assert.equal(categoriseTransaction(tx("COLES EXPRESS", -4000), rules), "Transport");
assert.equal(categoriseTransaction(tx("HOME LOAN REPAYMENT", -180000), rules), "Housing");
assert.equal(categoriseTransaction(tx("TRANSFER TO SAVER", -40000), rules), "Transfers");
assert.notEqual(categoriseTransaction(tx("SALARY SACRIFICE", -5000), rules), "Income");

const scaled = analyseCsv(
  "Date,Description,Amount\n01/10/2026,WOOLWORTHS,-300.00\n01/11/2026,WOOLWORTHS,-300.00\n",
  { rules, budget: { Groceries: 25000 } },
);
assert.equal(scaled.budget[0].status, "over");
assert.equal(scaled.budget[0].allowance_cents, 50000);
assert.equal(scaled.budget[0].actual_cents, 60000);

const tight = analyseCsv(
  "Date,Description,Amount\n01/10/2026,SALARY,100.00\n02/10/2026,WOOLWORTHS,-150.00\n",
  { rules, budget },
);
assert.equal(tight.insights[0].text, "Spending is $50.00 more than income in this period.");

const sydney = analyseCsv(readFileSync(new URL("../samples/sydney.csv", import.meta.url), "utf8"), { rules, budget });
assert.equal(sydney.totals.transaction_count, 42);
assert.equal(sydney.totals.expenditure_cents, 661849);
assert.equal(sydney.totals.savings_rate_tenths, 318);
assert.equal(sydney.budget[0].category, "Travel");
assert.equal(sydney.insights[0].text, "Travel is $160.00 over the $160.00 budget for this period.");

console.log("engine tests passed");
