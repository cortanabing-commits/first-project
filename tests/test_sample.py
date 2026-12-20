"""The fictional Sydney samples drive the published demo."""

import re
from pathlib import Path

from budget.report import analyse_text

ROOT = Path(__file__).resolve().parents[1]
SYDNEY = (ROOT / "samples" / "sydney.csv").read_text(encoding="utf-8")
WESTPAC = (ROOT / "samples" / "westpac.csv").read_text(encoding="utf-8")


def test_samples_have_no_real_account_numbers():
    for path in (ROOT / "samples").glob("*.csv"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\b\d{12,19}\b", text), path
        for bsb in re.findall(r"\b(\d{3})-(\d{3})\b", text):
            assert bsb == ("000", "000"), path


def test_sydney_sample_matches_the_budget_story():
    report = analyse_text(SYDNEY)
    assert report["currency"] == "AUD"
    assert report["symbol"] == "$"
    assert report["warnings"] == []
    assert report["period"]["label"] == "1 Oct 2026 \u2013 30 Nov 2026"
    assert report["totals"] == {
        "income_cents": 970000,
        "expenditure_cents": 661849,
        "set_aside_cents": 80000,
        "surplus_cents": 308151,
        "cashflow_cents": 228151,
        "savings_rate_tenths": 318,
        "transaction_count": 42,
    }
    assert [row["category"] for row in report["budget"]] == [
        "Travel",
        "Shopping",
        "Housing",
        "Utilities",
        "Eating Out",
        "Groceries",
        "Entertainment",
        "Transport",
        "Cash / ATM",
        "Insurance",
        "Uncategorised",
        "Health",
        "Finance",
    ]
    by_status = {row["category"]: row for row in report["budget"]}
    assert by_status["Travel"]["status"] == "over"
    assert by_status["Travel"]["percent_tenths"] == 2000
    assert by_status["Shopping"]["remaining_cents"] == -13080
    assert by_status["Shopping"]["percent_tenths"] == 1545
    assert by_status["Housing"]["status"] == "on track"
    assert by_status["Housing"]["percent_tenths"] == 1000
    assert by_status["Cash / ATM"]["percent_tenths"] == 813
    assert report["monthly"][0]["expenditure_cents"] == 316294
    assert report["monthly"][1]["expenditure_cents"] == 345555
    assert [row["category"] for row in report["categories"][:5]] == [
        "Housing",
        "Utilities",
        "Groceries",
        "Shopping",
        "Travel",
    ]
    assert report["merchants"][:2] == [
        {"description": "RENT PAYMENT", "total_cents": 440000, "count": 2},
        {"description": "QANTAS AIRWAYS", "total_cents": 32000, "count": 1},
    ]
    assert [row["description"] for row in report["largest"][:3]] == [
        "RENT PAYMENT",
        "RENT PAYMENT",
        "QANTAS AIRWAYS",
    ]
    assert report["largest"][0]["date"] == "2026-10-01"
    assert report["largest"][0]["amount_cents"] == 220000
    assert report["transactions"][0]["description"] == "SALARY"
    assert report["transactions"][1]["description"] == "RENT PAYMENT"
    assert report["insights"] == [
        {"tone": "bad", "text": "Travel is $160.00 over the $160.00 budget for this period."},
        {"tone": "bad", "text": "Shopping is $130.80 over the $240.00 budget for this period."},
        {"tone": "good", "text": "Savings rate is 31.8% of income, including money moved to savings."},
        {"tone": "warn", "text": "Spending in Nov 2026 was $292.61 higher than Oct 2026."},
        {
            "tone": "warn",
            "text": "$27.00 is still uncategorised. Add a keyword rule so it lands in the right budget.",
        },
    ]
    assert all("£" not in item["text"] for item in report["insights"])


def test_october_budget_is_not_scaled_across_november():
    report = analyse_text(SYDNEY, month="2026-10")
    assert report["totals"]["transaction_count"] == 21
    assert report["totals"]["income_cents"] == 485000
    assert report["totals"]["expenditure_cents"] == 316294
    housing = next(row for row in report["budget"] if row["category"] == "Housing")
    assert housing["months"] == 1
    assert housing["status"] == "on track"
    assert housing["allowance_cents"] == 220000


def test_westpac_columns_and_running_balance():
    report = analyse_text(WESTPAC)
    assert report["totals"]["income_cents"] == 485000
    assert report["totals"]["expenditure_cents"] == 264870
    assert report["totals"]["set_aside_cents"] == 40000
    assert report["totals"]["cashflow_cents"] == 180130
    assert report["totals"]["savings_rate_tenths"] == 454
    assert report["transactions"][0]["balance_cents"] == 485000
    travel = next(row for row in report["budget"] if row["category"] == "Travel")
    housing = next(row for row in report["budget"] if row["category"] == "Housing")
    assert travel["status"] == "over"
    assert travel["months"] == 1
    assert housing["status"] == "on track"


def test_unreadable_date_is_reported():
    report = analyse_text(
        "Date,Description,Amount\n01/10/2026,COLES,-5.00\nnot-a-date,X,-1.00\n"
    )
    assert report["warnings"] == ["Skipped 1 row with an unreadable date."]
    assert report["totals"]["transaction_count"] == 1
    assert report["totals"]["expenditure_cents"] == 500


def test_pound_amounts_select_gbp_but_aud_is_the_default():
    report = analyse_text("Date,Description,Amount\n01/10/2026,COLES,-£5.00\n")
    assert report["currency"] == "GBP"
    assert report["symbol"] == "£"
    assert report["totals"]["expenditure_cents"] == 500
