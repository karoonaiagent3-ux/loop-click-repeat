"""Meta Reels Publishing API (Graph API v25.0) for a Facebook Page.

Needs a long-lived Page access token (FB_PAGE_TOKEN) from an app user with the
CREATE_CONTENT task on the Page; permissions pages_show_list,
pages_read_engagement, pages_manage_posts.
Flow: start -> upload bytes to rupload -> finish (PUBLISHED or SCHEDULED).
"""
import os
import time

import requests

V = "v25.0"
G = f"https://graph.facebook.com/{V}"


def _tok():
    return os.environ["FB_PAGE_TOKEN"]


def page_info(page_id):
    r = requests.get(f"{G}/{page_id}", params={"fields": "id,name,username,link", "access_token": _tok()},
                     timeout=60)
    r.raise_for_status()
    return r.json()


def start(page_id):
    r = requests.post(f"{G}/{page_id}/video_reels", data={"upload_phase": "start", "access_token": _tok()},
                      timeout=60)
    r.raise_for_status()
    return r.json()["video_id"]


def upload(video_id, path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        r = requests.post(f"https://rupload.facebook.com/video-upload/{V}/{video_id}",
                          headers={"Authorization": f"OAuth {_tok()}", "offset": "0", "file_size": str(size)},
                          data=f, timeout=600)
    r.raise_for_status()
    return r.json()


def finish(page_id, video_id, description, title=None, schedule_unix=None, draft=False):
    data = {"upload_phase": "finish", "video_id": video_id, "description": description,
            "access_token": _tok()}
    if title:
        data["title"] = title
    if draft:                       # private test: reel exists but is not public
        data["video_state"] = "DRAFT"
    elif schedule_unix:
        data["video_state"] = "SCHEDULED"
        data["scheduled_publish_time"] = str(int(schedule_unix))
    else:
        data["video_state"] = "PUBLISHED"
    r = requests.post(f"{G}/{page_id}/video_reels", data=data, timeout=120)
    r.raise_for_status()
    return r.json()


def status(video_id):
    r = requests.get(f"{G}/{video_id}", params={"fields": "status,permalink_url,published,created_time",
                                                 "access_token": _tok()}, timeout=60)
    r.raise_for_status()
    return r.json()


def wait_published(video_id, timeout_s=900, poll=15):
    """Published only when the platform says so - an upload receipt is not enough."""
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout_s:
        last = status(video_id)
        st = last.get("status", {})
        pub = st.get("publishing_phase", {}).get("status")
        vs = st.get("video_status")
        if pub == "complete" and vs in ("ready", "published", None):
            return True, last
        if vs == "error" or pub == "error":
            return False, last
        time.sleep(poll)
    return False, last
