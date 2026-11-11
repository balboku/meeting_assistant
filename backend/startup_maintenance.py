"""Non-blocking startup backup with the existing single-writer lease."""
import logging
import os
import threading
from datetime import datetime
from uuid import uuid4

from backend import database

logger = logging.getLogger("MeetingAssistant.StartupBackup")
LEASE_NAME = "meeting-assistant-startup-maintenance"
_LEASE_SECONDS = 15 * 60
_DETAILS = {
    "idle": "尚未執行啟動備份",
    "running": "背景備份驗證中；會議功能可繼續使用",
    "succeeded": "啟動備份與維護已完成",
    "skipped": "已有維護程序或本次已略過；請參閱備份健康狀態",
    "failed": "備份或啟動維護未完成；會議功能可繼續使用，請通知管理員",
}


class StartupMaintenance:
    def __init__(self):
        self._lock = threading.Lock()
        self._state = "idle"

    def _set(self, state):
        with self._lock:
            self._state = state

    def status(self):
        with self._lock:
            return {"state": self._state, "detail": _DETAILS[self._state]}

    def start(self, prepare, operation):
        with self._lock:
            if self._state == "running":
                return
            self._state = "running"
        owner = f"startup:{os.getpid()}:{uuid4().hex[:12]}"
        generation = None
        try:
            generation = database.try_acquire_runtime_lease(LEASE_NAME, owner, lease_seconds=_LEASE_SECONDS)
            if generation is None:
                self._set("skipped")
                logger.info("已有維護鎖，本行程略過重複維護")
                return
            # Old transcription temp files must be inspected before this
            # process's queue worker can start using or creating them.
            prepare()
            threading.Thread(target=self._run, args=(owner, generation, operation),
                             name="startup-backup", daemon=True).start()
        except Exception:
            logger.exception("啟動維護準備失敗；服務繼續啟動")
            if generation is not None:
                self._release(owner, generation)
            self._set("failed")

    @staticmethod
    def _release(owner, generation):
        try:
            return database.release_runtime_lease(LEASE_NAME, owner, generation)
        except Exception:
            logger.exception("無法釋放啟動維護鎖；會由到期時間解除")
            return False

    @staticmethod
    def _renew(owner, generation, finished, lost):
        while not finished.wait(60):
            try:
                if not database.renew_runtime_lease(LEASE_NAME, owner, generation, lease_seconds=_LEASE_SECONDS):
                    lost.set()
                    logger.error("啟動維護鎖已失效")
                    return
            except Exception:
                logger.exception("啟動維護鎖續期失敗")

    def _run(self, owner, generation, operation):
        finished, lost = threading.Event(), threading.Event()
        state = "failed"

        def check_lease():
            lease = database.get_runtime_lease(LEASE_NAME)
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if (lost.is_set() or not lease or lease["owner_id"] != owner
                    or lease["generation"] != generation or lease["expires_at"] <= now):
                raise RuntimeError("啟動維護鎖已失效")

        try:
            threading.Thread(target=self._renew, args=(owner, generation, finished, lost),
                             name="startup-backup-lease", daemon=True).start()
            operation(check_lease)
            check_lease()
            state = "succeeded"
        except Exception:
            logger.exception("背景備份或啟動維護失敗；會議服務繼續運作")
        finally:
            finished.set()
            if not self._release(owner, generation):
                state = "failed"
            self._set(state)
