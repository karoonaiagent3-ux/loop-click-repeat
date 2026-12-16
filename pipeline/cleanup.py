"""Delete a clip's working files once it is fully published (or closed).
Only deletes files the system itself created and listed in clip['files']."""
import os

from .publisher import all_published
from .state import now_iso

CLOSED = ("REJECTED", "EXPIRED", "QC_FAILED", "REVISE_REQUESTED")


def eligible(c):
    if c["status"] == "CLEANED":
        return False
    if c["status"] in CLOSED:
        return True
    if c["status"] == "APPROVED":
        posts = [c["posts"][p]["status"] for p in c["posts"]]
        if "PUBLISHED" in posts and "FAILED" in posts:
            return False           # one side live, other failing: keep files for recovery
        return all_published(c)
    return False


def clean_clip(store, cid, drive_delete=None):
    c = store.clip(cid)
    if not eligible(c):
        return {"cleaned": False, "status": c["status"]}
    results = {}
    for kind, ref in sorted(c.get("files", {}).items()):
        if ref.startswith("gdrive:"):
            ok = drive_delete(ref[7:]) if drive_delete else False
        else:
            if os.path.isdir(ref):
                for root, dirs, files in os.walk(ref, topdown=False):
                    for f in files:
                        os.remove(os.path.join(root, f))
                    for d in dirs:
                        os.rmdir(os.path.join(root, d))
                os.rmdir(ref)
            elif os.path.exists(ref):
                os.remove(ref)
            ok = not os.path.exists(ref)
        results[kind] = ok
    if all(results.values()):
        store.set_clip_status(cid, "CLEANED", cleaned_at=now_iso(), cleanup=results)
    else:
        store.log("cleanup_incomplete", clip=cid, results=results)
    return {"cleaned": all(results.values()), "results": results}
