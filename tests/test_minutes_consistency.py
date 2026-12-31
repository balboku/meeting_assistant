"""Offline synthetic evidence tests. No user recordings or database required."""
from copy import deepcopy
from datetime import date
from unittest import TestCase
from unittest.mock import patch

from backend import tasks
from backend.minutes_view import build_minutes_view, topic_minutes_markdown
from backend.company_vocabulary import vocabulary_context


def speech(*lines):
    return "\n".join(f"[{clock}] **[發言者不明]**：{words}" for clock, words in lines)


def ground(transcript, topics=(), decisions=(), actions=()):
    return tasks._normalize_summary_payload(
        dict(discussion_summary=list(topics), final_decisions=list(decisions), action_items=list(actions)),
        transcript, date(2026, 12, 30))


class ConsistencyTests(TestCase):
    def test_bulk_recheck_does_not_apply_new_generation_rules(self):
        transcript = speech(("00:01", "銅環跟銅棒部品測試。"), ("00:15", "同伴同環的料不足。"))
        record = dict(id=1, output_path=__file__, full_content=transcript, summary="備料含同環、同棒。")
        with patch.object(tasks, "update_meeting_content_with_revision") as write:
            self.assertEqual(tasks._normalize_saved_meeting_content(record), (record, False))
            write.assert_not_called()
        generated = tasks._normalize_domain_terms(transcript)
        self.assertIn("同伴銅環", generated)
        self.assertIn("銅環、銅棒", tasks._normalize_domain_terms(record["summary"]))
        old = tasks._build_quality_report({}, [], generated)
        new = tasks._build_quality_report({}, [], generated, new_task=True)
        self.assertNotIn("名詞或人名", str(old["warnings"]))
        self.assertIn("名詞或人名", str(new["warnings"]))

    def test_protect_facts_and_other_decisions_in_same_topic(self):
        transcript = speech(
            ("01:05", "目前防呆是自動停機。"),
            ("01:14", "能不能取代自動停機，需依 trial 結果再確認。"),
            ("01:30", "包裝已通過。"))
        first = dict(topic="產品測試", summary="確認產品測試有異常，未來將設定自動停機作為防呆。"
                     "並確認未來將其列入檢驗標準。包裝已通過。",
                     key_points=["確認納入檢驗標準。", "包裝已通過。"], evidence_timecodes=["01:14"])
        second = dict(topic="其他", summary="已確認列入檢驗標準。")
        decisions = [dict(decision="將自動停機設為防呆機制，並將該特性納入檢驗標準。",
                          related_discussions=["D1"], status="confirmed", evidence_timecodes=["01:14"]),
                     dict(decision="包裝已通過。", related_discussions=["D1"], status="confirmed",
                          evidence_timecodes=["01:30"])]
        payload = ground(transcript, [first, second], decisions)
        d, other = payload["discussion_summary"]
        r, confirmed = payload["final_decisions"]
        self.assertIn("現行防呆措施為自動停機", d["summary"])
        self.assertIn("確認產品測試有異常", d["summary"])
        self.assertIn("包裝已通過", d["summary"])
        self.assertIn("須待 trial", d["key_points"][0])
        self.assertNotIn("並確認未來", d["summary"])
        self.assertEqual(other["summary"], second["summary"])
        self.assertEqual(confirmed["status"], "confirmed")
        self.assertEqual(r["status"], "pending")
        self.assertIn("待驗證：是否", r["decision"])
        self.assertEqual(r["evidence_timecodes"], ["01:05", "01:14"])
        self.assertIn("並確認未來", first["summary"])

    def test_normalize_lists_once_in_both_formats_without_touching_metadata(self):
        topic = dict(topic="準備", summary="零件：同環與同棒。", key_points=["備料含同環、同棒。"],
                     impact="零件同環", open_questions=["同棒壓接？"], evidence_timecodes=["00:01"])
        before = deepcopy(topic)
        transcript = speech(("00:01", "同環跟同棒部品測試。"), ("00:15", "同伴同環的料不足。"))
        payload = ground(transcript, [topic])
        self.assertEqual(topic, before)
        normalized = tasks._normalize_domain_terms(transcript)
        self.assertIn("同伴銅環", normalized)
        self.assertNotIn("銅棒銅環", normalized)
        md = tasks._summary_json_to_markdown(payload) + "\n\n## 完整逐字稿\n" + normalized
        record = dict(structured_summary=payload, full_content=md)
        self.assertTrue(build_minutes_view(record)["available"])
        for body in (topic_minutes_markdown(record), md):
            self.assertNotIn("同環", body)
            self.assertNotIn("同棒", body)
            self.assertIn("備料含銅環、銅棒", body)
        self.assertEqual(payload["discussion_summary"][0]["evidence_timecodes"], ["00:01"])

    def test_unrelated_homophones_and_explicit_dictionary_win(self):
        isolated = speech(("02:00", "同伴同環的料不足。"), ("02:15", "同伴在不同環境練棒球。"))
        self.assertEqual(tasks._normalize_domain_terms(isolated), isolated)
        with vocabulary_context({"terms": [{"canonical": "同環", "aliases": []}]}):
            topic = dict(topic="詞庫", key_points=["零件同環"])
            self.assertEqual(ground("", [topic])["discussion_summary"][0]["key_points"], ["零件同環"])


class ActionJoinTests(TestCase):
    def test_adjacent_question_and_answer_without_batch_assumption(self):
        transcript = speech(("00:40", "正 12% 跟負 12% 測得如何？"),
                            ("00:52", "測完仍需再放量。"),
                            ("01:16", "我們沒有考過的 EVT 樣品是正負12%。"))
        topic = dict(topic="樣品", evidence_timecodes=["00:52", "01:16"])
        payload = ground(transcript, [topic])
        action, = payload["action_items"]
        self.assertIn("±12%", action["task"])
        self.assertIn("待確認", action["task"])
        self.assertEqual(action["source_timecodes"], ["00:40", "00:52", "01:16"])
        self.assertEqual(action["related_discussions"], ["D1"])
        self.assertEqual(action["due"], "未提及")
        self.assertEqual(action["owner"], "未提及")
        self.assertEqual(len(ground(transcript, [topic], actions=[action])["action_items"]), 1)

    def test_delivery_wish_is_not_a_deadline(self):
        transcript = speech(("05:30", "希望是 1 月 8 號嗎？1 月 8 號可以寄出一個脈絡。"))
        a, = ground(transcript)["action_items"]
        self.assertIn("2027/01/08", a["task"])
        self.assertIn("待確認", a["task"])
        self.assertEqual(a["due"], "未提及")
        self.assertNotIn("下班前", str(a))
        self.assertNotIn("brief", str(a))
        invented = dict(task="提供 brief summary", due_source="1/8 下班前", source_timecodes=["05:30"])
        self.assertEqual(ground(transcript, actions=[invented])["action_items"], [a])

    def test_sample_hearing_note_is_limited_to_cited_topic(self):
        transcript = speech(("00:15", "沒有考過的 DVT 樣品。"), ("00:30", "未烘烤的樣品。"))
        topic = dict(topic="試驗", summary="將使用未經高溫烤測的 DVT 樣品。",
                     key_points=["使用未烤過樣品。"], evidence_timecodes=["00:15"])
        d, other = ground(transcript, [topic, dict(topic, evidence_timecodes=["00:30"])])["discussion_summary"]
        self.assertIn(" DVT 樣品（烘烤狀態待核聽）", d["summary"])
        self.assertIn("待核聽", d["key_points"][0])
        self.assertEqual(other["summary"], topic["summary"])
        self.assertEqual(other["key_points"], topic["key_points"])

    def test_negative_conflicting_or_distant_context(self):
        for question, response in [
            ("正10%跟負15%測了嗎？", "仍需再放量。"),
            ("±15% 測了嗎？", "不用再放量。"),
            ("±15% 測了嗎？", "不要再放量。"),
            ("±15% 測了嗎？", "不會再放量。"),
            ("±15% 測了嗎？", "還需評估要再放量。"),
            ("±15% 測了嗎？", "另一批仍需再放量。"),
            ("±15% 測了嗎？", "改成 22% 仍需放量。"),
        ]:
            with self.subTest(response=response):
                self.assertFalse(ground(speech(("00:00", question), ("00:08", response)))["action_items"])
        for end in ["取消", "不用了", "先不用"]:
            transcript = speech(("00:01", "1/8 下班前提供 brief summary。"), ("00:10", end))
            self.assertFalse(ground(transcript)["action_items"])
        distant = speech(("00:01", "±15% 測了嗎？"), ("02:39", "仍需再放量。"))
        self.assertFalse(ground(distant)["action_items"])

    def test_two_turn_deadline_and_duplicate_control(self):
        transcript = speech(("04:00", "請在 1/8 下班前，"), ("04:05", "提供簡要摘要。"))
        a, = ground(transcript)["action_items"]
        self.assertEqual(a["source_timecodes"], ["04:00", "04:05"])
        self.assertEqual(a["due"], "2027/01/08下班前")
        self.assertEqual(len(ground(transcript, actions=[a])["action_items"]), 1)

    def test_raw_sample_claim_does_not_become_verified(self):
        transcript = speech(("00:30", "有提到熱處理。"), ("00:45", "再準備考過的樣品看切割面。"))
        action = dict(task="提供經熱處理考過的樣品檢查切割面", source_timecodes=["00:45"])
        revised, = ground(transcript, actions=[action])["action_items"]
        self.assertIn("待核聽", revised["task"])
        self.assertNotIn("烤過", revised["task"])
        self.assertEqual(revised["source_timecodes"], ["00:30", "00:45"])
