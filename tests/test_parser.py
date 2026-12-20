"""Bank CSV parsing, aimed at Australian exports."""

from datetime import datetime
from pathlib import Path

import pytest

from budget.parser import parse_csv


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_australian_dates_are_day_first(tmp_path):
    path = write(
        tmp_path,
        "dates.csv",
        "Date,Description,Amount\n"
        "05/10/2026,NETFLIX,-18.99\n"
        "14/10/2026,AMPOL,-72.40\n"
        "01/10/26,COLES,-10.00\n"
        "01-Mar-2026,WOOLWORTHS,-8.50\n",
    )
    txns = parse_csv(path)
    assert [t.date for t in txns] == [
        datetime(2026, 3, 1),
        datetime(2026, 10, 1),
        datetime(2026, 10, 5),
        datetime(2026, 10, 14),
    ]


def test_aud_prefix_trailing_minus_and_unicode_minus(tmp_path):
    path = write(
        tmp_path,
        "amounts.csv",
        "Date,Description,Amount\n"
        "01/10/2026,COLES,A$12.50-\n"
        "02/10/2026,ALDI,−5.50\n"
        '03/10/2026,SALARY,"A$1,234.56"\n'
        "04/10/2026,KMART,(8.10)\n",
    )
    txns = parse_csv(path)
    assert [t.amount_cents for t in txns] == [-1250, -550, 123456, -810]


def test_debit_credit_dr_cr_markers(tmp_path):
    path = write(
        tmp_path,
        "drcr.csv",
        "Date,Description,Amount\n"
        "01/10/2026,WOOLWORTHS,54.20 DR\n"
        '02/10/2026,SALARY,"3,200.00 CR"\n',
    )
    txns = parse_csv(path)
    assert [t.amount_cents for t in txns] == [-5420, 320000]


def test_westpac_debit_and_credit_columns(tmp_path):
    path = write(
        tmp_path,
        "westpac.csv",
        "Bank Account,Date,Narrative,Debit Amount,Credit Amount,Balance,Categories,Serial\n"
        "000-000 00000000,01/10/2026,SALARY,,4850.00,4850.00,,1\n"
        "000-000 00000000,02/10/2026,WOOLWORTHS,86.40,,4763.60,,2\n",
    )
    txns = parse_csv(path)
    assert txns[0].description == "SALARY"
    assert txns[0].amount_cents == 485000
    assert txns[0].balance_cents == 485000
    assert txns[1].amount_cents == -8640
    assert txns[1].balance_cents == 476360


def test_amount_header_with_currency_suffix(tmp_path):
    path = write(
        tmp_path,
        "suffix.csv",
        "Date,Description,Amount ($)\n01/10/2026,COLES,-5.00\n",
    )
    txns = parse_csv(path)
    assert txns[0].amount_cents == -500


def test_skips_preamble_until_header(tmp_path):
    path = write(
        tmp_path,
        "preamble.csv",
        "Exported from NetBank\n"
        "Account,00000000\n"
        "\n"
        "Date,Description,Amount,Balance\n"
        "01/10/2026,NETFLIX,-18.99,100.00\n",
    )
    txns = parse_csv(path)
    assert len(txns) == 1
    assert txns[0].description == "NETFLIX"
    assert txns[0].amount_cents == -1899
    assert txns[0].balance_cents == 10000


def test_anz_joins_detail_columns(tmp_path):
    path = write(
        tmp_path,
        "anz.csv",
        "Type,Details,Particulars,Code,Reference,Amount,Date\n"
        "EFTPOS,PURCHASE,WOOLWORTHS 2345,05,REF,-42.10,02/10/2026\n",
    )
    txns = parse_csv(path)
    assert txns[0].date == datetime(2026, 10, 2)
    assert txns[0].amount_cents == -4210
    assert "WOOLWORTHS" in txns[0].description


def test_semicolon_delimiter(tmp_path):
    path = write(
        tmp_path,
        "semi.csv",
        "Date;Description;Amount\n01/10/2026;COLES;-10.00\n",
    )
    txns = parse_csv(path)
    assert txns[0].description == "COLES"
    assert txns[0].amount_cents == -1000


def test_missing_header_is_a_clear_error(tmp_path):
    path = write(tmp_path, "bad.csv", "hello world\nno columns here\n")
    with pytest.raises(ValueError, match="header"):
        parse_csv(path)


def test_unreadable_date_is_skipped_later_by_report(tmp_path):
    path = write(
        tmp_path,
        "mixed.csv",
        "Date,Description,Amount\n01/10/2026,COLES,-5.00\nnot-a-date,X,-1.00\n",
    )
    txns = parse_csv(path)
    assert len(txns) == 1
    assert txns[0].description == "COLES"


def test_utf8_bom(tmp_path):
    path = tmp_path / "bom.csv"
    path.write_bytes("\ufeffDate,Description,Amount\n01/10/2026,COLES,-1.00\n".encode())
    txns = parse_csv(path)
    assert txns[0].amount_cents == -100
