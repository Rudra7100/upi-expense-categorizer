"""Streamlit UI for the Indian UPI & Bank Statement Expense Categorizer."""

import calendar
from datetime import date
import io
import os
import pandas as pd
import plotly.express as px
import streamlit as st
from pdf_extractor import extract_transactions_from_pdf
from processor import load_category_rules, process_transactions, save_category_rule

LEDGER_FILE = "my_expenses.csv"
NEED_CATEGORIES = {"Food & Dining", "Groceries", "Bills & Utilities", "Travel & Commute", "Health & Medical"}

SAMPLE_CSV = """date,raw_description,amount,type
2026-12-01,UPI/433510293841/ZOMATO MEDIA PVT/zomato@okaxis/UPI,420.00,DEBIT
2026-12-02,UPI/433510998812/UBER INDIA SYSTEMS/uber@okicici/UPI,265.50,DEBIT
2026-12-03,UPI/433511234567/JIO PREPAID RECHARGE/jio@ybl/UPI,299.00,DEBIT
2026-12-04,UPI/433512987654/BLINKIT GROCERY/blinkit@okhdfcbank/UPI,640.00,DEBIT
2026-12-04,UPI/433512987655/BLINKIT GROCERY/blinkit@okhdfcbank/UPI,640.00,DEBIT
2026-12-06,NEFT/0009182736/INTERNSHIP STIPEND - ACME TECH,15000.00,CREDIT
2026-12-08,UPI/433514567890/IRCTC WEB UPI/irctc@okaxis/UPI,815.00,DEBIT
2026-12-10,UPI/433515678901/AMAZON SELLER SERVICES/amazon@apl/UPI,1499.00,DEBIT
2026-12-12,UPI/433516789012/SWIGGY INSTAMART/swiggy@okicici/UPI,355.00,DEBIT
2026-12-18,UPI/433519012345/RAHUL SHARMA FRIEND/rahul99@okaxis/UPI,500.00,DEBIT
"""


def load_personal_ledger() -> pd.DataFrame:
    if os.path.exists(LEDGER_FILE):
        return pd.read_csv(LEDGER_FILE)
    return pd.DataFrame(columns=["date", "raw_description", "amount", "type"])


def append_to_personal_ledger(entry: dict) -> None:
    df_existing = load_personal_ledger()
    df_updated = pd.concat([df_existing, pd.DataFrame([entry])], ignore_index=True)
    df_updated.to_csv(LEDGER_FILE, index=False)


st.set_page_config(page_title="UPI Expense Categorizer", page_icon="💸", layout="wide")
st.title("💸 UPI & Bank Statement Expense Categorizer")
st.caption("Local-first personal finance parser with built-in spending guardrails for Indian UPI users.")

rules = load_category_rules()

with st.sidebar:
    st.header("1. Choose Mode")
    mode = st.radio(
        "Data Source",
        options=["Start Fresh (My Tracker)", "Upload CSV / Bank PDF", "Sample Demo"],
        index=2,
    )

    uploaded_file = None
    pdf_password = ""
    if mode == "Upload CSV / Bank PDF":
        uploaded_file = st.file_uploader("Upload Statement", type=["csv", "pdf"])
        pdf_password = st.text_input("PDF Password (if protected)", type="password")

    st.header("2. Smart Spend Constraints")
    monthly_budget = st.number_input("Monthly Budget / Pocket Money (₹)", min_value=100, value=6000, step=500)
    savings_lock = st.number_input("🔒 Savings Lock (Pay Yourself First ₹)", min_value=0, value=500, step=100)
    single_txn_cap = st.number_input("🛑 Impulse Guard (Max 1-Time Spend ₹)", min_value=50, value=750, step=50)

    st.header("3. Add Expense / Pocket Money")
    with st.form("manual_txn_form", clear_on_submit=True):
        m_date = st.date_input("Date")
        m_desc = st.text_input("Paid To / Source", placeholder="e.g., Zomato, Canteen, Pocket Money")
        m_amount = st.number_input("Amount (₹)", min_value=1.0, value=100.0, step=10.0)
        m_type = st.selectbox("Type", options=["DEBIT", "CREDIT"])
        if st.form_submit_button("➕ Save Transaction", use_container_width=True):
            if m_desc.strip():
                if m_type == "DEBIT" and m_amount > single_txn_cap:
                    st.toast(f"⚠️ Impulse Alert: ₹{m_amount:,.0f} exceeds your ₹{single_txn_cap:,.0f} cap!", icon="🛑")
                append_to_personal_ledger(
                    {
                        "date": str(m_date),
                        "raw_description": m_desc.strip(),
                        "amount": float(m_amount),
                        "type": m_type,
                    }
                )
                st.success("Saved to personal ledger!")
                st.rerun()

    if mode == "Start Fresh (My Tracker)" and os.path.exists(LEDGER_FILE):
        if st.button("🗑️ Reset My Tracker to ₹0", use_container_width=True):
            os.remove(LEDGER_FILE)
            st.rerun()

    st.header("4. Teach New Merchant Rule")
    new_kw = st.text_input("Merchant keyword (e.g., canteen)")
    new_cat = st.selectbox("Assign Category", options=list(rules.keys()))
    if st.button("Save Rule to JSON", use_container_width=True):
        if new_kw.strip():
            save_category_rule(new_cat, new_kw)
            st.success(f"Saved '{new_kw}' -> {new_cat}")
            st.rerun()

# Load data based on selected mode
if mode == "Upload CSV / Bank PDF":
    if uploaded_file is not None:
        if uploaded_file.name.lower().endswith(".pdf"):
            raw_df = extract_transactions_from_pdf(uploaded_file, password=pdf_password)
        else:
            raw_df = pd.read_csv(uploaded_file)
    else:
        st.info("Upload your FamPay, GPay, or bank statement (CSV/PDF) in the sidebar to analyze it.")
        st.stop()
elif mode == "Sample Demo":
    raw_df = pd.read_csv(io.StringIO(SAMPLE_CSV))
else:
    raw_df = load_personal_ledger()
    if raw_df.empty:
        st.info("👋 Welcome! Add your pocket money (`CREDIT`) or first expense (`DEBIT`) in the sidebar to start from ₹0.")
        st.stop()

df = process_transactions(raw_df, rules)
debits = df[df["type"] == "DEBIT"].copy()
total_spent = debits["amount"].sum()

# Spendable budget after locking savings
spendable_budget = max(monthly_budget - savings_lock, 0)
remaining_spendable = spendable_budget - total_spent

today = date.today()
days_in_month = calendar.monthrange(today.year, today.month)[1]
days_left = max(days_in_month - today.day + 1, 1)
safe_daily_spend = max(remaining_spendable / days_left, 0)

# KPI Row
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Spent", f"₹{total_spent:,.2f}")
c2.metric("Safe Spend Left (After Lock)", f"₹{remaining_spendable:,.2f}", delta=f"₹{savings_lock:,.0f} locked")
c3.metric("Daily Safe Limit", f"₹{safe_daily_spend:,.0f}/day", delta=f"{days_left} days left")
c4.metric("Duplicate Alerts", int(df["is_duplicate"].sum()))

# Budget Utilization Progress Bar
utilization = min(total_spent / spendable_budget, 1.0) if spendable_budget > 0 else 1.0
st.progress(utilization, text=f"Spendable Budget Used: {min((total_spent / max(spendable_budget, 1)) * 100, 999):.1f}% (₹{total_spent:,.0f} of ₹{spendable_budget:,.0f})")

# Smart Guardrail Alerts
if total_spent > spendable_budget:
    st.error(f"🚨 Spendable budget breached! You dipped into your ₹{savings_lock:,.0f} locked savings.")

duplicates = df[df["is_duplicate"]]
if not duplicates.empty:
    st.warning(
        "⚠️ Potential duplicate charge(s): "
        + ", ".join(f"{r['merchant_name']} (₹{r['amount']:,.0f})" for _, r in duplicates.iterrows())
    )

impulse_hits = debits[debits["amount"] > single_txn_cap]
if not impulse_hits.empty:
    st.warning(
        f"🛑 Impulse Guard (>{single_txn_cap:,.0f} limit): "
        + ", ".join(f"{r['merchant_name']} (₹{r['amount']:,.0f})" for _, r in impulse_hits.iterrows())
    )

# Recurring / Habit Merchant Detector (2+ debits to same merchant)
freq_merchants = debits["merchant_name"].value_counts()
repeat_list = freq_merchants[freq_merchants >= 2]
if not repeat_list.empty:
    st.info(
        "🔁 Recurring / Frequent Merchants: "
        + ", ".join(f"{m} ({cnt}x)" for m, cnt in repeat_list.items())
    )

if not debits.empty:
    debits["spend_type"] = debits["category"].apply(lambda c: "Needs" if c in NEED_CATEGORIES else "Wants")
    left, mid, right = st.columns(3)
    with left:
        st.subheader("Spending by Category")
        cat_df = debits.groupby("category", as_index=False)["amount"].sum()
        st.plotly_chart(px.pie(cat_df, names="category", values="amount", hole=0.4), use_container_width=True)

    with mid:
        st.subheader("Needs vs. Wants")
        nw_df = debits.groupby("spend_type", as_index=False)["amount"].sum()
        st.plotly_chart(px.pie(nw_df, names="spend_type", values="amount", hole=0.4), use_container_width=True)

    with right:
        st.subheader("Top Merchants")
        merch_df = debits.groupby("merchant_name", as_index=False)["amount"].sum().sort_values("amount", ascending=False).head(7)
        st.plotly_chart(px.bar(merch_df, x="merchant_name", y="amount", text_auto=".0f"), use_container_width=True)

# Search & Filter Controls
st.subheader("Cleaned & Categorized Transactions")
f1, f2 = st.columns([2, 1])
search_query = f1.text_input("🔍 Search merchant or narration", placeholder="Type Zomato, UPI, Blinkit...")
cat_filter = f2.multiselect("Filter Category", options=sorted(df["category"].unique().tolist()))

filtered_df = df.copy()
if search_query.strip():
    mask = (
        filtered_df["merchant_name"].str.contains(search_query, case=False, na=False)
        | filtered_df["raw_description"].str.contains(search_query, case=False, na=False)
    )
    filtered_df = filtered_df[mask]
if cat_filter:
    filtered_df = filtered_df[filtered_df["category"].isin(cat_filter)]

edited_df = st.data_editor(
    filtered_df[["date", "merchant_name", "category", "amount", "type", "is_duplicate", "raw_description"]],
    column_config={
        "category": st.column_config.SelectboxColumn("Category", options=list(rules.keys()) + ["Uncategorized"]),
        "amount": st.column_config.NumberColumn("Amount (₹)", format="₹%.2f"),
    },
    use_container_width=True,
    hide_index=True,
)

st.download_button(
    "⬇️ Download Categorized CSV",
    data=edited_df.to_csv(index=False).encode("utf-8"),
    file_name="categorized_expenses.csv",
    mime="text/csv",
)