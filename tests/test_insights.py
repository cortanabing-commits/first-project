"""Insight copy uses AUD and the budget result."""

from datetime import datetime

from budget.insights import generate_insights
from budget.parser import Transaction


def totals(income, expenditure, surplus_tenths):
    return {
        "income_cents": income,
        "expenditure_cents": expenditure,
        "surplus_cents": income - expenditure,
        "savings_rate_tenths": surplus_tenths,
    }


def test_over_budget_insight_uses_aud_not_pounds():
    budget_rows = [
        {
            "category": "Travel",
            "allowance_cents": 16000,
            "actual_cents": 32000,
            "remaining_cents": -16000,
            "status": "over",
        }
    ]
    monthly = [
        {"label": "Oct 2026", "expenditure_cents": 10000},
        {"label": "Nov 2026", "expenditure_cents": 14000},
    ]
    insights = generate_insights(budget_rows, totals(970000, 661849, 318), monthly)
    text = " ".join(item["text"] for item in insights)
    assert "£" not in text
    assert insights[0] == {
        "tone": "bad",
        "text": "Travel is $160.00 over the $160.00 budget for this period.",
    }
    assert any(item["text"] == "Spending in Nov 2026 was $40.00 higher than Oct 2026." for item in insights)
    assert any("31.8%" in item["text"] for item in insights)


def test_negative_savings_rate_when_there_is_no_income_budget_room():
    insights = generate_insights([], totals(10000, 15000, -500), [])
    assert insights[0]["tone"] == "bad"
    assert insights[0]["text"] == "Spending is $50.00 more than income in this period."


def test_no_income_has_its_own_message():
    insights = generate_insights([], totals(0, 5000, None), [])
    assert insights[0]["text"] == "No income was found in this statement, so there is no savings rate yet."
