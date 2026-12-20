"""Spending compared with a monthly budget."""

from datetime import datetime

from budget.compare import compare_to_budget
from budget.parser import Transaction


def txn(amount_cents, category, month):
    return Transaction(datetime(2026, month, 1), category, amount_cents, category=category)


def test_allowance_scales_with_months_and_flags_overspend():
    txns = [
        txn(-30000, "Groceries", 10),
        txn(-30000, "Groceries", 11),
    ]
    rows = compare_to_budget(txns, {"Groceries": 25000})
    row = rows[0]
    assert row["months"] == 2
    assert row["actual_cents"] == 60000
    assert row["allowance_cents"] == 50000
    assert row["remaining_cents"] == -10000
    assert row["status"] == "over"


def test_exact_spend_is_on_track_and_unused_budget_is_under():
    txns = [txn(-220000, "Housing", 10)]
    rows = {row["category"]: row for row in compare_to_budget(txns, {"Housing": 220000, "Travel": 8000})}
    assert rows["Housing"]["status"] == "on track"
    assert rows["Housing"]["remaining_cents"] == 0
    assert rows["Travel"]["status"] == "under"
    assert rows["Travel"]["actual_cents"] == 0


def test_spend_without_a_budget_is_unbudgeted():
    txns = [txn(-1500, "Pets", 10)]
    by_cat = {r["category"]: r for r in compare_to_budget(txns, {"Groceries": 10000})}
    assert by_cat["Pets"]["status"] == "unbudgeted"
    assert by_cat["Pets"]["percent_tenths"] is None
    assert by_cat["Groceries"]["status"] == "under"


def test_refund_lowers_actual_against_the_budget():
    txns = [
        Transaction(datetime(2026, 10, 1), "WOOLWORTHS", -8000, category="Groceries"),
        Transaction(datetime(2026, 10, 2), "WOOLWORTHS REFUND", 2000, category="Groceries"),
    ]
    row = compare_to_budget(txns, {"Groceries": 10000})[0]
    assert row["actual_cents"] == 6000
    assert row["status"] == "under"


def test_transfers_are_left_out_of_the_budget():
    txns = [txn(-40000, "Transfers", 10), txn(-1000, "Groceries", 10)]
    categories = [row["category"] for row in compare_to_budget(txns, {"Groceries": 5000})]
    assert "Transfers" not in categories
