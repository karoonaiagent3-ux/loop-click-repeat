# Loop Click Repeat - clip pipeline

*The End Is the Beginning.* Procedural satisfying 3D loops, rendered headless in the cloud,
approved by email, published to Facebook Page Reels + YouTube Shorts.

## Stack (all free tiers)
| Job | Tool | Free limit used |
|---|---|---|
| Render | Blender 4.2 LTS (`bpy` wheel, Cycles CPU) + FFmpeg | GitHub Actions standard runner, free for **public** repos |
| Schedule | GitHub Actions cron (+ in-job wait to the exact minute) | cron can start late; jobs start early and hold |
| State queue | one JSON file in a private Google Drive folder | 15 GB Drive |
| Approval | Gmail API (send + read thread) | personal Gmail |
| Preview storage | private Drive folder, preview shared with approver only + email attachment | 25 MB/email |
| YouTube | Data API v3 `videos.insert` (resumable), `publishAt` | 10,000 units/day default |
| Facebook | Graph API v25.0 `/{page}/video_reels` | 30 API reels / Page / 24 h |

## Layout
```
render/      scene_common.py, concepts.py (mechanisms), render_clip.py
audio/       synth.py  - loop-exact circular sound synthesis
qc/          qc.py     - encode, 3x preview, seam/spec checks on the encoded file
pipeline/    state queue, concept/originality agent, captions, approval email + parser,
             publishers (YouTube, Facebook), cleanup, main CLI
.github/workflows/  daily-render, approval-email, poll-and-publish, keepalive
tests/       end-to-end simulation (fake mailbox + fake platforms)
```

## Daily timeline (Asia/Bangkok)
05:00 plan 3 concepts -> render matrix (3 parallel jobs) -> QC -> upload to Drive ->
11:10 approval email -> every 10 min read replies -> approved clips uploaded with native
schedule for 18:35 / 18:58 / 19:21 -> confirm live on each platform -> delete working files.

## Modes
`LCR_MODE=private` (default): YouTube uploads stay private; Facebook reels are uploaded as
unpublished DRAFT (never public). `LCR_MODE=live` only after every gate in the owner checklist passes.

## Run tests
`pip install -r requirements.txt && python -m pytest -q tests`
