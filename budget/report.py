"""Build the analysis report shared by the CLI and the browser."""

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .analysis import (
    date_range,
    expenditure_total,
    income_total,
    largest_transactions,
    monthly_summary,
    net_position,
    set_aside_total,
    spending_by_category,
    top_merchants,
)
from .categoriser import _budget_file, categorise_all
from .compare import compare_to_budget
from .insights import generate_insights
from .money import dollars_to_cents, format_day, month_label, percent_tenths, rate_tenths
from .parser import ParseResult, Transaction, detect_currency, parse_statement, parse_statement_text

_DEFAULT_BUDGET = Path(__file__).resolve().parent / "data" / "default_budget.json"


def load_budget_cents() -> dict[str, int]:
    data = json.loads(_DEFAULT_BUDGET.read_text(encoding="utf-8"))
    path = _budget_file()
    if path.exists():
        try:
            overlay = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            overlay = {}
        for key, value in overlay.items():
            for existing in list(data):
                if existing.lower() == str(key).lower() and existing != key:
                    del data[existing]
            data[str(key)] = value
    return {str(key): dollars_to_cents(value) for key, value in data.items()}


def save_budget_amount(category: str, amount: str) -> None:
    quant = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if quant < 0:
        raise ValueError("Budget must be zero or more.")
    stored: int | float = int(quant) if quant == quant.to_integral() else float(quant)
    path = _budget_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    for key in list(data):
        if str(key).lower() == category.lower():
            del data[key]
    data[category] = stored
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _warnings(skipped_dates: int, skipped_amounts: int) -> list[str]:
    warnings = []
    if skipped_dates == 1:
        warnings.append("Skipped 1 row with an unreadable date.")
    elif skipped_dates > 1:
        warnings.append(f"Skipped {skipped_dates} rows with unreadable dates.")
    if skipped_amounts == 1:
        warnings.append("Skipped 1 row with an unreadable amount.")
    elif skipped_amounts > 1:
        warnings.append(f"Skipped {skipped_amounts} rows with unreadable amounts.")
    return warnings


def build_report(
    transactions: list[Transaction],
    budget: dict[str, int],
    month: str | None = None,
    skipped_dates: int = 0,
    skipped_amounts: int = 0,
    currency: str = "AUD",
    symbol: str = "$",
) -> dict:
    chosen = list(transactions)
    if month:
        chosen = [transaction for transaction in chosen if transaction.date.strftime("%Y-%m") == month]
    chosen.sort(key=lambda transaction: transaction.date)

    income = income_total(chosen)
    expenditure = expenditure_total(chosen)
    set_aside = set_aside_total(chosen)
    surplus = income - expenditure
    cashflow = net_position(chosen)
    monthly_rows = []
    for key, bucket in monthly_summary(chosen).items():
        monthly_rows.append({"month": key, "label": month_label(key), **bucket})
    budget_rows = compare_to_budget(chosen, budget) if chosen else []
    totals = {
        "income_cents": income,
        "expenditure_cents": expenditure,
        "set_aside_cents": set_aside,
        "surplus_cents": surplus,
        "cashflow_cents": cashflow,
        "savings_rate_tenths": rate_tenths(surplus, income),
        "transaction_count": len(chosen),
    }
    categories = []
    for name, amount in spending_by_category(chosen).items():
        if amount <= 0:
            continue
        categories.append({
            "category": name,
            "amount_cents": amount,
            "percent_tenths": percent_tenths(amount, expenditure) if expenditure > 0 else None,
        })
    start, end = date_range(chosen)
    if start and end:
        label = f"{format_day(start)} \u2013 {format_day(end)}"
    else:
        label = "No transactions"
    return {
        "currency": currency,
        "symbol": symbol,
        "period": {
            "start": start.date().isoformat() if start else None,
            "end": end.date().isoformat() if end else None,
            "months": [row["month"] for row in monthly_rows],
            "label": label,
        },
        "totals": totals,
        "budget": budget_rows,
        "categories": categories,
        "monthly": monthly_rows,
        "merchants": [
            {"description": desc, "total_cents": total, "count": count}
            for desc, total, count in top_merchants(chosen)
        ],
        "largest": [
            {
                "date": transaction.date.date().isoformat(),
                "description": transaction.description,
                "category": transaction.category or "Uncategorised",
                "amount_cents": -transaction.amount_cents,
            }
            for transaction in largest_transactions(chosen)
        ],
        "insights": generate_insights(budget_rows, totals, monthly_rows, symbol),
        "transactions": [
            {
                "date": transaction.date.date().isoformat(),
                "description": transaction.description,
                "category": transaction.category or "Uncategorised",
                "amount_cents": transaction.amount_cents,
                "balance_cents": transaction.balance_cents,
            }
            for transaction in chosen
        ],
        "warnings": _warnings(skipped_dates, skipped_amounts),
    }


def analyse_parsed(
    parsed: ParseResult,
    text: str,
    month: str | None = None,
    budget: dict[str, int] | None = None,
    custom: list[dict] | None = None,
) -> dict:
    categorise_all(parsed.transactions, custom=custom)
    currency, symbol = detect_currency(text)
    return build_report(
        parsed.transactions,
        load_budget_cents() if budget is None else budget,
        month=month,
        skipped_dates=parsed.skipped_dates,
        skipped_amounts=parsed.skipped_amounts,
        currency=currency,
        symbol=symbol,
    )


def analyse_text(
    text: str,
    month: str | None = None,
    budget: dict[str, int] | None = None,
    custom: list[dict] | None = None,
) -> dict:
    return analyse_parsed(parse_statement_text(text), text, month, budget, custom)


def analyse_path(path: str | Path, month: str | None = None) -> dict:
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8-sig")
    return analyse_parsed(parse_statement(file_path), text, month)
