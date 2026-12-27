"""PDF statement parser for Indian bank and UPI statements using pdfplumber."""

import re
import pandas as pd
import pdfplumber

DATE_RE = re.compile(r"\b\d{2}[-/]\d{2}[-/]\d{2,4}\b")
AMOUNT_RE = re.compile(r"\b\d{1,3}(?:,\d{3})*(?:\.\d{2})\b")


def extract_transactions_from_pdf(uploaded_pdf, password: str | None = None) -> pd.DataFrame:
    """Extract date, narration, and debit amount rows from an uploaded bank/UPI PDF."""
    records: list[dict] = []

    with pdfplumber.open(uploaded_pdf, password=password or None) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            for line in text.splitlines():
                date_match = DATE_RE.search(line)
                amounts = AMOUNT_RE.findall(line)
                if date_match and amounts:
                    date_str = date_match.group(0)
                    # Take the first monetary value on the line as transaction amount
                    amount_val = float(amounts[0].replace(",", ""))
                    txn_type = "CREDIT" if " cr" in line.lower() else "DEBIT"
                    records.append(
                        {
                            "date": date_str,
                            "raw_description": line.strip(),
                            "amount": amount_val,
                            "type": txn_type,
                        }
                    )

    if not records:
        raise ValueError("No readable transaction rows found in this PDF.")
    return pd.DataFrame(records)