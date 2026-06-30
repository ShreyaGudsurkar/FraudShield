
import streamlit as st

from api_client import ApiClient

st.set_page_config(page_title="FraudShield", page_icon="🛡️", layout="wide")

st.title("FraudShield Dashboard")

client = ApiClient()
source_filter = st.selectbox(
    "Data source",
    options=["All", "credit_card", "paysim"],
)

try:
    health = client.health()
    metrics = client.metrics(
        source=None if source_filter == "All" else source_filter,
    )
    recent_alerts = client.recent_alerts(limit=10)
except Exception as exc:
    st.error(f"Could not reach FraudShield API: {exc}")
    st.stop()

st.success(f"API status: {health['status']}")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total transactions", metrics["total_transactions"])
col2.metric("Flagged transactions", metrics["flagged_transactions"])
col3.metric("Open alerts", metrics["open_alerts"])
col4.metric("Fraud rate", f"{metrics['fraud_rate'] * 100:.2f}%")

st.subheader("Recent alerts")
if recent_alerts:
    st.dataframe(recent_alerts, use_container_width=True)
else:
    st.info("No alerts yet.")
