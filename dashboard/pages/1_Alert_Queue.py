
import pandas as pd
import streamlit as st

from api_client import ApiClient

st.set_page_config(page_title="Alert Queue", layout="wide")
st.title("Alert Queue")

client = ApiClient()
col1, col2 = st.columns(2)
with col1:
    status_filter = st.selectbox(
        "Status",
        options=["All", "OPEN", "UNDER_REVIEW", "CONFIRMED_FRAUD", "FALSE_POSITIVE", "RESOLVED"],
    )
with col2:
    source_filter = st.selectbox(
        "Data source",
        options=["All", "credit_card", "paysim"],
    )

try:
    alerts = client.list_alerts(
        status=None if status_filter == "All" else status_filter,
        source=None if source_filter == "All" else source_filter,
        limit=200,
    )
except Exception as exc:
    st.error(f"Failed to load alerts: {exc}")
    st.stop()

if not alerts:
    st.info("No alerts found.")
    st.stop()

st.dataframe(pd.DataFrame(alerts), use_container_width=True)

st.subheader("Review alert")
alert_id = st.number_input("Alert ID", min_value=1, step=1)
reviewer_name = st.text_input("Reviewer name", value="analyst")
review_notes = st.text_area("Review notes")

col1, col2, col3 = st.columns(3)
with col1:
    if st.button("Mark under review"):
        client.review_alert(alert_id, reviewer_name, "UNDER_REVIEW", review_notes)
        st.success("Alert marked UNDER_REVIEW")
with col2:
    if st.button("Confirm fraud"):
        client.resolve_alert(alert_id, reviewer_name, "CONFIRMED_FRAUD", review_notes)
        st.success("Alert confirmed as fraud")
with col3:
    if st.button("Mark false positive"):
        client.resolve_alert(alert_id, reviewer_name, "FALSE_POSITIVE", review_notes)
        st.success("Alert marked false positive")
