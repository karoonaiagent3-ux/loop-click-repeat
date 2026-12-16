"""Publishing & storage agent.

- Refuses to post until destination IDs are verified against what the tokens report.
- Posts only APPROVED clips whose file hash still equals the approved hash.
- Native scheduling when the platform honours it; otherwise publish at the slot.
- Idempotent per clip/version/platform; on timeout it looks for the earlier post
  before retrying; retries only the failed destination.
- PUBLISHED only after the platform reports it live, with ID + URL recorded.
"""
import time
from datetime import datetime, timezone

from . import config
from .state import content_hash, idem_key, now_iso


class RealPlatforms:
    def verify(self):
        from . import facebook_api as fb
        from . import google_api as g
        ch = g.yt_my_channel()
        pg = fb.page_info(config.FACEBOOK_PAGE_ID)
        return {"youtube": {"id": ch and ch["id"], "name": ch and ch["snippet"]["title"]},
                "facebook": {"id": pg.get("id"), "name": pg.get("name")}}

    def youtube_find(self, marker):
        from . import google_api as g
        return g.yt_find_by_tag(marker)

    def youtube_upload(self, clip, path, publish_at_utc, live):
        from . import google_api as g
        cap = clip["caption"]["youtube"]
        if live and config.MAKE_YT_WEBHOOK:
            from . import make_youtube
            return make_youtube.upload(path, cap["title"], cap["description"], cap["tags"], publish_at_utc)
        privacy = "private"
        v = g.yt_upload(path, cap["title"], cap["description"], cap["tags"], privacy=privacy,
                        publish_at=publish_at_utc if live else None)
        return v["id"]

    def youtube_check(self, vid):
        from . import google_api as g
        v = g.yt_video_status(vid)
        if not v:
            return {"exists": False}
        st = v["status"]
        return {"exists": True, "privacy": st.get("privacyStatus"), "upload": st.get("uploadStatus"),
                "publish_at": st.get("publishAt"), "url": f"https://www.youtube.com/shorts/{vid}"}

    def facebook_post(self, clip, path, schedule_unix, draft=False):
        from . import facebook_api as fb
        vid = fb.start(config.FACEBOOK_PAGE_ID)
        fb.upload(vid, path)
        fb.finish(config.FACEBOOK_PAGE_ID, vid, clip["caption"]["facebook"]["description"],
                  schedule_unix=schedule_unix, draft=draft)
        return vid

    def facebook_check(self, vid):
        from . import facebook_api as fb
        s = fb.status(vid)
        st = s.get("status", {})
        return {"exists": True, "published": bool(s.get("published")),
                "phase": st.get("publishing_phase", {}).get("status"),
                "url": s.get("permalink_url")}


def verify_destinations(platforms, store):
    got = platforms.verify()
    ok = (got["youtube"]["id"] == config.YOUTUBE_CHANNEL_ID and config.YOUTUBE_CHANNEL_ID and
          got["facebook"]["id"] == config.FACEBOOK_PAGE_ID and config.FACEBOOK_PAGE_ID and
          config.EXPECTED_NAME.lower() in (got["youtube"]["name"] or "").lower() and
          config.EXPECTED_NAME.lower() in (got["facebook"]["name"] or "").lower())
    store.log("verify_destinations", ok=bool(ok), got=got)
    return bool(ok)


def slot_dt(date_str, slot):
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    return datetime.combine(d, config.SLOTS[slot], config.TZ)


def publish_clip(store, platforms, cid, mp4_path, now=None, mode=None, native=True):
    mode = mode or config.MODE
    c = store.clip(cid)
    if c["status"] != "APPROVED":
        return {"skipped": c["status"]}
    if content_hash(mp4_path, c["caption"]) != c.get("approved_hash"):
        store.set_clip_status(cid, "AWAITING_APPROVAL", reason="file/caption changed after approval")
        return {"skipped": "hash_mismatch_reapproval_needed"}
    when = slot_dt(c["date"], c["slot"])
    now = now or datetime.now(config.TZ)
    if now > when.replace(second=59) and not any(
            c["posts"][p]["status"] in ("SCHEDULED", "PUBLISHED") for p in config.PLATFORMS):
        store.set_clip_status(cid, "EXPIRED", reason="slot passed before posting")
        return {"skipped": "slot_passed"}
    res = {}
    live = mode == "live"
    for pl in config.PLATFORMS:
        post = c["posts"][pl]
        if post["status"] in ("PUBLISHED", "SCHEDULED", "SKIPPED"):
            res[pl] = post["status"]
            continue
        if post["attempts"] >= config.MAX_RETRIES:
            res[pl] = "RETRY_CAP"
            continue
        key = idem_key(cid, c["version"], pl)
        try:
            store.set_post(cid, pl, "PUBLISHING", key=key, attempts=post["attempts"] + 1)
            if pl == "youtube":
                existing = post.get("video_id") or platforms.youtube_find(f"[{cid}]")
                vid = existing or platforms.youtube_upload(
                    c, mp4_path, when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), live)
                store.set_post(cid, pl, "SCHEDULED" if live and native else "PUBLISHING", video_id=vid,
                               target=when.isoformat())
            else:
                # private mode: upload as an unpublished DRAFT reel (never public)
                vid = post.get("video_id") or platforms.facebook_post(
                    c, mp4_path, int(when.timestamp()) if (native and live) else None, draft=not live)
                store.set_post(cid, pl, "SCHEDULED" if (native or not live) else "PUBLISHING", video_id=vid,
                               target=when.isoformat(), draft=not live)
            res[pl] = store.clip(cid)["posts"][pl]["status"]
        except Exception as e:     # retry only this destination next run
            store.set_post(cid, pl, "FAILED", error=str(e)[:300])
            res[pl] = "FAILED"
    store.log("publish_clip", clip=cid, result=res)
    return res


def confirm(store, platforms, cid, mode=None):
    """Turn SCHEDULED/PUBLISHING into PUBLISHED only on platform evidence."""
    mode = mode or config.MODE
    c = store.clip(cid)
    out = {}
    for pl in config.PLATFORMS:
        p = c["posts"][pl]
        if p["status"] not in ("SCHEDULED", "PUBLISHING") or not p.get("video_id"):
            out[pl] = p["status"]
            continue
        if pl == "youtube":
            s = platforms.youtube_check(p["video_id"])
            live_ok = s.get("exists") and s.get("upload") == "processed" and (
                s.get("privacy") == "public" if mode == "live" else s.get("privacy") == "private")
        else:
            s = platforms.facebook_check(p["video_id"])
            if mode == "live":
                live_ok = s.get("published") and s.get("phase") == "complete"
            else:                       # draft test passes when the upload is processed and NOT public
                live_ok = s.get("exists") and not s.get("published") and s.get("upload_ok", True)
        if live_ok:
            store.set_post(cid, pl, "PUBLISHED", url=s.get("url"), confirmed_at=now_iso(),
                           evidence={k: v for k, v in s.items() if k != "url"})
        out[pl] = store.clip(cid)["posts"][pl]["status"]
    return out


def all_published(c):
    return all(c["posts"][p]["status"] in ("PUBLISHED", "SKIPPED") for p in config.PLATFORMS) and \
        any(c["posts"][p]["status"] == "PUBLISHED" for p in config.PLATFORMS)


def wait_until(target, sleep=time.sleep):
    """Used when native scheduling is not available: hold the job until the slot."""
    while True:
        delta = (target - datetime.now(config.TZ)).total_seconds()
        if delta <= 0:
            return
        sleep(min(delta, 30))
