"""Totals for a categorised statement.

Spending is what left the account on ordinary purchases. Refunds reduce the
category they belong to. Transfers and savings are set aside, not spent.
"""

from collections import defaultdict
from datetime import datetime

from .categoriser import is_spend_category
from .money import rate_tenths
from .parser import Transaction

_SET_ASIDE = {"Savings", "Transfers"}


def spending_by_category(transactions: list[Transaction]) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        category = transaction.category or "Uncategorised"
        if not is_spend_category(category):
            continue
        totals[category] -= transaction.amount_cents
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return dict(ranked)


def income_total(transactions: list[Transaction]) -> int:
    return sum(
        transaction.amount_cents
        for transaction in transactions
        if transaction.amount_cents > 0 and (transaction.category or "") == "Income"
    )


def expenditure_total(transactions: list[Transaction]) -> int:
    return sum(spending_by_category(transactions).values())


def set_aside_total(transactions: list[Transaction]) -> int:
    total = 0
    for transaction in transactions:
        if (transaction.category or "") in _SET_ASIDE:
            total -= transaction.amount_cents
    return total


def net_position(transactions: list[Transaction]) -> int:
    return sum(transaction.amount_cents for transaction in transactions)


def savings_rate(transactions: list[Transaction]) -> float | None:
    income = income_total(transactions)
    tenths = rate_tenths(income - expenditure_total(transactions), income)
    if tenths is None:
        return None
    return tenths / 10


def monthly_summary(transactions: list[Transaction]) -> dict[str, dict[str, int]]:
    months: dict[str, dict[str, int]] = {}
    for transaction in transactions:
        key = transaction.date.strftime("%Y-%m")
        bucket = months.setdefault(key, {
            "income_cents": 0,
            "expenditure_cents": 0,
            "set_aside_cents": 0,
        })
        category = transaction.category or "Uncategorised"
        if category == "Income" and transaction.amount_cents > 0:
            bucket["income_cents"] += transaction.amount_cents
        elif category in _SET_ASIDE:
            bucket["set_aside_cents"] -= transaction.amount_cents
        elif is_spend_category(category):
            bucket["expenditure_cents"] -= transaction.amount_cents
    for bucket in months.values():
        bucket["surplus_cents"] = bucket["income_cents"] - bucket["expenditure_cents"]
        bucket["cashflow_cents"] = bucket["surplus_cents"] - bucket["set_aside_cents"]
    return dict(sorted(months.items()))


def monthly_category_breakdown(transactions: list[Transaction]) -> dict[str, dict[str, int]]:
    result: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for transaction in transactions:
        category = transaction.category or "Uncategorised"
        if not is_spend_category(category):
            continue
        result[transaction.date.strftime("%Y-%m")][category] -= transaction.amount_cents
    return {month: dict(sorted(categories.items(), key=lambda item: (-item[1], item[0]))) for month, categories in sorted(result.items())}


def top_merchants(transactions: list[Transaction], n: int = 10) -> list[tuple[str, int, int]]:
    totals: dict[str, list[int]] = {}
    for transaction in transactions:
        if not is_spend_category(transaction.category):
            continue
        slot = totals.setdefault(transaction.description, [0, 0])
        if transaction.amount_cents < 0:
            slot[0] -= transaction.amount_cents
            slot[1] += 1
        elif transaction.amount_cents > 0:
            slot[0] -= transaction.amount_cents
    ranked = [(desc, total, count) for desc, (total, count) in totals.items() if total > 0]
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return ranked[:n]


def largest_transactions(transactions: list[Transaction], n: int = 10) -> list[Transaction]:
    debits = [
        transaction for transaction in transactions
        if transaction.amount_cents < 0 and is_spend_category(transaction.category)
    ]
    debits.sort(key=lambda transaction: (transaction.amount_cents, transaction.date, transaction.description))
    return debits[:n]


def date_range(transactions: list[Transaction]) -> tuple[datetime | None, datetime | None]:
    if not transactions:
        return None, None
    dates = [transaction.date for transaction in transactions]
    return min(dates), max(dates)
