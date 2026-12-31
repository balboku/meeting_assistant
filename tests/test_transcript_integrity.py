"""Synthetic regression cases for evidence-preserving meeting delivery."""
import tempfile
from datetime import date
from pathlib import Path
from unittest import TestCase, mock

from backend import tasks
from backend import exporter
from backend.recovery_overlap import merge_recovery_windows
from backend.transcript_integrity import coverage_warnings, mark_transcript


def turn(t, words, speaker="發言者不明"):
    return f"[{t}] **[{speaker}]**：{words}"


def merge(a, b, start=836, end=844):
    return merge_recovery_windows(a, b, start, end, tasks._timestamped_transcript_blocks_in_order)


class RecoveryTests(TestCase):
    def test_gap_repair_keeps_both_speakers_and_rejects_out_of_range(self):
        first = turn("00:03", "原文。")
        a, b = turn("00:20", "請稍等。", "發言者 A"), turn("00:20", "好。", "發言者 B")
        repair = dict(start_seconds=10, end_seconds=30, transcript="\n".join([turn("00:03", "錯段"), a, b]))
        self.assertEqual(tasks._merge_transcript_gap_repairs(first, [repair, repair]), "\n\n".join([first, a, b]))

    def test_terms_need_context_and_names_require_listening(self):
        normalize = tasks._normalize_domain_terms
        self.assertEqual(normalize("同環跟同棒熔接出現裂痕"), "銅環跟銅棒熔接出現裂痕")
        self.assertEqual(normalize("不同環境的零件，王小明考過了"), "不同環境的零件，王小明考過了")

    def test_partial_and_fuzzy(self):
        short = turn("12:57", "那下次有沒有新的方式可以")
        long = turn("12:53", "那下次有沒有新的方式可以安排下午的活動？")
        left, right, notes = merge(short, long, 773, 781)
        self.assertEqual((left, right), ("", long))
        self.assertTrue(notes)
        first = turn("13:56", "今天中午先去圖書館借參考書對不對，因為大家可能本來想去，但是之前都閉館嘛。", "發言者 A（片段 5-aaaaaaaa）")
        second = turn("13:56", "提早去圖書館借參考書對對對，因為大家可能原本想去，但是之前都閉管嘛。", "發言者 A")
        next_line = turn("14:04", "對，我們等著做。", "發言者 B")
        a, b, notes = merge(first, second + "\n" + next_line)
        self.assertEqual(a, first)
        self.assertEqual(b, next_line)
        self.assertIn("核對", notes[0])

    def test_distinct_numbers_polarity_speakers_and_windows_survive(self):
        words = "確認這次試驗的放量範圍為正負20%，下週提供文件。"
        a = turn("13:56", words, "發言者 A")
        for b in [turn("13:56", words.replace("20", "25"), "發言者 A"),
                  turn("13:56", words.replace("確認", "不確認"), "發言者 A"),
                  turn("13:56", words, "發言者 B"), turn("14:25", words, "發言者 A")]:
            self.assertEqual(merge(a, b)[:2], (a, b))
        self.assertEqual(merge(a, a, 836, 836)[:2], (a, a))

    def test_overlapping_recovery_trims_only_repeated_prefix(self):
        a = turn("13:13", "我記得，我們並不是拿上週烤過的餅乾送給老師。")
        b = turn("13:25", "我們並不是拿上週考過的餅乾送給老師，我們準備了水果。")
        first, second, notes = merge(a, b, 805, 813)
        self.assertEqual(first, a)
        self.assertEqual(second, turn("13:25", "我們準備了水果。"))
        self.assertTrue(notes)

    def test_reversed_boundary_keeps_the_untruncated_conclusion(self):
        fragment = turn("14:26", "會後續在準備...上週的，有上週的，有上週的在正負20%在...")
        complete = turn("14:25", "會，後面再準備，上週的，有上週的，有上週的正負20%，再請大家看看本週數據。")
        before, after, notes = merge(fragment, complete, 865, 873)
        self.assertEqual((before, after), ("", complete))
        self.assertIn("核對", notes[0])

    def test_incomplete_sentence_is_advisory_not_a_retry(self):
        transcript = turn("01:51", "在操場旁邊的公園有") + "\n" + turn("02:26", "幾棵樹。")
        report = tasks._build_quality_report({}, [], transcript)
        self.assertEqual(report["blocking_segment_indices"], [])
        self.assertLess(report["score"], 100)
        self.assertEqual(report["suspected_gaps"][0]["start_seconds"], 111)
        marked = mark_transcript("## 四、完整逐字稿 (Verbatim Transcript)\n" + transcript, report)
        self.assertIn("01:51–02:26", marked)
        self.assertNotIn("完整逐字稿", marked)
        self.assertEqual(tasks._extract_transcript_section_body(marked).strip(), transcript)
        self.assertFalse(coverage_warnings(transcript.replace("有", "有。")))

    def test_job_cache_and_audio_identity(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(tasks, "shared_cache_allowed", return_value=False):
            out = Path(temp)
            source = out / "sample.wav"
            source.write_bytes(b"one")
            ctx = tasks._segment_cache_context(source, "mock", 1, 5)
            with mock.patch.object(tasks, "_segment_cache_quality_issues", return_value=[]):
                path = tasks._save_segment_transcript_cache(out, "a", 0, ctx, "first")
                self.assertEqual(tasks._load_segment_transcript_cache(out, "a", 0, ctx), "first")
                other = tasks._segment_cache_file(out, "b", 0)
                other.parent.mkdir()
                other.write_bytes(path.read_bytes())
                self.assertIsNone(tasks._load_segment_transcript_cache(out, "b", 0, ctx))
                self.assertIsNone(tasks._load_segment_transcript_cache(out, "a", 0, {**ctx, "source_audio_sha256": "bad"}))
                self.assertNotEqual(tasks._segment_cache_dir(out, "a/b"), tasks._segment_cache_dir(out, "a_b"))


class GroundingTests(TestCase):
    def test_both_word_layouts_do_not_imply_manual_signoff(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as root:
            template = Path(root) / "base.docx"
            doc = Document()
            body = doc.add_table(rows=6, cols=4)
            body.cell(0, 2).text = "地點\nPlace"
            body.cell(1, 0).text = "出席者\nAttendee"
            header = doc.sections[0].header.add_table(1, 1, width=body.cell(0, 1).width)
            header.cell(0, 0).text = "MM"
            doc.save(template)
            record = dict(full_content="| R1 | D1 | 實施 | 有紀錄 | confirmed |", review_status="generated")
            with mock.patch.object(exporter, "_template_path", return_value=template):
                for layout in ("topics", "original"):
                    target = Path(root) / f"{layout}.docx"
                    self.assertTrue(exporter.export_meeting_to_docx(record, str(target), layout=layout))
                    legacy = Document(target)
                    self.assertEqual(legacy.tables[0].cell(0, 3).text, "")
                    self.assertEqual(legacy.tables[0].cell(1, 1).text, "")
                    self.assertEqual(legacy.sections[0].header.tables[0].cell(0, 0).text, "MM")
                    self.assertIn("confirmed", legacy.tables[0].cell(5, 0)._tc.xml)
                    guarded = {**record, "quality_report": {"minutes_guard_version": 1}}
                    self.assertTrue(exporter.export_meeting_to_docx(guarded, str(target), layout=layout))
                    result = Document(target)
                    self.assertEqual(result.tables[0].cell(0, 3).text, "待提供")
                    self.assertEqual(result.tables[0].cell(1, 1).text, "待提供")
                    self.assertIn("待提供", result.sections[0].header.tables[0].cell(0, 0).text)
                    self.assertIn("待人工審閱", result.tables[0].cell(5, 0)._tc.xml)
            self.assertIn("confirmed", record["full_content"])

    def normalize(self, transcript, decisions=None, actions=None):
        return tasks._normalize_summary_payload(dict(final_decisions=decisions or [], action_items=actions or []),
                                                transcript, date(2026, 12, 31))

    def test_conditional_decision(self):
        transcript = turn("12:53", "現行方法暫時維持。") + "\n" + turn("14:53", "方案仍需透過下次的 trial。")
        item = dict(decision="將該特性納入未來檢驗標準", status="confirmed", basis="已通過", evidence_timecodes=["12:53", "14:53"])
        result = self.normalize(transcript, [item])["final_decisions"][0]
        self.assertEqual(result["status"], "pending")
        self.assertIn("待驗證", result["decision"])
        self.assertIn("trial", result["basis"])
        definite = self.normalize(turn("12:53", "trial 已通過，正式採用。"), [item])["final_decisions"][0]
        self.assertEqual(definite["status"], "confirmed")

    def test_condition_can_start_in_next_turn_but_not_in_unrelated_discussion(self):
        proposal = dict(decision="列入標準", status="confirmed", evidence_timecodes=["01:00"])
        for code, expected in (("01:04", "pending"), ("03:40", "confirmed")):
            transcript = turn("01:00", "會。") + "\n" + turn(code, "但要等 trial 結果才能確認。")
            result = self.normalize(transcript, [proposal])["final_decisions"][0]
            self.assertEqual(result["status"], expected)

    def test_deadlines_and_explicit_outputs(self):
        transcript = "\n".join([
            turn("08:57", "我會在 1 月 4 號準備資料。"),
            turn("09:31", "1/4 下班前提供 brief summary。"),
            turn("13:25", "未烘烤樣品 ±20% 放量。"),
            turn("14:25", "烘烤後樣品另行提供試驗。"),
        ])
        action = dict(task="準備討論資料", owner="張先生", due_source="1月4號", source_timecodes=["08:57"])
        items = self.normalize(transcript, actions=[action])["action_items"]
        self.assertEqual(len(items), 4)
        self.assertEqual(items[0]["owner"], "未提及")
        self.assertEqual(items[0]["due"], "2027/01/04")
        self.assertEqual(items[1]["due"], "2027/01/04下班前")
        self.assertIn("±20%", items[2]["task"])
        self.assertEqual(items[3]["due"], "未提及")
        self.assertEqual(tasks._resolve_spoken_due("2026年1月4日", date(2026, 12, 31)), "2026/01/04")
        self.assertEqual(self.normalize(turn("00:00", "沒有其他議題。"))["action_items"], [])
