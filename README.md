# 💸 UPI & Bank Statement Expense Categorizer

A local-first Python application that parses messy Indian bank and UPI statements (CSV & PDF), extracts readable merchant names using regex pipelines, categorizes spending, and flags potential duplicate charges—without uploading sensitive financial data to any external server.

![Demo Preview](assets/demo.gif)
*(Tip: Replace this line with a screenshot or screen recording GIF of your dashboard after pushing to GitHub)*

---

## 🎯 Problem Statement
Indian bank and UPI statements contain cluttered transaction narrations (e.g., `UPI/433510293841/ZOMATO MEDIA PVT/zomato@okaxis/UPI`), making monthly expense tracking manual and tedious. Uploading personal bank statements to third-party cloud tools also raises privacy concerns.

## ✨ Key Features
- **Multi-Format Ingestion:** Supports both CSV exports and text-based bank/UPI PDF statements (including password-protected PDFs via `pdfplumber`).
- **Indian UPI Regex Cleaner:** Normalizes slash-delimited (`UPI/RRN/Merchant/VPA`) and hyphen-delimited (`UPI-Merchant-VPA`) narrations while stripping banking noise tokens.
- **Config-Driven Categorization:** Maps merchants to categories via an editable `category_rules.json` file, with a sidebar UI to save new merchant rules persistently.
- **Duplicate Charge Detection:** Automatically flags accidental double debits matching the same date, merchant, and amount.
- **Interactive Dashboard & Export:** Built with Streamlit and Plotly for live category editing, budget tracking, and one-click CSV export.

---

## 🏗️ Project Structure

```text
upi-expense-categorizer/
├── app.py                  # Streamlit UI, KPIs, budget tracker & Plotly charts
├── processor.py            # Regex merchant extraction, categorization & duplicate detection
├── pdf_extractor.py        # pdfplumber parser for Indian bank/UPI PDFs
├── category_rules.json     # Editable keyword-to-category configuration
├── requirements.txt        # Project dependencies
├── tests/
│   └── test_processor.py   # Pytest unit tests for regex extraction & anomaly logic
└── README.md