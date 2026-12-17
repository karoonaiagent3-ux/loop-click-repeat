"""Thin REST clients for Gmail, Drive and YouTube Data API v3.

One OAuth client (owner's own Google Cloud project, "In production" status so
refresh tokens don't expire after 7 days). Two refresh tokens:
  GOOGLE_REFRESH_TOKEN_MAIL    - sender mailbox: gmail.send, gmail.readonly, drive.file
  GOOGLE_REFRESH_TOKEN_YOUTUBE - brand channel:  youtube.upload, youtube.readonly
"""
import base64
import json
import mimetypes
import os
import time
from email.message import EmailMessage

import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
_cache = {}


def access_token(which="MAIL"):
    key = f"GOOGLE_REFRESH_TOKEN_{which}"
    if key in _cache and _cache[key][1] > time.time() + 60:
        return _cache[key][0]
    r = requests.post(TOKEN_URL, data={
        "client_id": os.environ["GOOGLE_CLIENT_ID"],
        "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "refresh_token": os.environ[key],
        "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    j = r.json()
    _cache[key] = (j["access_token"], time.time() + j.get("expires_in", 3000))
    return j["access_token"]


def _h(which="MAIL"):
    return {"Authorization": f"Bearer {access_token(which)}"}


# ------------------------------------------------------------------ Gmail
def gmail_send(to, subject, html, text, attachments=(), thread_id=None, in_reply_to=None):
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    for path in attachments:
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        maint, sub = ctype.split("/")
        with open(path, "rb") as f:
            msg.add_attachment(f.read(), maintype=maint, subtype=sub, filename=os.path.basename(path))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    body = {"raw": raw}
    if thread_id:
        body["threadId"] = thread_id
    r = requests.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                      headers=_h(), json=body, timeout=120)
    r.raise_for_status()
    return r.json()          # {id, threadId, labelIds}


def gmail_thread(thread_id):
    r = requests.get(f"https://gmail.googleapis.com/gmail/v1/users/me/threads/{thread_id}",
                     headers=_h(), params={"format": "full"}, timeout=60)
    r.raise_for_status()
    return r.json()


def gmail_search(q):
    r = requests.get("https://gmail.googleapis.com/gmail/v1/users/me/messages",
                     headers=_h(), params={"q": q, "maxResults": 50}, timeout=60)
    r.raise_for_status()
    return r.json().get("messages", [])


def message_parts(msg):
    """-> (headers dict, plain text body)"""
    headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}

    def walk(p):
        if p.get("mimeType") == "text/plain" and p.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "replace")
        for c in p.get("parts", []) or []:
            t = walk(c)
            if t:
                return t
        return ""

    def walk_html(p):
        if p.get("mimeType") == "text/html" and p.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "replace")
        for c in p.get("parts", []) or []:
            t = walk_html(c)
            if t:
                return t
        return ""
    text = walk(msg["payload"])
    if not text.strip():                 # HTML-only replies (e.g. iPhone Mail)
        text = html_to_text(walk_html(msg["payload"]))
    return headers, text


def html_to_text(h):
    """Plain text of an HTML reply, without the quoted original."""
    import html as _html
    import re as _re
    h = _re.split(r"(?i)<blockquote|<div[^>]*class=\"?gmail_quote", h, maxsplit=1)[0]
    h = _re.sub(r"(?is)<(script|style|head)[^>]*>.*?</\1>", "", h)
    h = _re.sub(r"(?i)<br[^>]*>|</?(div|p|li|tr|h\d)(\s[^>]*)?>", "\n", h)
    h = _re.sub(r"<[^>]+>", "", h)
    h = _html.unescape(h).replace("\u200b", "").replace("\ufeff", "")
    return "\n".join(line.strip() for line in h.split("\n")).strip()


# ------------------------------------------------------------------ Drive
def drive_upload(path, name=None, folder_id=None, mime=None):
    meta = {"name": name or os.path.basename(path)}
    if folder_id:
        meta["parents"] = [folder_id]
    mime = mime or mimetypes.guess_type(path)[0] or "application/octet-stream"
    boundary = "lcrboundary"
    with open(path, "rb") as f:
        data = f.read()
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
            f"--{boundary}\r\nContent-Type: {mime}\r\n\r\n").encode() + data + f"\r\n--{boundary}--".encode()
    r = requests.post("https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,webViewLink",
                      headers={**_h(), "Content-Type": f"multipart/related; boundary={boundary}"},
                      data=body, timeout=300)
    r.raise_for_status()
    return r.json()


def drive_share_with(file_id, email):
    """Restricted share: only the approver's Google account, reader, no notification."""
    r = requests.post(f"https://www.googleapis.com/drive/v3/files/{file_id}/permissions",
                      headers=_h(), params={"sendNotificationEmail": "false"},
                      json={"type": "user", "role": "reader", "emailAddress": email}, timeout=60)
    r.raise_for_status()
    return r.json()


def drive_delete(file_id):
    r = requests.delete(f"https://www.googleapis.com/drive/v3/files/{file_id}", headers=_h(), timeout=60)
    if r.status_code not in (204, 404):
        r.raise_for_status()
    # verify
    g = requests.get(f"https://www.googleapis.com/drive/v3/files/{file_id}", headers=_h(), timeout=60)
    return g.status_code == 404


def drive_download_json(file_id):
    m = requests.get(f"https://www.googleapis.com/drive/v3/files/{file_id}",
                     headers=_h(), params={"fields": "version"}, timeout=60)
    m.raise_for_status()
    r = requests.get(f"https://www.googleapis.com/drive/v3/files/{file_id}",
                     headers=_h(), params={"alt": "media"}, timeout=60)
    r.raise_for_status()
    txt = r.text.strip()
    return (json.loads(txt) if txt else None), m.json()["version"]


def drive_upload_json(file_id, data, expect_rev=None):
    if expect_rev is not None:
        m = requests.get(f"https://www.googleapis.com/drive/v3/files/{file_id}",
                         headers=_h(), params={"fields": "version"}, timeout=60)
        m.raise_for_status()
        if m.json()["version"] != expect_rev:
            raise RuntimeError("state conflict: Drive file changed since it was read")
    r = requests.patch(f"https://www.googleapis.com/upload/drive/v3/files/{file_id}?uploadType=media",
                       headers={**_h(), "Content-Type": "application/json"},
                       data=json.dumps(data, ensure_ascii=False, indent=1).encode(), timeout=60)
    r.raise_for_status()


# ------------------------------------------------------------------ YouTube
YT = "https://www.googleapis.com/youtube/v3"


def yt_my_channel():
    r = requests.get(f"{YT}/channels", headers=_h("YOUTUBE"),
                     params={"part": "id,snippet,status", "mine": "true"}, timeout=60)
    r.raise_for_status()
    items = r.json().get("items", [])
    return items[0] if items else None


def yt_upload(path, title, description, tags, privacy="private", publish_at=None):
    """Resumable upload. publish_at (RFC3339 UTC) requires privacy=private and
    only takes effect for audited API projects (unaudited => stays private)."""
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False}
    if publish_at:
        status["publishAt"] = publish_at
    meta = {"snippet": {"title": title[:100], "description": description, "tags": tags, "categoryId": "24"},
            "status": status}
    size = os.path.getsize(path)
    init = requests.post("https://www.googleapis.com/upload/youtube/v3/videos",
                         params={"uploadType": "resumable", "part": "snippet,status"},
                         headers={**_h("YOUTUBE"), "X-Upload-Content-Type": "video/mp4",
                                  "X-Upload-Content-Length": str(size)},
                         json=meta, timeout=60)
    init.raise_for_status()
    url = init.headers["Location"]
    with open(path, "rb") as f:
        r = requests.put(url, data=f, headers={"Content-Type": "video/mp4"}, timeout=600)
    r.raise_for_status()
    return r.json()          # video resource with id


def yt_video_status(video_id):
    r = requests.get(f"{YT}/videos", headers=_h("YOUTUBE"),
                     params={"part": "status,processingDetails,snippet", "id": video_id}, timeout=60)
    r.raise_for_status()
    items = r.json().get("items", [])
    return items[0] if items else None


def yt_find_by_tag(marker):
    """Before re-uploading after a timeout, look for a video already carrying our idempotency marker."""
    r = requests.get(f"{YT}/search", headers=_h("YOUTUBE"),
                     params={"part": "id,snippet", "forMine": "true", "type": "video", "q": marker,
                             "maxResults": 5}, timeout=60)
    if r.status_code != 200:
        return None
    for it in r.json().get("items", []):
        if marker in it["snippet"].get("description", "") or marker in it["snippet"].get("title", ""):
            return it["id"]["videoId"]
    return None


def drive_download(file_id, path):
    r = requests.get(f"https://www.googleapis.com/drive/v3/files/{file_id}", headers=_h(),
                     params={"alt": "media"}, timeout=600, stream=True)
    r.raise_for_status()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    return path
