from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import database
from backend.structured_backfill import apply_structured_minutes_backfill
from backend.structured_minutes import parse_standardized_minutes


MINUTES = """# 測試

## 一、討論摘要 (Discussion Summary)

### D1. 驗證主題
- 摘要：討論一項可驗證內容
- 背景：既有問題
- 重點：需要測試
- 影響/風險：延誤風險
- 待釐清：未提及
- 佐證時間：00:10

## 二、最終決議 (Final Decisions)

| ID | 關聯討論 | 決議 | 依據 | 狀態 |
| --- | --- | --- | --- | --- |
| R1 | D1 | 採用方案 | 會議明確同意<br>佐證：00:20 | confirmed |

## 三、待辦事項 (Action Items)

| ID | 關聯討論 | 關聯決議 | 任務 | 負責人 | 期限 | 優先級 |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | D1 | R1 | 完成測試<br>佐證：00:30 | 未提及 | 未提及 | 高 |

## 📝 四、完整逐字稿 (Verbatim Transcript)
"""


class StructuredBackfillTests(unittest.TestCase):
    def test_parser_preserves_ids_relations_evidence_and_missing_fields(self) -> None:
        parsed = parse_standardized_minutes(MINUTES)

        self.assertEqual(parsed["parse_errors"], [])
        self.assertEqual(parsed["discussion_summary"][0]["id"], "D1")
        self.assertEqual(
            parsed["final_decisions"][0]["evidence_timecodes"],
            ["00:20"],
        )
        action = parsed["action_items"][0]
        self.assertEqual(action["related_decisions"], ["R1"])
        self.assertEqual(action["source_timecodes"], ["00:30"])
        self.assertEqual((action["owner"], action["due"]), ("未提及", "未提及"))
        for key in ("discussion_summary", "final_decisions", "action_items"):
            self.assertNotIn("confirmation_required", parsed[key][0])

    def test_backfill_retains_minutes_without_starting_review(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            output = root / "meeting.md"
            output.write_text(MINUTES, encoding="utf-8")
            with mock.patch.object(database, "DB_PATH", root / "meetings.db"):
                database.init_db()
                database.upsert_app_user(
                    email="admin@example.com",
                    display_name="Admin",
                    role="admin",
                    is_active=True,
                )
                meeting_id = database.save_meeting(
                    title="backfill",
                    date="2026/07/30",
                    source_audio="source.webm",
                    output_path=str(output),
                )
                result = apply_structured_minutes_backfill(
                    [(meeting_id, parse_standardized_minutes(MINUTES))],
                    actor_email="admin@example.com",
                )
                self.assertEqual(result["applied_meetings"], 1)
                self.assertEqual(result["items_created"], 3)
                detail = database.get_meeting(meeting_id)
                self.assertEqual(detail["review_status"], "generated")
                self.assertTrue(all(i["review_status"] == "generated" for i in detail["structured_items"]))
                self.assertEqual(detail["structured_summary"]["action_items"][0]["owner"], "未提及")
                with database.get_db() as conn:
                    self.assertEqual(conn.execute("SELECT * FROM meeting_confirmation_tasks").fetchall(), [])
            self.assertEqual(output.read_text(encoding="utf-8"), MINUTES)

    def test_new_minutes_neither_enqueue_nor_modify_historical_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            with mock.patch.object(database, "DB_PATH", root / "meetings.db"):
                database.init_db()
                old_id = database.save_meeting(
                    title="legacy", date="2026/07/30", source_audio="old.webm",
                    output_path=str(root / "old.md"), structured_summary=parse_standardized_minutes(MINUTES),
                )
                with database.get_db() as conn:
                    conn.execute("""INSERT INTO meeting_confirmation_tasks
                                    (meeting_id, meeting_item_id, field_name)
                                    SELECT meeting_id, id, 'owner' FROM meeting_items
                                    WHERE meeting_id=? AND item_key='A1'""", (old_id,))
                    history = conn.execute("SELECT * FROM meeting_confirmation_tasks").fetchall()
                    self.assertEqual(len(history), 1)
                database.init_db()
                structured = parse_standardized_minutes(MINUTES)
                structured["action_items"][0].update(source_timecodes=[], confirmation_required=["owner"])
                new_id = database.save_meeting(
                    title="new", date="2026/07/31", source_audio="new.webm",
                    output_path=str(root / "new.md"), structured_summary=structured,
                )
                detail = database.get_meeting(new_id)
                self.assertEqual(detail["structured_summary"]["final_decisions"][0]["decision"], "採用方案")
                action = next(i["payload"] for i in detail["structured_items"] if i["item_key"] == "A1")
                self.assertEqual(action["task"], "完成測試")
                self.assertNotIn("confirmation_required", action)
                with database.get_db() as conn:
                    self.assertEqual(conn.execute("SELECT * FROM meeting_confirmation_tasks").fetchall(), history)


if __name__ == "__main__":
    unittest.main()
