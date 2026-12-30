"""Legacy table retained for existing databases and backup compatibility only."""

from __future__ import annotations

import re
import sqlite3


def confirmation_tasks_sql(
    table: str = "meeting_confirmation_tasks",
    *,
    if_not_exists: bool = False,
) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table):
        raise ValueError(f"unsafe table name: {table}")
    guard = "IF NOT EXISTS " if if_not_exists else ""
    return f"""
        CREATE TABLE {guard}{table} (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            meeting_id        INTEGER NOT NULL,
            meeting_item_id   INTEGER NOT NULL,
            field_name        TEXT NOT NULL,
            source_value      TEXT,
            status            TEXT NOT NULL DEFAULT 'pending'
                              CHECK(status IN ('pending','resolved','waived')),
            resolution_value  TEXT,
            resolution_note   TEXT,
            resolved_by       TEXT,
            resolved_at       TEXT,
            created_at        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            UNIQUE(meeting_item_id, field_name),
            FOREIGN KEY(meeting_id) REFERENCES meetings(id) ON DELETE CASCADE,
            FOREIGN KEY(meeting_item_id) REFERENCES meeting_items(id) ON DELETE CASCADE
        )
    """


def ensure_confirmation_tasks_table(conn: sqlite3.Connection) -> None:
    conn.execute(confirmation_tasks_sql(if_not_exists=True))
    conn.execute(
        """CREATE INDEX IF NOT EXISTS idx_confirmation_tasks_status
             ON meeting_confirmation_tasks(status, meeting_id, id)"""
    )
