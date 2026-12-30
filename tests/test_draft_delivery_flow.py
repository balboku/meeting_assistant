"""Exercise delivery across the worker, checkpoint, Markdown and SQLite boundaries."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from backend import database, partial_delivery, tasks


class DraftDeliveryFlowTests(unittest.TestCase):
    JOB = "synthetic-draft"
    RAW = "UNVERIFIED_CANDIDATE"
    GOOD = ("已確認產品測試的範圍與時程。", "其他討論內容。", "下一次會議將檢視實際測試結果。")

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory()))
        self.source = root / "sample.wav"
        self.source.write_bytes(b"original")
        self.output = root / "out"
        stack.enter_context(patch.object(database, "DB_PATH", root / "test.sqlite"))
        stack.enter_context(patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}))
        database.init_db()
        database.create_job(self.JOB)
        slices = []
        for i in range(3):
            path = root / f"part-{i}.wav"
            path.write_bytes(f"part {i}".encode())
            slices.append(tasks.AudioSlice(path, 60 * i, 60 * (i + 1)))

        def stub(name, **options):
            return stack.enter_context(patch.object(tasks, name, **options))

        stack.enter_context(patch.object(tasks.genai, "Client"))
        stub("_prepare_audio_for_transcription", return_value=(self.source, {}))
        stub("_split_audio_to_segments", return_value=slices)
        stub("_audio_has_insufficient_transcription_evidence", return_value=False)
        stub("diarize_transcript", side_effect=lambda text: text)
        self.bad = {1}

        def transcribe(client, path, index, *args, **kwargs):
            content = self.RAW if index in self.bad else self.GOOD[index]
            return f"[00:00] **[發言者 A]**：{content}"

        self.transcribe = stub("_transcribe_segment", side_effect=transcribe)
        stub("_segment_transcript_current_quality_issues", side_effect=lambda transcript, *a, **kw:
             [partial_delivery.FRAGMENT_MARKER] if self.RAW in transcript else [])
        stub("_segment_cache_quality_issues", return_value=[])
        payload = {"discussion_summary": [{"topic": "產品測試", "summary": self.GOOD[0],
                                           "evidence_timecodes": ["00:00"]}],
                   "final_decisions": [], "action_items": []}
        self.generate = stub("_generate_text_with_fallback",
                             return_value=(SimpleNamespace(text=json.dumps(payload)), "fake-model"))
        self.repair = stub("_repair_meeting_content_if_needed", side_effect=lambda **kw: kw["meeting_content"])
        self.translate = stub("_append_transcript_chinese_translation", side_effect=lambda client, md, *args: (md, {}))
        self.save = stub("save_meeting", wraps=tasks.save_meeting)

    def process(self):
        return tasks.process_audio_task(self.JOB, self.source, self.output, cleanup_source_audio=True)

    def draft(self):
        result = self.process()
        job = database.get_job(self.JOB)
        self.assertEqual(job["status"], "done", job["message"])
        self.assertIn("草稿", job["message"])
        self.assertEqual(str(result), job["output_path"])
        self.assertEqual(self.source.read_bytes(), b"original")
        self.assertEqual([c.args[2] for c in self.transcribe.call_args_list], [0, 1, 2])
        self.save.assert_called_once()
        saved = self.save.call_args.kwargs
        report = saved["quality_report"]
        self.assertEqual(report["delivery_status"], "draft")
        self.assertEqual(report["unconfirmed_segment_indices"], sorted(self.bad))
        self.assertNotIn(self.RAW, str(saved))
        self.assertIsNone(partial_delivery.ACTIVE_DELIVERY.get())
        return result.read_text(encoding="utf-8"), saved["structured_summary"]

    def test_bad_middle_segment_only_in_appendix_not_summary_or_cache(self):
        md, _ = self.draft()
        body, appendix = md.split("## 待確認轉錄原文（不作決議依據）")
        self.assertNotIn(self.RAW, body)
        self.assertEqual(appendix.count(self.RAW), 1)
        self.assertIn("01:00", appendix)
        self.assertIn("02:00", appendix)
        self.generate.assert_called_once()
        prompt = str(self.generate.call_args.kwargs["contents"])
        for text in (self.GOOD[0], self.GOOD[2]):
            self.assertIn(text, prompt)
            self.assertIn(text, body)
        for stage in (self.generate, self.repair, self.translate):
            self.assertNotIn(self.RAW, str(stage.call_args_list))
        cached = [p.read_text(encoding="utf-8") for p in self.output.rglob("*.json")]
        self.assertTrue(cached)
        self.assertNotIn(self.RAW, "".join(cached))

    def test_all_unconfirmed_skips_summary_model_and_has_no_decisions(self):
        self.bad = {0, 1, 2}
        md, structured = self.draft()
        self.generate.assert_not_called()
        self.assertEqual(md.count(self.RAW), 3)
        self.assertEqual(structured["final_decisions"], [])
        self.assertEqual(structured["action_items"], [])

    def test_cancellation_after_summary_cannot_publish_a_draft(self):
        self.translate.side_effect = tasks.JobCancelled()
        self.assertIsNone(self.process())
        self.assertEqual(database.get_job(self.JOB)["status"], "cancelled")
        self.save.assert_not_called()
        self.assertFalse(list(self.output.rglob("*.md")))
        self.assertEqual(self.source.read_bytes(), b"original")
        self.assertIsNone(partial_delivery.ACTIVE_DELIVERY.get())
