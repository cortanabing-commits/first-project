"""Compare category spending with a monthly budget."""

from .analysis import spending_by_category
from .categoriser import is_spend_category
from .money import percent_tenths
from .parser import Transaction

_STATUS_RANK = {"over": 0, "on track": 1, "under": 2, "unbudgeted": 3}


def compare_to_budget(transactions: list[Transaction], budget: dict[str, int]) -> list[dict]:
    """Budget values are monthly cents. The allowance covers every month in the statement."""
    month_count = len({transaction.date.strftime("%Y-%m") for transaction in transactions}) or 1
    actuals = spending_by_category(transactions)
    actual_by_name = {name.lower(): (name, amount) for name, amount in actuals.items()}

    ordered: list[str] = []
    seen: set[str] = set()
    budget_by_name: dict[str, int] = {}
    for name, monthly in budget.items():
        if not is_spend_category(name):
            continue
        key = name.lower()
        budget_by_name[key] = int(monthly)
        if key not in seen:
            seen.add(key)
            ordered.append(name)
    for name in actuals:
        key = name.lower()
        if key not in seen:
            seen.add(key)
            ordered.append(name)

    rows = []
    for name in ordered:
        key = name.lower()
        monthly = budget_by_name.get(key, 0)
        actual_name, actual = actual_by_name.get(key, (name, 0))
        display = actual_name if key in actual_by_name and key not in budget_by_name else name
        if key in budget_by_name:
            display = name
        allowance = monthly * month_count
        if monthly == 0 and actual == 0:
            continue
        if monthly == 0:
            status = "unbudgeted"
            used = None
        elif actual == allowance:
            status = "on track"
            used = percent_tenths(actual, allowance)
        elif actual > allowance:
            status = "over"
            used = percent_tenths(actual, allowance)
        else:
            status = "under"
            used = percent_tenths(actual, allowance)
        rows.append({
            "category": display,
            "monthly_cents": monthly,
            "months": month_count,
            "allowance_cents": allowance,
            "actual_cents": actual,
            "remaining_cents": allowance - actual,
            "percent_tenths": used,
            "status": status,
        })

    def sort_key(row: dict):
        under_percent = -(row["percent_tenths"] if row["percent_tenths"] is not None else -1)
        return (
            _STATUS_RANK[row["status"]],
            row["remaining_cents"] if row["status"] == "over" else 0,
            under_percent if row["status"] == "under" else 0,
            -row["actual_cents"] if row["status"] == "unbudgeted" else 0,
            row["category"],
        )

    rows.sort(key=sort_key)
    return rows
