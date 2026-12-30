from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from backend import acoustic_activity as activity, speech_process, tasks, transcript_audio_quality


class AcousticActivityTests(unittest.TestCase):
    def test_long_audio_gets_bounded_local_time_without_extra_cloud_budget(self):
        with patch.object(activity,"run_speech",return_value=[]) as run:
            for duration,timeout in [(16000,60),(60000,60),(120000,90),(298000,179),(360000,180)]:
                activity._probe("x",1,1,0,duration,())
                self.assertEqual(run.call_args.kwargs["timeout"],timeout)

    def tearDown(self):
        activity._probe.cache_clear()

    def test_meeting_wide_budget_charges_failures_and_stops_more_native_calls(self):
        budget = activity.AcousticBudget(remaining_seconds=10)
        token = activity.ACTIVE_ACOUSTIC_BUDGET.set(budget)
        try:
            with patch.object(activity.time,"monotonic",side_effect=[100,110]), \
                 patch.object(activity,"run_speech",side_effect=speech_process.SpeechWorkerTimeout("slow")) as run:
                with self.assertRaises(speech_process.SpeechWorkerTimeout):
                    activity._probe("x",1,1,0,16000,())
                self.assertEqual(run.call_args.kwargs["timeout"],10)
            self.assertTrue(budget.exhausted)
            with patch.object(activity,"run_speech") as run:
                with self.assertRaises(speech_process.SpeechWorkerError):
                    activity._probe("x",1,1,0,16000,())
                run.assert_not_called()
        finally:
            activity.ACTIVE_ACOUSTIC_BUDGET.reset(token)

    def test_failed_window_is_not_rechecked_in_same_meeting(self):
        budget = activity.AcousticBudget()
        token = activity.ACTIVE_ACOUSTIC_BUDGET.set(budget)
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/"x.wav"
                path.touch()
                with patch.object(activity,"capabilities",return_value={"diarization":True}), \
                     patch.object(activity,"model_paths",return_value={}), \
                     patch.object(activity,"run_speech",side_effect=speech_process.SpeechWorkerTimeout("slow")) as run:
                    self.assertIsNone(activity.speech_ranges(path,start_ms=0,duration_ms=16000))
                    self.assertIsNone(activity.speech_ranges(path,start_ms=0,duration_ms=16000))
                    self.assertEqual(run.call_count,1)
        finally:
            activity.ACTIVE_ACOUSTIC_BUDGET.reset(token)

    def test_window_offsets_union_cache_and_file_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"audio.wav"
            path.write_bytes(b"source")
            models={name:path for name in ["segmentation","embedding"]}
            segments=[{"start":1,"end":2,"speaker":0},{"start":1.5,"end":3,"speaker":1}]
            with patch.object(activity,"capabilities",return_value={"diarization":True}), \
                 patch.object(activity,"model_paths",return_value=models), \
                 patch.object(activity,"run_speech",return_value=segments) as run:
                self.assertEqual(activity.speech_ranges(path,start_ms=98000,duration_ms=16000),((900,3100),))
                self.assertEqual(activity.speech_ranges(path,start_ms=98000,duration_ms=16000),((900,3100),))
                self.assertEqual(run.call_count,1)
                self.assertEqual(run.call_args.kwargs["audio_start_seconds"],98)
                self.assertEqual(run.call_args.kwargs["audio_duration_seconds"],16)
                self.assertEqual(run.call_args.kwargs["timeout"],60)
                path.write_bytes(b"changed source")
                activity.speech_ranges(path,start_ms=98000,duration_ms=16000)
                self.assertEqual(run.call_count,2)

    def test_no_model_or_failed_native_check_retains_energy_gate(self):
        with patch.object(activity,"speech_ranges",return_value=None), \
             patch("pydub.silence.detect_nonsilent",return_value=[(0,30000)]) as energy:
            self.assertEqual(activity.detect_speech_activity([0]*30000,audio_path=Path("x"),offset_ms=0,
                             min_silence_len=500,silence_thresh=-50,seek_step=100),[(0,30000)])
            energy.assert_called_once()
        with patch.object(activity,"speech_ranges",return_value=()), \
             patch("pydub.silence.detect_nonsilent") as energy:
            self.assertEqual(activity.detect_speech_activity([0]*30000,audio_path=Path("x"),offset_ms=0),())
            energy.assert_not_called()

    def test_out_of_bounds_and_errors_are_not_silence(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"x.wav"
            path.touch()
            with patch.object(activity,"capabilities",return_value={"diarization":True}), \
                 patch.object(activity,"model_paths",return_value={}), \
                 patch.object(activity,"run_speech",return_value=[{"start":0,"end":100,"speaker":0}]):
                self.assertIsNone(activity.speech_ranges(path,start_ms=0,duration_ms=16000))
            for error in [speech_process.SpeechWorkerTimeout("timeout"),OSError("missing")]:
                with patch.object(activity,"capabilities",return_value={"diarization":True}), \
                     patch.object(activity,"model_paths",return_value={}), \
                     patch.object(activity,"run_speech",side_effect=error):
                    self.assertIsNone(activity.speech_ranges(path,start_ms=0,duration_ms=16000))
            with patch.object(activity,"capabilities",return_value={"diarization":True}), \
                 patch.object(activity,"model_paths",return_value={}), \
                 patch.object(activity,"run_speech",side_effect=RuntimeError("cancelled")):
                with self.assertRaisesRegex(RuntimeError,"cancelled"):
                    activity.speech_ranges(path,start_ms=0,duration_ms=16000)

    def test_crop_validation_prevents_invalid_subprocess_calls(self):
        for options in [{"audio_start_seconds":-1},{"audio_start_seconds":float("nan")},
                        {"audio_duration_seconds":0},{"audio_duration_seconds":float("inf")}]:
            with patch.object(speech_process,"_run") as run,self.assertRaises(ValueError):
                speech_process.run_speech("diarize","x.wav",models={},**options)
            run.assert_not_called()

    def test_acoustic_activity_corrects_sparse_text_but_still_flags_real_omission_and_excess(self):
        class Audio:
            dBFS=-25
            def __len__(self): return 40000
            def __getitem__(self,_): return self
        text="[00:00] **[發言者 A]**：我們確認這個風險分析的運輸項目。"
        params=dict(expected_start_seconds=0,expected_end_seconds=40)
        with patch("pydub.AudioSegment.from_file",return_value=Audio()):
            for ranges,low,excess in [([(1000,4000)],False,False), ([(0,40000)],True,False),
                                       ([],False,True), ([(0,500)],False,True)]:
                with patch.object(tasks,"_detect_speech_activity",return_value=ranges), \
                     patch.object(transcript_audio_quality,"detect_speech_activity",return_value=ranges):
                    self.assertEqual(bool(tasks._speech_backed_transcript_density_quality_issues(Path("x"),text,**params)),low)
                    self.assertEqual(bool(transcript_audio_quality.speech_backed_transcript_excess_density_quality_issues(Path("x"),text,**params)),excess)
