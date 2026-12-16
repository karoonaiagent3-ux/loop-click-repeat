"""Parse the approver's reply. Only the newly typed text counts.

Supported (English or Thai):
  APPROVE ALL | อนุมัติทั้งหมด
  APPROVE 1,3 | อนุมัติ 1,3
  REJECT ALL  | ไม่อนุมัติทั้งหมด
  REVISE 2: <what to change>   (also: แก้ 2: ...)
Anything else, or conflicting commands, is AMBIGUOUS and approves nothing.
"""
import re

QUOTE_HEADERS = [
    re.compile(r"^On .+wrote:\s*$", re.I),
    re.compile(r"^เมื่อ .+เขียนว่า:?\s*$"),
    re.compile(r"^\s*-{2,}\s*Original Message\s*-{2,}", re.I),
    re.compile(r"^From:\s", re.I),
    re.compile(r"^จาก:\s"),
    re.compile(r"^Sent from my ", re.I),
    re.compile(r"^ส่งจาก"),
    re.compile(r"^--\s*$"),                     # signature delimiter
]

AUTO_REPLY_HEADERS = {"auto-submitted", "x-autoreply", "x-autorespond", "precedence"}


def is_auto_reply(headers):
    h = {k.lower(): (v or "").lower() for k, v in headers.items()}
    if h.get("auto-submitted", "no") not in ("", "no"):
        return True
    if "x-autoreply" in h or "x-autorespond" in h:
        return True
    if h.get("precedence") in ("auto_reply", "bulk", "junk"):
        return True
    subj = h.get("subject", "")
    return bool(re.search(r"(out of office|automatic reply|autoreply|ตอบกลับอัตโนมัติ)", subj))


def new_text(body):
    """Keep only lines typed above the quoted original / signature."""
    out = []
    for line in body.replace("\r\n", "\n").split("\n"):
        s = line.strip()
        if s.startswith(">"):
            break
        if any(p.match(s) for p in QUOTE_HEADERS):
            break
        out.append(line)
    return "\n".join(out).strip()


_NUMS = r"([0-9][0-9\s,และand&]*)"


def _nums(s):
    return sorted({int(x) for x in re.findall(r"\d+", s)})


def parse(body, valid_clips=(1, 2, 3)):
    """Return {"action": APPROVE|REJECT|REVISE|AMBIGUOUS|NONE, "clips": [...], "notes": {n: text}}."""
    text = new_text(body)
    if not text:
        return {"action": "NONE", "clips": [], "notes": {}, "text": ""}
    t = re.sub(r"[ \t]+", " ", text)
    found = []
    for line in t.split("\n"):
        L = line.strip()
        if not L:
            continue
        U = L.upper()
        if re.fullmatch(r"(APPROVE ALL|อนุมัติทั้งหมด)[.!]?", U):
            found.append(("APPROVE", list(valid_clips), None))
        elif re.fullmatch(r"(REJECT ALL|ไม่อนุมัติทั้งหมด)[.!]?", U):
            found.append(("REJECT", list(valid_clips), None))
        elif m := re.fullmatch(r"(?:APPROVE|อนุมัติ)\s*(?:CLIP|คลิป)?\s*" + _NUMS + r"[.!]?", U):
            found.append(("APPROVE", _nums(m.group(1)), None))
        elif m := re.fullmatch(r"(?:REJECT|ไม่อนุมัติ)\s*(?:CLIP|คลิป)?\s*" + _NUMS + r"[.!]?", U):
            found.append(("REJECT", _nums(m.group(1)), None))
        elif m := re.match(r"(?:REVISE|แก้ไข|แก้)\s*(?:CLIP|คลิป)?\s*(\d+)\s*[:：]\s*(.+)$", L, re.I):
            found.append(("REVISE", [int(m.group(1))], m.group(2).strip()))
        else:
            # free text line that is not a command makes the reply ambiguous only
            # when it also contains a command-like word
            if re.search(r"\b(APPROVE|REJECT|REVISE)\b|อนุมัติ|แก้", U):
                return {"action": "AMBIGUOUS", "clips": [], "notes": {}, "text": text}
    if not found:
        return {"action": "AMBIGUOUS", "clips": [], "notes": {}, "text": text}
    actions = {f[0] for f in found}
    clips = sorted({c for f in found for c in f[1]})
    if any(c not in valid_clips for c in clips):
        return {"action": "AMBIGUOUS", "clips": [], "notes": {}, "text": text}
    if actions == {"REVISE"}:
        return {"action": "REVISE", "clips": clips, "notes": {f[1][0]: f[2] for f in found}, "text": text}
    if len(actions) == 1:
        return {"action": actions.pop(), "clips": clips, "notes": {}, "text": text}
    # mixed: approve some + revise others is allowed when they don't overlap
    if actions <= {"APPROVE", "REVISE", "REJECT"}:
        by = {}
        for a, cs, _ in found:
            for c in cs:
                if c in by and by[c] != a:
                    return {"action": "AMBIGUOUS", "clips": [], "notes": {}, "text": text}
                by[c] = a
        return {"action": "MIXED", "clips": clips, "by_clip": by,
                "notes": {f[1][0]: f[2] for f in found if f[0] == "REVISE"}, "text": text}
    return {"action": "AMBIGUOUS", "clips": [], "notes": {}, "text": text}


def sender_ok(from_header, approver):
    m = re.search(r"<([^>]+)>", from_header or "")
    addr = (m.group(1) if m else (from_header or "")).strip().lower()
    return addr == approver.lower()


def batch_id_in(subject, batch_id):
    return batch_id in (subject or "")
