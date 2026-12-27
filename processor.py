"""Core transaction processing: UPI regex cleaning, categorization, and anomaly detection."""

import json
import re
from pathlib import Path
import pandas as pd

NOISE_TOKENS: set[str] = {
    "upi", "imps", "neft", "rtgs", "pos", "atm", "wdl", "trf", "transfer",
    "payment", "paid", "to", "from", "via", "pvt", "ltd", "limited", "india", "private"
}

UPI_SLASH_RE = re.compile(r"^UPI/\d{6,}/([^/]+)(?:/.*)?$", re.IGNORECASE)
UPI_HYPHEN_RE = re.compile(r"^UPI-([A-Za-z0-9 &._-]+?)-(?:[^-]+@[^-]+|\d{6,})(?:-.*)?$", re.IGNORECASE)


def load_category_rules(filepath: str = "category_rules.json") -> dict[str, list[str]]:
    """Load keyword-to-category rules from a JSON config file."""
    path = Path(filepath)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_category_rule(category: str, keyword: str, filepath: str = "category_rules.json") -> None:
    """Persist a new merchant keyword rule into category_rules.json."""
    rules = load_category_rules(filepath)
    clean_kw = keyword.strip().lower()
    if not clean_kw:
        return
    rules.setdefault(category, [])
    if clean_kw not in rules[category]:
        rules[category].append(clean_kw)
    with Path(filepath).open("w", encoding="utf-8") as file:
        json.dump(rules, file, indent=2)


def extract_merchant_name(raw_desc: str) -> str:
    """Extract clean merchant name from Indian UPI/bank narration strings."""
    if not isinstance(raw_desc, str) or not raw_desc.strip():
        return "Unknown Merchant"

    text = raw_desc.strip()
    match = UPI_SLASH_RE.match(text) or UPI_HYPHEN_RE.match(text)
    if match:
        candidate = match.group(1).strip()
    else:
        candidate = re.sub(r"\b[\w.-]+@[a-zA-Z]+\b", " ", text)
        candidate = re.sub(r"\b\d{6,}\b", " ", candidate)
        candidate = re.sub(r"[^a-zA-Z0-9\s&']", " ", candidate)

    tokens = [w for w in candidate.split() if w.lower() not in NOISE_TOKENS and not w.isdigit()]
    return " ".join(tokens[:4]).title() if tokens else "Unknown Merchant"


def categorize_transaction(merchant: str, raw_desc: str, rules: dict[str, list[str]]) -> str:
    """Match cleaned merchant or raw narration against loaded category rules."""
    search_blob = f"{merchant} {raw_desc}".lower()
    for category, keywords in rules.items():
        if any(kw in search_blob for kw in keywords):
            return category
    return "Uncategorized"


def process_transactions(df: pd.DataFrame, rules: dict[str, list[str]]) -> pd.DataFrame:
    """Normalize columns, clean merchants, categorize, and flag duplicates/subscriptions."""
    data = df.copy()
    data.columns = [c.strip().lower() for c in data.columns]

    col_map = {
        "narration": "raw_description",
        "description": "raw_description",
        "particulars": "raw_description",
        "txn date": "date",
        "transaction date": "date",
        "withdrawal": "amount",
        "debit": "amount",
    }
    data = data.rename(columns={k: v for k, v in col_map.items() if k in data.columns})

    if "type" not in data.columns:
        data["type"] = "DEBIT"

    data["amount"] = pd.to_numeric(data["amount"], errors="coerce").fillna(0.0).abs()
    data["type"] = data["type"].astype(str).str.upper().str.strip()
    data["merchant_name"] = data["raw_description"].apply(extract_merchant_name)
    data["category"] = data.apply(
        lambda row: categorize_transaction(row["merchant_name"], str(row["raw_description"]), rules),
        axis=1,
    )

    # Flag duplicate debits (same date + merchant + amount)
    data["is_duplicate"] = (
        (data["type"] == "DEBIT")
        & data.duplicated(subset=["date", "merchant_name", "amount"], keep="first")
    )
    return data