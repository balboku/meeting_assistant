"""Regression checks for generated recovery audio, without using real recordings."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from backend import cleanup, tasks
from backend.recovery_policy import recovery_subsegment_path


class RecoveryCleanupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "original.webm"
        self.now = 1_750_000_000

    def make(self, path, age=90_000):
        path.write_bytes(b"fixture")
        os.utime(path, (self.now - age,) * 2)
        return path

    def child(self, index, fmt="mp3"):
        return recovery_subsegment_path(self.source, 30, index, index * 30000, (index + 1) * 30000, fmt)

    def test_only_expired_generated_segments_are_removed(self):
        expired = {self.make(self.child(1)), self.make(self.child(1001, "flac"), 86400)}
        protected = self.make(self.child(2))
        keep = {protected, self.make(self.source), self.make(self.child(3), 86399)}
        for name in ("_recovery_user.mp3", "_recovery_" + "a" * 20 + "_30s_000.webm",
                     "_recovery_" + "b" * 20 + "_30s_000.mp3.bak",
                     "_recovery_" + "a" * 20 + "_30s_00.mp3",
                     "_recovery_" + "1" * 20 + "_0s_000.mp3", "09-30-cancelled.webm"):
            keep.add(self.make(self.root / name))
        link = self.child(4)
        os.link(self.source, link)
        keep.add(link)
        deleted = cleanup.cleanup_stale_source_audio_temp_segments(self.root, [protected], now=self.now)
        self.assertEqual(set(deleted), expired)
        self.assertEqual(set(self.root.iterdir()), keep)
        self.assertEqual(cleanup.cleanup_stale_source_audio_temp_segments(self.root, [protected], now=self.now), [])

    def test_cancel_before_first_child_schedules_all_created_children_for_cleanup(self):
        children = [(self.child(i), i * 30, (i + 1) * 30) for i in range(3)]
        temporary = []
        with (
            patch.object(tasks, "_prepare_recovery_speech_focus_audio", return_value=(self.source, "original")),
            patch.object(tasks, "_split_audio_to_subsegments", return_value=children),
            patch.object(tasks, "_raise_if_cancelled", side_effect=RuntimeError("cancel fixture")),
            patch.object(tasks, "update_job_status"),
            patch.object(tasks, "_transcribe_segment") as transcribe,
        ):
            with self.assertRaisesRegex(RuntimeError, "cancel fixture"):
                tasks._transcribe_segment_with_recovery(
                    object(), self.source, 0, 1, "job", "model", offset_seconds=0,
                    duration_seconds=90, is_last_segment=True, direct_recovery=True,
                    temp_segment_paths=temporary,
                )
        transcribe.assert_not_called()
        self.assertEqual(temporary, [p for p, _, _ in children])

    def test_startup_protects_active_meeting_and_training_sources(self):
        from backend import main

        meeting, course, pending, expired = (self.make(self.child(i)) for i in range(4))
        with (
            patch.object(main, "SOURCE_AUDIO_DIR", self.root),
            patch.object(main, "cleanup_stale_temp_files_for_jobs"),
            patch.object(main, "list_meeting_source_audio_refs", return_value=[{"source_audio": meeting.name}]),
            patch.object(main.training_store, "source_references", return_value={course.name: {}}),
            patch.object(cleanup, "get_db") as get_db,
        ):
            import json
            get_db.return_value.__enter__.return_value.execute.return_value.fetchall.return_value = [
                {"payload_json": json.dumps({"audio_path": str(pending)})}
            ]
            main._prepare_startup_maintenance()
        self.assertEqual(set(self.root.iterdir()), {meeting, course, pending})
        self.assertFalse(expired.exists())

    def test_inventory_and_storage_use_the_same_filter_as_cleanup(self):
        from backend import main

        self.make(self.child(0))
        self.make(self.child(1, "flac"))
        original = self.make(self.root / "_recovery_family.mp3")
        with (
            patch.object(main, "SOURCE_AUDIO_DIR", self.root),
            patch.object(main, "_source_audio_refs_by_name", return_value={}),
            patch.object(main, "_active_source_audio_refs_by_name", return_value={}),
            patch.object(main.training_store, "source_references", return_value={}),
            patch.object(main, "_storage_source_media_type", return_value="audio"),
        ):
            stats = main._directory_file_stats(self.root, set(main.SUPPORTED_MEDIA_FORMATS), largest_limit=0)
            inventory = main._source_media_inventory()
        self.assertEqual(stats[0], 1)
        self.assertEqual(stats[1], original.stat().st_size)
        self.assertEqual([item.name for item in inventory.files], [original.name])
        self.assertEqual(inventory.unlinked_files, 1)
