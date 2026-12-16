"""Static configuration. Secrets come only from environment variables
(GitHub Actions encrypted secrets in production)."""
import os
from datetime import time, timedelta, timezone

TZ = timezone(timedelta(hours=7))          # Asia/Bangkok, no DST
BRAND = "Loop Click Repeat"
TAGLINE = "The End Is the Beginning."
APPROVER_EMAIL = os.environ.get("LCR_APPROVER_EMAIL", "approver@example.com")   # real value: GitHub secret
SENDER_EMAIL = os.environ.get("LCR_SENDER_EMAIL", "sender@example.com")

APPROVAL_SEND_AT = time(11, 10)
SLOTS = {1: time(18, 35), 2: time(18, 58), 3: time(19, 21)}
CLIPS_PER_DAY = 3
DURATION_RANGE = (6.0, 12.0)

PLATFORMS = ("youtube", "facebook")

# Verified destination IDs. The publisher refuses to run while these are empty
# or do not match what the tokens report (see publisher.verify_destinations).
YOUTUBE_CHANNEL_ID = os.environ.get("LCR_YOUTUBE_CHANNEL_ID", "")
FACEBOOK_PAGE_ID = os.environ.get("LCR_FACEBOOK_PAGE_ID", "")
EXPECTED_NAME = BRAND

# Live posting is off until every gate in docs/OWNER_CHECKLIST.md passes.
# "private": YouTube uploads stay private, Facebook reels are uploaded as DRAFT
#            (never public) - the end-to-end test mode.
# "live":    real scheduled posts after email approval.
MODE = os.environ.get("LCR_MODE", "private")

MAX_RETRIES = 4
STATE_BACKEND = os.environ.get("LCR_STATE_BACKEND", "local")   # local | gdrive
STATE_PATH = os.environ.get("LCR_STATE_PATH", "state/state.json")
GDRIVE_STATE_FILE_ID = os.environ.get("LCR_GDRIVE_STATE_FILE_ID", "")
GDRIVE_PREVIEW_FOLDER_ID = os.environ.get("LCR_GDRIVE_PREVIEW_FOLDER_ID", "")

# YouTube public uploads go through a Make.com scenario (Make's YouTube app is
# Google-verified, so no API audit is needed). Custom webhook URL = secret.
MAKE_YT_WEBHOOK = os.environ.get("LCR_MAKE_YT_WEBHOOK", "")
MAKE_MAX_BYTES = int(os.environ.get("LCR_MAKE_MAX_BYTES", str(5 * 1024 * 1024)))   # Make free plan file cap
