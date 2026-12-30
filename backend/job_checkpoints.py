"""Job-local checkpoints for validated stages and forced-rerun quota resume."""
from __future__ import annotations

import hashlib
import inspect
import json
from contextvars import ContextVar
from functools import wraps
from pathlib import Path

from backend.model_availability import is_quota_error, quota_wait_until
from backend.training_context import ACTIVE_TRAINING
from backend.training_draft_sources import record_verified_slice
from backend.partial_delivery import segment_confirmed

ACTIVE_CHECKPOINTS = ContextVar("meeting_job_checkpoints", default=None)


def _read_checkpoint(path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    serialized = json.dumps(payload["value"], sort_keys=True, ensure_ascii=False).encode()
    if payload.get("sha256") != hashlib.sha256(serialized).hexdigest():
        raise ValueError("Checkpoint checksum mismatch")
    return tuple(payload["value"]) if payload.get("tuple") else payload["value"]


def _write_checkpoint(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    checksum = hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    temporary.write_text(json.dumps({"tuple": isinstance(value, tuple), "value": value, "sha256": checksum},
                                    ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


class JobCheckpoints:
    def __init__(self, output_dir, job_id, source_sha256, error_detail="", forced=False, resume_verified=False):
        self.root = Path(output_dir) / "job_checkpoints" / hashlib.sha256(job_id.encode()).hexdigest()
        self.job_id = job_id
        self.source_sha256, self.forced = source_sha256, forced
        self.quota_resume = is_quota_error(error_detail) or quota_wait_until(error_detail) is not None
        self.resume_verified = resume_verified and not forced

    @classmethod
    def for_job(cls, output_dir, job_id, source_sha256, job, forced=False):
        return cls(output_dir, job_id, source_sha256, job.get("error_detail") or "", forced,
                   resume_verified=int(job.get("attempts") or 0) > 1)

    def path(self, stage, arguments):
        from backend.company_vocabulary import ACTIVE_VOCABULARY
        from backend.local_speech import processing_profile
        # Preserve verified ASR journals from previous releases. Speaker
        # clustering happens after ASR; changing it must not spend ASR quota again.
        if stage == "verified_segment" and not arguments.get("context", {}).get("dictionary_sha256"):
            arguments = dict(arguments, context={k: v for k, v in arguments.get("context", {}).items()
                                                if k != "dictionary_sha256"})
        identity = {"version": 1, "source": self.source_sha256, "stage": stage, "arguments": arguments}
        if stage == "_generate_meeting_content_from_transcript":
            identity.update(vocabulary=(ACTIVE_VOCABULARY.get() or {}).get("sha256"), speech=processing_profile())
        digest = hashlib.sha256(json.dumps(identity, sort_keys=True, default=str,
                                          ensure_ascii=False).encode()).hexdigest()
        return self.root / f"{digest}.json"


def checkpointed(function):
    """Save only a stage's successful validated return, never a raw model draft."""
    signature = inspect.signature(function)
    @wraps(function)
    def call(*args, **kwargs):
        scope = ACTIVE_CHECKPOINTS.get()
        if scope is None:
            return function(*args, **kwargs)
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        arguments = {k: v for k, v in bound.arguments.items() if k != "client" and not callable(v)}
        path = scope.path(function.__name__, arguments)
        try:
            return _read_checkpoint(path)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        value = function(*args, **kwargs)
        _write_checkpoint(path, value)
        return value
    return call


def quota_resume():
    scope = ACTIVE_CHECKPOINTS.get()
    return bool(scope and scope.quota_resume)


def shared_cache_allowed():
    scope = ACTIVE_CHECKPOINTS.get()
    return not (scope and scope.quota_resume and scope.forced)


def load_verified_segment(index, context):
    scope = ACTIVE_CHECKPOINTS.get()
    if not scope or not (scope.quota_resume or scope.resume_verified):
        return None
    try:
        value = _read_checkpoint(scope.path("verified_segment", {"index": index, "context": context}))
        text = value["transcript"]
        return text if isinstance(text, str) and text.strip() and segment_confirmed(index, text) else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


def save_verified_segment(index, context, transcript, responding_models):
    if not segment_confirmed(index, transcript):
        return
    scope = ACTIVE_CHECKPOINTS.get()
    if scope:
        path = scope.path("verified_segment", {"index": index, "context": context})
        _write_checkpoint(path,
                          {"transcript": transcript, "responding_models": responding_models})
        part_id = ACTIVE_TRAINING.get()
        if isinstance(part_id, str):
            record_verified_slice(scope.root, scope.job_id, part_id, scope.source_sha256, index, context, path)
