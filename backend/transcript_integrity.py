"""Advisory coverage checks after assembly. No retries or edits to cached speech."""
import re

_TURN = re.compile(r"^\[(\d{1,3}):([0-5]\d)\][ \t]*(?:\**\[[^\]\n]+\]\**[：:])?([^\n]*)", re.M)
_HEADER = re.compile(r"^##[^\n]*(?:完整逐字稿|Verbatim Transcript)[^\n]*$", re.M | re.I)
_METAL = re.compile(r"熔接|融接|焊接|壓接|鉚接|零件|部品|治具|壓痕|裂痕")


def normalize_parts(text, *, new_task=True):
    """Only correct established component homophones in a parts context."""
    if not text or ("同環" not in text and "同棒" not in text):
        return text
    # A later turn about stock may omit the part type. Require the same
    # transcript to establish the parts pair; never infer 同伴 means 銅棒.
    pair = re.compile(r"(?<!不)[同銅]環(?:跟|及|、|與|和)[同銅]棒(?!球|次)")
    anchored = False

    def line(match):
        nonlocal anchored
        value = match[0]
        is_turn = _TURN.match(value)
        if _METAL.search(value) or (new_task and "備料" in value and pair.search(value)):
            value = re.sub(r"(?<!不)同環(?!境|節|保|路|狀)", "銅環", value)
            value = re.sub(r"(?<!不)同棒(?!球|次)", "銅棒", value)
            if new_task and is_turn and pair.search(value):
                anchored = True
        elif anchored and is_turn and re.search(r"料不足|試的|試過|缺料|備料", value):
            value = re.sub(r"(?<=同伴)同環(?=[的，。就是、]|$)", "銅環", value)
        return value
    return re.sub(r"[^\n]+", line, text)


def _time(seconds):
    return f"{seconds // 60:02}:{seconds % 60:02}"


def coverage_warnings(transcript):
    """Short, unfinished turns are not explained by a 45s timestamp cadence.
    Never equate a timestamp gap alone with speech or a definite omission.
    """
    turns = [(int(m[1]) * 60 + int(m[2]), m[3].strip()) for m in _TURN.finditer(transcript)]
    warnings = []
    for (start, words), (end, _) in zip(turns, turns[1:]):
        duration = end - start
        if duration < 25 or not words or re.search(r"[.!?。！？…]$", words):
            continue
        if not re.search(r"(?:有|要|會|在|的|是|跟|把|和|但|所以|因為|因爲|然後|就是說|這個|如果|當時|沒有|到|還|與|就|需要|將|[，,：:])$", words):
            continue
        if len(re.sub(r"\W", "", words)) > duration:
            continue
        warnings.append({"start_seconds": start, "end_seconds": end,
                         "reason": f"{_time(start)}–{_time(end)} 句子中斷，疑有缺漏，請核對原音"})
    return warnings


def guard_report(report, transcript, *, new_task=False):
    gaps = coverage_warnings(transcript)
    if gaps:
        report["suspected_gaps"] = gaps
    problems = [g["reason"] for g in gaps]
    for m in _TURN.finditer(transcript):
        words = m[3]
        if ((new_task and "同伴銅環" in words)
                or ("考過" in words and re.search("熱處理|烘|溫度|樣品|正負|滅菌|預熱|±", words))
                or ("江志達" in words and "佳世達" in transcript)):
            problems.append(f"{m[1]}:{m[2]} 名詞或人名疑有同音誤轉，保留原文，請核對原音")
    for seg in report.get("segments", []):
        for note in seg.get("recovery_notes") or []:
            if "重疊" in note and "請核對原音" in note:
                problems.append(str(note))
    if problems:
        report["warnings"] = list(dict.fromkeys([*report.get("warnings", []), *problems]))
        report["transcript_coverage"] = "unverified"
    if report.get("warnings") and report.get("label") == "良好":
        report["label"] = "可用，建議抽查"
        report["score"] = min(95, report.get("score", 100))
    return report


def add_speaker_report(report, speakers):
    report["diarization"] = speakers
    if speakers.get("message"):
        report["warnings"].append(speakers["message"])
        if report["label"] == "良好":
            report.update(label="可用，建議抽查", score=min(95, report["score"]))


def mark_transcript(content, report):
    gaps = report.get("suspected_gaps", [])
    if not (gaps or report.get("transcript_coverage") or report.get("delivery_status") == "draft"
            or any("聲學輔助檢查已達" in str(w) for w in report.get("warnings", []))):
        return content
    heading = "## 📝 四、逐字稿（待人工審閱） (Verbatim Transcript)"
    content = _HEADER.sub(heading, content, count=1)
    if gaps:
        ranges = "、".join(_time(g["start_seconds"]) + "–" + _time(g["end_seconds"]) for g in gaps)
        return f"> 逐字稿疑有缺漏：{ranges}。請核對原音，未猜補內容。\n\n" + content
    return content
