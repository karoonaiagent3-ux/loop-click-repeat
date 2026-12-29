"""End-to-end simulation of one day with fake platforms and a fake mailbox.

Covers: QC gating, partial approval, duplicate reply, auto-reply, spoofed
sender, ambiguous reply, late approval, revise, re-approval after a file change,
one destination failing then retried alone, timeout recovery without a double
post, platform-confirmed publish, cleanup only after both platforms are live.
"""
import json
import os
from datetime import datetime

import pytest

from pipeline import approval, approval_parser as ap, cleanup, config, publisher
from pipeline.main import cmd_ingest_qc, cmd_plan, cmd_send_approval
from pipeline.state import Store

DATE = "2026-12-17"
APPROVER = "approver@example.com"
GOOD_AUTH = "mx.google.com; dkim=pass header.i=@example.com; spf=pass; dmarc=pass header.from=example.com"


# --------------------------------------------------------------- parser
@pytest.mark.parametrize("body,action,clips", [
    ("APPROVE ALL", "APPROVE", [1, 2, 3]),
    ("อนุมัติทั้งหมด", "APPROVE", [1, 2, 3]),
    ("approve 1,3", "APPROVE", [1, 3]),
    ("อนุมัติ 1,3", "APPROVE", [1, 3]),
    ("REJECT ALL", "REJECT", [1, 2, 3]),
    ("ไม่อนุมัติทั้งหมด", "REJECT", [1, 2, 3]),
    ("REVISE 2: make it brighter", "REVISE", [2]),
    ("ok", "AMBIGUOUS", []),
    ("APPROVE 4", "AMBIGUOUS", []),
    ("approve all\nreject all", "AMBIGUOUS", []),
    ("I might approve later", "AMBIGUOUS", []),
    ("APPROVE 1,3\n\nOn Tue, 16 Dec 2026 at 11:10 LCR <x@y> wrote:\n> APPROVE ALL", "APPROVE", [1, 3]),
    ("APPROVE 1\n--\nOwner\nsent with love", "APPROVE", [1]),
    ("APPROVE 1\nREVISE 2: slower camera", "MIXED", [1, 2]),
])
def test_parser(body, action, clips):
    r = ap.parse(body)
    assert r["action"] == action
    assert r["clips"] == clips


def test_auto_reply_and_sender():
    assert ap.is_auto_reply({"Auto-Submitted": "auto-replied", "Subject": "x"})
    assert ap.is_auto_reply({"Subject": "Automatic reply: away"})
    assert not ap.is_auto_reply({"Subject": "Re: [Loop Click Repeat]"})
    assert ap.sender_ok("Owner <Approver@Example.com>", APPROVER)
    assert not ap.sender_ok("Evil <approver@example.com.evil.io>", APPROVER)


# --------------------------------------------------------------- fakes
class FakePlatforms:
    def __init__(self):
        self.yt, self.fb = {}, {}
        self.fail_fb = 0
        self.timeout_yt_once = False
        self.uploads = {"youtube": 0, "facebook": 0}

    def verify(self):
        return {"youtube": {"id": "UC_TEST", "name": "Loop Click Repeat"},
                "facebook": {"id": "PAGE_TEST", "name": "Loop Click Repeat"}}

    def youtube_find(self, marker):
        for vid, v in self.yt.items():
            if marker in v["desc"]:
                return vid
        return None

    def youtube_upload(self, clip, path, publish_at, live):
        self.uploads["youtube"] += 1
        vid = f"yt{len(self.yt) + 1}"
        self.yt[vid] = {"desc": clip["caption"]["youtube"]["description"], "privacy": "private",
                        "publish_at": publish_at}
        if self.timeout_yt_once:            # upload landed, but our client timed out
            self.timeout_yt_once = False
            raise TimeoutError("read timeout")
        return vid

    def youtube_check(self, vid):
        v = self.yt.get(vid)
        return {"exists": bool(v), "privacy": v and v["privacy"], "upload": "processed",
                "url": f"https://www.youtube.com/shorts/{vid}"}

    def facebook_post(self, clip, path, schedule_unix, draft=False):
        self.uploads["facebook"] += 1
        if self.fail_fb:
            self.fail_fb -= 1
            raise RuntimeError("fb 500")
        vid = f"fb{len(self.fb) + 1}"
        self.fb[vid] = {"published": False, "at": schedule_unix, "draft": draft}
        return vid

    def facebook_check(self, vid):
        v = self.fb[vid]
        return {"exists": True, "published": v["published"], "phase": "complete" if v["published"] else "scheduled",
                "url": f"https://facebook.com/reel/{vid}"}


def make_clip_files(work, cid, passed=True):
    d = os.path.join(work, cid)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "final.mp4"), "wb").write(os.urandom(2048))
    open(os.path.join(d, "preview_3x.mp4"), "wb").write(os.urandom(512))
    json.dump({"pass": passed, "checks": {"x": passed}, "probe": {"duration": 8.0}, "dhash": ["0" * 64]},
              open(os.path.join(d, "qc.json"), "w"))


class A:
    def __init__(self, work):
        self.date, self.work, self.clip = DATE, work, ""


def reply(mid, body, thread="T1", sender=APPROVER, auth=GOOD_AUTH, extra=None, bid="B20261217"):
    h = {"From": f"Owner <{sender}>", "Subject": f"Re: [Loop Click Repeat] ขออนุมัติ 3 คลิป | {DATE} | {bid}",
         "Authentication-Results": auth, "X-LCR-Thread": thread}
    h.update(extra or {})
    return (mid, h, body)


@pytest.fixture
def day(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "APPROVER_EMAIL", APPROVER)
    monkeypatch.setattr(config, "YOUTUBE_CHANNEL_ID", "UC_TEST")
    monkeypatch.setattr(config, "FACEBOOK_PAGE_ID", "PAGE_TEST")
    work = str(tmp_path / "work")
    store = Store("local", str(tmp_path / "state.json")).load()
    a = A(work)
    cmd_plan(store, a)
    ids = store.data["batches"]["B20261217"]["clips"]
    assert len(ids) == 3
    # clip 2 fails QC
    for i, cid in enumerate(ids):
        make_clip_files(work, cid, passed=(i != 1))
    cmd_ingest_qc(store, a, upload=False)
    sent = {}

    def fake_send(**kw):
        sent.update(kw)
        return {"id": "M0", "threadId": "T1"}
    cmd_send_approval(store, a, send=fake_send)
    store.save()
    return store, a, ids, sent


def test_full_day(day):
    store, a, ids, sent = day
    c1, c2, c3 = ids
    # QC gate: only 2 clips in the email, with the real count stated
    assert "QC ผ่าน 2 จาก 3" in sent["html"]
    assert len(sent["attachments"]) == 2
    assert sent["subject"] == f"[Loop Click Repeat] ขออนุมัติ 3 คลิป | {DATE} | B20261217"
    assert store.clip(c2)["status"] == "QC_FAILED"

    t_morning = datetime(2026, 12, 17, 12, 0, tzinfo=config.TZ)
    msgs = [
        reply("R1", "Out of office", extra={"Auto-Submitted": "auto-replied"}),
        reply("R2", "APPROVE ALL", sender="attacker@example.org"),
        reply("R3", "APPROVE ALL", auth="mx.google.com; dkim=fail; dmarc=fail header.from=example.com"),
        reply("R4", "looks nice, approve?"),
        reply("R5", "APPROVE 1\n\nOn Wed wrote:\n> APPROVE ALL"),
    ]
    approval.process_replies(store, "B20261217", msgs, now=t_morning)
    log = {e["message_id"]: e["result"] for e in store.data["approval_log"]}
    assert log == {"R1": "IGNORED_AUTO_REPLY", "R2": "IGNORED_SENDER", "R3": "IGNORED_SENDER",
                   "R4": "NO_CHANGE_AMBIGUOUS", "R5": "1:APPROVED"}
    assert store.clip(c1)["status"] == "APPROVED"
    assert store.clip(c3)["status"] == "AWAITING_APPROVAL"

    # duplicate delivery of the same message is ignored
    approval.process_replies(store, "B20261217", msgs, now=t_morning)
    assert len(store.data["approval_log"]) == 5

    # clip 3 approved after its slot (19:21) -> expired, not posted
    late = datetime(2026, 12, 17, 19, 30, tzinfo=config.TZ)
    approval.process_replies(store, "B20261217", [reply("R6", "APPROVE 3")], now=late)
    assert store.clip(c3)["status"] == "EXPIRED"

    # publish clip 1 in live mode: Facebook fails once, YouTube times out after landing
    fp = FakePlatforms()
    fp.fail_fb = 1
    fp.timeout_yt_once = True
    assert publisher.verify_destinations(fp, store)
    mp4 = os.path.join(a.work, c1, "final.mp4")
    now = datetime(2026, 12, 17, 12, 5, tzinfo=config.TZ)
    r = publisher.publish_clip(store, fp, c1, mp4, now=now, mode="live")
    assert r == {"youtube": "FAILED", "facebook": "FAILED"}
    # retry: YouTube finds the earlier upload by marker (no double upload); FB retried alone
    r = publisher.publish_clip(store, fp, c1, mp4, now=now, mode="live")
    assert r == {"youtube": "SCHEDULED", "facebook": "SCHEDULED"}
    assert fp.uploads == {"youtube": 1, "facebook": 2}
    assert len(fp.yt) == 1
    # a third run does nothing (idempotent)
    publisher.publish_clip(store, fp, c1, mp4, now=now, mode="live")
    assert fp.uploads == {"youtube": 1, "facebook": 2}

    # YouTube goes public at the slot, Facebook not yet -> not cleaned, files kept
    fp.yt["yt1"]["privacy"] = "public"
    publisher.confirm(store, fp, c1, mode="live")
    posts = store.clip(c1)["posts"]
    assert posts["youtube"]["status"] == "PUBLISHED" and posts["facebook"]["status"] == "SCHEDULED"
    assert posts["youtube"]["url"].endswith("/yt1")
    assert cleanup.clean_clip(store, c1)["cleaned"] is False
    assert os.path.exists(mp4)

    # Facebook live -> both published -> cleanup deletes and verifies
    fp.fb["fb1"]["published"] = True
    publisher.confirm(store, fp, c1, mode="live")
    res = cleanup.clean_clip(store, c1)
    assert res["cleaned"] and not os.path.exists(os.path.join(a.work, c1))
    assert store.clip(c1)["status"] == "CLEANED"
    # rejected / expired / QC-failed clips get cleaned when the day closes
    for cid in (c2, c3):
        assert cleanup.clean_clip(store, cid)["cleaned"]
    store.save()


def test_file_change_after_approval_needs_reapproval(day):
    store, a, ids, _ = day
    c1 = ids[0]
    approval.process_replies(store, "B20261217", [reply("R1", "APPROVE ALL")],
                             now=datetime(2026, 12, 17, 12, 0, tzinfo=config.TZ))
    mp4 = os.path.join(a.work, c1, "final.mp4")
    open(mp4, "ab").write(b"tamper")
    r = publisher.publish_clip(store, FakePlatforms(), c1, mp4,
                               now=datetime(2026, 12, 17, 12, 5, tzinfo=config.TZ), mode="live")
    assert r == {"skipped": "hash_mismatch_reapproval_needed"}
    assert store.clip(c1)["status"] == "AWAITING_APPROVAL"


def test_revise_and_reject(day):
    store, a, ids, _ = day
    approval.process_replies(store, "B20261217", [reply("R1", "REVISE 1: slower drop\nREJECT 3")],
                             now=datetime(2026, 12, 17, 12, 0, tzinfo=config.TZ))
    assert store.clip(ids[0])["status"] == "REVISE_REQUESTED"
    assert store.clip(ids[0])["revise_note"] == "slower drop"
    assert store.clip(ids[2])["status"] == "REJECTED"


def test_wrong_batch_ignored(day):
    store, a, ids, _ = day
    approval.process_replies(store, "B20261217", [reply("R1", "APPROVE ALL", bid="B20261201")],
                             now=datetime(2026, 12, 17, 12, 0, tzinfo=config.TZ))
    assert store.data["approval_log"][-1]["result"] == "IGNORED_WRONG_BATCH"


def test_private_mode_skips_facebook(day):
    store, a, ids, _ = day
    approval.process_replies(store, "B20261217", [reply("R1", "APPROVE 1")],
                             now=datetime(2026, 12, 17, 12, 0, tzinfo=config.TZ))
    fp = FakePlatforms()
    r = publisher.publish_clip(store, fp, ids[0], os.path.join(a.work, ids[0], "final.mp4"),
                               now=datetime(2026, 12, 17, 12, 5, tzinfo=config.TZ), mode="private")
    assert r["facebook"] == "SCHEDULED" and fp.fb["fb1"]["draft"] is True and fp.fb["fb1"]["at"] is None
    assert fp.yt["yt1"]["privacy"] == "private"
    out = publisher.confirm(store, fp, ids[0], mode="private")
    assert out == {"youtube": "PUBLISHED", "facebook": "PUBLISHED"}   # private-mode evidence only
    assert cleanup.clean_clip(store, ids[0])["cleaned"]


def test_same_mailbox_approver(day, monkeypatch):
    """Owner approves from the same Gmail account that sent the email."""
    store, a, ids, _ = day
    monkeypatch.setattr(config, "SENDER_EMAIL", APPROVER)
    now = datetime(2026, 12, 17, 12, 0, tzinfo=config.TZ)
    msgs = [
        reply("M0", "APPROVE ALL", extra={"X-LCR-Labels": "SENT"}),            # our own email: skipped
        reply("S1", "APPROVE ALL", auth="", extra={"X-LCR-Labels": "INBOX"}),  # spoofed From, delivered from outside
        reply("S2", "APPROVE 3", auth="", extra={"X-LCR-Labels": "SENT,INBOX"}),
    ]
    approval.process_replies(store, "B20261217", msgs, now=now)
    log = {e["message_id"]: e["result"] for e in store.data["approval_log"]}
    assert log == {"S1": "IGNORED_SENDER", "S2": "3:APPROVED"}
    assert store.clip(ids[2])["status"] == "APPROVED"


def test_destination_mismatch_blocks(day, monkeypatch):
    store, *_ = day
    monkeypatch.setattr(config, "YOUTUBE_CHANNEL_ID", "UC_OTHER_CHANNEL")
    assert not publisher.verify_destinations(FakePlatforms(), store)


def test_originality_no_repeat():
    from pipeline import concept_agent as ca
    hist = []
    for day_n in range(10):
        plan = ca.plan_day(f"2027-01-{day_n + 1:02d}", hist)
        for c in plan:
            if "fingerprint" in c:
                for h in hist:
                    assert ca.distance(c["fingerprint"], h) >= 4
                hist.append(c["fingerprint"])


def test_all_durations_are_loop_safe():
    from pipeline import concept_agent as ca
    for mech, lib in ca.LIBRARY.items():
        for T in lib["durations"]:
            assert ca.loop_safe(T), (mech, T)
            assert 6 <= T <= 16


def test_story_stages_are_planned_first_and_can_be_captioned():
    from pipeline import captions, concept_agent as ca
    hist = []
    for batch, date in ((1, "2026-12-30"), (2, "2026-12-31")):
        day = ca.plan_day(date, hist)
        assert {c["mechanism"] for c in day} == {mm for mm, lib in ca.LIBRARY.items() if lib.get("story") == batch}
        hist += [c["fingerprint"] for c in day]
    for c in ca.plan_day("2026-12-30", []) + day:
        cap = captions.make({**c, "id": "X"}, seed="X")
        assert "?" in cap["youtube"]["title"]
