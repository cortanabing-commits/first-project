/**
 * Statement analysis that mirrors the Python package.
 * Money is integer cents. Dates are day-first, as Australian banks export them.
 */

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH_INDEX = {
  jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3, apr: 4, april: 4, may: 5,
  jun: 6, june: 6, jul: 7, july: 7, aug: 8, august: 8, sep: 9, sept: 9, september: 9,
  oct: 10, october: 10, nov: 11, november: 11, dec: 12, december: 12,
};
const DATE_PRIORITY = ["transaction date", "trans date", "date", "posted date", "value date", "processed date"];
const DESC_PRIORITY = ["narrative", "transaction description", "transaction details", "description", "details", "particulars", "payee", "merchant name", "merchant", "memo", "reference"];
const AMOUNT_PRIORITY = ["amount", "transaction amount", "value"];
const DEBIT_PRIORITY = ["debit", "debit amount", "withdrawals", "money out", "paid out"];
const CREDIT_PRIORITY = ["credit", "credit amount", "deposits", "money in", "paid in"];
const BALANCE_PRIORITY = ["balance", "running balance", "account balance", "available balance"];
const DATE_NAMES = new Set(DATE_PRIORITY);
const DESC_NAMES = new Set(DESC_PRIORITY);
const AMOUNT_NAMES = new Set(AMOUNT_PRIORITY);
const DEBIT_NAMES = new Set(DEBIT_PRIORITY);
const CREDIT_NAMES = new Set(CREDIT_PRIORITY);
const SET_ASIDE = new Set(["Savings", "Transfers"]);
const NON_SPEND = new Set(["Income", "Savings", "Transfers"]);
const STATUS_RANK = { over: 0, "on track": 1, under: 2, unbudgeted: 3 };

export function dollarsToCents(value) {
  if (typeof value === "number" && Number.isInteger(value)) return value * 100;
  return parseAmountCents(String(value));
}

export function formatCents(cents, symbol = "$") {
  const sign = cents < 0 ? "-" : "";
  const abs = Math.abs(cents);
  const dollars = Math.floor(abs / 100);
  const rem = abs % 100;
  const grouped = String(dollars).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${sign}${symbol}${grouped}.${String(rem).padStart(2, "0")}`;
}

export function formatRate(tenths) {
  const sign = tenths < 0 ? "-" : "";
  const abs = Math.abs(tenths);
  return `${sign}${Math.floor(abs / 10)}.${abs % 10}`;
}

function rateTenths(surplusCents, incomeCents) {
  if (incomeCents <= 0) return null;
  const sign = surplusCents >= 0 ? 1 : -1;
  const numer = Math.abs(surplusCents) * 1000;
  return sign * Math.floor((numer + Math.floor(incomeCents / 2)) / incomeCents);
}

function percentTenths(actualCents, allowanceCents) {
  if (allowanceCents <= 0) return null;
  const sign = actualCents >= 0 ? 1 : -1;
  const numer = Math.abs(actualCents) * 1000;
  return sign * Math.floor((numer + Math.floor(allowanceCents / 2)) / allowanceCents);
}

function normaliseHeader(header) {
  return String(header || "")
    .trim()
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/\([^)]*\)/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function normaliseText(text) {
  return String(text || "").toLowerCase().replaceAll("&", " and ").replace(/\s+/g, " ").trim();
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function keywordIn(description, keyword) {
  const kw = normaliseText(keyword);
  if (!kw) return false;
  return new RegExp(`(?<![a-z0-9])${escapeRegExp(kw)}(?![a-z0-9])`).test(normaliseText(description));
}

function bestCategory(description, rules, isCredit) {
  let best = null;
  rules.forEach((rule, index) => {
    if (rule.category === "Income" && !isCredit) return;
    for (const keyword of rule.keywords || []) {
      if (!keywordIn(description, keyword)) continue;
      const score = [normaliseText(keyword).length, -index];
      if (!best || score[0] > best.score[0] || (score[0] === best.score[0] && score[1] > best.score[1])) {
        best = { score, category: rule.category };
      }
    }
  });
  return best ? best.category : null;
}

export function categoriseTransaction(transaction, rules, custom = []) {
  const credit = transaction.amount_cents > 0;
  return bestCategory(transaction.description, custom, credit)
    || bestCategory(transaction.description, rules, credit)
    || (credit ? "Income" : "Uncategorised");
}

function isSpend(category) {
  return !NON_SPEND.has(category || "Uncategorised");
}

export function parseAmountCents(value) {
  let raw = String(value ?? "").trim();
  if (raw === "" || raw === "-" || raw === "–" || raw === "—" || raw === "−") return 0;
  raw = raw.replaceAll("−", "-").replaceAll("–", "-").replaceAll("—", "-").trim();
  let negative = false;
  if (raw.startsWith("(") && raw.endsWith(")")) {
    negative = true;
    raw = raw.slice(1, -1).trim();
  }
  raw = raw.replace(/^(?:AUD|AU\$|A\$)/i, "");
  raw = raw.replaceAll("A$", "").replaceAll("AU$", "");
  raw = raw.replace(/[£$€\s,]/g, "");
  raw = raw.replace(/^AUD/i, "");
  const hyphens = raw.match(/-/g);
  if (raw.endsWith("-") && hyphens && hyphens.length === 1) {
    negative = true;
    raw = raw.slice(0, -1);
  }
  if (raw.startsWith("+")) raw = raw.slice(1);
  if (/DR$/i.test(raw)) {
    negative = true;
    raw = raw.slice(0, -2);
  } else if (/CR$/i.test(raw)) {
    raw = raw.slice(0, -2);
  }
  raw = raw.trim();
  if (raw === "" || raw === "-") return 0;
  let signed = false;
  if (raw.startsWith("-")) {
    signed = true;
    raw = raw.slice(1);
  }
  if (!/^\d+(\.\d+)?$/.test(raw)) throw new Error(`Unrecognised amount: ${value}`);
  const [whole, fraction = ""] = raw.split(".");
  const frac = (fraction + "00").slice(0, 2);
  let cents = Number(whole) * 100 + Number(frac);
  if (fraction.length > 2 && fraction[2] >= "5") cents += 1;
  return negative || signed ? -Math.abs(cents) : cents;
}

function parseDate(value) {
  let text = value.trim().replace(/\s+\d{1,2}:\d{2}(?::\d{2})?$/, "");
  const patterns = [
    /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/,
    /^(\d{1,2})\/(\d{1,2})\/(\d{2})$/,
    /^(\d{4})-(\d{2})-(\d{2})$/,
    /^(\d{1,2})-(\d{1,2})-(\d{4})$/,
    /^(\d{1,2})-(\d{1,2})-(\d{2})$/,
    /^(\d{4})\/(\d{2})\/(\d{2})$/,
  ];
  const numeric = (year, month, day) => {
    const fullYear = year < 100 ? 2000 + year : year;
    const check = new Date(Date.UTC(fullYear, month - 1, day));
    if (check.getUTCFullYear() !== fullYear || check.getUTCMonth() !== month - 1 || check.getUTCDate() !== day) {
      throw new Error(`Unrecognised date format: ${value}`);
    }
    return `${fullYear}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  };
  let match = patterns[0].exec(text);
  if (match) return numeric(Number(match[3]), Number(match[2]), Number(match[1]));
  match = patterns[1].exec(text);
  if (match) return numeric(Number(match[3]), Number(match[2]), Number(match[1]));
  match = patterns[2].exec(text);
  if (match) return numeric(Number(match[1]), Number(match[2]), Number(match[3]));
  match = patterns[3].exec(text);
  if (match) return numeric(Number(match[3]), Number(match[2]), Number(match[1]));
  match = patterns[4].exec(text);
  if (match) return numeric(Number(match[3]), Number(match[2]), Number(match[1]));
  match = patterns[5].exec(text);
  if (match) return numeric(Number(match[1]), Number(match[2]), Number(match[3]));
  match = /^(\d{1,2})[ /\-]([A-Za-z]{3,9})[ /\-](\d{2,4})$/.exec(text);
  if (match) {
    const month = MONTH_INDEX[match[2].toLowerCase()];
    if (!month) throw new Error(`Unrecognised date format: ${value}`);
    return numeric(Number(match[3]), month, Number(match[1]));
  }
  throw new Error(`Unrecognised date format: ${value}`);
}

function parseLine(line, delimiter) {
  const cells = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (quoted) {
      if (ch === '"') {
        if (line[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          quoted = false;
        }
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      quoted = true;
    } else if (ch === delimiter) {
      cells.push(field);
      field = "";
    } else {
      field += ch;
    }
  }
  cells.push(field);
  return cells;
}

function isHeader(cells) {
  const norms = new Set(cells.filter((cell) => cell && cell.trim()).map(normaliseHeader));
  const hasDate = [...DATE_NAMES].some((name) => norms.has(name));
  const hasDesc = [...DESC_NAMES].some((name) => norms.has(name));
  const hasMoney = [...AMOUNT_NAMES, ...DEBIT_NAMES, ...CREDIT_NAMES].some((name) => norms.has(name));
  return hasDate && hasDesc && hasMoney;
}

function locateHeader(text) {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/);
  for (let index = 0; index < lines.length; index += 1) {
    if (!lines[index].trim()) continue;
    for (const delimiter of [",", ";", "\t"]) {
      if (isHeader(parseLine(lines[index], delimiter))) return { index, delimiter, lines };
    }
  }
  throw new Error("Could not find a header row with date, description, and amount columns.");
}

function pick(headers, priority) {
  const norms = headers.map(normaliseHeader);
  for (const name of priority) {
    const index = norms.indexOf(name);
    if (index !== -1) return index;
  }
  return -1;
}

function descriptionIndexes(headers) {
  const norms = headers.map(normaliseHeader);
  const indexes = [];
  for (const name of DESC_PRIORITY) {
    norms.forEach((norm, index) => {
      if (norm === name && !indexes.includes(index)) indexes.push(index);
    });
  }
  return indexes;
}

export function parseStatement(text) {
  const located = locateHeader(text);
  const slice = located.lines.slice(located.index).join("\n");
  const records = [];
  let field = "";
  let row = [];
  let quoted = false;
  for (let i = 0; i < slice.length; i += 1) {
    const ch = slice[i];
    if (quoted) {
      if (ch === '"') {
        if (slice[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          quoted = false;
        }
      } else {
        field += ch;
      }
      continue;
    }
    if (ch === '"') {
      quoted = true;
    } else if (ch === located.delimiter) {
      row.push(field);
      field = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && slice[i + 1] === "\n") i += 1;
      row.push(field);
      field = "";
      if (row.some((cell) => cell !== "")) records.push(row);
      row = [];
    } else {
      field += ch;
    }
  }
  if (field.length || row.length) {
    row.push(field);
    if (row.some((cell) => cell !== "")) records.push(row);
  }
  if (!records.length) {
    throw new Error("Could not find a header row with date, description, and amount columns.");
  }
  const headers = records[0].map((header) => header || "");
  const dateI = pick(headers, DATE_PRIORITY);
  const amountI = pick(headers, AMOUNT_PRIORITY);
  const debitI = pick(headers, DEBIT_PRIORITY);
  const creditI = pick(headers, CREDIT_PRIORITY);
  const balanceI = pick(headers, BALANCE_PRIORITY);
  const descI = descriptionIndexes(headers);
  if (dateI < 0 || !descI.length || (amountI < 0 && debitI < 0 && creditI < 0)) {
    throw new Error("Could not find a header row with date, description, and amount columns.");
  }
  const transactions = [];
  let skippedDates = 0;
  let skippedAmounts = 0;
  for (const record of records.slice(1)) {
    const rawDate = (record[dateI] || "").trim();
    if (!rawDate || DATE_NAMES.has(normaliseHeader(rawDate))) continue;
    let date;
    try {
      date = parseDate(rawDate);
    } catch {
      skippedDates += 1;
      continue;
    }
    const parts = [];
    for (const index of descI) {
      const part = (record[index] || "").trim();
      if (part && !parts.includes(part)) parts.push(part);
    }
    let amount = 0;
    try {
      const rawAmount = amountI >= 0 ? (record[amountI] || "").trim() : "";
      if (amountI >= 0 && !["", "-", "–", "—", "−"].includes(rawAmount)) {
        amount = parseAmountCents(rawAmount);
      } else {
        const debit = debitI >= 0 ? Math.abs(parseAmountCents(record[debitI] || "")) : 0;
        const credit = creditI >= 0 ? Math.abs(parseAmountCents(record[creditI] || "")) : 0;
        amount = credit - debit;
      }
    } catch {
      skippedAmounts += 1;
      continue;
    }
    let balance = null;
    if (balanceI >= 0 && (record[balanceI] || "").trim()) {
      try {
        balance = parseAmountCents(record[balanceI]);
      } catch {
        balance = null;
      }
    }
    transactions.push({
      date,
      description: parts.join(" "),
      amount_cents: amount,
      balance_cents: balance,
      category: null,
    });
  }
  transactions.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  return { transactions, skipped_dates: skippedDates, skipped_amounts: skippedAmounts };
}

function spendingByCategory(transactions) {
  const totals = new Map();
  for (const tx of transactions) {
    const category = tx.category || "Uncategorised";
    if (!isSpend(category)) continue;
    totals.set(category, (totals.get(category) || 0) - tx.amount_cents);
  }
  return [...totals.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
}

function incomeTotal(transactions) {
  return transactions.reduce((sum, tx) => (
    tx.amount_cents > 0 && tx.category === "Income" ? sum + tx.amount_cents : sum
  ), 0);
}

function expenditureTotal(transactions) {
  return spendingByCategory(transactions).reduce((sum, [, amount]) => sum + amount, 0);
}

function setAsideTotal(transactions) {
  return transactions.reduce((sum, tx) => (
    SET_ASIDE.has(tx.category || "") ? sum - tx.amount_cents : sum
  ), 0);
}

function netPosition(transactions) {
  return transactions.reduce((sum, tx) => sum + tx.amount_cents, 0);
}

function monthlySummary(transactions) {
  const months = new Map();
  for (const tx of transactions) {
    const key = tx.date.slice(0, 7);
    if (!months.has(key)) {
      months.set(key, { income_cents: 0, expenditure_cents: 0, set_aside_cents: 0 });
    }
    const bucket = months.get(key);
    const category = tx.category || "Uncategorised";
    if (category === "Income" && tx.amount_cents > 0) bucket.income_cents += tx.amount_cents;
    else if (SET_ASIDE.has(category)) bucket.set_aside_cents -= tx.amount_cents;
    else if (isSpend(category)) bucket.expenditure_cents -= tx.amount_cents;
  }
  return [...months.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([month, bucket]) => ({
    month,
    label: `${MONTHS[Number(month.slice(5)) - 1]} ${month.slice(0, 4)}`,
    ...bucket,
    surplus_cents: bucket.income_cents - bucket.expenditure_cents,
    cashflow_cents: bucket.income_cents - bucket.expenditure_cents - bucket.set_aside_cents,
  }));
}

export function compareToBudget(transactions, budget) {
  const monthCount = new Set(transactions.map((tx) => tx.date.slice(0, 7))).size || 1;
  const actuals = spendingByCategory(transactions);
  const actualByName = new Map(actuals.map(([name, amount]) => [name.toLowerCase(), [name, amount]]));
  const ordered = [];
  const seen = new Set();
  const budgetByName = new Map();
  for (const [name, monthly] of Object.entries(budget)) {
    if (!isSpend(name)) continue;
    const key = name.toLowerCase();
    budgetByName.set(key, monthly);
    if (!seen.has(key)) {
      seen.add(key);
      ordered.push(name);
    }
  }
  for (const [name] of actuals) {
    const key = name.toLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      ordered.push(name);
    }
  }
  const rows = [];
  for (const name of ordered) {
    const key = name.toLowerCase();
    const monthly = budgetByName.get(key) || 0;
    const [actualName, actual] = actualByName.get(key) || [name, 0];
    const display = budgetByName.has(key) ? name : actualName;
    const allowance = monthly * monthCount;
    if (monthly === 0 && actual === 0) continue;
    let status = "under";
    let used = percentTenths(actual, allowance);
    if (monthly === 0) {
      status = "unbudgeted";
      used = null;
    } else if (actual === allowance) {
      status = "on track";
    } else if (actual > allowance) {
      status = "over";
    }
    rows.push({
      category: display,
      monthly_cents: monthly,
      months: monthCount,
      allowance_cents: allowance,
      actual_cents: actual,
      remaining_cents: allowance - actual,
      percent_tenths: used,
      status,
    });
  }
  rows.sort((a, b) => {
    if (STATUS_RANK[a.status] !== STATUS_RANK[b.status]) return STATUS_RANK[a.status] - STATUS_RANK[b.status];
    if (a.status === "over" && a.remaining_cents !== b.remaining_cents) return a.remaining_cents - b.remaining_cents;
    if (a.status === "under") {
      const ap = a.percent_tenths ?? -1;
      const bp = b.percent_tenths ?? -1;
      if (ap !== bp) return bp - ap;
    }
    if (a.status === "unbudgeted" && a.actual_cents !== b.actual_cents) return b.actual_cents - a.actual_cents;
    if (a.category < b.category) return -1;
    if (a.category > b.category) return 1;
    return 0;
  });
  return rows;
}

function warningsFor(skippedDates, skippedAmounts) {
  const warnings = [];
  if (skippedDates === 1) warnings.push("Skipped 1 row with an unreadable date.");
  else if (skippedDates > 1) warnings.push(`Skipped ${skippedDates} rows with unreadable dates.`);
  if (skippedAmounts === 1) warnings.push("Skipped 1 row with an unreadable amount.");
  else if (skippedAmounts > 1) warnings.push(`Skipped ${skippedAmounts} rows with unreadable amounts.`);
  return warnings;
}

function generateInsights(budgetRows, totals, monthly, symbol = "$") {
  const insights = [];
  const overs = budgetRows.filter((row) => row.status === "over").sort((a, b) => a.remaining_cents - b.remaining_cents);
  for (const row of overs.slice(0, 3)) {
    insights.push({
      tone: "bad",
      text: `${row.category} is ${formatCents(-row.remaining_cents, symbol)} over the ${formatCents(row.allowance_cents, symbol)} budget for this period.`,
    });
  }
  const income = totals.income_cents;
  const rate = totals.savings_rate_tenths;
  if (income <= 0 || rate == null) {
    insights.push({ tone: "warn", text: "No income was found in this statement, so there is no savings rate yet." });
  } else if (rate >= 200) {
    insights.push({ tone: "good", text: `Savings rate is ${formatRate(rate)}% of income, including money moved to savings.` });
  } else if (rate >= 0) {
    insights.push({
      tone: "info",
      text: `Savings rate is ${formatRate(rate)}% of income, including money moved to savings. A common target is at least 20%.`,
    });
  } else {
    insights.push({
      tone: "bad",
      text: `Spending is ${formatCents(totals.expenditure_cents - totals.income_cents, symbol)} more than income in this period.`,
    });
  }
  if (monthly.length >= 2) {
    const previous = monthly[monthly.length - 2];
    const latest = monthly[monthly.length - 1];
    const delta = latest.expenditure_cents - previous.expenditure_cents;
    if (delta > 0) {
      insights.push({ tone: "warn", text: `Spending in ${latest.label} was ${formatCents(delta, symbol)} higher than ${previous.label}.` });
    } else if (delta < 0) {
      insights.push({ tone: "good", text: `Spending in ${latest.label} was ${formatCents(-delta, symbol)} lower than ${previous.label}.` });
    } else {
      insights.push({ tone: "info", text: `Spending in ${latest.label} was the same as ${previous.label}.` });
    }
  }
  const uncategorised = budgetRows.find((row) => row.category.toLowerCase() === "uncategorised" && row.actual_cents > 0);
  if (uncategorised) {
    insights.push({
      tone: "warn",
      text: `${formatCents(uncategorised.actual_cents, symbol)} is still uncategorised. Add a keyword rule so it lands in the right budget.`,
    });
  }
  if (!overs.length && income > 0 && (rate || 0) >= 0) {
    insights.push({ tone: "good", text: "Every budgeted category is within its allowance." });
  }
  return insights;
}

export function detectCurrency(text) {
  if (text.includes("£")) return { currency: "GBP", symbol: "£" };
  if (text.includes("€")) return { currency: "EUR", symbol: "€" };
  return { currency: "AUD", symbol: "$" };
}

export function buildReport(transactions, options = {}) {
  const rules = options.rules || [];
  const custom = options.custom || [];
  const budget = options.budget || {};
  let chosen = transactions.map((tx) => ({ ...tx }));
  for (const tx of chosen) {
    if (!tx.category) tx.category = categoriseTransaction(tx, rules, custom);
  }
  if (options.month) chosen = chosen.filter((tx) => tx.date.slice(0, 7) === options.month);
  chosen.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  const income = incomeTotal(chosen);
  const expenditure = expenditureTotal(chosen);
  const setAside = setAsideTotal(chosen);
  const surplus = income - expenditure;
  const monthly = monthlySummary(chosen);
  const budgetRows = chosen.length ? compareToBudget(chosen, budget) : [];
  const totals = {
    income_cents: income,
    expenditure_cents: expenditure,
    set_aside_cents: setAside,
    surplus_cents: surplus,
    cashflow_cents: netPosition(chosen),
    savings_rate_tenths: rateTenths(surplus, income),
    transaction_count: chosen.length,
  };
  const categories = spendingByCategory(chosen)
    .filter(([, amount]) => amount > 0)
    .map(([category, amount]) => ({
      category,
      amount_cents: amount,
      percent_tenths: expenditure > 0 ? percentTenths(amount, expenditure) : null,
    }));
  const merchantMap = new Map();
  for (const tx of chosen) {
    if (!isSpend(tx.category)) continue;
    const slot = merchantMap.get(tx.description) || { total: 0, count: 0 };
    if (tx.amount_cents < 0) {
      slot.total -= tx.amount_cents;
      slot.count += 1;
    } else if (tx.amount_cents > 0) {
      slot.total -= tx.amount_cents;
    }
    merchantMap.set(tx.description, slot);
  }
  const merchants = [...merchantMap.entries()]
    .filter(([, slot]) => slot.total > 0)
    .sort((a, b) => b[1].total - a[1].total || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))
    .slice(0, 10)
    .map(([description, slot]) => ({ description, total_cents: slot.total, count: slot.count }));
  const largest = chosen
    .filter((tx) => tx.amount_cents < 0 && isSpend(tx.category))
    .sort((a, b) => a.amount_cents - b.amount_cents || (a.date < b.date ? -1 : a.date > b.date ? 1 : 0) || (a.description < b.description ? -1 : a.description > b.description ? 1 : 0))
    .slice(0, 10)
    .map((tx) => ({
      date: tx.date,
      description: tx.description,
      category: tx.category || "Uncategorised",
      amount_cents: -tx.amount_cents,
    }));
  const { currency, symbol } = detectCurrency(options.text || "");
  let label = "No transactions";
  let start = null;
  let end = null;
  if (chosen.length) {
    start = chosen[0].date;
    end = chosen[chosen.length - 1].date;
    const [sy, sm, sd] = start.split("-").map(Number);
    const [ey, em, ed] = end.split("-").map(Number);
    label = `${sd} ${MONTHS[sm - 1]} ${sy} \u2013 ${ed} ${MONTHS[em - 1]} ${ey}`;
  }
  return {
    currency: options.currency || currency,
    symbol: options.symbol || symbol,
    period: {
      start,
      end,
      months: monthly.map((row) => row.month),
      label,
    },
    totals,
    budget: budgetRows,
    categories,
    monthly,
    merchants,
    largest,
    insights: generateInsights(budgetRows, totals, monthly, options.symbol || symbol),
    transactions: chosen.map((tx) => ({
      date: tx.date,
      description: tx.description,
      category: tx.category || "Uncategorised",
      amount_cents: tx.amount_cents,
      balance_cents: tx.balance_cents,
    })),
    warnings: warningsFor(options.skipped_dates || 0, options.skipped_amounts || 0),
  };
}

export function analyseCsv(text, options = {}) {
  const parsed = parseStatement(text);
  return buildReport(parsed.transactions, {
    ...options,
    text,
    skipped_dates: parsed.skipped_dates,
    skipped_amounts: parsed.skipped_amounts,
  });
}
