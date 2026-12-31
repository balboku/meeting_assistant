"""Ground model suggestions in the current transcript, never in another meeting."""
from datetime import date, timedelta
import re

from backend.minutes_actions import join_deliverables


_WEEKDAY_INDEX = dict(zip("一二三四五六日天", [0, 1, 2, 3, 4, 5, 6, 6]))
_DUE = re.compile(
    r"(?:(?:20\d\d[年/-])?\d{1,2}[月/-]\d{1,2}[日號]?"
    r"|(?:下週|下禮拜|下個禮拜)[一二三四五六日天]?|今天|今日|明天|月底)"
    r"(?:下班前|下班以前|中午前|上午|下午|前)?"
)
_REQUIRED = re.compile(
    r"(?:仍|還|尚|也)?(?:須|需|要等|有待|取決於|視|待|等到|透過|根據|依據).{0,22}?"
    r"(?:\btrial\b|試驗|試做|試作|驗證|測試(?:結果|通過)|實驗結果|樣品確認)"
    r"|(?:\btrial\b|試驗|驗證|測試).{0,12}(?:才|待|再確認|再定義|後再|後決定)"
    r"|尚未定案|待驗證|待確認", re.I
)
_UNKNOWN = re.compile(r"不明|未知|不詳|無法辨識|未辨識|多人重疊|多人／切換|（片段 \d+|unknown", re.I)


def _resolve_spoken_due(source_text, meeting_date):
    """Resolve forward-looking action deadlines, preserving the actual qualifier."""
    source = re.sub(r"\s+", "", source_text or "")
    if not source or not meeting_date:
        return source
    phrase = re.sub(r"(下班前|下班以前|中午前|上午|下午|前)$", "", source)
    suffix = source[len(phrase):]
    if phrase in {"今天", "今日", "明天"}:
        resolved = meeting_date + timedelta(days=int(phrase == "明天"))
        return f"{resolved:%Y/%m/%d}（原文：{source}）"
    week = re.fullmatch(r"(?:下週|下禮拜|下個禮拜)([一二三四五六日天])", phrase)
    if week:
        resolved = meeting_date + timedelta(days=7 - meeting_date.weekday() + _WEEKDAY_INDEX[week[1]])
        return f"{resolved:%Y/%m/%d}（原文：{source}）"
    match = re.fullmatch(r"(?:(20\d\d)[年/-])?(\d{1,2})[月/-](\d{1,2})[日號]?", phrase)
    if not match:
        return source
    month, day = map(int, match.groups()[1:])
    year = int(match[1] or meeting_date.year)
    # Only infer a year across a near-term New Year boundary. A past date
    # elsewhere in the year is not automatically a twelve-month commitment.
    if not match[1] and meeting_date.month >= 10 and month <= 3:
        year += 1
    try:
        resolved = date(year, month, day)
    except ValueError:
        return source
    return f"{resolved:%Y/%m/%d}{suffix}"


def evidence(turns, codes):
    wanted = set(codes)
    return [(speaker, words) for t, speaker, words in turns
            if f"{t // 60:02}:{t % 60:02}" in wanted]


def guard_decision(item, turns):
    quotes = [words for _, words in evidence(turns, item["evidence_timecodes"])]
    text = str(item.get("decision") or "")
    basis = str(item.get("basis") or item.get("reason") or "")
    cited = set(item["evidence_timecodes"])
    for (start, _, _), (end, _, following) in zip(turns, turns[1:]):
        if (f"{start // 60:02}:{start % 60:02}" in cited and 0 <= end - start <= 8
                and re.match(r"^(?:不過|還是|但|只是|仍|要等|還需|需等)", following)
                and _REQUIRED.search(following) and following not in quotes):
            quotes.append(following)
            item["evidence_timecodes"].append(f"{end // 60:02}:{end % 60:02}")
    condition = next((q for q in quotes if _REQUIRED.search(q)), None)
    if not condition and (_REQUIRED.search(text) or _REQUIRED.search(basis)):
        item["status"] = "pending"
        item["verification_required"] = True
        item["basis"] = "條件待核對，引用發言不足以確認。"
        return
    if not condition:
        return
    item["status"] = "pending"
    item["verification_required"] = True
    term = "trial" if re.search(r"\btrial\b", condition, re.I) else "驗證"
    proposal = re.sub(r"^(?:已確認|已決議|確定|正式決定)[：:， ]*", "", text).rstrip("。")
    if "待驗證：" in proposal:
        return
    if not re.search(r"\btrial\b|試驗|試做|試作|驗證|測試|實驗|樣品確認", condition, re.I):
        item["decision"] = f"待確認：{proposal}"
        item["basis"] = "原文條件：「" + condition.strip() + "」"
        return
    item["decision"] = f"待驗證：{proposal}。是否採用須依 {term} 結果再決定。"
    # Do not keep an invented basis that claims an unconditional approval.
    item["basis"] = "原文條件：「" + condition.strip() + "」"


def guard_action(item, turns, meeting_date, transcript):
    sources = evidence(turns, item["source_timecodes"])
    owner = str(item.get("owner") or item.get("assignee") or "").strip()
    for speaker, words in sources:
        if re.search(r"(?:我們這邊|我這邊|我)(?:後續)?(?:會|要|再|來|先|負責|預計|打算|需要)", words):
            owner = speaker if not _UNKNOWN.search(speaker) else "未提及"
            break
    else:
        # Speaker attribution or a named assignment is required. Merely
        # consulting a person, or guessing a name from a company, is not enough.
        task = str(item.get("task") or "").strip()
        def assigned(words):
            return (task and owner + task in re.sub(r"\s+", "", words)) or re.search(
                re.escape(owner) + r"(?:來)?(?:負責|承辦|接手)", words)
        if transcript and not (any(owner == speaker or assigned(words) for speaker, words in sources)
                               or (not turns and assigned(transcript))):
            owner = "未提及"
    item["owner"] = "未提及" if not owner or _UNKNOWN.search(owner) else owner
    item.pop("assignee", None)

    preferred = re.sub(r"\s+", "", str(item.get("due_source") or ""))
    dates = [m[0] for _, words in sources for m in _DUE.finditer(re.sub(r"\s+", "", words))]
    options = [d for d in dates if preferred and preferred in d]
    spoken = max(options, key=len, default=None)
    if not spoken and len(set(dates)) == 1:
        spoken = dates[0]
    source = spoken or (preferred if not sources else "")
    if source:
        item["due_source"] = source
        item["due"] = _resolve_spoken_due(source, meeting_date)
    elif sources:
        item["due_source"] = item["due"] = "未提及"


def supplement_deliverables(actions, turns, meeting_date, discussions):
    join_deliverables(actions, turns, discussions, lambda source: _resolve_spoken_due(source, meeting_date), _DUE)
