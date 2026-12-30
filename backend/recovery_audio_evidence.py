"""A bounded second opinion for uncertainty-only recovery, never an ASR bypass."""
import logging
from pathlib import Path

from backend.local_speech import ACTIVE_SPEECH, capabilities, model_paths
from backend.speech_process import SpeechWorkerError, run_speech
from backend.acoustic_activity import local_check_time

logger = logging.getLogger("MeetingAssistant.RecoveryAudioEvidence")


def no_speech_detected(path: Path, *, duration_seconds: int) -> bool:
    """Confirm short non-speech windows locally after ASR declined to guess.

    Energy detectors also fire on handling/keyboard noise. Do not count these
    as repeated ASR failures when the acoustic model finds no speech either.
    A negative result is not proof of silence: retain the uncertainty marker,
    never cache it as verified text. Missing models/errors fail conservatively.
    """
    if not 0 < duration_seconds <= 60 or not path.is_file() or not capabilities()["diarization"]:
        return False
    check = (ACTIVE_SPEECH.get() or {}).get("check_cancelled", lambda: None)
    try:
        with local_check_time(60) as timeout:
            segments = run_speech(
                "diarize", path, models=model_paths(), check_cancelled=check,
                timeout=timeout,
                # Lift quiet speech before checking, rather than treating a quiet
                # raw recording's negative result as evidence of no speech.
                audio_filter="highpass=f=70,dynaudnorm=f=150:g=9:p=0.9:m=12",
            )
        return not segments
    except (SpeechWorkerError, OSError, ValueError) as exc:
        logger.warning("本機人聲核對未完成，保留原補救防線：%s", type(exc).__name__)
        return False
