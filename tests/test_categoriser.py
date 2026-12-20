"""Keyword categorisation for Australian merchants."""

from datetime import datetime

from budget.categoriser import categorise, categorise_all, save_custom_rule
from budget.parser import Transaction


def txn(description: str, amount_cents: int) -> Transaction:
    return Transaction(datetime(2026, 10, 1), description, amount_cents)


def test_australian_merchants():
    assert categorise(txn("WOOLWORTHS METRO", -8640)) == "Groceries"
    assert categorise(txn("COLES", -6420)) == "Groceries"
    assert categorise(txn("COLES EXPRESS", -4000)) == "Transport"
    assert categorise(txn("UBER EATS", -4230)) == "Eating Out"
    assert categorise(txn("UBER TRIP", -2840)) == "Transport"
    assert categorise(txn("OPAL CARD TOP UP", -4000)) == "Transport"
    assert categorise(txn("SYDNEY WATER DIRECT DEBIT", -4000)) == "Utilities"
    assert categorise(txn("RENT PAYMENT", -220000)) == "Housing"
    assert categorise(txn("HOME LOAN REPAYMENT", -180000)) == "Housing"
    assert categorise(txn("NETFLIX.COM", -1899)) == "Entertainment"
    assert categorise(txn("NRMA INSURANCE", -9500)) == "Insurance"
    assert categorise(txn("QANTAS AIRWAYS", -32000)) == "Travel"
    assert categorise(txn("ATM WITHDRAWAL", -8000)) == "Cash / ATM"


def test_coffee_is_eating_out_not_a_bank_fee():
    assert categorise(txn("CORNER COFFEE", -450)) == "Eating Out"
    assert categorise(txn("COFFEE CLUB", -760)) == "Eating Out"


def test_generic_direct_debit_stays_uncategorised():
    assert categorise(txn("RANDOM DIRECT DEBIT", -2000)) == "Uncategorised"


def test_account_fee_is_finance():
    assert categorise(txn("MONTHLY ACCOUNT FEE", -500)) == "Finance"


def test_transfer_to_saver_is_not_spending():
    assert categorise(txn("TRANSFER TO SAVER", -40000)) == "Transfers"


def test_salary_credit_is_income_and_sacrifice_debit_is_not():
    assert categorise(txn("SALARY", 485000)) == "Income"
    assert categorise(txn("SALARY SACRIFICE", -5000)) != "Income"


def test_refund_keeps_the_merchant_category():
    assert categorise(txn("WOOLWORTHS REFUND", 1200)) == "Groceries"


def test_cashback_credit_is_income():
    assert categorise(txn("SHOP CASHBACK", 500)) == "Income"


def test_custom_rule_beats_default(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("BUDGET_APP_HOME", str(tmp_path / "cfg"))
    save_custom_rule("Streaming", ["netflix"])
    assert categorise(txn("NETFLIX.COM", -1899)) == "Streaming"


def test_existing_category_is_kept():
    item = txn("WOOLWORTHS", -1000)
    item.category = "Already"
    assert categorise_all([item])[0].category == "Already"
