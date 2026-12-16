"""Hold the job until HH:MM Asia/Bangkok today (no-op if already past)."""
import sys, time
from datetime import datetime, timedelta, timezone
tz = timezone(timedelta(hours=7))
h, m = map(int, sys.argv[1].split(":"))
now = datetime.now(tz)
target = now.replace(hour=h, minute=m, second=0, microsecond=0)
while (d := (target - datetime.now(tz)).total_seconds()) > 0:
    time.sleep(min(d, 20))
print("released at", datetime.now(tz).isoformat(), "target", target.isoformat())
