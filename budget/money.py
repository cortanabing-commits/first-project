"""Cent-accurate money helpers. Reports use integer cents, not binary floats."""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def dollars_to_cents(value) -> int:
    if isinstance(value, bool):
        raise ValueError(f"Not a dollar amount: {value!r}")
    if isinstance(value, int):
        return value * 100
    quant = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(quant * 100)


def format_cents(cents: int, symbol: str = "$") -> str:
    sign = "-" if cents < 0 else ""
    dollars, rem = divmod(abs(int(cents)), 100)
    return f"{sign}{symbol}{dollars:,}.{rem:02d}"


def format_rate(tenths: int) -> str:
    sign = "-" if tenths < 0 else ""
    tenths = abs(int(tenths))
    return f"{sign}{tenths // 10}.{tenths % 10}"


def rate_tenths(surplus_cents: int, income_cents: int) -> int | None:
    """Savings rate in tenths of a percent. 318 means 31.8%."""
    if income_cents <= 0:
        return None
    sign = 1 if surplus_cents >= 0 else -1
    numer = abs(surplus_cents) * 1000
    return sign * ((numer + income_cents // 2) // income_cents)


def percent_tenths(actual_cents: int, allowance_cents: int) -> int | None:
    """Percent used, in tenths. 1545 means 154.5%."""
    if allowance_cents <= 0:
        return None
    sign = 1 if actual_cents >= 0 else -1
    numer = abs(actual_cents) * 1000
    return sign * ((numer + allowance_cents // 2) // allowance_cents)


def month_label(key: str) -> str:
    year, month = key.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def format_day(value: datetime) -> str:
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"
