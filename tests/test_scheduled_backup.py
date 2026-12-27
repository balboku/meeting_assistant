"""The standalone backup task must never start the server or force a weekly copy."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from backend import database
from backend.startup_maintenance import LEASE_NAME
from ops import scheduled_backup as task


class ScheduledBackupTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.local = self.root / "backups"
        self.remote = self.root / "remote"
        self.remote.mkdir()
        self.db = self.root / "meetings.db"
        self.enterContext(patch.object(database, "DB_PATH", self.db))
        self.enterContext(patch.dict(os.environ, {
            "DB_PATH": str(self.db),
            "MEETING_OUTPUT_DIR": str(self.root / "output"),
            "MEETING_PREVIOUS_MINUTES_DIR": str(self.root / "previous"),
            "MEETING_SOURCE_AUDIO_DIR": str(self.root / "source"),
            "MEETING_BACKUP_DIR": str(self.local),
            "MEETING_OFFSITE_BACKUP_DIR": str(self.remote),
            "BACKUP_MIN_INTERVAL_HOURS": "168",
        }))
        database.init_db()

    def run_check(self):
        return task._check(Mock(), self.db, self.local, self.remote, 168)

    def test_due_change_and_replica_retry_without_forcing_or_restarting(self):
        self.assertEqual(self.run_check(), "created")
        self.assertEqual(self.run_check(), "not_due")
        first = next(self.local.glob("meeting_records_*.zip"))
        self.assertTrue((self.remote / first.name).exists())
        (self.remote / (first.name + ".sha256")).unlink()
        self.assertEqual(self.run_check(), "reused")
        self.assertEqual(self.run_check(), "not_due")
        self.assertEqual(len(list(self.local.glob("meetings_*.db"))), 1)
        for p in list(self.remote.glob("meeting_records_*")):
            p.rename(p.with_name("previous_" + p.name))
        old = time.time() - 169 * 3600
        for path in list(self.local.glob("meeting*")):
            prefix = "meetings" if path.suffix == ".db" else "meeting_records"
            path = path.rename(path.with_name(prefix + "_20000101_000000" + path.suffix))
            os.utime(path, (old, old))
        self.assertEqual(self.run_check(), "reused")
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("INSERT INTO app_meta (key,value) VALUES ('schedule_fixture','changed')")
        with patch.object(task, "run_startup_maintenance", wraps=task.run_startup_maintenance) as maintenance:
            self.assertEqual(self.run_check(), "created")
            self.assertFalse(maintenance.call_args.kwargs["force_backup"])
        self.assertEqual(len(list(self.local.glob("meeting_records_*.zip"))), 2)
        self.assertTrue(all((self.remote / p.name).is_file() for p in self.local.glob("meeting_records_*.zip")))

    def test_skips_active_queue_and_lost_lock(self):
        with patch.object(task, "run_startup_maintenance") as maintenance:
            with patch.object(task, "_active_job_count", return_value=1):
                self.assertEqual(self.run_check(), "busy")
            with self.assertRaisesRegex(RuntimeError, "lease"):
                task._check(Mock(side_effect=RuntimeError("lease")), self.db, self.local, self.remote, 168)
            maintenance.assert_not_called()

    def test_overlap_with_startup_is_deferred(self):
        generation = database.try_acquire_runtime_lease(LEASE_NAME, "test-startup")
        try:
            with patch.object(task, "_check") as check:
                self.assertEqual(task.main(), 2)
                check.assert_not_called()
        finally:
            database.release_runtime_lease(LEASE_NAME, "test-startup", generation)

    def test_unmounted_offsite_does_not_prevent_local_backup_or_report_success(self):
        self.remote = self.root / "not-mounted"
        with self.assertRaisesRegex(RuntimeError, "Offsite"):
            self.run_check()
        self.assertFalse(self.remote.exists())
        self.assertEqual(len(list(self.local.glob("meeting_records_*.zip"))), 1)
        with self.assertRaises(OSError):
            self.run_check()
