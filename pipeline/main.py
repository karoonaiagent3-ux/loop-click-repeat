"""Studio Director CLI - each GitHub Actions job calls one subcommand.

  plan            --date D            choose 3 original concepts, queue them
  ingest-qc       --date D --work W   read QC results, captions, hash, upload to Drive
  send-approval   --date D            (11:10) email the batch with previews
  poll            --date D            read replies; schedule approved clips natively
  publish-window  --date D            fallback: hold until each slot, then post
  confirm         --date D            verify live posts, then clean up
  status          --date D
"""
import argparse
import json
import os
import sys
from datetime import datetime

from . import approval, captions, cleanup, concept_agent, config, publisher
from .state import Store, content_hash


def _clips(store, date):
    b = store.data["batches"].get(f"B{date.replace('-', '')}")
    return b, ([store.clip(c) for c in b["clips"]] if b else [])


def cmd_plan(store, a):
    bid = f"B{a.date.replace('-', '')}"
    if bid in store.data["batches"] and store.data["batches"][bid].get("clips"):
        print("already planned", bid)
        return
    if bid in store.data["batches"]:
        print("re-planning empty batch", bid)       # e.g. the stock was empty at 05:00
    history = list(store.data["fingerprints"])
    concepts = concept_agent.plan_day(a.date, history)
    os.makedirs(a.work, exist_ok=True)
    ids = []
    seq = len(store.data["clips"])
    for i, c in enumerate(concepts, 1):
        if c.get("blocked"):
            store.log("concept_blocked", detail=c)
            continue
        seq += 1
        cid = f"LCR-{seq:04d}"
        c.update({"id": cid, "date": a.date, "slot": i, "batch": bid})
        store.add_clip({k: v for k, v in c.items()})
        json.dump(c, open(os.path.join(a.work, f"{cid}.json"), "w"), indent=1)
        ids.append(cid)
    store.data["batches"][bid] = {"date": a.date, "clips": ids, "created": datetime.now(config.TZ).isoformat()}
    print(json.dumps(ids))
    if len(ids) < len(concepts):
        _alert_owner(f"[{config.BRAND}] ด่านใหม่ไม่พอ วันนี้ทำได้ {len(ids)}/{len(concepts)} คลิป",
                     f"วันที่ {a.date} ระบบหาด่านที่ยังไม่เคยใช้ได้แค่ {len(ids)} ด่าน "
                     "จึงไม่เรนเดอร์คลิปที่เหลือ เพื่อไม่ให้ด่านซ้ำ ต้องเพิ่มด่านใหม่เข้าคลัง")
    left = concept_agent.stock_left(history + [c["fingerprint"] for c in concepts if c.get("fingerprint")])
    if len(left) < 6:
        _alert_owner(f"[{config.BRAND}] คลังด่านเหลือ {len(left)} ด่าน",
                     f"หลังรอบวันที่ {a.date} คลังด่านที่ยังไม่เคยใช้เหลือ {len(left)} ด่าน "
                     f"({', '.join(left) or '-'}) พอใช้อีกไม่ถึง 2 วัน ถึงเวลาออกแบบด่านชุดใหม่")


def _alert_owner(subject, text):
    try:
        from . import google_api as g
        g.gmail_send(to=config.APPROVER_EMAIL, subject=subject, html=text, text=text)
    except Exception as ex:
        print("alert failed", str(ex)[:200])


def cmd_ingest_qc(store, a, upload=True):
    b, clips = _clips(store, a.date)
    b["qc_failed"] = []
    for c in clips:
        d = os.path.join(a.work, c["id"])
        qc = json.load(open(os.path.join(d, "qc.json")))
        if c["status"] == "PLANNED":
            store.set_clip_status(c["id"], "RENDERED")
        if not qc["pass"]:
            store.set_clip_status(c["id"], "QC_FAILED", qc=qc["checks"])
            b["qc_failed"].append(c["id"])
            continue
        cap = captions.make(c, seed=c["id"])
        files = {"workdir": d}
        info = {"caption": cap, "loop_highlight": cap["highlight"], "qc": qc["checks"],
                "content_hash": None if os.path.exists(os.path.join(d, "uploaded.json")) else content_hash(os.path.join(d, "final.mp4"), cap),
                "duration_s": qc["probe"]["duration"], "dhash": qc["dhash"],
                "preview_name": f"{c['id']}_preview_3x.mp4"}
        up = os.path.join(d, "uploaded.json")
        if os.path.exists(up):                      # matrix job already uploaded to Drive
            u = json.load(open(up))
            files.update(u["files"])
            info["preview_link"] = u.get("preview_link", "")
            info["content_hash"] = u["content_hash"]
        elif upload:
            from . import google_api as g
            fin = g.drive_upload(os.path.join(d, "final.mp4"), f"{c['id']}_v{c['version']}.mp4",
                                 config.GDRIVE_PREVIEW_FOLDER_ID)
            pv = g.drive_upload(os.path.join(d, "preview_3x.mp4"), info["preview_name"],
                                config.GDRIVE_PREVIEW_FOLDER_ID)
            g.drive_share_with(pv["id"], config.APPROVER_EMAIL)
            files.update({"final": "gdrive:" + fin["id"], "preview": "gdrive:" + pv["id"]})
            info["preview_link"] = pv["webViewLink"]
        info["files"] = files
        store.set_clip_status(c["id"], "QC_PASSED", **info)
        store.data["fingerprints"].append(c["fingerprint"])


def cmd_upload_clip(store, a):
    """Matrix job: push final + preview to the private Drive folder, share preview with approver only."""
    from . import google_api as g
    c = store.clip(a.clip) if a.clip in store.data["clips"] else json.load(open(os.path.join(a.work, f"{a.clip}.json")))
    d = os.path.join(a.work, a.clip)
    cap = captions.make(c, seed=c["id"])
    fin = g.drive_upload(os.path.join(d, "final.mp4"), f"{c['id']}_v{c.get('version', 1)}.mp4",
                         config.GDRIVE_PREVIEW_FOLDER_ID)
    pv = g.drive_upload(os.path.join(d, "preview_3x.mp4"), f"{c['id']}_preview_3x.mp4",
                        config.GDRIVE_PREVIEW_FOLDER_ID)
    g.drive_share_with(pv["id"], config.APPROVER_EMAIL)
    json.dump({"files": {"final": "gdrive:" + fin["id"], "preview": "gdrive:" + pv["id"]},
               "preview_link": pv["webViewLink"],
               "content_hash": content_hash(os.path.join(d, "final.mp4"), cap)},
              open(os.path.join(d, "uploaded.json"), "w"))


def cmd_fetch(store, a):
    """Download today's finals (and previews) from Drive into the job workspace."""
    from . import google_api as g
    b, clips = _clips(store, a.date)
    for c in clips:
        for kind, name in (("final", "final.mp4"), ("preview", "preview_3x.mp4")):
            ref = c.get("files", {}).get(kind, "")
            if ref.startswith("gdrive:") and c["status"] not in ("CLEANED",):
                g.drive_download(ref[7:], os.path.join(a.work, c["id"], name))


def cmd_send_approval(store, a, send=None):
    b, clips = _clips(store, a.date)
    bid = f"B{a.date.replace('-', '')}"
    if b.get("sent_message_id"):
        print("already sent")
        return
    for c in clips:
        if c["status"] == "QC_PASSED":
            store.set_clip_status(c["id"], "AWAITING_APPROVAL")
    html, text, n = approval.build_email(store, bid)
    if n == 0:
        store.log("approval_skipped", batch=bid, reason="no clip passed QC")
        return
    atts = [os.path.join(a.work, c["id"], "preview_3x.mp4") for c in clips if c["status"] == "AWAITING_APPROVAL"]
    atts = [p for p in atts if os.path.exists(p)]
    send = send or (lambda **kw: __import__("pipeline.google_api", fromlist=["x"]).gmail_send(**kw))
    r = send(to=config.APPROVER_EMAIL, subject=approval.subject(a.date, bid), html=html, text=text,
             attachments=atts)
    b.update({"sent_message_id": r["id"], "thread_id": r["threadId"],
              "sent_at": datetime.now(config.TZ).isoformat()})


def cmd_poll(store, a, platforms=None):
    bid = f"B{a.date.replace('-', '')}"
    applied = approval.poll_gmail(store, bid)
    print(json.dumps(applied, ensure_ascii=False))
    _notify_owner(store, bid, applied)


def _notify_owner(store, bid, applied, send=None):
    """Answer every reply in the approval thread, so a reply is never ignored silently."""
    if not applied:
        return
    b = store.data["batches"][bid]
    send = send or (lambda **kw: __import__("pipeline.google_api", fromlist=["x"]).gmail_send(**kw))
    lines = []
    for e in applied:
        r = e.get("result", "")
        if r.startswith("NO_CHANGE") or r == "NO_MATCH":
            lines.append("ระบบอ่านคำตอบล่าสุดไม่ออก ยังไม่มีคลิปไหนถูกอนุมัติ "
                         "กรุณาตอบเมลนี้ใหม่ โดยพิมพ์คำสั่งไว้บรรทัดแรก (ดูตัวอย่างคำสั่งในเมลแรก)")
        else:
            lines.append("รับคำสั่งแล้ว: " + r.replace("APPROVED", "อนุมัติ").replace("LATE", "เลยเวลาแล้ว")
                         .replace("REJECTED", "ไม่อนุมัติ").replace("REVISE", "ขอแก้"))
    for cid in b["clips"]:
        c = store.clip(cid)
        if c["status"] == "APPROVED":
            lines.append(f"คลิป {c['slot']} ({cid}) จะโพสต์ {config.SLOTS[c['slot']].strftime('%H:%M')} น.")
    text = "\n".join(lines)
    try:
        r = send(to=config.APPROVER_EMAIL, subject=approval.subject(a_date(bid), bid), html=text.replace("\n", "<br>"),
                 text=text, thread_id=b.get("thread_id"), in_reply_to=None)
        b.setdefault("system_message_ids", []).append(r["id"])
    except Exception as ex:          # a failed notice must not block publishing
        store.log("notify_failed", batch=bid, error=str(ex)[:200])


def a_date(bid):
    return f"{bid[1:5]}-{bid[5:7]}-{bid[7:9]}"


def cmd_post_now(store, a, platforms=None):
    """Owner-ordered immediate post of clips that passed QC (e.g. after a missed slot)."""
    from . import facebook_api as fb
    from . import google_api as g
    from . import make_youtube
    ids = [x.strip() for x in a.clip.split(",") if x.strip()]
    for cid in ids:
        c = store.clip(cid)
        if not c.get("files", {}).get("final", "").startswith("gdrive:"):
            print(cid, "no final on Drive"); continue
        mp4 = os.path.join(a.work, cid, "final.mp4")
        g.drive_download(c["files"]["final"][7:], mp4)
        cap = c["caption"]
        if c["status"] != "APPROVED":
            store.set_clip_status(cid, "APPROVED", approved_at=datetime.now(config.TZ).isoformat(), approved_by="owner_post_now")
        for pl in config.PLATFORMS:
            if c.get("posts", {}).get(pl, {}).get("status") in ("PUBLISHED", "SCHEDULED"):
                continue
            try:
                if pl == "youtube":
                    vid = make_youtube.upload(mp4, cap["youtube"]["title"], cap["youtube"]["description"],
                                              cap["youtube"].get("tags", []), None)
                    store.set_post(cid, pl, "PUBLISHED", video_id=vid, url=f"https://www.youtube.com/shorts/{vid}")
                else:
                    vid = fb.start(config.FACEBOOK_PAGE_ID)
                    fb.upload(vid, mp4)
                    fb.finish(config.FACEBOOK_PAGE_ID, vid, cap["facebook"]["description"])
                    ok, st = fb.wait_published(vid)
                    store.set_post(cid, pl, "PUBLISHED" if ok else "PUBLISHING", video_id=vid,
                                   url="https://www.facebook.com" + ((st or {}).get("permalink_url") or ""))
                print(cid, pl, store.clip(cid)["posts"][pl])
            except Exception as ex:
                store.set_post(cid, pl, "FAILED", error=str(ex)[:300])
                print(cid, pl, "FAILED", str(ex)[:300])


def cmd_publish(store, a, platforms=None, native=True):
    platforms = platforms or publisher.RealPlatforms()
    if config.MODE == "live" and not publisher.verify_destinations(platforms, store):
        raise SystemExit("destination check failed - refusing to post")
    b, clips = _clips(store, a.date)
    for c in clips:
        if c["status"] != "APPROVED":
            continue
        mp4 = os.path.join(a.work, c["id"], "final.mp4")
        if not native:
            publisher.wait_until(publisher.slot_dt(a.date, c["slot"]))
        print(c["id"], publisher.publish_clip(store, platforms, c["id"], mp4, native=native))


def cmd_confirm(store, a, platforms=None):
    platforms = platforms or publisher.RealPlatforms()
    b, clips = _clips(store, a.date)
    from . import google_api as g
    for c in clips:
        if c["status"] == "APPROVED":
            print(c["id"], publisher.confirm(store, platforms, c["id"]))
        print(c["id"], cleanup.clean_clip(store, c["id"], drive_delete=g.drive_delete))


def cmd_health(store, a):
    """Daily token check before the 11:10 email: refresh Google tokens, call each
    platform as the brand account. Any failure blocks posting and emails the owner."""
    from . import facebook_api as fb
    from . import google_api as g
    problems = []
    for which in ("MAIL", "YOUTUBE"):
        try:
            g.access_token(which)
        except Exception as e:
            problems.append(f"Google {which} token: {str(e)[:120]}")
    try:
        ch = g.yt_my_channel()
        if not ch or ch["id"] != config.YOUTUBE_CHANNEL_ID:
            problems.append(f"YouTube token is not the brand channel ({ch and ch['id']})")
    except Exception as e:
        problems.append(f"YouTube API: {str(e)[:120]}")
    try:
        pg = fb.page_info(config.FACEBOOK_PAGE_ID)
        if pg.get("id") != config.FACEBOOK_PAGE_ID:
            problems.append(f"Facebook token is not the brand Page ({pg.get('id')})")
    except Exception as e:
        problems.append(f"Facebook Page token: {str(e)[:120]}")
    store.data["health"] = {"at": datetime.now(config.TZ).isoformat(), "ok": not problems, "problems": problems}
    if problems:
        try:
            g.gmail_send(to=config.APPROVER_EMAIL, subject=f"[{config.BRAND}] token/สิทธิ์มีปัญหา - หยุดโพสต์ไว้ก่อน",
                         html="<br>".join(problems), text="\n".join(problems))
        except Exception:
            pass
        print("\n".join(problems))
        store.save()
        sys.exit(3)


def cmd_export_status(store, a):
    """Small public-safe status JSON for the office dashboard (no links, no tokens)."""
    b, clips = _clips(store, a.date)
    out = {"updated": datetime.now(config.TZ).isoformat(), "clips": [
        {"id": c["id"], "title": c.get("caption", {}).get("highlight", c["mechanism"]),
         "desc": c["mechanism"], "slot": config.SLOTS[c["slot"]].strftime("%H:%M"),
         "state": c["status"], "posts": {p: c["posts"][p]["status"] for p in c["posts"]}} for c in clips]}
    json.dump(out, open(os.path.join(a.work, "status.json"), "w"), indent=1)


def bootstrap():
    """One-time: create the private work folder and the state file with the pipeline's
    own token (drive.file scope only reaches files the pipeline itself created)."""
    import requests
    from . import google_api as g
    h = {**g._h(), "Content-Type": "application/json"}
    folder = requests.post("https://www.googleapis.com/drive/v3/files", headers=h,
                           json={"name": "LCR-pipeline", "mimeType": "application/vnd.google-apps.folder"}).json()
    state = requests.post("https://www.googleapis.com/drive/v3/files", headers=h,
                          json={"name": "lcr_state.json", "parents": [folder["id"]], "mimeType": "application/json"}).json()
    print(json.dumps({"LCR_GDRIVE_PREVIEW_FOLDER_ID": folder["id"], "LCR_GDRIVE_STATE_FILE_ID": state["id"]}))


def cmd_status(store, a):
    b, clips = _clips(store, a.date)
    for c in clips:
        print(c["id"], c["slot"], c["status"], {p: c["posts"][p]["status"] for p in c["posts"]})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--date", default=datetime.now(config.TZ).strftime("%Y-%m-%d"))
    ap.add_argument("--work", default="work")
    ap.add_argument("--fallback-timed", action="store_true")
    ap.add_argument("--clip", default="")
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "bootstrap":
        return bootstrap()
    store = Store().load()
    fn = {"plan": cmd_plan, "ingest-qc": cmd_ingest_qc, "send-approval": cmd_send_approval,
          "poll": cmd_poll, "confirm": cmd_confirm, "status": cmd_status,
          "upload-clip": cmd_upload_clip, "post-now": cmd_post_now, "fetch": cmd_fetch, "health": cmd_health,
          "export-status": cmd_export_status}.get(a.cmd)
    if a.cmd == "publish":
        cmd_publish(store, a, native=not a.fallback_timed)
    elif fn:
        fn(store, a)
    else:
        sys.exit(f"unknown command {a.cmd}")
    if a.cmd not in ("upload-clip", "fetch", "status", "export-status") and not a.no_save:
        store.save()


if __name__ == "__main__":
    main()
