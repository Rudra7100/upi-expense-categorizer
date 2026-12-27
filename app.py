"""Streamlit UI for the Indian UPI & Bank Statement Expense Categorizer."""

import io
import pandas as pd
import plotly.express as px
import streamlit as st
from pdf_extractor import extract_transactions_from_pdf
from processor import load_category_rules, process_transactions, save_category_rule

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

st.set_page_config(page_title="UPI Expense Categorizer", page_icon="💸", layout="wide")

if "manual_txns" not in st.session_state:
    st.session_state["manual_txns"] = []

st.title("💸 UPI & Bank Statement Expense Categorizer")
st.caption("Modular, local-first personal finance parser for Indian UPI & bank statements.")

rules = load_category_rules()

with st.sidebar:
    st.header("1. Upload Statement")
    uploaded_file = st.file_uploader("Upload CSV or Bank PDF", type=["csv", "pdf"])
    pdf_password = st.text_input("PDF Password (if protected)", type="password")

    st.header("2. Monthly Budget")
    monthly_budget = st.number_input("Target Budget (₹)", min_value=500, value=6000, step=500)

    st.header("3. Teach New Merchant Rule")
    new_kw = st.text_input("Merchant keyword (e.g., chaayos)")
    new_cat = st.selectbox("Assign Category", options=list(rules.keys()))
    if st.button("Save Rule to JSON", use_container_width=True):
        if new_kw.strip():
            save_category_rule(new_cat, new_kw)
            st.success(f"Saved '{new_kw}' -> {new_cat}")
            st.rerun()

    st.header("4. Add Transaction Manually")
    with st.form("manual_txn_form", clear_on_submit=True):
        m_date = st.date_input("Date")
        m_desc = st.text_input("UPI Narration / Merchant", placeholder="e.g., UPI/998877/CHAAYOS CAFE/UPI")
        m_amount = st.number_input("Amount (₹)", min_value=1.0, value=150.0, step=10.0)
        m_type = st.selectbox("Type", options=["DEBIT", "CREDIT"])
        if st.form_submit_button("➕ Add Entry", use_container_width=True):
            if m_desc.strip():
                st.session_state["manual_txns"].append(
                    {
                        "date": str(m_date),
                        "raw_description": m_desc.strip(),
                        "amount": float(m_amount),
                        "type": m_type,
                    }
                )
                st.rerun()

    if st.session_state["manual_txns"]:
        if st.button(f"Clear Manual Entries ({len(st.session_state['manual_txns'])})", use_container_width=True):
            st.session_state["manual_txns"] = []
            st.rerun()

if uploaded_file is not None:
    if uploaded_file.name.lower().endswith(".pdf"):
        raw_df = extract_transactions_from_pdf(uploaded_file, password=pdf_password)
    else:
        raw_df = pd.read_csv(uploaded_file)
else:
    raw_df = pd.read_csv(io.StringIO(SAMPLE_CSV))
    st.info("Showing sample Indian UPI transactions. Upload a CSV/PDF or add entries manually in the sidebar!")

if st.session_state["manual_txns"]:
    manual_df = pd.DataFrame(st.session_state["manual_txns"])
    raw_df = pd.concat([raw_df, manual_df], ignore_index=True)

df = process_transactions(raw_df, rules)
debits = df[df["type"] == "DEBIT"]
total_spent = debits["amount"].sum()

# KPI Row
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Spent", f"₹{total_spent:,.2f}")
c2.metric("Remaining Budget", f"₹{monthly_budget - total_spent:,.2f}")
c3.metric("Transactions", len(df))
c4.metric("Duplicate Alerts", int(df["is_duplicate"].sum()))

if total_spent > monthly_budget:
    st.error(f"🚨 You exceeded your monthly budget of ₹{monthly_budget:,.0f}!")

duplicates = df[df["is_duplicate"]]
if not duplicates.empty:
    st.warning(
        "⚠️ Potential duplicate charge(s): "
        + ", ".join(f"{r['merchant_name']} (₹{r['amount']:,.0f})" for _, r in duplicates.iterrows())
    )

left, right = st.columns(2)
with left:
    st.subheader("Spending by Category")
    cat_df = debits.groupby("category", as_index=False)["amount"].sum()
    st.plotly_chart(px.pie(cat_df, names="category", values="amount", hole=0.4), use_container_width=True)

with right:
    st.subheader("Top Merchants")
    merch_df = debits.groupby("merchant_name", as_index=False)["amount"].sum().sort_values("amount", ascending=False).head(7)
    st.plotly_chart(px.bar(merch_df, x="merchant_name", y="amount", text_auto=".0f"), use_container_width=True)

st.subheader("Cleaned & Categorized Transactions")
edited_df = st.data_editor(
    df[["date", "merchant_name", "category", "amount", "type", "is_duplicate", "raw_description"]],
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