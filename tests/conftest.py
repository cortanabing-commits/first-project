"""Shared fixtures for budget tests."""

from datetime import datetime

import pytest

from budget.parser import Transaction


def make_txn(description: str, amount_cents: int, year=2026, month=10, day=1) -> Transaction:
    return Transaction(
        date=datetime(year, month, day),
        description=description,
        amount_cents=amount_cents,
    )


@pytest.fixture
def txn():
    return make_txn


@pytest.fixture(autouse=True)
def isolate_home_config(monkeypatch, tmp_path):
    """Keep custom rules and budgets out of the real home directory."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("BUDGET_APP_HOME", str(tmp_path / "budget-config"))
