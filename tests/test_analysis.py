"""Spending totals treat refunds, savings, and income differently."""

from datetime import datetime

from budget.analysis import (
    expenditure_total,
    income_total,
    monthly_summary,
    net_position,
    savings_rate,
    set_aside_total,
    spending_by_category,
)
from budget.parser import Transaction


def txn(description, amount_cents, category, month=10, day=1):
    return Transaction(
        datetime(2026, month, day),
        description,
        amount_cents,
        category=category,
    )


def test_refund_reduces_category_spend_and_is_not_income():
    txns = [
        txn("WOOLWORTHS", -8000, "Groceries"),
        txn("WOOLWORTHS REFUND", 2000, "Groceries"),
        txn("SALARY", 200000, "Income"),
    ]
    assert spending_by_category(txns)["Groceries"] == 6000
    assert income_total(txns) == 200000
    assert expenditure_total(txns) == 6000


def test_transfers_are_set_aside_not_expenditure():
    txns = [
        txn("SALARY", 200000, "Income"),
        txn("TRANSFER TO SAVER", -40000, "Transfers"),
        txn("WOOLWORTHS", -10000, "Groceries"),
    ]
    assert expenditure_total(txns) == 10000
    assert set_aside_total(txns) == 40000
    assert net_position(txns) == 150000
    assert income_total(txns) - expenditure_total(txns) - set_aside_total(txns) == net_position(txns)


def test_savings_rate_is_unspent_share_of_income():
    txns = [
        txn("SALARY", 100000, "Income"),
        txn("RENT", -40000, "Housing"),
    ]
    assert savings_rate(txns) == 60.0


def test_monthly_summary_splits_spend_and_set_aside():
    txns = [
        txn("SALARY", 100000, "Income", month=10),
        txn("RENT", -40000, "Housing", month=10),
        txn("TRANSFER TO SAVER", -10000, "Transfers", month=10),
        txn("SALARY", 100000, "Income", month=11),
        txn("RENT", -50000, "Housing", month=11),
    ]
    months = monthly_summary(txns)
    assert months["2026-10"]["income_cents"] == 100000
    assert months["2026-10"]["expenditure_cents"] == 40000
    assert months["2026-10"]["set_aside_cents"] == 10000
    assert months["2026-10"]["surplus_cents"] == 60000
    assert months["2026-11"]["expenditure_cents"] == 50000
