"""CLI for the personal budget analyser."""

from decimal import InvalidOperation
from pathlib import Path

import typer
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

from .analysis import monthly_category_breakdown
from .categoriser import save_custom_rule
from .money import format_cents, format_rate
from .parser import detect_currency, parse_statement
from .report import analyse_parsed, load_budget_cents, save_budget_amount

app = typer.Typer(
    help="Personal budget analyser for Australian bank statements. Amounts default to AUD.",
    no_args_is_help=True,
)
console = Console(width=120, force_terminal=False, color_system=None)

_STATUS = {"over": "Over", "under": "Under", "on track": "On track", "unbudgeted": "Unbudgeted"}


def _money(cents: int, symbol: str) -> str:
    return format_cents(cents, symbol)


def _load(files: list[Path]):
    transactions = []
    skipped_dates = 0
    skipped_amounts = 0
    texts: list[str] = []
    for file_path in files:
        try:
            text = file_path.read_text(encoding="utf-8-sig")
            parsed = parse_statement(file_path)
        except (OSError, ValueError, UnicodeError) as exc:
            console.print(f"Failed to load {file_path.name}: {exc}")
            continue
        texts.append(text)
        transactions.extend(parsed.transactions)
        skipped_dates += parsed.skipped_dates
        skipped_amounts += parsed.skipped_amounts
        console.print(f"Loaded {len(parsed.transactions)} transactions from {file_path.name}")
    transactions.sort(key=lambda transaction: transaction.date)
    currency, symbol = detect_currency("\n".join(texts))
    return transactions, skipped_dates, skipped_amounts, currency, symbol, "\n".join(texts)


def _report(files: list[Path], month: str | None):
    transactions, skipped_dates, skipped_amounts, currency, symbol, text = _load(files)
    if not transactions:
        console.print("No transactions loaded.")
        raise typer.Exit(1)
    from .parser import ParseResult

    parsed = ParseResult(transactions, skipped_dates, skipped_amounts)
    report = analyse_parsed(parsed, text, month=month, budget=load_budget_cents())
    for warning in report["warnings"]:
        console.print(warning)
    if month and not report["transactions"]:
        console.print(f"No transactions found for {month}.")
        raise typer.Exit(1)
    return report


def _budget_table(report: dict) -> Table:
    symbol = report["symbol"]
    table = Table(title="Spending against budget", box=box.ROUNDED)
    table.add_column("Category")
    table.add_column("Spent", justify="right")
    table.add_column("Allowance", justify="right")
    table.add_column("Left", justify="right")
    table.add_column("Status")
    for row in report["budget"]:
        table.add_row(
            escape(row["category"]),
            _money(row["actual_cents"], symbol),
            _money(row["allowance_cents"], symbol),
            _money(row["remaining_cents"], symbol),
            _STATUS[row["status"]],
        )
    return table


def _print_totals(report: dict) -> None:
    totals = report["totals"]
    symbol = report["symbol"]
    table = Table(box=box.ROUNDED, show_header=False, padding=(0, 2))
    table.add_column(style="bold")
    table.add_column(justify="right")
    table.add_row("Total income", _money(totals["income_cents"], symbol))
    table.add_row("Total spending", _money(totals["expenditure_cents"], symbol))
    table.add_row("Set aside", _money(totals["set_aside_cents"], symbol))
    table.add_row("Unspent", _money(totals["surplus_cents"], symbol))
    table.add_row("Cashflow", _money(totals["cashflow_cents"], symbol))
    rate = totals["savings_rate_tenths"]
    table.add_row("Savings rate", "n/a" if rate is None else f"{format_rate(rate)}%")
    console.print(table)


def _print_insights(report: dict) -> None:
    if not report["insights"]:
        return
    console.print(Panel(
        "\n".join(f"• {escape(item['text'])}" for item in report["insights"]),
        title="Insights",
    ))


@app.command()
def summary(
    files: list[Path] = typer.Argument(..., help="CSV bank statement file(s)"),
    month: str | None = typer.Option(None, "--month", "-m", help="Limit to one month, YYYY-MM"),
):
    """Show income, spending, and how that compares with your budget."""
    report = _report(files, month)
    console.print()
    console.print(Panel(
        f"Period: {report['period']['label']}    Transactions: {report['totals']['transaction_count']}",
        title=f"Budget summary · {report['currency']}",
    ))
    _print_totals(report)
    console.print(_budget_table(report))
    _print_insights(report)
    console.print()


@app.command()
def check(
    files: list[Path] = typer.Argument(..., help="CSV bank statement file(s)"),
    month: str | None = typer.Option(None, "--month", "-m", help="Limit to one month, YYYY-MM"),
):
    """Compare spending in each category with its monthly budget."""
    report = _report(files, month)
    months = report["budget"][0]["months"] if report["budget"] else 0
    console.print()
    console.print(Panel(
        f"{report['period']['label']} · allowance covers {months} month{'s' if months != 1 else ''}",
        title=f"Budget check · {report['currency']}",
    ))
    console.print(_budget_table(report))
    _print_insights(report)
    console.print()


@app.command()
def categories(
    files: list[Path] = typer.Argument(..., help="CSV bank statement file(s)"),
    month: str | None = typer.Option(None, "--month", "-m", help="Limit to one month, YYYY-MM"),
):
    """Break down spending by category."""
    report = _report(files, month)
    symbol = report["symbol"]
    table = Table(title="Spending by category", box=box.ROUNDED)
    table.add_column("Category")
    table.add_column("Amount", justify="right")
    table.add_column("% of spend", justify="right")
    for row in report["categories"]:
        percent = "n/a" if row["percent_tenths"] is None else f"{row['percent_tenths'] / 10:.1f}%"
        table.add_row(escape(row["category"]), _money(row["amount_cents"], symbol), percent)
    console.print()
    console.print(table)
    console.print()


@app.command()
def monthly(
    files: list[Path] = typer.Argument(..., help="CSV bank statement file(s)"),
    breakdown: bool = typer.Option(False, "--breakdown", "-b", help="Show categories inside each month"),
):
    """Show month-by-month income and spending."""
    report = _report(files, None)
    symbol = report["symbol"]
    table = Table(title="Monthly summary", box=box.ROUNDED)
    table.add_column("Month")
    table.add_column("Income", justify="right")
    table.add_column("Spending", justify="right")
    table.add_column("Set aside", justify="right")
    table.add_column("Unspent", justify="right")
    for row in report["monthly"]:
        table.add_row(
            row["label"],
            _money(row["income_cents"], symbol),
            _money(row["expenditure_cents"], symbol),
            _money(row["set_aside_cents"], symbol),
            _money(row["surplus_cents"], symbol),
        )
    console.print()
    console.print(table)
    if breakdown:
        from .parser import Transaction
        from datetime import datetime

        transactions = [
            Transaction(
                date=datetime.fromisoformat(row["date"]),
                description=row["description"],
                amount_cents=row["amount_cents"],
                balance_cents=row["balance_cents"],
                category=row["category"],
            )
            for row in report["transactions"]
        ]
        for month, cats in monthly_category_breakdown(transactions).items():
            cat_table = Table(title=f"{month_label_from(month)} categories", box=box.SIMPLE)
            cat_table.add_column("Category")
            cat_table.add_column("Amount", justify="right")
            for name, amount in cats.items():
                if amount <= 0:
                    continue
                cat_table.add_row(escape(name), _money(amount, symbol))
            console.print(cat_table)
    console.print()


def month_label_from(key: str) -> str:
    from .money import month_label
    return month_label(key)


@app.command()
def merchants(
    files: list[Path] = typer.Argument(..., help="CSV bank statement file(s)"),
    top: int = typer.Option(10, "--top", "-n", help="How many merchants to show"),
):
    """List the merchants you spend the most at."""
    report = _report(files, None)
    symbol = report["symbol"]
    table = Table(title=f"Top {top} merchants", box=box.ROUNDED)
    table.add_column("#", justify="right")
    table.add_column("Merchant")
    table.add_column("Total", justify="right")
    table.add_column("Transactions", justify="right")
    for index, row in enumerate(report["merchants"][:top], start=1):
        average = row["total_cents"] // row["count"] if row["count"] else 0
        table.add_row(
            str(index),
            escape(row["description"]),
            _money(row["total_cents"], symbol),
            f"{row['count']} · avg {_money(average, symbol)}",
        )
    console.print()
    console.print(table)
    console.print()


@app.command()
def largest(
    files: list[Path] = typer.Argument(..., help="CSV bank statement file(s)"),
    top: int = typer.Option(10, "--top", "-n", help="How many transactions to show"),
):
    """Show the largest individual purchases."""
    report = _report(files, None)
    symbol = report["symbol"]
    table = Table(title=f"Top {top} purchases", box=box.ROUNDED)
    table.add_column("Date")
    table.add_column("Description")
    table.add_column("Category")
    table.add_column("Amount", justify="right")
    for row in report["largest"][:top]:
        table.add_row(
            row["date"],
            escape(row["description"]),
            escape(row["category"]),
            _money(row["amount_cents"], symbol),
        )
    console.print()
    console.print(table)
    console.print()


@app.command()
def transactions(
    files: list[Path] = typer.Argument(..., help="CSV bank statement file(s)"),
    month: str | None = typer.Option(None, "--month", "-m", help="Limit to one month, YYYY-MM"),
    category: str | None = typer.Option(None, "--category", "-c", help="Category name"),
    search: str | None = typer.Option(None, "--search", "-s", help="Text in the description"),
    debits_only: bool = typer.Option(False, "--debits", help="Spending rows only"),
    credits_only: bool = typer.Option(False, "--credits", help="Money-in rows only"),
):
    """List transactions, with optional filters."""
    report = _report(files, month)
    rows = report["transactions"]
    if category:
        rows = [row for row in rows if row["category"].lower() == category.lower()]
    if search:
        needle = search.lower()
        rows = [row for row in rows if needle in row["description"].lower()]
    if debits_only:
        rows = [row for row in rows if row["amount_cents"] < 0]
    if credits_only:
        rows = [row for row in rows if row["amount_cents"] > 0]
    symbol = report["symbol"]
    show_balance = any(row["balance_cents"] is not None for row in rows)
    table = Table(title=f"Transactions ({len(rows)})", box=box.ROUNDED)
    table.add_column("Date")
    table.add_column("Description")
    table.add_column("Category")
    table.add_column("Amount", justify="right")
    if show_balance:
        table.add_column("Balance", justify="right")
    for row in rows:
        values = [
            row["date"],
            escape(row["description"]),
            escape(row["category"]),
            _money(row["amount_cents"], symbol),
        ]
        if show_balance:
            values.append("—" if row["balance_cents"] is None else _money(row["balance_cents"], symbol))
        table.add_row(*values)
    console.print()
    console.print(table)
    console.print()


@app.command("add-rule")
def add_rule(
    category: str = typer.Argument(..., help="Category name, for example Pets"),
    keywords: list[str] = typer.Argument(..., help="Words to look for in the description"),
):
    """Remember a categorisation rule on this computer.

    Example: budget add-rule Pets petbarn
    """
    save_custom_rule(category, keywords)
    console.print(f"Saved rule: {category} matches {', '.join(keywords)}")


@app.command("set-budget")
def set_budget(
    category: str = typer.Argument(..., help="Category name, for example Groceries"),
    amount: str = typer.Argument(..., help="Monthly amount in dollars, for example 220"),
):
    """Set the monthly budget for a category on this computer."""
    try:
        save_budget_amount(category, amount)
    except (InvalidOperation, ValueError) as exc:
        console.print(f"Could not save that budget: {exc}")
        raise typer.Exit(1) from exc
    saved = load_budget_cents()
    match = next(cents for name, cents in saved.items() if name.lower() == category.lower())
    console.print(f"Saved {category} monthly budget: {_money(match, '$')}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
