"""SQLite persistence with parameterized queries and explicit state transitions."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

STATUSES = {"Open": ["In Progress", "Resolved"], "In Progress": ["Open", "Resolved"], "Resolved": ["Open"]}
class Store:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("TICKET_DB", "tickets.db"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS tickets (
                id TEXT PRIMARY KEY, subject TEXT NOT NULL, message TEXT NOT NULL,
                category TEXT, confidence REAL, department TEXT, priority TEXT,
                sentiment TEXT, manual_review INTEGER, draft TEXT, status TEXT,
                created_at TEXT, updated_at TEXT, suggested_department TEXT)""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(tickets)")}
            if "suggested_department" not in columns:
                db.execute("ALTER TABLE tickets ADD COLUMN suggested_department TEXT")
                db.execute("UPDATE tickets SET suggested_department=department")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self, subject, message, result):
        subject, message = subject.strip(), message.strip()
        if not subject or not message or len(subject) > 200 or len(message) > 10000:
            raise ValueError("Subject (1-200) and message (1-10000) are required")
        now = datetime.now(timezone.utc).isoformat()
        ticket = dict(id=str(uuid4()), subject=subject, message=message, **result,
                      status="Open", created_at=now, updated_at=now)
        columns = ("id","subject","message","category","confidence","department","priority",
                   "sentiment","manual_review","draft","status","created_at","updated_at","suggested_department")
        with self.connection() as db:
            db.execute("INSERT INTO tickets (" + ",".join(columns) + ") VALUES (" + ",".join("?" for _ in columns) + ")",
                       [ticket[c] for c in columns])
        return ticket

    def get(self, ticket_id):
        with self.connection() as db:
            row = db.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
            return dict(row) if row else None

    def list(self, status=None, limit=100):
        limit = max(1, min(int(limit), 500))
        with self.connection() as db:
            if status:
                rows = db.execute("SELECT * FROM tickets WHERE status=? ORDER BY created_at DESC LIMIT ?", (status, limit))
            else:
                rows = db.execute("SELECT * FROM tickets ORDER BY created_at DESC LIMIT ?", (limit,))
            return [dict(row) for row in rows]

    def change_status(self, ticket_id, status):
        with self.connection() as db:
            row = db.execute("SELECT status FROM tickets WHERE id=?", (ticket_id,)).fetchone()
            if row is None:
                raise KeyError(ticket_id)
            if status not in STATUSES[row["status"]]:
                raise ValueError("Invalid status transition")
            db.execute("UPDATE tickets SET status=?, updated_at=? WHERE id=?",
                       (status, datetime.now(timezone.utc).isoformat(), ticket_id))
        return self.get(ticket_id)

    def assign_department(self, ticket_id, department):
        from support.triage import ROUTES
        if department not in set(ROUTES.values()) | {"Security Review", "Manual Triage"}:
            raise ValueError("Invalid department")
        with self.connection() as db:
            cursor = db.execute("UPDATE tickets SET department=?, manual_review=?, updated_at=? WHERE id=?",
                (department, int(department == "Manual Triage"), datetime.now(timezone.utc).isoformat(), ticket_id))
            if cursor.rowcount == 0:
                raise KeyError(ticket_id)
        return self.get(ticket_id)

    def stats(self):
        with self.connection() as db:
            total = db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
            by_status = dict(db.execute("SELECT status,COUNT(*) FROM tickets GROUP BY status").fetchall())
            by_department = dict(db.execute("SELECT department,COUNT(*) FROM tickets GROUP BY department").fetchall())
            critical = db.execute("SELECT COUNT(*) FROM tickets WHERE priority='Critical' AND status!='Resolved'").fetchone()[0]
        return {"total": total, "by_status": by_status, "by_department": by_department, "critical_open": critical}
