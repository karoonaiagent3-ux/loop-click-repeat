"""Summarise qc.json files into a markdown QC report. usage: report.py DIR [DIR...]"""
import json
import os
import sys

rows = []
for d in sys.argv[1:]:
    q = json.load(open(os.path.join(d, "qc.json")))
    c = json.load(open(os.path.join(d, "concept.json"))) if os.path.exists(os.path.join(d, "concept.json")) else {}
    p, v, a = q["probe"], q["visual"], q["audio"]
    rows.append(f"## {c.get('id', os.path.basename(d))} - {c.get('mechanism', '')}: {'PASS' if q['pass'] else 'FAIL'}\n")
    rows.append(f"- Spec: {p['vcodec']} {p['profile']} {p['w']}x{p['h']} {p['fps']:.0f} fps {p['pix_fmt']}, "
                f"{p['duration']:.3f}s, {p['nb_frames']} frames (expected {q['N']}), "
                f"audio {p['acodec']} {p['ar']} Hz {p['ac']}ch, {p['size_mb']} MB")
    rows.append(f"- Visual seam: last->first diff {v['seam_diff']} vs neighbour steps {v['neighbour_step']} "
                f"(ratio {v['seam_ratio']}; max step in clip {v['max_step']}); frozen steps {v['frozen_steps']}, "
                f"black frames {v['black_frames']}")
    rows.append(f"- Audio seam: jump {a.get('seam_jump')} vs p99.9 step {a.get('p99_9_step')}; "
                f"encoded wrap-point match {q['preview_audio'].get('seam_match')} (mid-clip {q['preview_audio'].get('mid_match')}), "
                f"samples {q['preview_audio'].get('final_len')}/{q['preview_audio'].get('expected_len')}, "
                f"3x preview gaps {q['preview_audio'].get('preview_gaps')}; loudness {q['loudness_lufs']} LUFS")
    rows.append(f"- 3x preview joins (decoded from the encoded file): ratios {q['preview']['join_ratios']}; "
                f"preview {q['preview_probe']['size_mb']} MB")
    rows.append("- Checks: " + ", ".join(f"{k}={'ok' if ok else 'FAIL'}" for k, ok in q["checks"].items()) + "\n")
print("\n".join(rows))
