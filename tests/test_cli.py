"""CLI smoke tests for the Australian budget summary."""

from typer.testing import CliRunner

from budget.cli import app

runner = CliRunner()


def test_summary_shows_aud_categories_and_budget(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("BUDGET_APP_HOME", str(tmp_path / "cfg"))
    statement = tmp_path / "statement.csv"
    statement.write_text(
        "Date,Description,Amount\n"
        "01/10/2026,SALARY,1000.00\n"
        "02/10/2026,WOOLWORTHS,-40.00\n"
        "03/10/2026,TRANSFER TO SAVER,-100.00\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["summary", str(statement)])
    assert result.exit_code == 0, result.stdout
    assert "AUD" in result.stdout
    assert "Groceries" in result.stdout
    assert "$1,000.00" in result.stdout
    assert "$40.00" in result.stdout
    assert "£" not in result.stdout


def test_check_flags_over_budget_after_set_budget(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("BUDGET_APP_HOME", str(tmp_path / "cfg"))
    statement = tmp_path / "statement.csv"
    statement.write_text(
        "Date,Description,Amount\n01/10/2026,WOOLWORTHS,-40.00\n01/10/2026,SALARY,1000.00\n",
        encoding="utf-8",
    )
    saved = runner.invoke(app, ["set-budget", "Groceries", "10"])
    assert saved.exit_code == 0, saved.stdout
    result = runner.invoke(app, ["check", str(statement)])
    assert result.exit_code == 0, result.stdout
    assert "Over" in result.stdout
    assert "Groceries" in result.stdout


def test_bad_file_exits_with_an_error(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("hello\n", encoding="utf-8")
    result = runner.invoke(app, ["summary", str(bad)])
    assert result.exit_code == 1


def test_add_rule_is_used_on_the_next_summary(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("BUDGET_APP_HOME", str(tmp_path / "cfg"))
    statement = tmp_path / "statement.csv"
    statement.write_text(
        "Date,Description,Amount\n01/10/2026,PETBARN,-15.00\n",
        encoding="utf-8",
    )
    added = runner.invoke(app, ["add-rule", "Pets", "petbarn"])
    assert added.exit_code == 0, added.stdout
    result = runner.invoke(app, ["summary", str(statement)])
    assert result.exit_code == 0, result.stdout
    assert "Pets" in result.stdout
