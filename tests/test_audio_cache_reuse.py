from pathlib import Path
import unittest
from unittest.mock import patch

from pydub import AudioSegment

from backend import tasks


class AudioCacheReuseTests(unittest.TestCase):
    def test_empty_caller_cache_reuses_decode_only_within_same_source_and_pass(self):
        clip = AudioSegment.silent(duration=5000)
        shared = {}

        def check(index, cache, path="fixture.wav"):
            return tasks._audio_backed_transcript_quality_issues(
                Path(path), f"[00:0{index}] **[發言者 A]**：測試。",
                audio_cache=cache, expected_start_seconds=index,
                expected_end_seconds=index + 1, audio_offset_seconds=0,
            )

        with patch.object(tasks, "TRANSCRIPT_SPEECH_DENSITY_VALIDATION_ENABLED", True), \
             patch.object(tasks, "_configure_ffmpeg_tools"), \
             patch.object(AudioSegment, "from_file", return_value=clip) as decode:
            results = [check(i, shared) for i in range(3)]
            self.assertIs(shared["fixture.wav"], clip)
            decode.assert_called_once_with("fixture.wav")
            check(0, shared, "other.wav")
            self.assertEqual(decode.call_count, 2)
            self.assertEqual(results, [check(i, None) for i in range(3)])
            self.assertEqual(decode.call_count, 5)
            check(0, {})
            self.assertEqual(decode.call_count, 6)
