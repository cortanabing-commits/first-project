import {
  analyseCsv,
  buildReport,
  dollarsToCents,
  formatCents,
  formatRate,
  parseAmountCents,
  parseStatement,
} from "./engine.js";

const STORAGE = {
  parts: "budget.statement.parts",
  name: "budget.statement.name",
  kind: "budget.statement.kind",
  budget: "budget.overrides",
  rules: "budget.customRules",
};

const state = {
  rules: [],
  defaultBudget: {},
  overrides: {},
  custom: [],
  parts: [],
  name: "Sydney sample",
  kind: "sydney",
  month: "",
  search: "",
};

const content = document.querySelector("#content");
const banner = document.querySelector("#banner");
const errorBox = document.querySelector("#error");

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[ch]));
}

function loadStorage() {
  try {
    state.overrides = JSON.parse(localStorage.getItem(STORAGE.budget) || "{}");
    state.custom = JSON.parse(localStorage.getItem(STORAGE.rules) || "[]");
  } catch {
    state.overrides = {};
    state.custom = [];
  }
}

function persist() {
  localStorage.setItem(STORAGE.parts, JSON.stringify(state.parts));
  localStorage.setItem(STORAGE.name, state.name);
  localStorage.setItem(STORAGE.kind, state.kind);
}

function budgetCents() {
  const merged = { ...state.defaultBudget };
  for (const [key, value] of Object.entries(state.overrides)) {
    const existing = Object.keys(merged).find((name) => name.toLowerCase() === key.toLowerCase());
    if (existing && existing !== key) delete merged[existing];
    merged[key] = value;
  }
  return Object.fromEntries(Object.entries(merged).map(([key, value]) => [key, dollarsToCents(value)]));
}

function analysisOptions(month) {
  return {
    rules: state.rules,
    budget: budgetCents(),
    custom: state.custom,
    text: state.parts.join("\n"),
    month: month || undefined,
  };
}

function makeReport(month) {
  if (state.parts.length === 1) return analyseCsv(state.parts[0], analysisOptions(month));
  const parsed = state.parts.map((text) => parseStatement(text));
  return buildReport(parsed.flatMap((item) => item.transactions), {
    ...analysisOptions(month),
    skipped_dates: parsed.reduce((sum, item) => sum + item.skipped_dates, 0),
    skipped_amounts: parsed.reduce((sum, item) => sum + item.skipped_amounts, 0),
  });
}

function centsToInput(cents) {
  const abs = Math.abs(cents);
  const dollars = Math.floor(abs / 100);
  const rem = abs % 100;
  return rem === 0 ? String(dollars) : `${dollars}.${String(rem).padStart(2, "0")}`;
}

function showError(message) {
  errorBox.hidden = !message;
  errorBox.textContent = message || "";
}

function statusLabel(status) {
  return { over: "Over", under: "Under", "on track": "On track", unbudgeted: "No budget" }[status] || status;
}

function render() {
  let full;
  let report;
  try {
    full = makeReport("");
    report = state.month ? makeReport(state.month) : full;
  } catch (error) {
    content.innerHTML = `<p class="error">${escapeHtml(error.message)}</p>`;
    return;
  }
  showError("");
  const symbol = report.symbol;
  const totals = report.totals;
  const rate = totals.savings_rate_tenths == null ? "n/a" : `${formatRate(totals.savings_rate_tenths)}%`;
  const overCount = report.budget.filter((row) => row.status === "over").length;
  const monthCount = report.budget[0]?.months || report.period.months.length || 1;
  const months = full.period.months;
  if (state.month && !months.includes(state.month)) state.month = "";

  banner.textContent = state.kind === "file"
    ? `Analysed from ${state.name} in this browser. Nothing is uploaded.`
    : "Showing fictional sample transactions, not a real account. Import a CSV when you want your own. Nothing is uploaded.";

  const monthOptions = [`<option value="">All months</option>`]
    .concat(months.map((month) => {
      const label = full.monthly.find((row) => row.month === month)?.label || month;
      const selected = month === state.month ? " selected" : "";
      return `<option value="${escapeHtml(month)}"${selected}>${escapeHtml(label)}</option>`;
    }))
    .join("");

  const insights = report.insights.map((item) => `
    <div class="insight">
      <span class="dot ${escapeHtml(item.tone)}"></span>
      <p>${escapeHtml(item.text)}</p>
    </div>`).join("");

  const budgetRows = report.budget.map((row) => {
    const pct = row.percent_tenths == null ? 0 : row.percent_tenths / 10;
    const width = Math.max(0, Math.min(100, pct));
    const note = row.status === "over"
      ? `${formatCents(-row.remaining_cents, symbol)} over the allowance`
      : row.status === "on track"
        ? "On the allowance"
        : row.status === "unbudgeted"
          ? "No monthly budget yet"
          : `${formatCents(row.remaining_cents, symbol)} left in the allowance`;
    const share = row.percent_tenths == null ? "" : ` · ${formatRate(row.percent_tenths)}%`;
    const tone = row.status === "on track" ? "on-track" : row.status;
    return `
      <div class="brow ${escapeHtml(tone)}">
        <div>
          <span class="bname">${escapeHtml(row.category)}</span>
          <span class="bpill ${escapeHtml(row.status === "on track" ? "on" : row.status)}">${escapeHtml(statusLabel(row.status))}</span>
          <span class="bsub">${escapeHtml(note)}</span>
        </div>
        <div>
          <div class="track" aria-hidden="true"><div class="fill ${escapeHtml(tone)}" style="width:${width}%"></div></div>
          <span class="bsub">${escapeHtml(formatCents(row.actual_cents, symbol))} of ${escapeHtml(formatCents(row.allowance_cents, symbol))}${share}</span>
        </div>
        <label class="bfig">
          <input class="budget-input" type="number" min="0" step="0.01" inputmode="decimal" data-category="${escapeHtml(row.category)}" value="${centsToInput(row.monthly_cents)}" aria-label="Monthly budget in dollars for ${escapeHtml(row.category)}">
        </label>
      </div>`;
  }).join("");

  const categories = report.categories.map((row) => `
    <tr>
      <td>${escapeHtml(row.category)}<div class="mini" aria-hidden="true"><span style="width:${Math.min(100, (row.percent_tenths || 0) / 10)}%"></span></div></td>
      <td class="num">${escapeHtml(formatCents(row.amount_cents, symbol))}</td>
      <td class="num">${row.percent_tenths == null ? "—" : `${formatRate(row.percent_tenths)}%`}</td>
    </tr>`).join("");

  const monthly = report.monthly.map((row) => `
    <tr>
      <td>${escapeHtml(row.label)}</td>
      <td class="num">${escapeHtml(formatCents(row.income_cents, symbol))}</td>
      <td class="num">${escapeHtml(formatCents(row.expenditure_cents, symbol))}</td>
      <td class="num">${escapeHtml(formatCents(row.surplus_cents, symbol))}</td>
    </tr>`).join("");

  const merchants = report.merchants.slice(0, 6).map((row) => `
    <tr>
      <td>${escapeHtml(row.description)}</td>
      <td class="num">${escapeHtml(formatCents(row.total_cents, symbol))}</td>
      <td class="num">${row.count}</td>
    </tr>`).join("");

  const showBalance = report.transactions.some((row) => row.balance_cents != null);
  const needle = state.search.trim().toLowerCase();
  const visible = report.transactions.filter((row) => !needle || row.description.toLowerCase().includes(needle));
  const txRows = visible.map((row) => `
    <tr>
      <td>${escapeHtml(row.date)}</td>
      <td>${escapeHtml(row.description)}</td>
      <td>${escapeHtml(row.category)}</td>
      <td class="num" style="color:${row.amount_cents < 0 ? "var(--red)" : "var(--green)"}">${escapeHtml(formatCents(row.amount_cents, symbol))}</td>
      ${showBalance ? `<td class="num">${row.balance_cents == null ? "—" : escapeHtml(formatCents(row.balance_cents, symbol))}</td>` : ""}
    </tr>`).join("");

  const chips = state.custom.map((rule, index) => `
    <span class="chip">${escapeHtml(rule.category)} · ${escapeHtml(rule.keywords.join(", "))}
      <button type="button" data-remove-rule="${index}" aria-label="Remove ${escapeHtml(rule.category)} rule">×</button>
    </span>`).join("");

  const warnings = (report.warnings || []).map((warning) => `<p class="error">${escapeHtml(warning)}</p>`).join("");
  const overNote = overCount ? `${overCount} ${overCount === 1 ? "category" : "categories"} over budget` : "Within the budget";
  const allowanceNote = monthCount === 1
    ? "The allowance is the monthly budget."
    : `The allowance is the monthly budget × ${monthCount} months.`;

  content.innerHTML = `
    ${warnings}
    <section class="hero" aria-label="Totals">
      <article class="stat">
        <span>Income</span>
        <strong>${escapeHtml(formatCents(totals.income_cents, symbol))}</strong>
        <em>${escapeHtml(report.currency)} · ${escapeHtml(report.period.label)}</em>
      </article>
      <article class="stat ${overCount ? "bad" : ""}">
        <span>Spending</span>
        <strong>${escapeHtml(formatCents(totals.expenditure_cents, symbol))}</strong>
        <em>${escapeHtml(overNote)}</em>
      </article>
      <article class="stat ${totals.surplus_cents >= 0 ? "good" : "bad"}">
        <span>Unspent</span>
        <strong>${escapeHtml(formatCents(totals.surplus_cents, symbol))}</strong>
        <em>Set aside ${escapeHtml(formatCents(totals.set_aside_cents, symbol))}</em>
      </article>
      <article class="stat ${totals.savings_rate_tenths != null && totals.savings_rate_tenths >= 200 ? "good" : ""}">
        <span>Savings rate</span>
        <strong>${escapeHtml(rate)}</strong>
        <em>Cashflow ${escapeHtml(formatCents(totals.cashflow_cents, symbol))}</em>
      </article>
    </section>
    <section class="card pad">
      <h2>What stands out</h2>
      <p class="lede">${report.totals.transaction_count} transactions. Transfers into savings are set aside, not counted as spending.</p>
      <div class="insights">${insights || "<p>No insights for this period.</p>"}</div>
    </section>
    <section class="card">
      <div class="toolbar">
        <div>
          <h2>Against the budget</h2>
          <p class="lede">${allowanceNote} The number on the right is the monthly budget in dollars. It stays in this browser.</p>
        </div>
        <label class="field">Month
          <select id="month">${monthOptions}</select>
        </label>
      </div>
      ${budgetRows}
      <p><button type="button" id="reset-budget" class="button quiet">Reset budgets</button></p>
    </section>
    <div class="split">
      <section class="card pad">
        <h2>Where it went</h2>
        <table>
          <thead><tr><th>Category</th><th class="num">Spent</th><th class="num">Share</th></tr></thead>
          <tbody>${categories}</tbody>
        </table>
      </section>
      <section class="card pad">
        <h2>By month</h2>
        <table>
          <thead><tr><th>Month</th><th class="num">Income</th><th class="num">Spending</th><th class="num">Unspent</th></tr></thead>
          <tbody>${monthly}</tbody>
        </table>
        <h3>Merchants</h3>
        <table>
          <thead><tr><th>Description</th><th class="num">Spent</th><th class="num">Times</th></tr></thead>
          <tbody>${merchants}</tbody>
        </table>
      </section>
    </div>
    <section class="card pad">
      <h2>Your rules</h2>
      <p class="lede">A keyword you add is checked before the built-in Australian list.</p>
      <div class="rules">${chips}</div>
      <form id="rule-form" class="rule-form">
        <label class="field">Category
          <input id="rule-category" type="text" required placeholder="Pets" autocomplete="off">
        </label>
        <label class="field">Keyword
          <input id="rule-keyword" type="text" required placeholder="petbarn" autocomplete="off">
        </label>
        <button class="button primary" type="submit">Add rule</button>
      </form>
    </section>
    <section class="card pad">
      <div class="toolbar">
        <h2>Transactions</h2>
        <label class="field">Search
          <input id="search" type="search" value="${escapeHtml(state.search)}" placeholder="Woolworths, rent, Opal">
        </label>
      </div>
      <div class="tx-wrap">
        <table>
          <thead>
            <tr>
              <th>Date</th><th>Description</th><th>Category</th><th class="num">Amount</th>
              ${showBalance ? "<th class=\"num\">Balance</th>" : ""}
            </tr>
          </thead>
          <tbody>${txRows || "<tr><td colspan=\"5\">No transactions match.</td></tr>"}</tbody>
        </table>
      </div>
    </section>`;

  document.querySelector("#month").addEventListener("change", (event) => {
    state.month = event.target.value;
    render();
  });
  const search = document.querySelector("#search");
  search.addEventListener("input", (event) => {
    state.search = event.target.value;
    const caret = event.target.selectionStart;
    render();
    const next = document.querySelector("#search");
    if (next) {
      next.focus();
      next.setSelectionRange(caret, caret);
    }
  });
  for (const input of document.querySelectorAll(".budget-input")) {
    input.addEventListener("change", () => {
      try {
        const cents = parseAmountCents(input.value || "0");
        if (cents < 0) throw new Error("Budget must be zero or more.");
        state.overrides[input.dataset.category] = input.value.trim() || "0";
        localStorage.setItem(STORAGE.budget, JSON.stringify(state.overrides));
        showError("");
        render();
      } catch (err) {
        showError(err.message || "Enter a budget amount such as 220.");
      }
    });
  }
  document.querySelector("#reset-budget").addEventListener("click", () => {
    state.overrides = {};
    localStorage.removeItem(STORAGE.budget);
    render();
  });
  document.querySelector("#rule-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const category = document.querySelector("#rule-category").value.trim();
    const keyword = document.querySelector("#rule-keyword").value.trim();
    if (!category || !keyword) return;
    const existing = state.custom.find((rule) => rule.category.toLowerCase() === category.toLowerCase());
    if (existing) {
      existing.category = category;
      if (!existing.keywords.some((item) => item.toLowerCase() === keyword.toLowerCase())) existing.keywords.push(keyword);
    } else {
      state.custom.push({ category, keywords: [keyword] });
    }
    localStorage.setItem(STORAGE.rules, JSON.stringify(state.custom));
    render();
  });
  for (const button of document.querySelectorAll("[data-remove-rule]")) {
    button.addEventListener("click", () => {
      state.custom.splice(Number(button.dataset.removeRule), 1);
      localStorage.setItem(STORAGE.rules, JSON.stringify(state.custom));
      render();
    });
  }
}

function useParts(parts, name, kind) {
  const previous = state.parts;
  state.parts = parts;
  try {
    makeReport("");
  } catch (error) {
    state.parts = previous;
    showError(error.message);
    return;
  }
  state.name = name;
  state.kind = kind;
  state.month = "";
  state.search = "";
  persist();
  render();
}

async function loadNamedSample(kind) {
  const file = kind === "westpac" ? "westpac.csv" : "sydney.csv";
  const response = await fetch(`./samples/${file}`);
  if (!response.ok) throw new Error(`Could not load the ${kind} sample.`);
  useParts([await response.text()], kind === "westpac" ? "Westpac sample" : "Sydney sample", kind);
}

async function readFiles(fileList) {
  const files = [...fileList];
  if (!files.length) return;
  useParts(await Promise.all(files.map((file) => file.text())), files.map((file) => file.name).join(", "), "file");
}

document.querySelector("#file").addEventListener("change", (event) => {
  readFiles(event.target.files).catch((error) => showError(error.message));
  event.target.value = "";
});
document.querySelector("#sample-sydney").addEventListener("click", () => {
  loadNamedSample("sydney").catch((error) => showError(error.message));
});
document.querySelector("#sample-westpac").addEventListener("click", () => {
  loadNamedSample("westpac").catch((error) => showError(error.message));
});
document.querySelector("#clear").addEventListener("click", () => {
  for (const key of Object.values(STORAGE)) localStorage.removeItem(key);
  state.overrides = {};
  state.custom = [];
  state.parts = [];
  loadNamedSample("sydney").catch((error) => showError(error.message));
});
document.body.addEventListener("dragover", (event) => {
  event.preventDefault();
  document.body.classList.add("dropping");
});
document.body.addEventListener("dragleave", () => document.body.classList.remove("dropping"));
document.body.addEventListener("drop", (event) => {
  event.preventDefault();
  document.body.classList.remove("dropping");
  if (event.dataTransfer?.files?.length) {
    readFiles(event.dataTransfer.files).catch((error) => showError(error.message));
  }
});

loadStorage();
const rulesResponse = await fetch("./data/rules.json");
const budgetResponse = await fetch("./data/default_budget.json");
if (!rulesResponse.ok || !budgetResponse.ok) {
  showError("Could not load the category rules.");
} else {
  state.rules = await rulesResponse.json();
  state.defaultBudget = await budgetResponse.json();
  const stored = localStorage.getItem(STORAGE.parts);
  if (stored) {
    try {
      const parsed = JSON.parse(stored);
      state.parts = Array.isArray(parsed) ? parsed : [stored];
    } catch {
      state.parts = [stored];
    }
    state.name = localStorage.getItem(STORAGE.name) || "Imported statement";
    state.kind = localStorage.getItem(STORAGE.kind) || "file";
    render();
  } else {
    loadNamedSample("sydney").catch((error) => showError(error.message));
  }
}
