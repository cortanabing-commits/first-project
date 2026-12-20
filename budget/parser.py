"""Bank statement parser for Australian and other common CSV exports.

Amounts are integer cents. Debits are negative and credits are positive.
Dates are read day-first, which is what Australian banks export.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Optional


@dataclass
class Transaction:
    date: datetime
    description: str
    amount_cents: int  # negative = debit, positive = credit
    balance_cents: Optional[int] = None
    category: Optional[str] = None
    raw: dict = field(default_factory=dict)

    @property
    def is_debit(self) -> bool:
        return self.amount_cents < 0

    @property
    def is_credit(self) -> bool:
        return self.amount_cents > 0


@dataclass
class ParseResult:
    transactions: list[Transaction]
    skipped_dates: int = 0
    skipped_amounts: int = 0


_DATE_PRIORITY = [
    "transaction date",
    "trans date",
    "date",
    "posted date",
    "value date",
    "processed date",
]
_DESC_PRIORITY = [
    "narrative",
    "transaction description",
    "transaction details",
    "description",
    "details",
    "particulars",
    "payee",
    "merchant name",
    "merchant",
    "memo",
    "reference",
]
_AMOUNT_PRIORITY = ["amount", "transaction amount", "value"]
_DEBIT_PRIORITY = ["debit", "debit amount", "withdrawals", "money out", "paid out"]
_CREDIT_PRIORITY = ["credit", "credit amount", "deposits", "money in", "paid in"]
_BALANCE_PRIORITY = ["balance", "running balance", "account balance", "available balance"]

_DATE_NAMES = set(_DATE_PRIORITY)
_DESC_NAMES = set(_DESC_PRIORITY)
_AMOUNT_NAMES = set(_AMOUNT_PRIORITY)
_DEBIT_NAMES = set(_DEBIT_PRIORITY)
_CREDIT_NAMES = set(_CREDIT_PRIORITY)

_MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def _normalise_header(header: str) -> str:
    text = (header or "").strip().lower().replace("_", " ")
    text = re.sub(r"\(.*?\)", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _parse_date(value: str) -> datetime:
    value = value.strip()
    value = re.sub(r"\s+\d{1,2}:\d{2}(?::\d{2})?$", "", value)
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d-%m-%y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    match = re.match(r"^(\d{1,2})[ /\-]([A-Za-z]{3,9})[ /\-](\d{2,4})$", value)
    if match:
        day_s, month_s, year_s = match.groups()
        month = _MONTHS.get(month_s.lower())
        if month:
            year = int(year_s)
            if year < 100:
                year += 2000
            return datetime(year, month, int(day_s))
    raise ValueError(f"Unrecognised date format: {value!r}")


def _parse_amount_cents(value: str) -> int:
    raw = (value or "").strip()
    if raw in {"", "-", "–", "—", "−"}:
        return 0
    raw = raw.replace("−", "-").replace("–", "-").replace("—", "-").strip()
    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative = True
        raw = raw[1:-1].strip()
    raw = re.sub(r"(?i)^(?:AUD|AU\$|A\$)", "", raw.strip())
    raw = raw.replace("A$", "").replace("AU$", "")
    raw = re.sub(r"[£$€\s,]", "", raw)
    raw = re.sub(r"(?i)^AUD", "", raw)
    if raw.endswith("-") and raw.count("-") == 1:
        negative = True
        raw = raw[:-1]
    if raw.startswith("+"):
        raw = raw[1:]
    if raw.upper().endswith("DR"):
        negative = True
        raw = raw[:-2]
    elif raw.upper().endswith("CR"):
        raw = raw[:-2]
    raw = raw.strip()
    if raw in {"", "-"}:
        return 0
    try:
        quant = Decimal(raw).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(f"Unrecognised amount: {value!r}") from exc
    cents = int(quant * 100)
    return -abs(cents) if negative else cents


def _is_header(cells: list[str]) -> bool:
    norms = {_normalise_header(cell) for cell in cells if cell and cell.strip()}
    has_date = bool(norms & _DATE_NAMES)
    has_desc = bool(norms & _DESC_NAMES)
    has_money = bool(norms & (_AMOUNT_NAMES | _DEBIT_NAMES | _CREDIT_NAMES))
    return has_date and has_desc and has_money


def _locate_header(text: str) -> tuple[int, str]:
    for index, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        for delimiter in (",", ";", "\t"):
            try:
                cells = next(csv.reader([line], delimiter=delimiter))
            except csv.Error:
                continue
            if _is_header(cells):
                return index, delimiter
    raise ValueError(
        "Could not find a header row with date, description, and amount columns."
    )


def _pick(headers: list[str], priority: list[str]) -> Optional[int]:
    norms = [_normalise_header(header) for header in headers]
    for name in priority:
        for index, norm in enumerate(norms):
            if norm == name:
                return index
    return None


def _description_indexes(headers: list[str]) -> list[int]:
    norms = [_normalise_header(header) for header in headers]
    indexes: list[int] = []
    for name in _DESC_PRIORITY:
        for index, norm in enumerate(norms):
            if norm == name and index not in indexes:
                indexes.append(index)
    return indexes


def _cell(row: dict, header: str | None) -> str:
    if not header:
        return ""
    value = row.get(header)
    return "" if value is None else str(value).strip()


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_statement_text(text: str) -> ParseResult:
    text = text.lstrip("\ufeff")
    start, delimiter = _locate_header(text)
    sliced = "\n".join(text.splitlines()[start:])
    reader = csv.DictReader(io.StringIO(sliced), delimiter=delimiter, restkey="_extra")
    if not reader.fieldnames:
        raise ValueError(
            "Could not find a header row with date, description, and amount columns."
        )
    headers = [header or "" for header in reader.fieldnames]
    date_i = _pick(headers, _DATE_PRIORITY)
    amount_i = _pick(headers, _AMOUNT_PRIORITY)
    debit_i = _pick(headers, _DEBIT_PRIORITY)
    credit_i = _pick(headers, _CREDIT_PRIORITY)
    balance_i = _pick(headers, _BALANCE_PRIORITY)
    desc_indexes = _description_indexes(headers)
    if date_i is None or not desc_indexes or (amount_i is None and debit_i is None and credit_i is None):
        raise ValueError(
            "Could not find a header row with date, description, and amount columns."
        )

    date_col = headers[date_i]
    amount_col = headers[amount_i] if amount_i is not None else None
    debit_col = headers[debit_i] if debit_i is not None else None
    credit_col = headers[credit_i] if credit_i is not None else None
    balance_col = headers[balance_i] if balance_i is not None else None
    desc_cols = [headers[index] for index in desc_indexes]

    transactions: list[Transaction] = []
    skipped_dates = 0
    skipped_amounts = 0
    for row in reader:
        raw_date = _cell(row, date_col)
        if not raw_date or _normalise_header(raw_date) in _DATE_NAMES:
            continue
        try:
            parsed_date = _parse_date(raw_date)
        except ValueError:
            skipped_dates += 1
            continue

        parts: list[str] = []
        for column in desc_cols:
            part = _cell(row, column)
            if part and part not in parts:
                parts.append(part)
        description = " ".join(parts)

        try:
            raw_amount = _cell(row, amount_col) if amount_col else ""
            if amount_col and raw_amount not in {"", "-", "–", "—", "−"}:
                amount_cents = _parse_amount_cents(raw_amount)
            else:
                debit = abs(_parse_amount_cents(_cell(row, debit_col))) if debit_col else 0
                credit = abs(_parse_amount_cents(_cell(row, credit_col))) if credit_col else 0
                amount_cents = credit - debit
        except ValueError:
            skipped_amounts += 1
            continue

        balance_cents = None
        raw_balance = _cell(row, balance_col) if balance_col else ""
        if raw_balance:
            try:
                balance_cents = _parse_amount_cents(raw_balance)
            except ValueError:
                balance_cents = None

        transactions.append(Transaction(
            date=parsed_date,
            description=description,
            amount_cents=amount_cents,
            balance_cents=balance_cents,
            raw={key: value for key, value in row.items() if key and key != "_extra"},
        ))

    transactions.sort(key=lambda item: item.date)
    return ParseResult(transactions, skipped_dates, skipped_amounts)


def parse_statement(path: str | Path) -> ParseResult:
    return parse_statement_text(_read_text(Path(path)))


def parse_csv(path: str | Path) -> list[Transaction]:
    return parse_statement(path).transactions


def detect_currency(text: str) -> tuple[str, str]:
    """Return (code, symbol). Australian statements are the default."""
    if "£" in text:
        return "GBP", "£"
    if "€" in text:
        return "EUR", "€"
    return "AUD", "$"
