"""Plain-language notes about a finished report."""

from .money import format_cents, format_rate


def generate_insights(budget_rows: list[dict], totals: dict, monthly: list[dict], symbol: str = "$") -> list[dict]:
    insights: list[dict] = []
    money = lambda cents: format_cents(cents, symbol)
    overs = [row for row in budget_rows if row["status"] == "over"]
    overs.sort(key=lambda row: row["remaining_cents"])
    for row in overs[:3]:
        insights.append({
            "tone": "bad",
            "text": (
                f"{row['category']} is {money(-row['remaining_cents'])} over "
                f"the {money(row['allowance_cents'])} budget for this period."
            ),
        })

    income = totals["income_cents"]
    rate = totals["savings_rate_tenths"]
    if income <= 0 or rate is None:
        insights.append({
            "tone": "warn",
            "text": "No income was found in this statement, so there is no savings rate yet.",
        })
    elif rate >= 200:
        insights.append({
            "tone": "good",
            "text": f"Savings rate is {format_rate(rate)}% of income, including money moved to savings.",
        })
    elif rate >= 0:
        insights.append({
            "tone": "info",
            "text": (
                f"Savings rate is {format_rate(rate)}% of income, including money moved to savings. "
                "A common target is at least 20%."
            ),
        })
    else:
        gap = totals["expenditure_cents"] - totals["income_cents"]
        insights.append({
            "tone": "bad",
            "text": f"Spending is {money(gap)} more than income in this period.",
        })

    if len(monthly) >= 2:
        previous, latest = monthly[-2], monthly[-1]
        delta = latest["expenditure_cents"] - previous["expenditure_cents"]
        if delta > 0:
            insights.append({
                "tone": "warn",
                "text": f"Spending in {latest['label']} was {money(delta)} higher than {previous['label']}.",
            })
        elif delta < 0:
            insights.append({
                "tone": "good",
                "text": f"Spending in {latest['label']} was {money(-delta)} lower than {previous['label']}.",
            })
        else:
            insights.append({
                "tone": "info",
                "text": f"Spending in {latest['label']} was the same as {previous['label']}.",
            })

    uncategorised = next(
        (
            row for row in budget_rows
            if row["category"].lower() == "uncategorised" and row["actual_cents"] > 0
        ),
        None,
    )
    if uncategorised:
        insights.append({
            "tone": "warn",
            "text": (
                f"{money(uncategorised['actual_cents'])} is still uncategorised. "
                "Add a keyword rule so it lands in the right budget."
            ),
        })

    if not overs and income > 0 and (rate or 0) >= 0:
        insights.append({
            "tone": "good",
            "text": "Every budgeted category is within its allowance.",
        })
    return insights
