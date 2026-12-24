"""Transparent prioritization, sentiment and human-reviewed draft replies."""
import os
import re

ROUTES = {
    "ACCOUNT": "Account Services", "CANCEL": "Billing", "CANCELLATION_FEE": "Billing",
    "CONTACT": "Customer Care", "DELIVERY": "Logistics",
    "FEEDBACK": "Customer Care", "INVOICE": "Billing", "NEWSLETTER": "Marketing", "SUBSCRIPTION": "Marketing",
    "ORDER": "Order Management", "PAYMENT": "Billing",
    "REFUND": "Returns & Refunds", "SHIPPING_ADDRESS": "Logistics", "SHIPPING": "Logistics",
}
DRAFTS = {
    "ACCOUNT": "Please describe the account issue without sharing your password or verification codes.",
    "PAYMENT": "Please share the transaction reference, not your full card number, so we can investigate.",
    "REFUND": "Please provide your order reference so we can review the refund request and applicable policy.",
    "ORDER": "Please share your order reference and the change or assistance you need.",
    "DELIVERY": "Please provide your order or tracking reference so we can investigate the shipment.",
    "SHIPPING": "Please provide your order reference so our team can check whether the address can be updated.",
    "SHIPPING_ADDRESS": "Please provide your order reference so our team can check whether the address can be updated.",
    "INVOICE": "Please provide your order reference so our billing team can review the invoice.",
}
def triage(model, subject, message):
    text = f"{subject} {message}".lower()
    category, confidence = model.predict(text)
    critical = re.search(r"\b(fraud|unauthori[sz]ed|stolen|hacked|security breach|account takeover)\b", text)
    urgent = re.search(r"\b(urgent|asap|immediately|double charged|overdue|not working|failed)\b", text)
    priority = "Critical" if critical else "High" if urgent else "Normal"
    negative = len(re.findall(r"\b(angry|terrible|awful|frustrated|disappointed|broken|failed|unacceptable|hate)\b", text))
    positive = len(re.findall(r"\b(thanks|thank you|great|excellent|happy|love|helpful)\b", text))
    sentiment = "Negative" if negative > positive else "Positive" if positive > negative else "Neutral"
    suggested_department = "Security Review" if critical else ROUTES.get(category, "Manual Triage")
    # A high model score is not a calibrated probability. Require explicit opt-in.
    auto_route = os.getenv("TICKET_AUTO_ROUTE", "0") == "1"
    review = bool(critical) or not auto_route or confidence < 0.55 or category not in ROUTES
    department = "Security Review" if critical else "Manual Triage" if review else suggested_department
    detail = ("Our team will review the details and follow up." if review else
              DRAFTS.get(category, "Please share relevant details so our team can look into your request."))
    draft = "Hello, thank you for contacting us. " + detail + " We appreciate your patience."
    return {"category": category, "confidence": confidence, "department": department, "suggested_department": suggested_department,
            "priority": priority, "sentiment": sentiment, "manual_review": review,
            "draft": draft}
