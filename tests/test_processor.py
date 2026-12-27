"""Unit tests for UPI narration regex extraction and categorization."""

import pandas as pd
from processor import categorize_transaction, extract_merchant_name, process_transactions


def test_upi_slash_format():
    raw = "UPI/433510293841/ZOMATO MEDIA PVT/zomato@okaxis/UPI"
    assert extract_merchant_name(raw) == "Zomato Media"


def test_upi_hyphen_format():
    raw = "UPI-SWIGGY-swiggy@okicici-433510293841"
    assert extract_merchant_name(raw) == "Swiggy"


def test_categorization_match():
    rules = {"Food & Dining": ["zomato", "swiggy"]}
    assert categorize_transaction("Zomato Media", "UPI/123/ZOMATO", rules) == "Food & Dining"
    assert categorize_transaction("Local Shop", "UPI/123/SHOP", rules) == "Uncategorized"


def test_duplicate_detection():
    df = pd.DataFrame(
        [
            {"date": "2026-12-04", "raw_description": "UPI/111/BLINKIT/a@ok", "amount": 500, "type": "DEBIT"},
            {"date": "2026-12-04", "raw_description": "UPI/112/BLINKIT/a@ok", "amount": 500, "type": "DEBIT"},
        ]
    )
    result = process_transactions(df, {"Food & Dining": ["blinkit"]})
    assert bool(result.loc[0, "is_duplicate"]) is False
    assert bool(result.loc[1, "is_duplicate"]) is True