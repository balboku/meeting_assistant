"""Bounded acoustic evidence for quality checks; energy is only a fallback."""
from functools import lru_cache
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
import logging
import math
from pathlib import Path
import time

from backend.local_speech import ACTIVE_SPEECH, capabilities, model_paths
from backend.speech_process import SpeechWorkerError, run_speech

logger = logging.getLogger("MeetingAssistant.AcousticActivity")
ACTIVE_ACOUSTIC_BUDGET = ContextVar("meeting_acoustic_budget", default=None)


@dataclass
class AcousticBudget:
    remaining_seconds: float = 180
    failed_windows: set = field(default_factory=set)
    exhausted: bool = False


@contextmanager
def local_check_time(timeout):
    budget = ACTIVE_ACOUSTIC_BUDGET.get()
    if budget is not None and budget.remaining_seconds < 1:
        budget.exhausted = True
        raise SpeechWorkerError("本輪本機聲學輔助檢查已達時間上限")
    start = time.monotonic()
    try:
        yield min(timeout, budget.remaining_seconds) if budget is not None else timeout
    finally:
        if budget is not None:
            budget.remaining_seconds = max(0, budget.remaining_seconds - (time.monotonic() - start))
            budget.exhausted = budget.remaining_seconds < 1


@lru_cache(maxsize=128)
def _probe(path, size, modified_ns, start_ms, duration_ms, models):
    del size, modified_ns  # Part of the cache identity, not inference inputs.
    check = (ACTIVE_SPEECH.get() or {}).get("check_cancelled", lambda: None)
    with local_check_time(min(180, max(60, duration_ms / 2000 + 30))) as timeout:
        segments = run_speech(
            "diarize", Path(path), models={name: Path(value) for name, value, _, _ in models},
            check_cancelled=check, timeout=timeout,
            audio_start_seconds=start_ms / 1000, audio_duration_seconds=duration_ms / 1000,
            audio_filter="highpass=f=70,dynaudnorm=f=150:g=9:p=0.9:m=12",
        )
    intervals = []
    for segment in sorted(segments, key=lambda value: value["start"]):
        if segment["end"] * 1000 > duration_ms + 500:
            raise SpeechWorkerError("Acoustic bounds exceed requested audio window")
        start = max(0, int(segment["start"] * 1000) - 100)
        end = min(duration_ms, math.ceil(segment["end"] * 1000) + 100)
        if intervals and start <= intervals[-1][1]:
            intervals[-1] = (intervals[-1][0], max(intervals[-1][1], end))
        elif end > start:
            intervals.append((start, end))
    return tuple(intervals)


def speech_ranges(path: Path, *, start_ms: int, duration_ms: int):
    """Return window-relative milliseconds, or None if evidence is unavailable.

    No downloads/cloud calls. Both missing-text and excess-text guards use the
    same acoustic intervals. Failed checks retain the existing energy gates.
    Anonymous intervals are cached in memory only, bound to file/model identity.
    """
    if not 0 < duration_ms <= 360_000 or start_ms < 0 or not path.is_file():
        return None
    if not capabilities()["diarization"]:
        return None
    check = (ACTIVE_SPEECH.get() or {}).get("check_cancelled", lambda: None)
    check()
    budget = ACTIVE_ACOUSTIC_BUDGET.get()
    identity = None
    try:
        stat = path.stat()
        models = tuple((name, str(model.resolve()), model.stat().st_size, model.stat().st_mtime_ns)
                       for name, model in model_paths().items() if name in {"segmentation", "embedding"})
        identity = (str(path.resolve()), stat.st_size, stat.st_mtime_ns, start_ms, duration_ms, models)
        if budget is not None and identity in budget.failed_windows:
            return None
        return _probe(*identity)
    except (SpeechWorkerError, OSError, ValueError) as exc:
        if budget is not None and identity is not None:
            budget.failed_windows.add(identity)
        logger.debug("本機聲學活動核對不可用，沿用原能量檢核：%s", type(exc).__name__)
        return None


def detect_speech_activity(audio, *, audio_path: Path, offset_ms: int, **energy_options):
    ranges = speech_ranges(audio_path, start_ms=offset_ms, duration_ms=len(audio))
    if ranges is not None:
        return ranges
    from pydub import silence
    return silence.detect_nonsilent(audio, **energy_options)
