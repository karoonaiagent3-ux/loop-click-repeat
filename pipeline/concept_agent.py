"""Concept & Originality agent.

Picks 3 concepts a day from the mechanism library, varying mechanism, objects,
layout, palette pair and pattern, and rejects anything whose fingerprint is
too close to a published or queued clip. A colour swap alone is never enough:
the distance requires a different mechanism OR >=3 structural changes.
"""
import hashlib
import itertools
import json
import random

PALETTES = {
    "magenta_lime": {"track_a": [0.58, 0.03, 0.62], "track_b": [0.62, 0.90, 0.04]},
    "coral_teal": {"track_a": [0.95, 0.30, 0.22], "track_b": [0.05, 0.55, 0.55]},
    "cobalt_amber": {"track_a": [0.06, 0.20, 0.80], "track_b": [0.98, 0.62, 0.05]},
    "lilac_mint": {"track_a": [0.55, 0.40, 0.90], "track_b": [0.35, 0.92, 0.62]},
    "cherry_cream": {"track_a": [0.75, 0.04, 0.12], "track_b": [0.93, 0.88, 0.72]},
    "ink_gold": {"track_a": [0.08, 0.08, 0.12], "track_b": [0.95, 0.75, 0.20]},
}

# role names each mechanism reads from params["palette"]
ROLES = {
    "infinity_run": ("track_a", "track_b"),
    "gear_lock": ("gear_a", "gear_b"),
    "endless_tower": ("bar_a", "bar_b"),
    "flip_field": ("tile_a", "tile_b"),
    "cradle_click": ("frame", "ball_a"),
}

LIBRARY = {
    "infinity_run": {
        "objects": ["glass marble", "ribbon track"],
        "event_seq": ["roll", "gate flick", "bridge near-miss", "gate flick", "return"],
        "variants": {"size": [2.2, 2.4, 2.6], "lift": [0.22, 0.28, 0.34], "wobble": [0.12, 0.18, 0.24],
                     "lens": [36, 37, 40]},
        "durations": [8.0, 9.6, 11.2],
        "camera": "fixed high three-quarter",
    },
    "gear_lock": {
        "objects": ["gears", "ratchet pawl"],
        "event_seq": ["tick", "turn", "lock click", "rest"],
        "variants": {"steps": [6, 8], "teeth_per_step": [3, 4], "move_frac": [0.5, 0.55, 0.6],
                     "lens": [32, 33, 35]},
        "durations": [8.0],
        "camera": "slow periodic sway",
    },
    "endless_tower": {
        "objects": ["bars", "criss-cross tower"],
        "event_seq": ["drop", "spin", "land", "lock", "camera rise"],
        "variants": {"drop_h": [4.0, 5.0], "lens": [40, 42, 45],
                     "pattern": [[0, 1, 0, 1, 2, 1], [1, 0, 1, 2, 1, 2], [0, 2, 0, 1, 0, 1]]},
        "durations": [6.4, 8.0, 9.6],
        "camera": "rising three-quarter",
    },
    # experimental: low-res render verified, full-res QC still pending
    "flip_field": {
        "objects": ["two-sided tiles", "grid"],
        "event_seq": ["wave sweep", "flip", "land tick", "second sweep"],
        "variants": {"cols": [5, 6], "rows": [9, 10], "flip_len": [0.14, 0.18], "axis": ["x", "y"],
                     "lens": [30, 32]},
        "durations": [8.0, 11.2],
        "camera": "fixed high",
    },
    "cradle_click": {
        "objects": ["pendulum balls", "frame"],
        "event_seq": ["swing out", "collide click", "swing other side", "collide click"],
        "variants": {"balls": [5, 7], "amp_deg": [32, 38], "swings": [2, 3], "lens": [28, 30]},
        "durations": [8.0, 9.6],
        "camera": "fixed front low",
    },
}


# Loop length rule: T * 30 fps must be whole frames AND T * 48000 must be a whole
# number of 1024-sample AAC frames, or the encoder pads the audio and the loop gets a
# tiny gap. Both hold when T is a multiple of 8/15 s (16 frames): 6.4, 8.0, 9.6, 11.2 s.
def loop_safe(T):
    return abs(T * 30 - round(T * 30)) < 1e-9 and abs(T * 48000 / 1024 - round(T * 48000 / 1024)) < 1e-9


def fingerprint(c):
    lib = LIBRARY[c["mechanism"]]
    p = c["params"]
    return {
        "mechanism": c["mechanism"],
        "objects": lib["objects"],
        "palette": c["palette_name"],
        "layout": json.dumps({k: p[k] for k in sorted(p) if k not in ("palette",)}, sort_keys=True),
        "camera": lib["camera"],
        "event_seq": lib["event_seq"],
        "duration": c["duration_s"],
    }


def distance(a, b):
    """0 = identical. >=3 counts as 'really different'."""
    if a["mechanism"] != b["mechanism"]:
        return 10
    d = 0
    d += a["palette"] != b["palette"]                # colour only adds 1
    la, lb = json.loads(a["layout"]), json.loads(b["layout"])
    d += sum(la.get(k) != lb.get(k) for k in set(la) | set(lb))
    d += a["duration"] != b["duration"]
    return d


def plan_day(date_str, history, n=3, min_distance=4):
    """history: list of fingerprints (published + queued). Returns n concepts,
    each from a different mechanism, searched exhaustively in a date-seeded order."""
    rng = random.Random(int(hashlib.sha1(date_str.encode()).hexdigest(), 16))
    mechs = list(LIBRARY)
    rng.shuffle(mechs)
    out, used_palettes = [], set()
    for mech in mechs:
        if len(out) == n:
            break
        lib = LIBRARY[mech]
        keys = list(lib["variants"])
        combos = list(itertools.product(*[lib["variants"][k] for k in keys], lib["durations"], PALETTES))
        rng.shuffle(combos)
        combos.sort(key=lambda cb: cb[-1] in used_palettes)       # prefer unused palettes today
        for combo in combos:
            params = dict(zip(keys, combo[:len(keys)]))
            pal = combo[-1]
            ra, rb = ROLES[mech]
            params["palette"] = {ra: PALETTES[pal]["track_a"], rb: PALETTES[pal]["track_b"]}
            c = {"mechanism": mech, "duration_s": combo[len(keys)], "params": params, "palette_name": pal}
            fp = fingerprint(c)
            if all(distance(fp, h) >= min_distance for h in history + [x["fingerprint"] for x in out]):
                c["fingerprint"] = fp
                out.append(c)
                used_palettes.add(pal)
                break
    while len(out) < n:
        out.append({"mechanism": None, "blocked": "no original variant left - library must grow"})
    return out


def library_capacity(min_distance=4):
    """How many mutually-distinct variants exist per mechanism (greedy estimate)."""
    cap = {}
    for mech, lib in LIBRARY.items():
        keys = list(lib["variants"])
        combos = list(itertools.product(*[lib["variants"][k] for k in keys], lib["durations"], PALETTES))
        chosen = []
        for combo in combos:
            p = dict(zip(keys, combo[:len(keys)]))
            c = {"mechanism": mech, "duration_s": combo[len(keys)], "params": p, "palette_name": combo[-1]}
            fp = fingerprint(c)
            if all(distance(fp, x) >= min_distance for x in chosen):
                chosen.append(fp)
        cap[mech] = len(chosen)
    return cap
