"""Keep generated structured minutes and their Markdown projection consistent."""
import re

from backend.minutes_grounding import evidence

# Only touch a claim tied to a specific decision. A shared topic alone cannot
# downgrade other, already agreed points in the same discussion.
_STANDARD = re.compile(r"(?:檢驗|檢測|驗收|判定|測試|品質|出貨|品管)(?:標準|規範|條件|基準)")
_ADOPTION = re.compile(r"確認|採納|採用|納入|列入|列為|訂為|定為|通過|核准|實施|上線|導入|將採|定案|決定|決議")
_UNRESOLVED = re.compile(r"待驗證|待確認|尚未|未定|未決|是否|不會|無法|不採|否決|再決定|再確認|不納入|未通過")
_CONTROLS = re.compile(r"防呆|防堵")
_METHOD = re.compile(r"提前切斷?|提早切斷?|自動停機|自動斷電|自動停止")
_FIELDS = ("topic", "title", "summary", "content", "context", "background", "key_points", "points",
           "impact", "risk", "risks", "open_questions", "pending_questions", "decision", "basis",
           "reason", "task", "description")


def _map_text(value, transform):
    if isinstance(value, str):
        return transform(value)
    if isinstance(value, list):
        return [_map_text(entry, transform) for entry in value]
    return value


def _code(seconds):
    return f"{seconds // 60:02}:{seconds % 60:02}"


def _existing_method(turns, codes, proposal):
    """Require an explicit current practice beside a cited alternative."""
    method = _METHOD.search(proposal)
    if not method or not _CONTROLS.search(proposal):
        return None
    stem = method[0].removesuffix("斷")
    for (a, _, prev), (b, _, words) in zip(turns, turns[1:]):
        if (_code(b) in codes and 0 < b - a <= 15 and stem in prev and stem in words
                and re.search(r"目前|現在|現行", prev) and _CONTROLS.search(prev)
                and re.search(r"替代|取代", words) and not re.search(r"未定|不是|取消|不採|[？?]", prev)):
            return method[0], _code(a)
    return None


def _shared_subject(clause, proposal):
    # Only distinctive shared wording; generic approval phrases do not count.
    for token in re.findall(r"[\u3400-\u9fffA-Za-z0-9]{4,}", _ADOPTION.sub(" ", clause)):
        if any(token[i:i+4] in proposal for i in range(len(token)-3)):
            return True
    return False


def _align_claims(topic, item, turns):
    proposal = item["decision"]
    codes = item["evidence_timecodes"]
    quotes = evidence(turns, codes)
    standards = set(_STANDARD.findall(proposal))
    requirement = "trial" if any(re.search(r"\btrial\b", q, re.I) for _, q in quotes) else "驗證"
    existing = _existing_method(turns, codes, proposal) if standards else None
    current = ""
    if existing:
        method, clock = existing
        current = f"現行防呆措施為{method}"
        if clock not in codes:
            codes.insert(0, clock)
        if clock not in topic["evidence_timecodes"]:
            topic["evidence_timecodes"].append(clock)
            topic["evidence_timecodes"].sort(key=lambda code: tuple(map(int, code.split(":"))))
        # Separate a current control from an independent future acceptance rule.
        parts = re.split(r"[，；。]", proposal.removeprefix("待驗證：").rstrip("。"))
        if (len(parts) == 3 and method in parts[0] and _STANDARD.search(parts[1])
                and parts[2].startswith("是否採用")):
            rule = re.sub(r"^並", "", parts[1])
            item["decision"] = f"{current}。待驗證：是否{rule}，須依 {requirement} 結果再決定。"

    def align(text):
        clauses = re.split(r"([，；。！？\n])", text)
        for i in range(0, len(clauses), 2):
            part = clauses[i]
            if not part or _UNRESOLVED.search(part):
                continue
            if current and existing[0] in part and _CONTROLS.search(part) and not _STANDARD.search(part):
                if re.search("將採|將設定|將以|將使用", part):
                    clauses[i] = current
                continue
            if not _ADOPTION.search(part):
                continue
            matched = standards.intersection(_STANDARD.findall(part))
            if len(matched) == 1 and re.search(r"列入|納入|列為|訂為|定為", part):
                # Retain the actual subject, quantities and modifiers.
                statement = re.sub(r"^(並|且)?(?:已經|已)?(?:確認|確定|決定|決議)?(?:未來)?", "", part)
                clauses[i] = f"是否{statement}，須待 {requirement} 結果確認"
            elif (not standards or matched) and _shared_subject(part, proposal):
                statement = re.sub(r"^(?:已經|已)?(?:確認|確定|決定|決議|核准)[：:]?", "", part)
                clauses[i] = f"待驗證提案：{statement}（尚未定案）"
        return "".join(clauses)

    for key in ("summary", "content", "context", "background", "key_points", "points", "impact", "risk", "risks"):
        if key in topic:
            topic[key] = _map_text(topic[key], align)


def _review_sample_state(topic, turns):
    # A homophone in the cited speech cannot establish a heat treatment.
    quotes = [q for _, q in evidence(turns, topic["evidence_timecodes"]) if "樣品" in q]
    if not any(re.search(r"沒(?:有)?考過|未考過", q) for q in quotes):
        return
    if any(re.search(r"未(?:經)?(?:烘|烤)|沒(?:有)?烤過", q) for q in quotes):
        return

    def review(text):
        return re.sub(r"未(?:經)?(?:高溫)?(?:烘烤|烤測|烤過)(?:的)?(\s*(?:[A-Z]{3}\s*)?樣品)",
                      r"\1（烘烤狀態待核聽）", text)

    for field in ("summary", "content", "key_points", "points"):
        if field in topic:
            topic[field] = _map_text(topic[field], review)


def reconcile_minutes(discussions, decisions, actions, turns, normalize):
    """Apply once before both export paths; never rewrite IDs, times or people."""
    for item in (*discussions, *decisions, *actions):
        for key in _FIELDS:
            if key in item:
                item[key] = _map_text(item[key], normalize)
    for topic in discussions:
        _review_sample_state(topic, turns)
    for item in decisions:
        if item.get("status") != "pending" or not item.get("verification_required"):
            continue
        for topic in discussions:
            if topic["id"] in item["related_discussions"]:
                _align_claims(topic, item, turns)
