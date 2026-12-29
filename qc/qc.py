"""Encode + QC for one loop clip.

encode: frames/*.png + loop.wav -> final.mp4 (1080x1920, 30 fps, H.264 High,
        yuv420p, closed 2 s GOP, AAC-LC 48 kHz stereo 192 kbps)
preview: final.mp4 played 3x -> preview_3x.mp4 (720x1280, small, for email)
qc:     every check runs on the *decoded encoded file*, not on the PNGs.

usage: python qc.py CLIP_DIR [--min 6 --max 12]
CLIP_DIR must contain frames/ events.json loop.wav ; writes final.mp4,
preview_3x.mp4, thumbs.jpg, qc.json
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

FPS = 30


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed: {r.stderr[-1500:]}")
    return r.stdout + r.stderr


def encode(d, N):
    T = N / FPS
    out = os.path.join(d, "final.mp4")
    run(["ffmpeg", "-y", "-v", "error",
         "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(d, "frames", "%04d.png"),
         "-i", os.path.join(d, "loop.wav"),
         "-vf", "scale=1080:1920:flags=lanczos,format=yuv420p",
         "-frames:v", str(N),
         "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "18",
         "-g", str(2 * FPS), "-keyint_min", str(2 * FPS), "-sc_threshold", "0", "-flags", "+cgop",
         "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-t", f"{T:.6f}", "-movflags", "+faststart", out])
    return out


def preview(d):
    src = os.path.join(d, "final.mp4")
    out = os.path.join(d, "preview_3x.mp4")
    # decode the encoded file 3 times in a row (tests the real seam twice). The concat
    # filter joins the decoded frames exactly; -stream_loop can drop or repeat a frame
    # at the loop point when audio and video end a few ms apart.
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-i", src, "-i", src,
         "-filter_complex", "[0:v][0:a][1:v][1:a][2:v][2:a]concat=n=3:v=1:a=1[cv][ca];"
                            "[cv]scale=720:1280:flags=lanczos[v]",
         "-map", "[v]", "-map", "[ca]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "27",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", out])
    return out


def probe(path):
    j = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    num, den = map(int, v["r_frame_rate"].split("/"))
    return {
        "vcodec": v["codec_name"], "profile": v.get("profile"), "w": v["width"], "h": v["height"],
        "fps": num / den, "pix_fmt": v["pix_fmt"], "nb_frames": int(v.get("nb_frames", 0)),
        "duration": float(j["format"]["duration"]),
        "acodec": a and a["codec_name"], "ar": a and int(a["sample_rate"]), "ac": a and a["channels"],
        "size_mb": round(int(j["format"]["size"]) / 1e6, 2),
    }


def decode_gray(path, w=270, h=480):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)


def decode_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "48000", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def visual_seam(frames):
    d = np.array([np.abs(frames[i + 1] - frames[i]).mean() for i in range(len(frames) - 1)])
    seam = float(np.abs(frames[0] - frames[-1]).mean())
    med = float(np.median(d))
    neigh = float((d[0] + d[-1]) / 2)
    frozen = int((d < 0.05).sum())
    black = int((frames.mean(axis=(1, 2)) < 8).sum())
    ratio = seam / max(neigh, 1e-6)
    # continuity band: the seam step must sit between the steps just before and just
    # after it (motion that starts/stops at the seam is fine, a jump or a stall is not)
    lo_n, hi_n = float(min(d[0], d[-1])), float(max(d[0], d[-1]))
    in_band = 0.5 * lo_n - 0.05 <= seam <= 2.0 * hi_n + 0.05
    return {"seam_diff": round(seam, 3), "median_step": round(med, 3), "neighbour_step": round(neigh, 3),
            "seam_ratio": round(ratio, 3), "max_step": round(float(d.max()), 3),
            "seam_vs_max": round(seam / max(float(d.max()), 1e-6), 3),
            "frozen_steps": frozen, "black_frames": black, "step_before": round(float(d[-1]), 3),
            "step_after": round(float(d[0]), 3), "seam_in_band": bool(in_band)}


def story_shape(frames, fps=FPS):
    """For clips over 10 s: does something happen at once, and is the second half new?
    opening_moving: share of the first half second with visible motion.
    halves_match: how closely the second half repeats the first, frame for frame
    (1.0 = the same clip played twice)."""
    d = np.array([np.abs(frames[i + 1] - frames[i]).mean() for i in range(len(frames) - 1)])
    k = fps // 2
    h = len(frames) // 2
    a, b = frames[:h], frames[h:2 * h]
    own = np.abs(a - a.mean(axis=0)).mean() + 1e-6       # how much the first half itself varies
    diff = np.abs(a - b).mean()
    longest = run_len = 0
    for x in d:
        run_len = run_len + 1 if x < 0.05 else 0
        longest = max(longest, run_len)
    return {"opening_moving": round(float((d[:k] >= 0.3).mean()), 3),
            "halves_match": round(float(max(0.0, 1 - diff / own)), 3), "longest_still_s": round(longest / fps, 2)}


def audio_seam(path, T):
    x = decode_audio(path)
    L = int(round(T * 48000))
    if len(x) < L // 2:
        return {"present": False}
    steps = np.abs(np.diff(x))
    jump = float(abs(x[0] - x[len(x) - 1]))
    p999 = float(np.percentile(steps, 99.9))
    win = 2400
    rms_end = float(np.sqrt((x[-win:] ** 2).mean()))
    rms_start = float(np.sqrt((x[:win] ** 2).mean()))
    db = lambda v: 20 * np.log10(max(v, 1e-6))
    return {"present": True, "samples": int(len(x)), "expected": L,
            "seam_jump": round(jump, 4), "p99_9_step": round(p999, 4),
            "level_end_db": round(db(rms_end), 1), "level_start_db": round(db(rms_start), 1)}


def preview_audio_joins(path, T, wav_path, final_path, n_joins=2):
    """Audio seam on the encoded files.
    1) Seam fidelity: the encoded final, decoded and read across its wrap point
       (tail + head, what a looping player plays), must match the designed
       circular sound at the same samples - a designed click passes, an encoder
       gap/offset/jump fails.
    2) The 3x preview must not contain a silence gap at either join."""
    import wave as _wave
    with _wave.open(wav_path) as w:
        src = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).astype(np.float32).mean(1) / 32768.0
    f = decode_audio(final_path)
    if len(f) == 0:
        return {"present": False}
    W = 1200                                                # +-25 ms around the wrap
    corr = lambda a, b: float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
    seam = corr(np.concatenate([f[-W:], f[:W]]), np.concatenate([src[-W:], src[:W]]))
    mid = len(src) // 2
    base = corr(f[mid - W:mid + W], src[mid - W:mid + W])
    x = decode_audio(path)
    L = len(src)
    gaps = []
    for k in range(1, n_joins + 1):
        j = k * L
        if j + 4800 > len(x):
            continue
        around = x[j - 4800:j + 4800]
        rms = float(np.sqrt((around ** 2).mean()) + 1e-9)
        blocks = [float(np.sqrt((x[i:i + 240] ** 2).mean())) for i in range(j - 480, j + 480, 240)]
        designed = np.concatenate([src[-480:], src[:480]])
        designed_min = min(float(np.sqrt((designed[i:i + 240] ** 2).mean())) for i in range(0, 960, 240))
        gaps.append(bool(min(blocks) < rms * 0.05 and rms > 1e-3 and designed_min > rms * 0.2))
    return {"present": True, "final_len": int(len(f)), "expected_len": int(L),
            "seam_match": round(seam, 3), "mid_match": round(base, 3), "preview_gaps": gaps}


def preview_joins(path, N):
    """In the 3x preview, the two joins must look like any other frame step."""
    fr = decode_gray(path, 180, 320)
    d = np.array([np.abs(fr[i + 1] - fr[i]).mean() for i in range(len(fr) - 1)])
    joins = [N - 1, 2 * N - 1]
    out, ok = [], []
    for j in joins:
        if j + 1 < len(d):
            lo_n, hi_n = float(min(d[j - 1], d[j + 1])), float(max(d[j - 1], d[j + 1]))
            out.append(round(float(d[j] / max((d[j - 1] + d[j + 1]) / 2, 1e-6)), 3))
            ok.append(bool(0.5 * lo_n - 0.05 <= d[j] <= 2.0 * hi_n + 0.05))
    return {"frames": int(len(fr)), "join_ratios": out, "join_in_band": ok}


def loudness(path):
    o = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    for line in reversed(o.splitlines()):
        if line.strip().startswith("I:"):
            return float(line.split()[1])
    return None


def dhash(img, size=8):
    g = img.convert("L").resize((size + 1, size), Image.LANCZOS)
    a = np.asarray(g, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return "".join("1" if b else "0" for b in bits)


def thumbs(d, N):
    picks = [int(N * k / 6) for k in range(6)]
    ims = [Image.open(os.path.join(d, "frames", f"{p:04d}.png")).convert("RGB") for p in picks]
    tw, th = 90, 160
    sheet = Image.new("RGB", (tw * 6, th))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (i * tw, 0))
    sheet.save(os.path.join(d, "thumbs.jpg"), quality=80)
    return [dhash(im) for im in ims]


def evaluate(r, lo, hi):
    p, v, a = r["probe"], r["visual"], r["audio"]
    checks = {
        "spec_h264_1080x1920_30fps": p["vcodec"] == "h264" and p["w"] == 1080 and p["h"] == 1920
        and abs(p["fps"] - 30) < 0.01 and p["pix_fmt"] == "yuv420p",
        "duration_in_range": lo <= p["duration"] <= hi + 0.05,
        "frame_count_exact": p["nb_frames"] == r["N"],
        "audio_aac_48k_stereo": (not a.get("present")) or (p["acodec"] == "aac" and p["ar"] == 48000 and p["ac"] == 2),
        # seam step must look like a normal step: not a jump, not a freeze
        # seam step vs its neighbours, and never far above the largest in-clip step
        # (1.25 allows the extra keyframe/GOP-boundary encode difference at frame 0)
        "visual_seam_smooth": v["seam_in_band"] and v["seam_vs_max"] <= 1.25,
        "no_frozen_or_black": v["frozen_steps"] <= 2 and v["black_frames"] == 0,
        "audio_seam_no_click": (not a.get("present")) or a["seam_jump"] <= max(3 * a["p99_9_step"], 0.02),
        "audio_join_no_gap_or_jump": (not r["preview_audio"].get("present")) or (
            r["preview_audio"]["seam_match"] >= 0.95 and r["preview_audio"]["final_len"] == r["preview_audio"]["expected_len"]
            and not any(r["preview_audio"]["preview_gaps"])),
        "loudness_ok": r["loudness_lufs"] is None or -22 <= r["loudness_lufs"] <= -10,
        "preview_joins_smooth": all(r["preview"]["join_in_band"]),
    }
    if p["duration"] > 10 and "story" in r:              # longer clips must earn their length
        # two still steps is the 8 s rule; a longer clip may take short beats of rest,
        # but never a hold over 0.2 s, nor more than 2% of its frames
        checks["no_frozen_or_black"] = (v["black_frames"] == 0 and r["story"]["longest_still_s"] <= 0.2
                                        and v["frozen_steps"] <= 0.02 * r["N"])
        checks["opens_moving"] = r["story"]["opening_moving"] >= 0.34
        checks["second_half_is_new"] = r["story"]["halves_match"] < 0.7
    r["checks"] = {k: bool(v) for k, v in checks.items()}
    r["pass"] = bool(all(checks.values()))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip_dir")
    ap.add_argument("--min", type=float, default=6)
    ap.add_argument("--max", type=float, default=16)
    ap.add_argument("--skip-encode", action="store_true")
    a = ap.parse_args()
    d = a.clip_dir
    ev = json.load(open(os.path.join(d, "events.json")))
    N = ev["N"]
    if not a.skip_encode:
        encode(d, N)
    preview(d)
    final = os.path.join(d, "final.mp4")
    r = {"N": N, "T": N / FPS, "probe": probe(final)}
    frames = decode_gray(final)
    r["visual"] = visual_seam(frames)
    r["story"] = story_shape(frames)
    r["audio"] = audio_seam(final, N / FPS)
    r["preview"] = preview_joins(os.path.join(d, "preview_3x.mp4"), N)
    r["preview_probe"] = probe(os.path.join(d, "preview_3x.mp4"))
    r["preview_audio"] = preview_audio_joins(os.path.join(d, "preview_3x.mp4"), N / FPS,
                                             os.path.join(d, "loop.wav"), final)
    r["loudness_lufs"] = loudness(final)
    r["dhash"] = thumbs(d, N)
    evaluate(r, a.min, a.max)
    json.dump(r, open(os.path.join(d, "qc.json"), "w"), indent=1)
    print(json.dumps({"pass": r["pass"], "checks": r["checks"]}, indent=1))
    sys.exit(0 if r["pass"] else 2)


if __name__ == "__main__":
    main()
