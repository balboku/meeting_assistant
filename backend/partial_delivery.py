"""Deliver reviewable meeting drafts without treating uncertain speech as evidence."""
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
import logging
import sqlite3

from backend import database
from backend.acoustic_activity import ACTIVE_ACOUSTIC_BUDGET, AcousticBudget
from backend.model_availability import ModelsQuotaWaiting
from backend.recovery_progress import RecoveryNoProgressError
from backend.training_context import ACTIVE_TRAINING
from backend.transcription_budget import ACTIVE_TRANSCRIPTION_BUDGET, TranscriptionRequestBudgetExceeded
from backend.transcript_audio_quality import transcript_is_uncertainty_only

ACTIVE_DELIVERY = ContextVar("meeting_partial_delivery", default=None)
RECOVERY_DEPTH = ContextVar("meeting_partial_recovery_depth", default=0)
FRAGMENT_MARKER = "逐字稿疑似連續短片段"


class TranscriptQualityError(RuntimeError):
    def __init__(self, message, transcript):
        super().__init__(message)
        self.transcript = transcript


class ReviewOnlyTranscript(Exception):
    def __init__(self, message, transcript):
        super().__init__(message)
        self.transcript = transcript


@dataclass
class Delivery:
    failures: dict = field(default_factory=dict)
    fragments: dict = field(default_factory=dict)
    pending_cache: dict = field(default_factory=dict)
    candidates: dict = field(default_factory=dict)


def quality_error(transcript, issues, segment_index, total_segments):
    message = f"第 {segment_index + 1}/{total_segments} 段轉錄不完整：" + "；".join(issues)
    state = ACTIVE_DELIVERY.get()
    if state:
        state.candidates.setdefault(segment_index, []).append(transcript)
    kind = (ReviewOnlyTranscript if state is not None and (
        RECOVERY_DEPTH.get() > 0 or all(FRAGMENT_MARKER in str(issue) for issue in issues)) else TranscriptQualityError)
    return kind(message, transcript)


def reviewable_meeting(function):
    @wraps(function)
    def run(job_id, *args, **kwargs):
        if ACTIVE_TRAINING.get():
            token = ACTIVE_DELIVERY.set(None)
            try:
                return function(job_id, *args, **kwargs)
            finally:
                ACTIVE_DELIVERY.reset(token)
        state = Delivery()
        token = ACTIVE_DELIVERY.set(state)
        acoustic_token = ACTIVE_ACOUSTIC_BUDGET.set(AcousticBudget())
        try:
            result = function(job_id, *args, **kwargs)
            if state.failures:
                try:
                    job = database.get_job(job_id)
                    if job and job["status"] == "done":
                        database.update_job_status(job_id, "done", "⚠️ 會議紀錄草稿已產出，部分片段待確認；未將未確認內容列為決議或待辦。",
                                                   output_path=job.get("output_path"),
                                                   progress_current=job.get("progress_current"), progress_total=job.get("progress_total"))
                except sqlite3.Error:
                    logging.getLogger("MeetingAssistant.PartialDelivery").warning("草稿已存檔，完成狀態文字未更新；請查看品質警示")
            return result
        finally:
            ACTIVE_ACOUSTIC_BUDGET.reset(acoustic_token)
            ACTIVE_DELIVERY.reset(token)
    return run


def _time(seconds):
    return f"{int(seconds)//60:02d}:{int(seconds)%60:02d}"


def _unknown(start):
    # Keep explanation outside the spoken text: it is not something anyone said.
    return f"[{_time(start)}] **[發言者不明]**：[聽不清]"


def segment_confirmed(index, transcript=None):
    state = ACTIVE_DELIVERY.get()
    return (not state or index not in state.failures) and (
        transcript is None or not transcript_is_uncertainty_only(transcript))


def source_cleanup_allowed():
    state = ACTIVE_DELIVERY.get()
    return not state or not state.failures


def reviewed_cache_store(function):
    @wraps(function)
    def run(*args, **kwargs):
        index = kwargs.get("segment_index", args[2] if len(args)>2 else None)
        context = kwargs.get("context", args[3] if len(args)>3 else {})
        text = kwargs.get("transcript", args[4] if len(args)>4 else "")
        if not segment_confirmed(context.get("recovery_parent_segment_index", index), text):
            return None
        return function(*args, **kwargs)
    return run


def reviewed_cache_load(function):
    @wraps(function)
    def run(*args, **kwargs):
        text = function(*args, **kwargs)
        index = kwargs.get("segment_index", args[2] if len(args)>2 else None)
        context = kwargs.get("context", args[3] if len(args)>3 else {})
        parent = context.get("recovery_parent_segment_index", index)
        state = ACTIVE_DELIVERY.get()
        if text and state and segment_confirmed(parent, text):
            state.pending_cache.pop(parent, None)
        return text if segment_confirmed(parent, text) else None
    return run


def reviewable_cache_validation(function):
    @wraps(function)
    def run(*args, **kwargs):
        issues = function(*args, **kwargs)
        state = ACTIVE_DELIVERY.get()
        if state and issues and all(FRAGMENT_MARKER in str(issue) for issue in issues):
            index = kwargs.get("segment_index", args[1] if len(args)>1 else 0)
            context = kwargs.get("context", args[2] if len(args)>2 else {})
            raw = kwargs.get("transcript", args[0] if args else "")
            parent = context.get("recovery_parent_segment_index", index)
            state.pending_cache[parent] = (raw, "；".join(issues))
        return issues
    return run


def reviewable_segment(function):
    @wraps(function)
    def run(*args, **kwargs):
        state = ACTIVE_DELIVERY.get()
        if state is None:
            return function(*args, **kwargs)
        index = args[2] if len(args) > 2 else kwargs["seg_index"]
        start = kwargs["offset_seconds"]
        end = start + kwargs["duration_seconds"]
        depth = kwargs.get("recovery_depth", 0)
        if index in state.failures:
            state.failures[index]["start_seconds"] = min(start, state.failures[index]["start_seconds"])
            state.failures[index]["end_seconds"] = max(end, state.failures[index]["end_seconds"])
            return _unknown(start)
        token = RECOVERY_DEPTH.set(depth)
        try:
            if depth == 0 and index in state.pending_cache:
                raw, reason = state.pending_cache.pop(index)
                raise ReviewOnlyTranscript(reason, raw)
            budget = ACTIVE_TRANSCRIPTION_BUDGET.get()
            if budget is not None:
                budget.ensure_available(index)
            text = function(*args, **kwargs)
            state.fragments[index, start, end] = text
            return text
        except (ReviewOnlyTranscript, TranscriptQualityError, RecoveryNoProgressError,
                TranscriptionRequestBudgetExceeded, ModelsQuotaWaiting) as exc:
            if depth > 0:
                raise
            return _record_review(state, index, start, end, exc, kwargs.get("quality_events"))
        finally:
            RECOVERY_DEPTH.reset(token)
    return run


def _record_review(state, index, start, end, exc, events):
    if isinstance(exc, TranscriptionRequestBudgetExceeded):
        reason = "本輪補救已達請求安全上限"
    elif isinstance(exc, RecoveryNoProgressError):
        reason = "連續補救仍無法確認語句"
    elif isinstance(exc, ModelsQuotaWaiting):
        reason = "可用模型額度暫不足，保留原始錄音"
    else:
        reason = str(exc)[:500]
    raw = "\n\n".join(dict.fromkeys([
        *state.candidates.get(index, []), getattr(exc, "transcript", ""),
        *(text for (part, a, b), text in sorted(state.fragments.items())
          if part == index and start <= a and b <= end),
    ])).strip()
    state.failures[index] = {"index": index, "start_seconds": start,
                             "end_seconds": end, "reason": reason, "raw": raw}
    if events is not None:
        events.append({"segment_index": index, "start_seconds": start,
                       "end_seconds": end, "issue": f"待確認：{reason}；先產出草稿，不猜補"})
    return _unknown(start)


def reviewable_repair(function):
    """Also cover partial-cache repair invoked directly by the meeting loop."""
    @wraps(function)
    def run(client, path, existing_transcript, **kwargs):
        state = ACTIVE_DELIVERY.get()
        if state is None or RECOVERY_DEPTH.get() > 0:
            return function(client, path, existing_transcript, **kwargs)
        index, start, end = (kwargs[key] for key in
                             ("segment_index", "segment_start_seconds", "segment_end_seconds"))
        if index in state.failures:
            return _unknown(start), ["待確認：本輪不再補救，先產出草稿"]
        if existing_transcript:
            state.candidates.setdefault(index, []).append(existing_transcript)
        try:
            return function(client, path, existing_transcript, **kwargs)
        except (ReviewOnlyTranscript, TranscriptQualityError, RecoveryNoProgressError,
                TranscriptionRequestBudgetExceeded, ModelsQuotaWaiting) as exc:
            return _record_review(state, index, start, end, exc, kwargs.get("quality_events")), ["待確認：先產出草稿"]
    return run


def attach_unconfirmed_appendix(content):
    state = ACTIVE_DELIVERY.get()
    if not state or not state.failures or "## 待確認轉錄原文（不作決議依據）" in content:
        return content
    notes = ["> ⚠️ 先行產出草稿：部分片段待確認。摘要僅依可確認逐字稿整理；下列待確認原文未提供給摘要模型，不作決議或待辦依據。"]
    appendix = ["\n\n## 待確認轉錄原文（不作決議依據）"]
    for index, item in sorted(state.failures.items()):
        label = f"第 {index+1} 段 {_time(item['start_seconds'])}–{_time(item['end_seconds'])}"
        appendix += [f"\n### {label}", f"\n待確認：{item['reason']}",
                     "\n候選原文只供核聽；可能包含不完整句或交界重複：\n"]
        appendix.append("\n".join("> " + line for line in (item["raw"] or "尚未取得可確認文字，請由上述時間回查原始錄音。").splitlines()))
    return "\n\n".join(notes) + "\n\n" + content + "\n".join(appendix)


def enrich_review_report(function):
    @wraps(function)
    def run(*args, **kwargs):
        report = function(*args, **kwargs)
        acoustic = ACTIVE_ACOUSTIC_BUDGET.get()
        if acoustic is not None and acoustic.exhausted:
            report["warnings"] = [*report.get("warnings", []), "本輪本機聲學輔助檢查已達 180 秒上限；未完成部分沿用原檢核並保留品質警示，不宣稱已通過聲學核對。"]
            report["score"] = min(95, report["score"])
            if report["label"] == "良好":
                report["label"] = "可用，建議抽查"
        state = ACTIVE_DELIVERY.get()
        if not state or not state.failures:
            return report
        report["delivery_status"] = "draft"
        report["unconfirmed_segment_indices"] = sorted(state.failures)
        report["label"] = "需人工確認"
        report["score"] = min(74, report.get("score", 100))
        for index, item in sorted(state.failures.items()):
            issue = f"待確認：第 {index+1} 段 {_time(item['start_seconds'])}–{_time(item['end_seconds'])}；{item['reason']}。已先產出草稿，未猜補。"
            report["warnings"] = list(dict.fromkeys([*report.get("warnings", []), issue]))
            segment = next((s for s in report["segments"] if s.get("index") == index), None)
            if segment is None:
                segment = {"index": index, "start_seconds": item["start_seconds"], "end_seconds": item["end_seconds"], "issues": []}
                report["segments"].append(segment)
            segment["status"] = "review"
            segment["issues"] = list(dict.fromkeys([*segment.get("issues", []), issue]))
            report["review_segments"] = [s for s in report.get("review_segments", []) if s.get("index") != index] + [dict(segment)]
        return report
    return run
