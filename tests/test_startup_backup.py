"""Exercise the real app lifecycle while a synthetic backup is blocked or fails."""
import asyncio
from contextlib import ExitStack
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import httpx

from backend import database
from backend.startup_maintenance import LEASE_NAME, StartupMaintenance


class StartupBackupTests(unittest.TestCase):
    def setUp(self):
        from backend import main

        self.main = main
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        temp = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.enter_context(patch.object(database, "DB_PATH", Path(temp) / "meetings.db"))
        database.init_db()
        self.controller = StartupMaintenance()
        self.stack.enter_context(patch.object(main, "startup_maintenance", self.controller))
        self.stack.enter_context(patch.object(main, "init_db"))
        self.stack.enter_context(patch.object(main, "get_schema_version", return_value=main.SCHEMA_VERSION))
        self.stack.enter_context(patch.object(main, "_worker_readiness_snapshot", return_value={"ready": True}))
        self.stack.enter_context(patch.object(main, "run_startup_health_checks", return_value=[]))
        self.stack.enter_context(patch.object(main, "capacity_health_checks", return_value=[]))
        self.stack.enter_context(patch.object(main, "queue_operational_metrics", return_value={}))
        monitor = Mock()
        monitor.snapshot.return_value = ({"ok": True}, {"configured": True, "ok": True})
        self.stack.enter_context(patch.object(main, "backup_health_monitor", monitor))
        self.calls = []
        self.worker = self.stack.enter_context(patch.object(main, "job_worker"))
        self.worker.start.side_effect = lambda: self.calls.append("worker")
        for name, tag in (("cleanup_stale_temp_files_for_jobs", "temp"),
                          ("cleanup_stale_source_audio_temp_segments", "segments"),
                          ("cleanup_source_media_archives", "archives"),
                          ("cleanup_terminal_jobs", "jobs")):
            self.stack.enter_context(patch.object(main, name, side_effect=lambda *a, t=tag, **k: self.calls.append(t)))

    async def wait_status(self, expected):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and self.controller.status()["state"] != expected:
            await asyncio.sleep(0.01)
        self.assertEqual(self.controller.status()["state"], expected)

    def exercise(self, *, fail):
        entered, finish = threading.Event(), threading.Event()

        def backup(*_args, **kwargs):
            kwargs["check_active"]()
            self.calls.append("backup-enter")
            entered.set()
            if not finish.wait(3):
                raise RuntimeError("lifespan blocked on backup")
            if fail:
                raise ValueError("replica checksum fixture; private path")
            self.calls.append("backup-done")

        async def scenario():
            async with self.main.lifespan(self.main.app):
                try:
                    self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                    self.assertEqual(self.controller.status()["state"], "running")
                    transport = httpx.ASGITransport(app=self.main.app)
                    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                        ready, history = await asyncio.gather(client.get("/readyz"), client.get("/history"))
                        self.assertEqual(ready.status_code, 200)
                        self.assertEqual(history.status_code, 307)
                        self.assertEqual(history.headers["Location"], "/static/index.html")
                        self.assertTrue(self.worker.start.called)
                        self.assertEqual(self.calls[:2], ["temp", "segments"])
                        self.assertNotIn("archives", self.calls)
                        finish.set()
                        await self.wait_status("failed" if fail else "succeeded")
                        self.assertIsNone(database.get_runtime_lease(LEASE_NAME))
                        self.assertEqual((await client.get("/readyz")).status_code, 200)
                        health = (await client.get("/health")).json()
                        checks = {check["name"]: check for check in health["checks"]}
                        if fail:
                            self.assertEqual(checks["startup_backup"]["status"], "warning")
                            self.assertEqual(health["status"], "degraded")
                            self.assertNotIn("private path", str(health))
                            self.assertNotIn("archives", self.calls)
                            self.assertNotIn("jobs", self.calls)
                        else:
                            self.assertNotIn("startup_backup", checks)
                            self.assertLess(self.calls.index("worker"), self.calls.index("backup-done"))
                            self.assertEqual(self.calls[-3:], ["backup-done", "archives", "jobs"])
                finally:
                    finish.set()

        with patch.object(self.main, "run_startup_maintenance", side_effect=backup):
            asyncio.run(scenario())
        self.worker.stop.assert_called_once()

    def test_slow_backup_does_not_block_startup_and_cleanup_waits_for_success(self):
        self.exercise(fail=False)

    def test_backup_exception_leaves_site_ready_and_visible_warning_even_with_cached_good_backup(self):
        self.exercise(fail=True)

    def test_existing_maintenance_lease_preserves_one_time_skip(self):
        database.try_acquire_runtime_lease(LEASE_NAME, "operator-fixture")
        with patch.object(self.main, "run_startup_maintenance") as backup:
            async def scenario():
                async with self.main.lifespan(self.main.app):
                    self.assertEqual(self.controller.status()["state"], "skipped")
                    self.assertEqual(self.calls, ["worker"])
            asyncio.run(scenario())
        backup.assert_not_called()
        self.assertEqual(database.get_runtime_lease(LEASE_NAME)["owner_id"], "operator-fixture")

    def test_pre_worker_housekeeping_passes_existing_audio_references_as_protected(self):
        with patch.object(self.main, "list_meeting_source_audio_refs",
                          return_value=[{"source_audio": "_seg_original.webm"}]), \
                patch.object(self.main.training_store, "source_references",
                             return_value={"_gap_course.webm": {}}):
            self.main._prepare_startup_maintenance()
        protected = self.main.cleanup_stale_source_audio_temp_segments.call_args.kwargs["active_paths"]
        self.assertEqual({p.name for p in protected}, {"_seg_original.webm", "_gap_course.webm"})
