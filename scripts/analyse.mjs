import { readFileSync } from "node:fs";
import { analyseCsv, dollarsToCents } from "../docs/engine.js";

const rules = JSON.parse(readFileSync(new URL("../budget/data/rules.json", import.meta.url), "utf8"));
const budgetDollars = JSON.parse(readFileSync(new URL("../budget/data/default_budget.json", import.meta.url), "utf8"));
const budget = Object.fromEntries(Object.entries(budgetDollars).map(([key, value]) => [key, dollarsToCents(value)]));
const csv = readFileSync(process.argv[2], "utf8");
process.stdout.write(JSON.stringify(analyseCsv(csv, { rules, budget })));
