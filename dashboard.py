import os
import requests
import streamlit as st

API = os.getenv("TICKET_API", "http://127.0.0.1:8000").rstrip("/")
st.set_page_config(page_title="Support Desk", page_icon="📨", layout="wide")
st.title("Customer Support Desk")
st.caption("Classify, prioritize and route incoming tickets for human review.")

def call(method, path, **kwargs):
    try:
        response = requests.request(method, API + path, timeout=8, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        st.error(f"API request failed: {exc}")
        return None

health = call("GET", "/health")
if not health:
    st.info("Start the API with: python -m uvicorn api:app")
    st.stop()
st.info(f"Active classifier: {health['model']}")
stats = call("GET", "/stats")
if stats:
    cols = st.columns(4)
    cols[0].metric("Tickets", stats["total"])
    cols[1].metric("Open", stats["by_status"].get("Open", 0))
    cols[2].metric("Resolved", stats["by_status"].get("Resolved", 0))
    cols[3].metric("Critical active", stats["critical_open"])
    if stats["by_department"]:
        st.bar_chart(stats["by_department"])
entry, queue = st.tabs(["New ticket", "Ticket queue"])
with entry:
    with st.form("ticket"):
        subject = st.text_input("Subject", max_chars=200)
        message = st.text_area("Message", max_chars=10000, height=150)
        submitted = st.form_submit_button("Classify and route", type="primary")
    if submitted:
        if not subject.strip() or not message.strip():
            st.warning("Enter a subject and message.")
        else:
            result = call("POST", "/tickets", json={"subject": subject, "message": message})
            if result:
                st.session_state["last_ticket"] = result
                st.rerun()
    if result := st.session_state.get("last_ticket"):
        st.success(f"Queued in {result['department']} · {result['priority']}")
        st.write(f"Suggested department: {result.get('suggested_department') or result['department']}")
        st.write(f"Category: {result['category']} | Model score: {result['confidence']:.1%} | Sentiment: {result['sentiment']}")
        st.text_area("Suggested reply (review before sending)", result["draft"], key=result["id"])
with queue:
    status = st.selectbox("Filter by status", ["All", "Open", "In Progress", "Resolved"])
    tickets = call("GET", "/tickets", params={} if status == "All" else {"status": status})
    if tickets:
        st.dataframe([{k: t[k] for k in ("subject","department","priority","status","sentiment","created_at")} for t in tickets],
                     use_container_width=True, hide_index=True)
        selected = st.selectbox("Inspect ticket", tickets, format_func=lambda t: f"{t['subject']} · {t['id'][:8]}")
        st.write(selected["message"])
        st.write(selected["draft"])
        st.write(f"Suggested department: {selected.get('suggested_department') or selected['department']}")
        departments = ["Manual Triage", "Account Services", "Billing", "Customer Care", "Logistics", "Marketing", "Order Management", "Returns & Refunds", "Security Review"]
        suggestion = selected.get("suggested_department") or selected["department"]
        assigned = st.selectbox("Assign department (human review)", departments, index=departments.index(suggestion) if suggestion in departments else 0)
        if st.button("Confirm assignment"):
            if call("PATCH", f"/tickets/{selected['id']}/department", json={"department": assigned}):
                st.rerun()
        if st.button("Generate suggested reply"):
            draft = call("POST", f"/tickets/{selected['id']}/draft")
            if draft:
                st.caption(draft["source"])
                st.text_area("Draft for review", draft["draft"])
        transitions = {"Open": ["In Progress", "Resolved"], "In Progress": ["Open", "Resolved"], "Resolved": ["Open"]}
        next_status = st.selectbox("Change status", transitions[selected["status"]])
        if st.button("Update status"):
            if call("PATCH", f"/tickets/{selected['id']}/status", json={"status": next_status}):
                st.rerun()
    elif tickets == []:
        st.info("No tickets match this filter.")
