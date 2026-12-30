from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from backend import partial_delivery as delivery, tasks
from backend.job_checkpoints import ACTIVE_CHECKPOINTS, JobCheckpoints, save_verified_segment
from backend.recovery_progress import RecoveryNoProgressError
from backend.training_context import ACTIVE_TRAINING
from backend.transcription_budget import ACTIVE_TRANSCRIPTION_BUDGET, TranscriptionRequestBudget


class PartialDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.state = delivery.Delivery()
        self.token = delivery.ACTIVE_DELIVERY.set(self.state)

    def tearDown(self):
        delivery.ACTIVE_DELIVERY.reset(self.token)

    def call(self, function, *, index=2, depth=0):
        return function(object(), Path("source.flac"), index, 5, "job", "model",
                        offset_seconds=598, duration_seconds=303, recovery_depth=depth,
                        quality_events=[])

    def fail(self, raw="[09:58] **[發言者 A]**：UNCONFIRMED_PRIVATE_CANDIDATE"):
        def run(*args, **kwargs):
            raise delivery.quality_error(raw, [delivery.FRAGMENT_MARKER], 2, 5)
        return delivery.reviewable_segment(run)

    def test_fragmentation_delivers_placeholder_preserves_raw_and_never_retries_same_segment(self):
        function=self.fail()
        text=self.call(function)
        self.assertEqual(text,"[09:58] **[發言者不明]**：[聽不清]")
        self.assertNotIn("PRIVATE",text)
        self.assertIn("PRIVATE",self.state.failures[2]["raw"])
        with patch.object(delivery,"quality_error",side_effect=AssertionError("no more calls")):
            self.assertEqual(self.call(function),text)

    def test_real_fault_still_gets_one_recovery_but_child_fault_is_reviewable(self):
        first=delivery.quality_error("source",["音訊含持續語音但缺漏"],2,5)
        self.assertIsInstance(first,delivery.TranscriptQualityError)
        token=delivery.RECOVERY_DEPTH.set(1)
        try:
            second=delivery.quality_error("source",["音訊含持續語音但缺漏"],2,5)
        finally:
            delivery.RECOVERY_DEPTH.reset(token)
        self.assertIsInstance(second,delivery.ReviewOnlyTranscript)
        self.assertNotIsInstance(second,RuntimeError)

    def test_no_progress_and_request_budget_produce_review_not_fake_certification(self):
        def no_progress(*args,**kwargs):
            raise RecoveryNoProgressError("no usable speech")
        self.assertIn("聽不清",self.call(delivery.reviewable_segment(no_progress)))
        self.assertFalse(delivery.segment_confirmed(2))
        self.state.failures.clear()
        budget=TranscriptionRequestBudget("job",segment_limit=0)
        token=ACTIVE_TRANSCRIPTION_BUDGET.set(budget)
        try:
            with patch.object(delivery,"quality_error",side_effect=AssertionError("no cloud")):
                text=self.call(delivery.reviewable_segment(lambda *a,**k:self.fail()))
            self.assertIn("聽不清",text)
            self.assertEqual(budget.total_requests,0)
        finally:
            ACTIVE_TRANSCRIPTION_BUDGET.reset(token)

    def test_cancellation_lease_loss_and_program_bugs_are_not_hidden(self):
        for error in [LookupError("cancelled"),RuntimeError("lease lost"),ValueError("bug")]:
            def fail(*args,**kwargs): raise error
            with self.assertRaises(type(error)):
                self.call(delivery.reviewable_segment(fail))
        self.assertFalse(self.state.failures)

    def test_outer_partial_cache_repair_is_reviewable_and_keeps_source(self):
        @delivery.reviewable_repair
        def repair(*args, **kwargs):
            raise delivery.ReviewOnlyTranscript("仍有缺漏", "candidate child")
        result, notes = repair(None, Path("source"), "original candidate", segment_index=2,
            segment_start_seconds=598, segment_end_seconds=901, quality_events=[])
        self.assertIn("聽不清", result)
        self.assertIn("待確認", notes[0])
        self.assertIn("original candidate", self.state.failures[2]["raw"])
        self.assertIn("candidate child", self.state.failures[2]["raw"])
        self.assertFalse(delivery.source_cleanup_allowed())
        self.state.failures.clear()
        self.assertTrue(delivery.source_cleanup_allowed())

    def test_local_check_budget_is_fresh_and_reset_per_meeting(self):
        @delivery.reviewable_meeting
        def job(job_id):
            budget = delivery.ACTIVE_ACOUSTIC_BUDGET.get()
            self.assertEqual(budget.remaining_seconds, 180)
            budget.remaining_seconds = 0
        self.assertIsNone(delivery.ACTIVE_ACOUSTIC_BUDGET.get())
        job("one")
        job("two")
        self.assertIsNone(delivery.ACTIVE_ACOUSTIC_BUDGET.get())

    def test_nested_error_bubbles_to_parent_without_more_recursive_calls(self):
        with self.assertRaises(delivery.ReviewOnlyTranscript):
            self.call(self.fail(),depth=1)
        self.assertFalse(self.state.failures)

    def test_appendix_is_local_only_and_does_not_enter_generation_or_repair_inputs(self):
        text=self.call(self.fail())
        full="[00:00] **[發言者 A]**：已確認討論產品設計文件，後續尚未作出其他決議。\n"+text
        with patch.object(tasks,"diarize_transcript",side_effect=lambda text:text), \
             patch.object(tasks,"update_job_status"), \
             patch.object(tasks,"_generate_text_with_fallback",return_value=(SimpleNamespace(text="{}"),"model")) as generate, \
             patch.object(tasks,"_summary_response_to_payload_and_markdown",return_value=("## 討論摘要\n僅已確認內容",{})):
            result=tasks._generate_meeting_content_from_transcript(object(),full_transcript=full,job_id="job",
                     summary_primary_model="model",summary_secondary_model="fallback",return_structured=True)
        self.assertNotIn("PRIVATE",str(generate.call_args.kwargs["contents"]))
        content,_,_=tasks._meeting_generation_values(result)
        self.assertNotIn("PRIVATE",content)  # Later repair/translation only see this.
        final=delivery.attach_unconfirmed_appendix(content)  # Persistence boundary only.
        self.assertIn("UNCONFIRMED_PRIVATE_CANDIDATE",final)
        self.assertIn("不作決議",final)
        self.assertEqual(delivery.attach_unconfirmed_appendix(final),final)

    def test_uncertain_cache_and_checkpoint_are_never_saved_as_verified(self):
        text=self.call(self.fail())
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            self.assertIsNone(tasks._save_segment_transcript_cache(root,"job",2,{},text))
            token=ACTIVE_CHECKPOINTS.set(JobCheckpoints(folder,"job","sha"))
            try:
                save_verified_segment(2,{},text,["model"])
            finally:
                ACTIVE_CHECKPOINTS.reset(token)
            self.assertFalse(any(p.is_file() for p in root.rglob("*")))

    def test_existing_fragment_cache_is_reviewed_without_another_model_call(self):
        @delivery.reviewable_cache_validation
        def validate(*args,**kwargs): return [delivery.FRAGMENT_MARKER]
        validate("raw cached candidate",segment_index=2,context={})
        called=[]
        @delivery.reviewable_segment
        def transcribe(*args,**kwargs):
            called.append(1)
            return "must not be called"
        self.assertIn("聽不清",self.call(transcribe))
        self.assertFalse(called)
        self.assertIn("raw cached candidate",self.state.failures[2]["raw"])

    def test_valid_fallback_cache_wins_over_bad_candidate(self):
        self.state.pending_cache[2]=("bad",delivery.FRAGMENT_MARKER)
        @delivery.reviewed_cache_load
        def load(*args,**kwargs): return "[09:58] **[A]**：已驗證內容。"
        self.assertIn("已驗證",load(None,"job",2,{}))
        self.assertNotIn(2,self.state.pending_cache)
        self.assertFalse(self.state.failures)

    def test_report_marks_draft_and_review_times_without_exposing_candidate_as_evidence(self):
        self.call(self.fail())
        @delivery.enrich_review_report
        def report(): return {"score":100,"label":"良好","warnings":[],"segments":[],"review_segments":[]}
        value=report()
        self.assertEqual(value["delivery_status"],"draft")
        self.assertEqual(value["label"],"需人工確認")
        self.assertEqual(value["unconfirmed_segment_indices"],[2])
        self.assertEqual(value["review_segments"][0]["start_seconds"],598)
        self.assertNotIn("PRIVATE",str(value))

    def test_five_unknown_segments_get_safe_local_summary_without_invented_decisions(self):
        text="\n".join(f"[{i*5:02d}:00] **[發言者不明]**：[聽不清]" for i in range(5))
        with patch.object(tasks,"diarize_transcript",side_effect=lambda text:text), \
             patch.object(tasks,"_generate_text_with_fallback") as generate:
            _,model,payload=tasks._generate_meeting_content_from_transcript(object(),full_transcript=text,job_id="job",
                  summary_primary_model="model",summary_secondary_model="fallback",return_structured=True)
        generate.assert_not_called()
        self.assertEqual(model,"local-insufficient-audio")
        self.assertEqual(payload["final_decisions"],[])
        self.assertEqual(payload["action_items"],[])

    def test_policy_is_job_scoped_and_training_keeps_its_existing_contract(self):
        @delivery.reviewable_meeting
        def job(job_id):
            self.assertIsNot(delivery.ACTIVE_DELIVERY.get(),self.state)
            self.call(self.fail())
            return "output"
        with patch.object(delivery.database,"get_job",return_value={"status":"done","output_path":"out.md"}), \
             patch.object(delivery.database,"update_job_status") as update:
            self.assertEqual(job("only-job"),"output")
            self.assertEqual(update.call_args.args[0],"only-job")
        self.assertIs(delivery.ACTIVE_DELIVERY.get(),self.state)
        self.assertFalse(self.state.failures)
        token=ACTIVE_TRAINING.set("part-id")
        try:
            @delivery.reviewable_meeting
            def training(job_id): return delivery.ACTIVE_DELIVERY.get()
            self.assertIsNone(training("course"))
        finally:
            ACTIVE_TRAINING.reset(token)
