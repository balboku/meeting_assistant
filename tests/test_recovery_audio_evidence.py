import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import recovery_audio_evidence as evidence, recovery_progress, speech_process


class RecoveryAudioEvidenceTests(unittest.TestCase):
    def test_empty_recovery_plan_has_no_transcript_to_patch(self):
        from backend import tasks
        with patch.object(tasks, "_export_audio_gap_segment") as export, \
             patch.object(tasks, "_transcribe_segment_with_recovery") as transcribe, \
             patch.object(tasks, "update_job_status") as status:
            for transcript in (None, "", "   "):
                result = tasks._repair_existing_segment_timestamp_gaps(
                    object(), Path("source.flac"), transcript,
                    gap_ranges=[{"start_seconds": 0, "end_seconds": 30}],
                    segment_index=0, total_segments=5, job_id="job", model="model",
                    segment_start_seconds=0, segment_end_seconds=298, is_last_segment=False,
                    speaker_context="", temp_segment_paths=[], quality_events=[],
                )
                self.assertEqual(result, (None, []))
        export.assert_not_called()
        transcribe.assert_not_called()
        status.assert_not_called()

    def test_recovery_keeps_unknown_markers_and_continues_non_speech_windows(self):
        from backend import tasks
        progress = recovery_progress.RecoveryProgress()
        with patch.object(tasks, "_audio_has_insufficient_transcription_evidence", return_value=False), \
             patch.object(tasks, "_transcribe_segment", return_value="[00:00] **[發言者不明]**：[聽不清]"), \
             patch.object(tasks, "_raise_if_segment_transcript_incomplete"), \
             patch.object(recovery_progress, "no_speech_detected", return_value=True) as acoustic:
            for start in (98, 114, 130):
                result = tasks._transcribe_segment_with_recovery(
                    object(), Path("window.flac"), 0, 5, "job", "model",
                    offset_seconds=start, duration_seconds=16, is_last_segment=False,
                    recovery_depth=1, recovery_progress=progress,
                )
                self.assertIn("[聽不清]", result)
        self.assertEqual(acoustic.call_count, 3)
        self.assertEqual(progress.consecutive_unresolved, 0)

    def test_no_speech_is_not_counted_but_does_not_reset_real_failures(self):
        progress = recovery_progress.RecoveryProgress(consecutive_unresolved=2)
        with patch.object(recovery_progress, "no_speech_detected", return_value=True) as check:
            progress.unresolved(segment_index=0, start_seconds=98, end_seconds=114,
                                audio_path=Path("window.flac"))
        self.assertEqual(progress.consecutive_unresolved, 2)
        check.assert_called_once_with(Path("window.flac"), duration_seconds=16)
        with patch.object(recovery_progress, "no_speech_detected", return_value=False):
            with self.assertRaises(recovery_progress.RecoveryNoProgressError):
                progress.unresolved(segment_index=0, start_seconds=114, end_seconds=130,
                                    audio_path=Path("speech.flac"))

    def test_absent_audio_keeps_original_stop_rule(self):
        progress = recovery_progress.RecoveryProgress()
        with patch.object(recovery_progress, "no_speech_detected") as check:
            for index in range(2):
                progress.unresolved(segment_index=0, start_seconds=index*10, end_seconds=index*10+10)
            with self.assertRaises(recovery_progress.RecoveryNoProgressError):
                progress.unresolved(segment_index=0, start_seconds=20, end_seconds=30)
        check.assert_not_called()

    def probe(self, value=None, error=None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"original.wav"
            path.write_bytes(b"original")
            with patch.object(evidence, "capabilities", return_value={"diarization": True}), \
                 patch.object(evidence, "run_speech", return_value=value, side_effect=error) as run:
                result = evidence.no_speech_detected(path, duration_seconds=16)
            self.assertEqual(path.read_bytes(), b"original")
            self.assertEqual(run.call_args.kwargs["timeout"], 60)
            self.assertIn("dynaudnorm", run.call_args.kwargs["audio_filter"])
            return result

    def test_no_speech_only_when_acoustic_check_succeeds(self):
        self.assertTrue(self.probe([]))
        self.assertFalse(self.probe([{"start": 0.3, "end": 0.6, "speaker": 0}]))
        for error in [speech_process.SpeechWorkerTimeout("timeout"),
                      speech_process.SpeechWorkerError("invalid"), OSError("missing")]:
            self.assertFalse(self.probe(error=error))

    def test_cancel_is_not_swallowed(self):
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            self.probe(error=RuntimeError("cancelled"))

    def test_long_missing_or_unavailable_windows_never_bypass_stop(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"audio.wav"
            path.touch()
            with patch.object(evidence, "capabilities", return_value={"diarization": False}), \
                 patch.object(evidence, "run_speech") as run:
                for duration in [0, 16, 61, 300]:
                    self.assertFalse(evidence.no_speech_detected(path, duration_seconds=duration))
                self.assertFalse(evidence.no_speech_detected(path.with_name("missing.wav"), duration_seconds=16))
            run.assert_not_called()


class ShortSpeechRunnerTests(unittest.TestCase):
    def test_per_call_timeout_is_stricter_and_filter_only_affects_copy(self):
        import json
        import time
        commands, deadlines, folders = [], [], []
        def run(command, **kwargs):
            commands.append(command)
            deadlines.append(kwargs["deadline"])
            if command[0] == speech_process.sys.executable:
                result = Path(command[6])
                folders.append(result.parent)
                result.write_text(json.dumps([]), encoding="utf-8")
        before = time.monotonic()
        with patch.object(speech_process, "_run", side_effect=run), \
             patch.object(speech_process, "timeout_seconds", return_value=300):
            self.assertEqual(speech_process.run_speech("diarize", "original.wav", models={},
                             timeout=60, audio_filter="highpass=f=70"), [])
        self.assertLessEqual(deadlines[0]-before, 61)
        self.assertEqual(deadlines[0], deadlines[1])
        self.assertIn("highpass=f=70", commands[0])
        self.assertNotEqual(commands[0][-1], "original.wav")
        self.assertFalse(folders[0].exists())

    def test_invalid_timeout_is_rejected_without_process(self):
        for timeout in [float("nan"), -1, 0]:
            with patch.object(speech_process, "_run") as run, self.assertRaises(ValueError):
                speech_process.run_speech("diarize", "a.wav", models={}, timeout=timeout)
            run.assert_not_called()
