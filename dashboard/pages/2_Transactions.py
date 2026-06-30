
import pandas as pd
import streamlit as st

from api_client import ApiClient

st.set_page_config(page_title="Transactions", layout="wide")
st.title("Transaction Explorer")

client = ApiClient()

col1, col2, col3, col4 = st.columns(4)
with col1:
    source_filter = st.selectbox(
        "Data source",
        options=["All", "credit_card", "paysim"],
    )
with col2:
    customer_id = st.text_input("Customer ID")
with col3:
    category = st.text_input("Category")
with col4:
    fraud_only = st.checkbox("Fraud predictions only")

try:
    transactions = client.list_transactions(
        customer_id=customer_id or None,
        fraud_prediction=True if fraud_only else None,
        category=category or None,
        source=None if source_filter == "All" else source_filter,
        limit=200,
    )
except Exception as exc:
    st.error(f"Failed to load transactions: {exc}")
    st.stop()

if not transactions:
    st.info("No transactions matched your filters.")
else:
    st.dataframe(pd.DataFrame(transactions), use_container_width=True)
