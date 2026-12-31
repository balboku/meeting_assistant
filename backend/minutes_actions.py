"""Bounded evidence joins for deliverables, not another model or job."""
import re

_BLOCK = re.compile(
    r"聽不清|未確認|不用|不需要|不必|不再|不要|不提供|取消|暫停|延後|作廢|假設|例如|可能|"
    r"如果|假如|是否|上次|曾經|昨天|已經|已提供|不放量|尚未決定|未決定|先不|改成|已寄出|無須"
    r"|不會|不能|無法|不打算|不想|還沒|不寄|暫不|尚未提供|不需|不准|禁止|暫緩"
)
_TENTATIVE = re.compile(r"希望|期望|盼望|建議|打算")
_DELIVERY = re.compile(r"提供|交付|寄出|提交|發出|送出")
_DOCUMENT = re.compile(r"briefsummary|簡要摘要|書面摘要|簡短摘要|討論摘要|會議摘要|脈絡")
_SCALE = re.compile(r"(?:(?:還|仍|需|要|須|請|準備|預計|將|會)(?:要|再|做|進行)*|再)放量")
_RANGE = re.compile(r"(?:±|正負)(\d+(?:\.\d+)?)%|正(\d+(?:\.\d+)?)%(?:跟|與|及|和|、|到|至)負\2%")
_SAMPLE = re.compile(r"樣品|試樣|樣本")
_NEW_SUBJECT = re.compile(r"另外|另一|其他|換個|下一個|別的|接下來|再來談")
_DATE = re.compile(r"(?:20\d\d[年/-])?\d{1,2}[月/-]\d{1,2}[日號]?(?:下班前|下班以前|中午前|上午|下午|前)?")


def _compact(words):
    return re.sub(r"\s+", "", words).lower().replace("趴", "%").replace("％", "%")


def _stamp(seconds):
    return f"{seconds // 60:02}:{seconds % 60:02}"


def _limits(text):
    return {a or b for a, b in _RANGE.findall(text)}


def _refs(discussions, codes):
    return [d["id"] for d in discussions if set(codes).intersection(d["evidence_timecodes"])]


def _near(rows, index, limit=20):
    if index:
        start, _, prev = rows[index - 1]
        if 0 < rows[index][0] - start <= limit and not _BLOCK.search(prev):
            return _stamp(start), prev
    return "", ""


def _emit(actions, discussions, task, codes, *, due="未提及", source="未提及"):
    actions.append(dict(id=f"A{len(actions)+1}", task=task, owner="未提及", priority="中",
                        due_source=source, due=due, source_timecodes=codes,
                        related_discussions=_refs(discussions, codes), related_decisions=[]))


def _document(actions, discussions, rows, index, resolve):
    seconds, speaker, text = rows[index]
    code = _stamp(seconds)
    # An earlier question (e.g. about the weekday) does not negate a
    # subsequent statement. Do not promote a request into a commitment.
    clause = re.split(r"[。！？!?；;]", text.rstrip("。！!"))[-1]
    document = _DOCUMENT.search(clause)
    delivery = _DELIVERY.search(clause)
    if not (document and delivery) or _BLOCK.search(clause):
        return
    codes = [code]
    previous, lead = _near(rows, index, 12)
    dates = set(_DATE.findall(clause))
    if (not dates and previous and speaker == rows[index-1][1] and not _NEW_SUBJECT.search(clause)
            and re.search(r"(?:請|預計|要在|需要|必須在|希望).{0,12}(?:下班前|中午前|之前|以前)$", lead.rstrip("，,：:"))
            and not _DELIVERY.search(lead)):
        dates = set(_DATE.findall(lead))
        codes.insert(0, previous)
    if len(dates) != 1:
        return
    date = dates.pop()
    when = resolve(date)
    tentative = bool(_TENTATIVE.search(text) or (len(codes) == 2 and _TENTATIVE.search(lead)))
    if not tentative and not re.search(r"請|須|會|負責|下班前|以前|之前|預計", clause + (lead if len(codes) == 2 else "")):
        return
    label = "brief summary" if document[0] == "briefsummary" else document[0]
    request = f"待確認：期望於 {when} {delivery[0]}「{label}」（非承諾期限）"
    for action in actions:
        if not (set(codes).intersection(action["source_timecodes"])
                and _DOCUMENT.search(_compact(str(action.get("task", ""))))):
            continue
        if tentative:
            action["task"] = request
            action["due_source"] = action["due"] = "未提及"
        elif len(codes) == 2:
            action["due_source"], action["due"] = date, when
        action["source_timecodes"] = list(dict.fromkeys(codes + action["source_timecodes"]))
        return
    if tentative:
        _emit(actions, discussions, request, codes)
    else:
        _emit(actions, discussions, clause.replace("briefsummary", "brief summary"), codes, due=when, source=date)


def _sample_note(rows, index, topics, percent):
    """A shared topic and percentage justify a cross-reference, not batch identity."""
    if len(topics) != 1:
        return "", []
    cited = set(topics[0]["evidence_timecodes"])
    matches = []
    for idx in range(index + 1, len(rows)):
        seconds, _, text = rows[idx]
        if seconds - rows[index][0] > 150:
            break
        code = _stamp(seconds)
        if code not in cited or _BLOCK.search(text) or _limits(text) != {percent}:
            continue
        if not (_SAMPLE.search(text) and re.search(r"未烤|沒(?:有)?[烤考]過|未烘烤", text)):
            continue
        clocks = [code]
        start, _, context = rows[idx - 1]
        if 0 < seconds - start <= 20 and re.search(r"不是拿.{0,10}烤過|未烘烤", context):
            clocks.insert(0, _stamp(start))
        sample = re.search(r"(dvt|evt|pvt)的?樣品", text)
        name = " " + sample[1].upper() + " 樣品" if sample else "樣品"
        matches.append((f"（是否使用另提的{name}、是否未烘烤，待確認）", clocks))
    return matches[0] if len(matches) == 1 else ("", [])


def _scale_up(actions, discussions, rows, index):
    seconds, _, text = rows[index]
    if (not _SCALE.search(text) or _TENTATIVE.search(text) or _NEW_SUBJECT.search(text)
            or "?" in text or "？" in text or re.search(r"考慮|建議|評估|還沒決定", text)):
        return
    codes = [_stamp(seconds)]
    context = text
    if not _limits(text):
        prev, question = _near(rows, index)
        if (not prev or not re.search(r"試|測|驗證", question)
                or not re.search(r"測|試|還要|仍需", text)
                or re.search(r"\d+%|別批|不同|換|改", text)):
            return
        codes.insert(0, prev)
        context = question
    limits = _limits(context)
    if len(limits) != 1 or not re.search(r"測|試|驗證", context):
        return
    percent = limits.pop()
    if any(number != percent for number in re.findall(r"(\d+(?:\.\d+)?)%", context)):
        return
    topics = [d for d in discussions if set(codes).intersection(d["evidence_timecodes"])]
    if len(topics) > 1:
        return
    note, more = _sample_note(rows, index, topics, percent)
    for action in actions:
        if "放量" in str(action.get("task", "")) and set(codes).intersection(action["source_timecodes"]):
            return
    _emit(actions, discussions, f"±{percent}% 測試需再放量{note}", codes + more)


def _review_heat_action(actions, rows, index):
    """Preserve a cited sample request, never translate an uncertain homophone."""
    seconds, _, text = rows[index]
    code = _stamp(seconds)
    if not ("考過" in text and re.search("準備|提供", text) and "切割" in text):
        return
    if not index:
        return
    start, _, lead = rows[index - 1]
    prev = _stamp(start)
    if not 0 < seconds-start <= 20 or "熱處理" not in lead or re.search(r"聽不清|不做|沒有熱處理|不熱處理", lead):
        return
    for action in actions:
        task = str(action.get("task") or "")
        if (code not in action["source_timecodes"] or "切割" not in task
                or not _SAMPLE.search(task) or "考過" not in task or "待核聽" in task):
            continue
        action["task"] = re.sub(r"(?:經)?熱處理考過的|考過的", "", task)
        action["task"] += "（另提熱處理；「考過」原詞及樣品處理狀態待核聽）"
        if prev not in action["source_timecodes"]:
            action["source_timecodes"].insert(0, prev)


def _literal_outputs(actions, discussions, words, code, resolve, date_pattern):
    """Split independently stated deliveries, never carry dates over a semicolon."""
    if _TENTATIVE.search(words) or re.search(r"[?？]", words):
        return
    for part in re.split(r"[；;。]|[，,、](?=(?:另|並|再|未|已|烘烤後|請|提供))", words):
        clause = part.strip()
        if not re.search(r"提供|交付|寄出|提交|放量|送驗|安排試驗", clause):
            continue
        text = _compact(clause)
        if _DOCUMENT.search(text) and "脈絡" not in text:
            key = _DOCUMENT
        elif _SAMPLE.search(text) or "放量" in text:
            key = next((k for k in _BATCHES if k.search(text)), None)
        else:
            continue
        if not key or any(key.search(_compact(str(a.get("task", "")))) and code in a["source_timecodes"]
                          for a in actions):
            continue
        match = date_pattern.search(text)
        source = match[0] if match else "未提及"
        _emit(actions, discussions, clause, [code], due=resolve(source), source=source)


_BATCHES = [re.compile(r"未(?:經)?(?:烘烤|熱處理)|未烤"), re.compile(r"烘烤後|熱處理後|已烘烤")]


def join_deliverables(actions, turns, discussions, resolve, date_pattern):
    rows = [(time, speaker, _compact(words)) for time, speaker, words in turns]
    for index, (time, _, text) in enumerate(rows):
        if not text or len(text) > 500 or _BLOCK.search(text):
            continue
        if index + 1 < len(rows):
            end, _, reply = rows[index + 1]
            if 0 <= end - time <= 12 and re.match(r"^(?:不[，,])?(?:取消|不用|不必|不需要|先不|改成|暫停|暫緩)", reply):
                continue
        _document(actions, discussions, rows, index, resolve)
        _scale_up(actions, discussions, rows, index)
        _review_heat_action(actions, rows, index)
        _literal_outputs(actions, discussions, turns[index][2], _stamp(time), resolve, date_pattern)
