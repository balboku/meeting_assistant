"""Reconcile physical recovery windows without mutating cached candidates."""
import re
from difflib import SequenceMatcher

_LABEL = re.compile(r"^\s*\[\d+:\d+\]\s*(?:\**\[([^\]]+)\]\**\s*[：:])?\s*")
_CRITICAL = re.compile(r"[-+±]?\d+(?:\.\d+)?|不|未|否|無|沒|禁|勿|取消|停止|改為|改成|但是|除非|只有|尚待|待確認|(?:no|not|never)\b", re.I)


def _turn(block):
    raw = block["body"]
    label = _LABEL.match(raw)
    if not label:
        return "", "", []
    text = raw[label.end():].lower()
    positions = [label.end() + i for i, char in enumerate(text)
                 if char.isalnum() or char in "+-±%％" or
                 (char == "." and i > 0 and text[i-1].isdigit() and text[i+1:i+2].isdigit())]
    # Per-window A/B tags are not identities. The suffix must not prevent
    # matching the same recording interval; distinct explicit labels still veto.
    label_text = re.sub(r"（片段 \d+(?:-[a-f0-9]+)?）$", "", label[1] or "")
    normalized = "".join(raw[i] for i in positions).lower().translate(str.maketrans("爲牀", "為床"))
    return label_text, normalized.replace("趴", "%").replace("％", "%"), positions


def _compatible(a, b):
    # Don't collapse a changed quantity, negation, condition or polarity.
    def protected(text):
        return (_CRITICAL.findall(text.replace("對不對", "對").replace("有沒有", "有")),
                re.findall(r"正負|[%±]", text))
    return protected(a) == protected(b)


def _trim_head(block, positions, length):
    # Cut original characters, never stitch model-generated words together.
    raw = block["body"]
    block["body"] = raw[:positions[0]] + raw[positions[length]:]
    block["normalized"] = _turn(block)[1]


def reconcile_tail(left, right, start, end):
    """Return a review reason only for competing *adjacent* recovery windows."""
    if not left or not right or start >= end:
        return ""
    x, y = left[-1], right[0]
    t, u = x["timestamp_seconds"], y["timestamp_seconds"]
    if not (start <= u <= end and start - 20 <= t <= end):
        return ""
    who, a, _ = _turn(x)
    other, b, pos = _turn(y)
    if who != other or min(len(a), len(b)) < 12:
        return ""
    label = f"{u // 60:02}:{u % 60:02}"
    if abs(t - u) <= 8:
        if a in b and _compatible(a, b):
            left.pop()
            return f"{label} 重疊短句已由較完整發言涵蓋"
        if b in a and _compatible(a, b):
            right.pop(0)
            return f"{label} 已略過重疊短句"

        # Competing versions with the same onset. A short, unfinished variant
        # may have a longer, fully punctuated counterpart in the next window.
        if abs(t - u) <= 1:
            small, large = sorted((a, b), key=len)
            matcher = SequenceMatcher(None, small, large, autojunk=False)
            common = sum(m.size for m in matcher.get_matching_blocks())
            if common >= 14 and common / len(small) >= .66:
                if (not _compatible(a, b) or
                        (common / len(large) < .60 and not re.search(r"(?:[.。…]{2,}|在|跟|的)$", x["body"].strip()))):
                    return f"{label} 重疊版本有歧義，請核對原音"
                if len(b) > len(a):
                    left.pop()
                else:
                    right.pop(0)
                return f"{label} 重疊轉寫版本擇一，請核對原音"

    # A full last sentence may be repeated as the beginning of a continuation.
    # Require a long verbatim run, with at most one ASR character difference.
    for n in range(min(len(a), len(b) - 5, 100), 13, -1):
        a_tail, b_head = a[-n:], b[:n]
        if not _compatible(a_tail, b_head):
            continue
        if sum(c != d for c, d in zip(a_tail, b_head)) <= (2 if n >= 25 else 1):
            _trim_head(y, pos, n)
            return f"{label} 已合併重疊句首，保留後續內容"
    # A near-identical sentence ending before a continuation, separated by
    # punctuation on both sides. Don't remove a new condition or quantity.
    head = re.split(r"[。？！]", y["body"][pos[0]:], 1)
    if len(head) == 2 and head[1].strip():
        n = sum(i < pos[0] + len(head[0]) for i in pos)
        prefix = b[:n].removeprefix("好").replace("的", "")
        tail = a.replace("的", "")[-len(prefix):]
        if (n < len(pos) and len(prefix) >= 12 and len(tail) == len(prefix)
                and _compatible(prefix, tail) and sum(x != y for x, y in zip(prefix, tail)) <= 1):
            _trim_head(y, pos, n)
            return f"{label} 已合併重疊句首，請核對原音"
    return ""


def merge_recovery_windows(previous, current, start, end, parse):
    pre, left = parse(previous)
    post, right = parse(current)
    notes = []
    while left and right:
        note = reconcile_tail(left, right, start, end)
        if not note:
            break
        notes.append(note)
        if "請核對" in note or "句首" in note:
            break
    if not notes:
        return previous, current, []
    def render(prefix, blocks):
        return "\n\n".join([*prefix, *(block["body"] for block in blocks)]).strip()
    return render(pre, left), render(post, right), notes
