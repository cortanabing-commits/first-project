"""Keyword categorisation. Longer keywords win, and your own rules win first."""

import json
import os
import re
from functools import lru_cache
from pathlib import Path

from .parser import Transaction

_RULES_PATH = Path(__file__).resolve().parent / "data" / "rules.json"
_NON_SPEND = {"Income", "Savings", "Transfers"}


def config_dir() -> Path:
    override = os.environ.get("BUDGET_APP_HOME")
    if override:
        return Path(override)
    return Path.home() / ".budget_app"


def _rules_file() -> Path:
    return config_dir() / "categories.json"


def _budget_file() -> Path:
    return config_dir() / "budget.json"


@lru_cache(maxsize=1)
def default_rules() -> list[dict]:
    return json.loads(_RULES_PATH.read_text(encoding="utf-8"))


def _normalise(text: str) -> str:
    text = text.lower().replace("&", " and ")
    return re.sub(r"\s+", " ", text).strip()


def _keyword_in(description: str, keyword: str) -> bool:
    keyword_norm = _normalise(keyword)
    if not keyword_norm:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(keyword_norm)}(?![a-z0-9])"
    return re.search(pattern, _normalise(description)) is not None


def _best_category(description: str, rules: list[dict], is_credit: bool) -> str | None:
    best: tuple[tuple[int, int], str] | None = None
    for index, rule in enumerate(rules):
        category = rule["category"]
        if category == "Income" and not is_credit:
            continue
        for keyword in rule.get("keywords", []):
            if _keyword_in(description, keyword):
                score = (len(_normalise(keyword)), -index)
                if best is None or score > best[0]:
                    best = (score, category)
    return None if best is None else best[1]


def load_custom_rules() -> list[dict]:
    path = _rules_file()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rules = []
    for item in data:
        category = str(item.get("category", "")).strip()
        keywords = [str(keyword) for keyword in item.get("keywords", []) if str(keyword).strip()]
        if category and keywords:
            rules.append({"category": category, "keywords": keywords})
    return rules


def save_custom_rule(category: str, keywords: list[str]) -> None:
    path = _rules_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = load_custom_rules()
    cleaned = [keyword.strip() for keyword in keywords if keyword.strip()]
    for index, rule in enumerate(existing):
        if rule["category"].lower() == category.lower():
            merged = list(dict.fromkeys([*rule["keywords"], *cleaned]))
            existing[index] = {"category": category, "keywords": merged}
            break
    else:
        existing.append({"category": category, "keywords": cleaned})
    path.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def categorise(transaction: Transaction, custom: list[dict] | None = None) -> str:
    custom_rules = load_custom_rules() if custom is None else custom
    match = _best_category(transaction.description, custom_rules, transaction.is_credit)
    if match:
        return match
    match = _best_category(transaction.description, default_rules(), transaction.is_credit)
    if match:
        return match
    return "Income" if transaction.is_credit else "Uncategorised"


def categorise_all(transactions: list[Transaction], custom: list[dict] | None = None) -> list[Transaction]:
    custom_rules = load_custom_rules() if custom is None else custom
    for transaction in transactions:
        if transaction.category is None:
            transaction.category = categorise(transaction, custom=custom_rules)
    return transactions


def is_spend_category(category: str | None) -> bool:
    return (category or "Uncategorised") not in _NON_SPEND
