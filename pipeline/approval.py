"""Approval agent: send the 11:10 email, read replies, update the shared state."""
import html
import re
from datetime import datetime

from . import approval_parser as ap
from . import config
from .state import now_iso


def subject(date_str, batch_id):
    return f"[{config.BRAND}] ขออนุมัติ 3 คลิป | {date_str} | {batch_id}"


def build_email(store, batch_id):
    b = store.data["batches"][batch_id]
    rows_html, rows_txt = [], []
    for n, cid in enumerate(b["clips"], 1):
        c = store.clip(cid)
        if c["status"] != "AWAITING_APPROVAL":
            continue
        slot = config.SLOTS[c["slot"]].strftime("%H:%M")
        link = c.get("preview_link", "")
        cap = c["caption"]
        rows_html.append(
            f"<tr><td style='padding:8px;border-bottom:1px solid #ddd'><b>คลิป {c['slot']}</b> ({cid} v{c['version']})<br>"
            f"โพสต์ {slot} น. ทั้ง YouTube + Facebook<br>ความยาว {c['duration_s']:.1f} วินาที<br>"
            f"<b>YouTube title:</b> {html.escape(cap['youtube']['title'])}<br>"
            f"<b>Caption (YT/FB):</b><pre style='white-space:pre-wrap;font-family:inherit'>{html.escape(cap['facebook']['description'])}</pre>"
            f"<b>จุดเด่นของลูป:</b> {html.escape(c['loop_highlight'])}<br>"
            f"พรีวิว 3 รอบ: ไฟล์แนบ <code>{c['preview_name']}</code>"
            + (f" หรือ <a href='{link}'>เปิดใน Google Drive</a>" if link else "") + "</td></tr>")
        rows_txt.append(f"คลิป {c['slot']} | {slot} | {c['duration_s']:.1f}s | {cap['youtube']['title']}")
    skipped = b.get("qc_failed", [])
    note = (f"<p>QC ผ่าน {len(rows_html)} จาก {config.CLIPS_PER_DAY} คลิป"
            + (f" (ไม่ผ่าน: {', '.join(skipped)})" if skipped else "") + "</p>")
    howto = ("<p>ตอบกลับอีเมลนี้ด้วยคำสั่งบรรทัดแรก:<br>APPROVE ALL / อนุมัติทั้งหมด<br>APPROVE 1,3 / อนุมัติ 1,3<br>"
             "REJECT ALL / ไม่อนุมัติทั้งหมด<br>REVISE 2: สิ่งที่ต้องการแก้</p>")
    html_body = (f"<div style='font-family:sans-serif'><h3>{config.BRAND} · Batch {batch_id}</h3>{note}"
                 f"<table style='border-collapse:collapse'>{''.join(rows_html)}</table>{howto}"
                 f"<p style='color:#888'>approval-key: {batch_id}</p></div>")
    text_body = "\n".join([f"{config.BRAND} Batch {batch_id}", *rows_txt,
                           "ตอบ: APPROVE ALL | APPROVE 1,3 | REJECT ALL | REVISE 2: ..."])
    return html_body, text_body, len(rows_html)


def authenticated(headers, approver, sender_mailbox=None):
    """Trust the provider's own data, not just the From line.
    - Reply from another mailbox: Gmail's Authentication-Results must show DKIM/DMARC pass.
    - Approver == sender mailbox (owner replies from the same Gmail account): the message
      must carry Gmail's SENT label, i.e. it was written inside this account."""
    if not ap.sender_ok(headers.get("From", ""), approver):
        return False
    same_box = sender_mailbox and approver.lower() == sender_mailbox.lower()
    if same_box:
        return "SENT" in headers.get("X-LCR-Labels", "").split(",")
    ar = " ".join(v for k, v in headers.items() if k.lower() == "authentication-results").lower()
    domain = approver.split("@")[-1].lower()
    return ("dmarc=pass" in ar or "dkim=pass" in ar) and f"header.from={domain}" in ar


def process_replies(store, batch_id, messages, now=None):
    """messages: list of (message_id, headers, body) for the batch thread, oldest first.
    Returns list of applied decisions."""
    now = now or datetime.now(config.TZ)
    b = store.data["batches"][batch_id]
    applied = []
    for mid, headers, body in messages:
        if store.processed(mid) or mid == b.get("sent_message_id") or mid in b.get("system_message_ids", []):
            continue
        store.mark_processed(mid)
        entry = {"at": now_iso(), "message_id": mid, "batch": batch_id}
        if not authenticated(headers, config.APPROVER_EMAIL, config.SENDER_EMAIL):
            entry["result"] = "IGNORED_SENDER"
        elif ap.is_auto_reply(headers):
            entry["result"] = "IGNORED_AUTO_REPLY"
        elif not ap.batch_id_in(headers.get("Subject", ""), batch_id) or \
                headers.get("X-LCR-Thread", b.get("thread_id")) != b.get("thread_id"):
            entry["result"] = "IGNORED_WRONG_BATCH"
        else:
            slots = [store.clip(c)["slot"] for c in b["clips"]
                     if store.clip(c)["status"] in ("AWAITING_APPROVAL", "APPROVED")]
            res = ap.parse(body, valid_clips=tuple(sorted(slots)) or (1, 2, 3))
            entry["parsed"] = {k: res[k] for k in ("action", "clips") if k in res}
            entry["result"] = _apply(store, b, res, now)
            applied.append(entry)
        store.data["approval_log"].append(entry)
    return applied


def _apply(store, b, res, now):
    if res["action"] in ("NONE", "AMBIGUOUS"):
        return "NO_CHANGE_AMBIGUOUS"
    by = res.get("by_clip") or {c: res["action"] for c in res["clips"]}
    out = []
    for cid in b["clips"]:
        c = store.clip(cid)
        act = by.get(c["slot"])
        if not act:
            continue
        if c["status"] not in ("AWAITING_APPROVAL",):
            out.append(f"{c['slot']}:SKIP_{c['status']}")
            continue
        slot_dt = datetime.combine(now.date(), config.SLOTS[c["slot"]], config.TZ)
        if act == "APPROVE":
            if now >= slot_dt:
                store.set_clip_status(cid, "EXPIRED", reason="approved after slot")
                out.append(f"{c['slot']}:LATE")
                continue
            store.set_clip_status(cid, "APPROVED", approved_hash=c["content_hash"], approved_at=now_iso())
            out.append(f"{c['slot']}:APPROVED")
        elif act == "REJECT":
            store.set_clip_status(cid, "REJECTED")
            out.append(f"{c['slot']}:REJECTED")
        elif act == "REVISE":
            store.set_clip_status(cid, "REVISE_REQUESTED", revise_note=res["notes"].get(c["slot"], ""))
            out.append(f"{c['slot']}:REVISE")
    return ",".join(out) or "NO_MATCH"


def poll_gmail(store, batch_id):
    from . import google_api as g
    b = store.data["batches"][batch_id]
    th = g.gmail_thread(b["thread_id"])
    msgs = []
    for m in th.get("messages", []):
        headers, body = g.message_parts(m)
        headers["X-LCR-Thread"] = m["threadId"]
        headers["X-LCR-Labels"] = ",".join(m.get("labelIds", []))
        msgs.append((m["id"], headers, body))
    return process_replies(store, batch_id, msgs)
