"""Unlinked originals must survive restore without becoming meeting records."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from backend import database, maintenance
from backend.retained_media_backup import validate_retained
from scripts.export_record_snapshot import export_snapshot


class RetainedMediaBackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.audio = self.root / "source_audio"
        self.audio.mkdir()
        self.dest = self.root / "backups"
        self.dest.mkdir()
        self.db = self.root / "meetings.db"
        doc = self.root / "doc.md"
        doc.write_text("minutes", encoding="utf-8")
        (self.audio / "linked.mp3").write_bytes(b"linked")
        with patch.object(database, "DB_PATH", self.db):
            database.init_db()
            database.save_meeting("title", "2026/12/30", "linked.mp3", str(doc))
        self.db_copy = maintenance.backup_database(self.db, self.dest)

    def snapshot(self, **kwargs):
        return maintenance.create_record_snapshot(
            self.db_copy, self.dest, source_media_dir=self.audio, **kwargs
        )

    def test_recover_unlinked_originals_without_new_records(self):
        for name in ("_seg_1.mp3", "_sub__test.wav", "_gap_001.flac", ".upload_abc.webm",
                     "_recovery_0123456789abcdefabcd_5s_001.mp3", "desktop.ini"):
            (self.audio / name).write_bytes(b"excluded")
        originals = {"保留.webm": b"unlinked", "_recovery_real.mp4": b"unlinked",
                     "another.mp3": b"linked"}
        for name, data in originals.items():
            (self.audio / name).write_bytes(data)
        snapshot = self.snapshot()
        result = maintenance.verify_record_snapshot(snapshot)
        self.assertTrue(result["recoverability_complete"])
        self.assertEqual((result["source_media"], result["retained_sources"]), (2, 3))
        replica = maintenance.replicate_record_snapshot(snapshot, self.root / "remote")
        portable = export_snapshot(snapshot, self.root / "portable.zip")
        for i, backup in enumerate([snapshot, replica, portable]):
            report = maintenance.restore_record_snapshot(backup, self.root / str(i))
            restored = Path(report["runtime"]["runtime_output"]) / "source_audio"
            self.assertEqual({p.name for p in restored.iterdir() if p.name in originals}, set(originals))
            self.assertEqual(len(list(restored.iterdir())), 4)
            for name, data in originals.items():
                self.assertEqual((restored / name).read_bytes(), data)
            self.assertEqual(report["verification"]["meetings"], 1)
            self.assertEqual(report["verification"]["jobs"], 0)

    def test_reject_malformed_or_redirected_mapping(self):
        (self.audio / "other.webm").write_bytes(b"an original")
        with zipfile.ZipFile(self.snapshot()) as archive:
            manifest = json.loads(archive.read("manifest.json"))
        item = manifest["retained_sources"][0]
        for invalid in ({"name": "../outside.webm"}, {"name": "x:evil.mp3"},
                        {"name": "_seg_1.wav"}, {"archive_path": "database/meetings.db"},
                        {"sha256": "0" * 64}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_retained(dict(manifest, retained_sources=[{**item, **invalid}]))

    def test_media_change_does_not_publish_or_prune(self):
        previous = self.snapshot()
        (self.audio / ("1" * 64 + ".webm")).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.snapshot(keep=1)
        self.assertEqual(list(self.dest.glob("*.zip")), [previous])

    def test_inventory_tracks_only_complete_files_and_detects_an_arrival(self):
        def inventory():
            return maintenance.current_backup_state(self.db, self.audio)["source_media_inventory_sha256"]

        original = inventory()
        (self.audio / ".upload_123.wav").write_bytes(b"partial")
        (self.audio / "_gap_x.wav").write_bytes(b"temporary")
        self.assertEqual(original, inventory())
        snapshot = maintenance.snapshot_retained

        def upload(*args):
            result = snapshot(*args)
            (self.audio / "late.wav").write_bytes(b"complete")
            return result

        with patch.object(maintenance, "snapshot_retained", upload), self.assertRaises(ValueError):
            self.snapshot()
        self.assertNotEqual(original, inventory())
        self.assertFalse(list(self.dest.glob("*.zip")))
