"""Post one rendered clip right now, publicly, to the Facebook Page (Reels API)
and to YouTube (through the Make scenario). Used for owner-approved one-off
posts such as the design samples; the daily flow goes through the publisher.

usage: python scripts/post_now.py MP4 --title T --desc D [--platforms youtube,facebook]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import config, facebook_api as fb, make_youtube  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mp4")
    ap.add_argument("--title", required=True)
    ap.add_argument("--desc", required=True)
    ap.add_argument("--platforms", default="youtube,facebook")
    a = ap.parse_args()
    out = {}
    for pl in a.platforms.split(","):
        try:
            if pl == "youtube":
                vid = make_youtube.upload(a.mp4, a.title, a.desc, [], None)
                out[pl] = {"id": vid, "url": f"https://www.youtube.com/shorts/{vid}"}
            elif pl == "facebook":
                vid = fb.start(config.FACEBOOK_PAGE_ID)
                fb.upload(vid, a.mp4)
                fb.finish(config.FACEBOOK_PAGE_ID, vid, a.desc, title=a.title)
                st = fb.wait_published(vid)
                out[pl] = {"id": vid, "status": st}
        except Exception as e:      # report and continue with the other platform
            out[pl] = {"error": str(e)[:300]}
    print(json.dumps(out, indent=1, default=str))
    sys.exit(0 if all("error" not in v for v in out.values()) else 1)


if __name__ == "__main__":
    main()
