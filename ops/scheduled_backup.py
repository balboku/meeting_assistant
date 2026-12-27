"""Windows task entry point. Check the weekly policy without starting the API."""
from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Load the same .env and paths as the manual CLI, but never call its force mode.
from scripts.run_backup import _active_job_count, _env_path, _positive_int
from backend import database
from backend.maintenance import run_startup_maintenance
from backend.startup_maintenance import StartupMaintenance

log = logging.getLogger("MeetingAssistant.ScheduledBackup")


def _latest(directory, pattern):
    return max(directory.glob(pattern), key=lambda p: p.stat().st_mtime, default=None)


def _within_interval(local, offsite, hours):
    """A cheap scheduling gate, not a health check. Never cache a verification here."""
    newest = _latest(local, "meeting_records_*.zip")
    db = _latest(local, "meetings_*.db")
    cutoff = time.time() - hours * 3600
    if not all(p and p.stat().st_size and cutoff < p.stat().st_mtime <= time.time()
               for p in (newest, db)):
        return False
    if offsite is None:
        return True
    mirror = offsite / newest.name
    marker = mirror.with_suffix(".zip.sha256")
    if not mirror.is_file() or mirror.stat().st_size != newest.stat().st_size or not marker.is_file():
        return False
    with newest.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    return marker.read_bytes().strip() == f"{digest}  {newest.name}".encode("ascii")


def _check(check_lease, db, local, offsite, hours):
    if _active_job_count(db):
        log.warning("deferred: active jobs")
        return "busy"
    available = offsite is None or offsite.is_dir()
    if _within_interval(local, offsite if available else None, hours):
        if not available:
            raise OSError("Offsite backup directory is unavailable")
        return "not_due"

    def guard():
        check_lease()
        if _active_job_count(db):
            raise RuntimeError("New jobs arrived; defer backup until the next check")

    guard()
    result = run_startup_maintenance(
        db, local,
        source_media_dir=_env_path("MEETING_SOURCE_AUDIO_DIR", "output/source_audio"),
        previous_minutes_dir=_env_path("MEETING_PREVIOUS_MINUTES_DIR", "output/previous_minutes"),
        markdown_dir=_env_path("MEETING_OUTPUT_DIR", "output"),
        offsite_backup_dir=offsite if available else None,
        backup_keep=_positive_int("DB_BACKUP_KEEP", 4),
        backup_min_interval_hours=hours,
        force_backup=False,
        check_active=guard,
    )
    if not result["snapshot_verification"].get("recoverability_complete"):
        raise RuntimeError("Incomplete local snapshot")
    if offsite is not None and not (result.get("offsite_snapshot_verification") or {}).get("recoverability_complete"):
        raise RuntimeError("Offsite backup unavailable or incomplete")
    return "created" if result["backup_created"] else "reused"


def main():
    db = _env_path("DB_PATH", "meetings.db")
    if not db.is_file() or database.DB_PATH.resolve() != db.resolve():
        log.error("Database missing or inconsistent")
        return 1
    local = _env_path("MEETING_BACKUP_DIR", "backups")
    offsite = (_env_path("MEETING_OFFSITE_BACKUP_DIR", "")
               if os.getenv("MEETING_OFFSITE_BACKUP_DIR", "").strip() else None)
    hours = _positive_int("BACKUP_MIN_INTERVAL_HOURS", _positive_int("FULL_SNAPSHOT_MIN_INTERVAL_HOURS", 168))
    # Use the same renewable single-writer lease as startup. Never run startup
    # cleanup, job recovery, or a queue worker from this task.
    lease = StartupMaintenance()
    results = []
    lease.start(lambda: None, lambda guard: results.append(_check(guard, db, local, offsite, hours)))
    while lease.status()["state"] == "running":
        time.sleep(1)
    state = lease.status()["state"]
    log.info("state=%s result=%s interval_hours=%s", state, results[0] if results else "-", hours)
    if state == "skipped" or results == ["busy"]:
        return 2
    return 0 if state == "succeeded" and results else 1


if __name__ == "__main__":
    os.chdir(ROOT)
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT / "logs" / "scheduled-backup.log", encoding="utf-8",
                        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", force=True)
    sys.exit(main())
