
import pandas as pd
import streamlit as st

from api_client import ApiClient

st.set_page_config(page_title="Customer Risk", layout="wide")
st.title("Customer Risk Profile")

client = ApiClient()
customer_id = st.text_input("Customer ID", placeholder="Enter cc_num / customer_id")

if not customer_id:
    st.info("Enter a customer ID to load their risk profile.")
    st.stop()

try:
    profile = client.customer_risk_profile(customer_id)
    transactions = client.customer_transactions(customer_id, limit=50)
    alerts = client.customer_alerts(customer_id, limit=50)
except Exception as exc:
    st.error(f"Failed to load customer profile: {exc}")
    st.stop()

col1, col2, col3 = st.columns(3)
col1.metric("Latest fraud probability", profile.get("latest_fraud_probability"))
col2.metric("Latest risk level", profile.get("latest_risk_level"))
col3.metric("Velocity (5m)", profile.get("transaction_velocity_5m"))

st.subheader("Recent transactions")
if transactions:
    st.dataframe(pd.DataFrame(transactions), use_container_width=True)
else:
    st.info("No transactions found for this customer.")

st.subheader("Customer alerts")
if alerts:
    st.dataframe(pd.DataFrame(alerts), use_container_width=True)
else:
    st.info("No alerts found for this customer.")
