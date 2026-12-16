"""Public YouTube uploads through a Make.com scenario.

Our own Google Cloud project is unaudited, so the YouTube API locks its uploads
to private. Make's YouTube app is verified, so the scenario
  Custom webhook -> YouTube "Upload a Video" -> Webhook response
can publish. The webhook gets the mp4 as multipart form data and answers with
the new video ID. Make's free plan caps files at 5 MB, so the clip is re-encoded
to fit (an 8 s clip at ~4 Mbit/s still looks clean).
"""
import json
import os
import subprocess
import tempfile

import requests

from . import config


def fit_for_make(path, max_bytes=None):
    max_bytes = max_bytes or config.MAKE_MAX_BYTES
    if os.path.getsize(path) <= max_bytes:
        return path
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).decode().strip())
    out = os.path.join(tempfile.mkdtemp(prefix="lcr_make_"), "yt.mp4")
    audio_k = 128
    for safety in (0.90, 0.80, 0.70):
        video_k = int(max_bytes * 8 * safety / dur / 1000) - audio_k
        log = os.path.join(os.path.dirname(out), "pass")
        base = ["ffmpeg", "-y", "-v", "error", "-i", path, "-c:v", "libx264", "-preset", "slow",
                "-b:v", f"{video_k}k", "-pix_fmt", "yuv420p", "-passlogfile", log]
        subprocess.run(base + ["-pass", "1", "-an", "-f", "mp4", os.devnull], check=True)
        subprocess.run(base + ["-pass", "2", "-c:a", "aac", "-b:a", f"{audio_k}k",
                               "-movflags", "+faststart", out], check=True)
        if os.path.getsize(out) <= max_bytes:
            return out
    raise RuntimeError("could not fit clip under Make file limit")


def upload(path, title, description, tags, publish_at_utc=None, url=None):
    url = url or config.MAKE_YT_WEBHOOK
    small = fit_for_make(path)
    if not publish_at_utc:          # a past date makes Make publish immediately
        from datetime import datetime, timedelta, timezone
        publish_at_utc = (datetime.now(timezone.utc) - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = {"title": title[:100], "description": description, "tags": ",".join(tags or []),
            "publish_at": publish_at_utc}
    with open(small, "rb") as f:
        r = requests.post(url, data=data, files={"file": ("clip.mp4", f, "video/mp4")}, timeout=300)
    r.raise_for_status()
    try:
        body = r.json()
        vid = body.get("id") or body.get("video_id")
    except (ValueError, json.JSONDecodeError):
        vid = r.text.strip()
    if not vid or len(vid) > 20 or " " in vid:
        raise RuntimeError(f"Make webhook returned no video id: {r.text[:200]}")
    return vid
