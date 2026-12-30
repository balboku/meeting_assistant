"""Explicit legacy import of parsed minutes. Never runs during startup."""

from __future__ import annotations

import json
from typing import Any, Iterable

from backend import database


def apply_structured_minutes_backfill(
    entries: Iterable[tuple[int, dict[str, Any]]],
    *,
    actor_email: str,
) -> dict[str, int]:
    """Apply already-validated parser results in one database transaction."""
    applied = 0
    items_created = 0
    skipped = 0
    with database.get_db() as conn:
        for meeting_id, structured_summary in entries:
            row = conn.execute(
                """SELECT structured_summary_json, approved_content_sha256
                     FROM meetings WHERE id=?""",
                (int(meeting_id),),
            ).fetchone()
            if row is None:
                raise KeyError(f"找不到會議：{meeting_id}")
            if row["structured_summary_json"] or row["approved_content_sha256"]:
                skipped += 1
                continue

            conn.execute(
                """UPDATE meetings
                      SET structured_summary_json=?
                    WHERE id=?""",
                (
                    json.dumps(structured_summary, ensure_ascii=False),
                    int(meeting_id),
                ),
            )
            database._replace_meeting_items(  # noqa: SLF001
                conn,
                int(meeting_id),
                structured_summary,
            )
            created = int(
                conn.execute(
                    "SELECT COUNT(*) FROM meeting_items WHERE meeting_id=?",
                    (int(meeting_id),),
                ).fetchone()[0]
            )
            items_created += created
            applied += 1

        actor = conn.execute(
            "SELECT id FROM app_users WHERE email=?",
            (str(actor_email or "").strip().lower(),),
        ).fetchone()
        conn.execute(
            """INSERT INTO audit_logs (
                   actor_user_id, actor_email, action, resource_type,
                   resource_id, detail_json, created_at
               ) VALUES (?, ?, 'meeting.structured_backfill',
                         'meeting_collection', 'all', ?, ?)""",
            (
                int(actor["id"]) if actor else None,
                str(actor_email or "").strip().lower() or None,
                json.dumps(
                    {
                        "applied_meetings": applied,
                        "items_created": items_created,
                        "skipped": skipped,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                ),
                database._now(),  # noqa: SLF001
            ),
        )
    return {
        "applied_meetings": applied,
        "items_created": items_created,
        "skipped": skipped,
    }
