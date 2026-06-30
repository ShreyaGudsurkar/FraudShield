
import pandas as pd
import streamlit as st

from api_client import ApiClient

st.set_page_config(page_title="Fraud Trends", layout="wide")
st.title("Fraud Trends")

client = ApiClient()

try:
    trend = client.fraud_trend(days=30)
    risky_customers = client.top_risky_customers(limit=10)
    transactions = client.list_transactions(limit=500)
except Exception as exc:
    st.error(f"Failed to load trend data: {exc}")
    st.stop()

st.subheader("Alerts over time")
if trend:
    trend_df = pd.DataFrame(trend)
    st.line_chart(trend_df.set_index("bucket_date")["alert_count"])
else:
    st.info("No alert trend data yet.")

st.subheader("Top risky customers")
if risky_customers:
    st.dataframe(pd.DataFrame(risky_customers), use_container_width=True)
else:
    st.info("No risky customers yet.")

st.subheader("Fraud probability distribution")
if transactions:
    probs = pd.Series([row["fraud_probability"] for row in transactions], name="fraud_probability")
    st.bar_chart(probs.value_counts(bins=10).sort_index())
else:
    st.info("No transactions available for distribution chart.")
