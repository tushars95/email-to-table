"""Results in SQLite, so a run can stop half way and carry on later."""

import sqlite3
from pathlib import Path

from .mail import Email
from .models import Report

_TABLES = """
CREATE TABLE IF NOT EXISTS emails (
    message_id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    sent_on TEXT,
    status TEXT NOT NULL CHECK (status IN ('ok', 'review', 'failed')),
    reason TEXT NOT NULL,
    report TEXT
);
"""


class Store:
    def __init__(self, path: Path | str) -> None:
        self.db = sqlite3.connect(path)
        self.db.executescript(_TABLES)

    def done(self, message_id: str) -> bool:
        """Failed emails are not done, so the next run tries them again."""
        query = "SELECT 1 FROM emails WHERE message_id = ? AND status != 'failed'"
        return self.db.execute(query, (message_id,)).fetchone() is not None

    def save(self, email: Email, status: str, reason: str = "", report: Report | None = None):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO emails VALUES (?, ?, ?, ?, ?, ?)",
                (
                    email.message_id,
                    email.subject,
                    email.sent_on.isoformat() if email.sent_on else None,
                    status,
                    reason,
                    report.model_dump_json() if report else None,
                ),
            )

    def rows(self) -> list[tuple[str, str, str, Report | None]]:
        """Return (status, subject, reason, report) for every email."""
        query = "SELECT status, subject, reason, report FROM emails ORDER BY sent_on, message_id"
        return [
            (status, subject, reason, Report.model_validate_json(report) if report else None)
            for status, subject, reason, report in self.db.execute(query)
        ]

    def close(self) -> None:
        self.db.close()
