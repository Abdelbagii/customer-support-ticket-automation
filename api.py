"""Local FastAPI ticket service."""
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Literal
from support.model import get_model
from support.store import Store
from support.triage import triage
from support.drafts import generate_draft

app = FastAPI(title="Customer Support Ticket Automation", version="1.0.0")
model, model_source = get_model()
store = Store()

class TicketInput(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=10000)

class DepartmentInput(BaseModel):
    department: str = Field(min_length=1, max_length=100)

class StatusInput(BaseModel):
    status: Literal["Open", "In Progress", "Resolved"]

@app.get("/health")
def health():
    return {"status": "ok", "model": model_source}

@app.post("/tickets", status_code=201)
def create_ticket(ticket: TicketInput):
    try:
        return store.create(ticket.subject, ticket.message, triage(model, ticket.subject, ticket.message))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@app.get("/tickets")
def list_tickets(status: Literal["Open", "In Progress", "Resolved"] | None = None,
                 limit: int = Query(100, ge=1, le=500)):
    return store.list(status, limit)

@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: str):
    ticket = store.get(ticket_id)
    if not ticket:
        raise HTTPException(404, "Ticket not found")
    return ticket

@app.patch("/tickets/{ticket_id}/status")
def update_status(ticket_id: str, body: StatusInput):
    try:
        return store.change_status(ticket_id, body.status)
    except KeyError as exc:
        raise HTTPException(404, "Ticket not found") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

@app.get("/stats")
def stats():
    return store.stats()

@app.post("/tickets/{ticket_id}/draft")
def draft_ticket(ticket_id: str):
    ticket = store.get(ticket_id)
    if not ticket:
        raise HTTPException(404, "Ticket not found")
    return generate_draft(ticket)

@app.patch("/tickets/{ticket_id}/department")
def assign_department(ticket_id: str, body: DepartmentInput):
    try:
        return store.assign_department(ticket_id, body.department)
    except KeyError as exc:
        raise HTTPException(404, "Ticket not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
