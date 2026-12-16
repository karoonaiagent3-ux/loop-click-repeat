"""Cloud state queue: one JSON document holding batches, clips, per-platform
post records, approval log and processed message ids.

Backends: local file (tests / CI artifact) or a Google Drive file (production).
Writers are serialised by the GitHub Actions `concurrency: lcr-state` group,
and every write is checked against the revision we read (optimistic lock).

Per clip/version/platform status:
  RENDERED -> QC_PASSED | QC_FAILED -> AWAITING_APPROVAL -> APPROVED | REJECTED | EXPIRED
  APPROVED -> SCHEDULED -> PUBLISHING -> PUBLISHED  (or FAILED, retried)
  clip-level CLEANED once every platform is PUBLISHED (or the clip was closed).
"""
import copy
import hashlib
import json
import os
from datetime import datetime

from . import config

CLIP_STATES = {"PLANNED", "RENDERED", "QC_PASSED", "QC_FAILED", "AWAITING_APPROVAL", "APPROVED",
               "REJECTED", "EXPIRED", "REVISE_REQUESTED", "CLEANED"}
POST_STATES = {"PENDING", "SCHEDULED", "PUBLISHING", "PUBLISHED", "FAILED", "SKIPPED"}

ALLOWED = {
    "PLANNED": {"RENDERED", "QC_FAILED"},
    "RENDERED": {"QC_PASSED", "QC_FAILED"},
    "QC_FAILED": {"PLANNED", "CLEANED"},
    "QC_PASSED": {"AWAITING_APPROVAL", "CLEANED"},
    "AWAITING_APPROVAL": {"APPROVED", "REJECTED", "EXPIRED", "REVISE_REQUESTED"},
    "REVISE_REQUESTED": {"PLANNED", "CLEANED"},
    "APPROVED": {"EXPIRED", "CLEANED", "AWAITING_APPROVAL"},
    "REJECTED": {"CLEANED"},
    "EXPIRED": {"CLEANED"},
    "CLEANED": set(),
}


def now_iso():
    return datetime.now(config.TZ).isoformat(timespec="seconds")


def content_hash(mp4_path, caption):
    """Approval is bound to the exact file bytes + publish text."""
    h = hashlib.sha256()
    with open(mp4_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    h.update(json.dumps(caption, sort_keys=True).encode())
    return h.hexdigest()[:16]


def idem_key(clip_id, version, platform):
    return f"{clip_id}:v{version}:{platform}"


class Store:
    def __init__(self, backend=None, path=None):
        self.backend = backend or config.STATE_BACKEND
        self.path = path or config.STATE_PATH
        self.rev = None
        self.data = None

    # ---- backends ----
    def load(self):
        if self.backend == "local":
            if os.path.exists(self.path):
                self.data = json.load(open(self.path))
            else:
                self.data = empty()
        else:
            from .google_api import drive_download_json
            self.data, self.rev = drive_download_json(config.GDRIVE_STATE_FILE_ID)
            self.data = self.data or empty()
        self._loaded_rev = self.data.get("rev", 0)
        return self

    def save(self):
        self.data["rev"] = self._loaded_rev + 1
        self.data["updated_at"] = now_iso()
        if self.backend == "local":
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            if os.path.exists(self.path):
                on_disk = json.load(open(self.path)).get("rev", 0)
                if on_disk != self._loaded_rev:
                    raise RuntimeError(f"state conflict: disk rev {on_disk} != loaded {self._loaded_rev}")
            tmp = self.path + ".tmp"
            json.dump(self.data, open(tmp, "w"), indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)
        else:
            from .google_api import drive_upload_json
            drive_upload_json(config.GDRIVE_STATE_FILE_ID, self.data, expect_rev=self.rev)
        self._loaded_rev = self.data["rev"]

    # ---- helpers ----
    def log(self, kind, **kw):
        self.data["log"].append({"at": now_iso(), "kind": kind, **kw})

    def clip(self, clip_id):
        return self.data["clips"][clip_id]

    def set_clip_status(self, clip_id, new, **extra):
        c = self.clip(clip_id)
        old = c["status"]
        if new != old and new not in ALLOWED[old]:
            raise ValueError(f"illegal transition {clip_id}: {old} -> {new}")
        c["status"] = new
        c.setdefault("history", []).append({"at": now_iso(), "from": old, "to": new, **extra})
        c.update(extra)

    def set_post(self, clip_id, platform, status, **extra):
        assert status in POST_STATES
        p = self.clip(clip_id)["posts"].setdefault(platform, {"status": "PENDING", "attempts": 0})
        p["status"] = status
        p.update(extra)
        p.setdefault("history", []).append({"at": now_iso(), "status": status})

    def add_clip(self, clip):
        clip.setdefault("status", "PLANNED")
        clip.setdefault("version", 1)
        clip.setdefault("posts", {pl: {"status": "PENDING", "attempts": 0} for pl in config.PLATFORMS})
        self.data["clips"][clip["id"]] = clip

    def processed(self, message_id):
        return message_id in self.data["processed_message_ids"]

    def mark_processed(self, message_id):
        self.data["processed_message_ids"].append(message_id)

    def snapshot(self):
        return copy.deepcopy(self.data)


def empty():
    return {"schema": 1, "rev": 0, "batches": {}, "clips": {}, "fingerprints": [],
            "processed_message_ids": [], "approval_log": [], "log": []}
