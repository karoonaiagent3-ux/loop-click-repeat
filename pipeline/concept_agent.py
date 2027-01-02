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

# Project design (owner-approved 2026-12-16): 8-second scale-recursive zoom loops in
# bright glossy primaries, like the reference Shorts. Each mechanism is its own stage.
PALETTES = {   # three level colours per clip (names from render/zoom_loops.PRIMARY)
    "primary": ["red", "yellow", "blue"],
    "candy": ["green", "magenta", "orange"],
    "citrus": ["lime", "blue", "orange"],
    "sunset": ["red", "orange", "magenta"],
    "garden": ["green", "yellow", "blue"],
    "berry": ["magenta", "blue", "lime"],
}

LIBRARY = {
    "button_drop": {
        "objects": ["sewing buttons"],
        "event_seq": ["drop", "bounce", "click", "zoom in"],
        "variants": {"k": [2.8, 3.0, 3.3], "pitch_deg": [48, 52, 58], "fstop": [0.18, 0.24]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "tile_slide": {
        "objects": ["sliding tiles", "3x3 board"],
        "event_seq": ["slide", "lock click", "slide", "zoom out"],
        "variants": {"k": [3.5, 3.6, 3.8], "pitch_deg": [52, 58, 64], "fstop": [0.18, 0.24]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "nest_box": {
        "objects": ["lidded boxes"],
        "event_seq": ["rattle", "lid flip", "click", "zoom in"],
        "variants": {"k": [2.8, 3.0, 3.2], "pitch_deg": [52, 56, 60], "fstop": [0.18, 0.24]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "die_tumble": {
        "objects": ["dice"],
        "event_seq": ["rock", "roll over edge", "thud", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.5], "pitch_deg": [66, 70, 74], "fstop": [0.8, 1.0]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "peg_pop": {
        "objects": ["round peg board", "pegs"],
        "event_seq": ["pop", "drop", "pop", "zoom out"],
        "variants": {"k": [3.2, 3.4, 3.6], "pitch_deg": [54, 58, 62], "fstop": [0.18, 0.24]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "brick_snap": {
        "objects": ["toy bricks with studs"],
        "event_seq": ["drop", "snap", "drop", "snap", "zoom out"],
        "variants": {"k": [2.6, 2.8, 3.0], "pitch_deg": [56, 60, 64], "fstop": [0.24, 0.3]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "newton_cradle": {
        "objects": ["pendulum cradle", "chrome balls"],
        "event_seq": ["swing", "knock", "swing", "knock", "zoom in"],
        "variants": {"k": [3.2, 3.4, 3.6], "pitch_deg": [38, 42, 46], "swing_deg": [32, 38]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "ferris_wheel": {
        "objects": ["ferris wheel", "cabins"],
        "event_seq": ["step turn", "cabins sway", "click", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [14, 18, 22], "cabins": [6, 8]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "cake_turntable": {
        "objects": ["tiered cake", "turntable", "candles"],
        "event_seq": ["turn", "click", "candles flicker", "zoom out"],
        "variants": {"k": [3.2, 3.4, 3.6], "pitch_deg": [52, 56, 60], "candles": [5, 6]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "tiny_planets": {
        "objects": ["planet", "ring", "moons"],
        "event_seq": ["spin", "orbit", "zoom in"],
        "variants": {"k": [3.2, 3.4, 3.6], "pitch_deg": [26, 30, 34], "tilt_deg": [14, 18, 24]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "spiral_steps": {
        "objects": ["spiral staircase", "ball"],
        "event_seq": ["hop", "hop", "tunnel", "zoom out"],
        "variants": {"k": [2.8, 3.0, 3.2], "pitch_deg": [22, 26, 30], "steps": [7, 8]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "stamp_press": {
        "objects": ["lever stamp", "block", "ink dot"],
        "event_seq": ["lift", "stamp", "ink", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [40, 44, 48], "lift_deg": [32, 38]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "ripple_pool": {
        "objects": ["round pool", "water drop", "ripples"],
        "event_seq": ["drop", "splash", "ripples", "zoom in"],
        "variants": {"k": [3.2, 3.4, 3.6], "pitch_deg": [44, 48, 52]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "origami_bloom": {
        "objects": ["paper petals", "centre disc"],
        "event_seq": ["fold up", "open", "wave", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [46, 50, 54], "petals": [8, 10]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "honeycomb_drip": {
        "objects": ["honeycomb cells", "honey drop"],
        "event_seq": ["drip", "dip", "puddle", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [46, 50, 54]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "domino_ring": {
        "objects": ["domino ring", "centre drum"],
        "event_seq": ["tip wave", "spring back", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [44, 48, 52], "dominoes": [12, 14]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "spring_launch": {
        "objects": ["spring plunger", "ball", "cup"],
        "event_seq": ["load", "launch", "arc", "cup", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [32, 36, 40], "arc": [1.6, 1.8]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "capsule_split": {
        "objects": ["gacha capsules", "star", "pedestal"],
        "event_seq": ["pop open", "star peeks", "close", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [40, 44, 48], "open_deg": [95, 105]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "marble_funnel": {
        "objects": ["funnel", "marble", "column"],
        "event_seq": ["spiral roll", "speed up", "drop", "zoom in"],
        "variants": {"k": [2.8, 3.0, 3.2], "pitch_deg": [46, 50, 54], "turns": [2.0, 2.5]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "piano_wave": {
        "objects": ["toy piano", "keys"],
        "event_seq": ["arpeggio up", "arpeggio down", "zoom out"],
        "variants": {"k": [2.8, 3.0, 3.2], "pitch_deg": [42, 46, 50]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "jelly_stack": {
        "objects": ["jelly cubes", "cake stand"],
        "event_seq": ["wobble", "wobble", "settle", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [36, 40, 44], "wobble": [0.28, 0.34]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "pendulum_clock": {
        "objects": ["grandfather clocks", "pendulums"],
        "event_seq": ["tick", "tock", "swing", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [18, 22, 26], "swing_deg": [18, 22, 26]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "seesaw_hop": {
        "objects": ["seesaws", "bouncing balls"],
        "event_seq": ["tilt", "hop", "land", "zoom out"],
        "variants": {"k": [3.0, 3.2], "pitch_deg": [22, 26, 30], "tilt_deg": [11, 13, 15],
                     "hop": [1.1, 1.3, 1.5]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "drawer_cabinet": {
        "objects": ["drawer cabinets", "knobs"],
        "event_seq": ["slide out", "slide in", "next drawer", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [22, 26, 30], "slide": [0.45, 0.55, 0.65]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "metronome": {
        "objects": ["metronomes", "swinging arms"],
        "event_seq": ["tick", "swing", "tick", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [20, 24, 28], "swing_deg": [22, 28, 32]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "windmill_hill": {
        "objects": ["windmills", "round hills"],
        "event_seq": ["sails turn", "breeze", "sails turn", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [20, 24, 28], "turns": [0.25, 0.5]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "pinwheel_garden": {
        "objects": ["pinwheels", "flowerpots"],
        "event_seq": ["spin", "spin", "spin", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [34, 38, 42]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "hourglass_flip": {
        "objects": ["hourglasses", "wooden stands"],
        "event_seq": ["sand falls", "flip", "sand falls", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [18, 22, 26]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "abacus_beads": {
        "objects": ["abacus frames", "beads"],
        "event_seq": ["slide", "click", "slide back", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [16, 20, 24]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "gyro_rings": {
        "objects": ["gimbal rings", "pivot pins"],
        "event_seq": ["turn", "cross turn", "turn", "zoom in"],
        "variants": {"k": [1.9, 2.0, 2.1], "pitch_deg": [18, 24, 30], "spin": [0.25, 0.5]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "lighthouse_beam": {
        "objects": ["lighthouses", "island trays"],
        "event_seq": ["beam sweep", "waves", "beam sweep", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [22, 26, 30], "turns": [0.5, 1.0]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "folding_fan": {
        "objects": ["paper fans", "display stands"],
        "event_seq": ["fan open", "hold", "snap shut", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [20, 24, 28], "spread_deg": [150, 160, 170]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "zigzag_run": {
        "objects": ["zigzag ramps", "rolling balls"],
        "event_seq": ["roll", "turn", "drop", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [18, 22, 26]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    "carousel": {
        "objects": ["carousels", "bobbing horses"],
        "event_seq": ["turn", "bob", "turn", "zoom out"],
        "variants": {"k": [2.9, 3.0, 3.1], "pitch_deg": [12, 16, 20], "turns": [0.25, 0.5]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "gumball_machine": {
        "objects": ["gumball machines", "gumballs"],
        "event_seq": ["knob turn", "roll out", "land", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [18, 22, 26]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "cube_unfold": {
        "objects": ["folding cubes", "trays"],
        "event_seq": ["unfold", "flat", "fold up", "zoom out"],
        "variants": {"k": [3.4, 3.6, 3.8], "pitch_deg": [26, 30, 34]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "cup_shuffle": {
        "objects": ["shuffling cups", "a hidden ball"],
        "event_seq": ["swap", "swap", "lift", "zoom out"],
        "variants": {"k": [3.0, 3.2, 3.4], "pitch_deg": [24, 28, 32]},
        "durations": [8.0],
        "camera": "continuous zoom out",
    },
    "morph_shape": {
        "objects": ["morphing die", "ball", "gear"],
        "event_seq": ["hold", "morph", "hold", "morph"],
        "variants": {"order": ["die_ball_gear", "die_gear_ball"], "teeth": [8, 10, 12]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "endless_stairs": {
        "objects": ["spiral staircase", "marble"],
        "event_seq": ["hop", "hop", "hop", "endless climb"],
        "variants": {"steps_per_turn": [14, 16, 18], "rise": [0.18, 0.2, 0.22], "hops": [6, 9]},
        "durations": [8.0],
        "camera": "fixed camera, turning world",
    },
    "portal_drop": {
        "objects": ["portals", "falling shapes"],
        "event_seq": ["fall", "portal", "fall", "portal"],
        "variants": {"passes": [2, 3]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "fill_drain": {
        "objects": ["clear box", "coloured balls", "trapdoor"],
        "event_seq": ["pour", "fill", "trapdoor drop", "refill"],
        "variants": {"seed": [3, 7, 11]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "shatter_glass": {
        "objects": ["crystal glass", "shards"],
        "event_seq": ["drop", "shatter", "rewind", "reassemble"],
        "variants": {"seed": [11, 23, 37], "drop": [1.5, 1.7], "cols_a": [8, 9, 10]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "slice_rejoin": {
        "objects": ["kinetic sand block", "knife"],
        "event_seq": ["slice", "spread", "slide back", "rejoin"],
        "variants": {"slices": [5, 6, 7], "layers": [3, 4]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "colour_sort": {
        "objects": ["sorting tubes", "coloured balls"],
        "event_seq": ["roll", "sort", "flip", "empty"],
        "variants": {"seed": [5, 9, 13]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "paper_fold": {
        "objects": ["paper sheet", "paper bird"],
        "event_seq": ["fold", "fold", "flap", "unfold"],
        "variants": {"flaps": [3, 4, 5]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "pendulum_wave": {
        "objects": ["pendulum row", "coloured bobs"],
        "event_seq": ["swing", "wave", "snake", "line up"],
        "variants": {"count": [10, 12, 14], "base_cycles": [5, 6], "amp_deg": [20, 26]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "gear_train": {
        "objects": ["meshing gears", "wall"],
        "event_seq": ["turn", "mesh", "turn", "tick"],
        "variants": {"teeth_per_loop": [24, 36], "module": [0.045, 0.05]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "tile_flip": {
        "objects": ["flip tiles", "board"],
        "event_seq": ["ripple", "flip", "ripple back", "flip"],
        "variants": {"wave": ["ring", "diag"], "nx": [6, 7], "ny": [8, 9]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "piston_row": {
        "objects": ["pistons", "flywheel"],
        "event_seq": ["pump", "pump", "spin", "pump"],
        "variants": {"pistons": [4, 6], "revs": [4, 6]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "conveyor_paint": {
        "objects": ["conveyor belt", "blocks", "stamp press"],
        "event_seq": ["step", "stamp", "step", "ride off"],
        "variants": {"steps": [3, 6]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "ball_lift": {
        "objects": ["lift wheel", "cups", "zigzag track"],
        "event_seq": ["scoop", "lift", "roll", "zigzag"],
        "variants": {"rounds": [1, 2]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "ring_stack": {
        "objects": ["stacking rings", "peg"],
        "event_seq": ["drop", "stack", "spring", "fly up"],
        "variants": {"rings": [4, 5, 6]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "orrery": {
        "objects": ["orrery planets", "glowing sun", "moon"],
        "event_seq": ["orbit", "orbit", "moon turn", "orbit"],
        "variants": {"orbits": [[4, 3, 2, 1], [5, 3, 2, 1]], "moon_orbits": [6, 8]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "jelly_hop": {
        "objects": ["jelly cubes"],
        "event_seq": ["crouch", "hop", "squash", "wave"],
        "variants": {"cubes": [4, 5], "hops": [2, 3]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "cube_twist": {
        "objects": ["puzzle cube", "stand"],
        "event_seq": ["twist", "twist", "untwist", "solved"],
        "variants": {"moves": [["x+", "z+", "y-", "x-", "z-", "y+"], ["z+", "x-", "y+", "z-", "x+", "y-"]]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "scissor_lift": {
        "objects": ["scissor lift", "parcels", "beacon"],
        "event_seq": ["rise", "hold", "fold down", "rest"],
        "variants": {"stages": [3, 4, 5]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "spinning_plates": {
        "objects": ["spinning plates", "poles"],
        "event_seq": ["spin", "wobble", "spin", "wobble"],
        "variants": {"plates": [4, 5], "spin": [8, 10]},
        "durations": [8.0],
        "camera": "fixed camera, gentle sway",
    },
    "gear_stack": {
        "objects": ["ratchet gears", "hub"],
        "event_seq": ["notch turn", "click", "counter-turn", "zoom in"],
        "variants": {"k": [3.0, 3.2, 3.5], "pitch_deg": [50, 55, 60], "teeth": [14, 16, 18],
                     "notches": [2, 3]},
        "durations": [8.0],
        "camera": "continuous zoom in",
    },
    # Longer "one clip, one question" stages (render/story_loops.py, story_loops2.py). story=batch number: planned first, in batch order.
    "cup_guess": {
        "objects": ["three cups", "a hidden ball"],
        "event_seq": ["cover", "shuffle", "faster shuffle", "wrong cup", "right cup"],
        "variants": {}, "durations": [16.0], "camera": "slow drift, push in", "story": 1,
    },
    "glass_dare": {
        "objects": ["glass tumbler", "shards"],
        "event_seq": ["small drop", "crack", "shatter", "reassemble"],
        "variants": {}, "durations": [12.8], "camera": "slow drift, rise and fall", "story": 1,
    },
    "domino_giant": {
        "objects": ["ten growing dominoes", "ball"],
        "event_seq": ["tap", "chain", "giant rocks", "giant falls", "stand up"],
        "variants": {}, "durations": [16.0], "camera": "pull back along the row", "story": 1,
    },
    "balloon_pop": {
        "objects": ["balloon", "hand pump", "needles", "confetti"],
        "event_seq": ["pump", "leak", "pump faster", "pop", "suck back"],
        "variants": {}, "durations": [12.8], "camera": "slow drift, push in", "story": 2,
    },
    "tower_knock": {
        "objects": ["round figure", "stacked discs", "mallet"],
        "event_seq": ["knock", "drop", "feint", "last knock", "restack"],
        "variants": {}, "durations": [16.0], "camera": "slow drift", "story": 2,
    },
    "marble_race": {
        "objects": ["four marbles", "race board"],
        "event_seq": ["gate", "lead changes", "comeback", "flag", "roll back"],
        "variants": {}, "durations": [16.0], "camera": "follows the pack", "story": 2,
    },
}


# Loop length rule: T * 30 fps must be whole frames AND T * 48000 must be a whole
# number of 1024-sample AAC frames, or the encoder pads the audio and the loop gets a
# tiny gap. Both hold when T is a multiple of 8/15 s (16 frames): 6.4, 8.0, 12.8, 16.0 s.
def loop_safe(T):
    return abs(T * 30 - round(T * 30)) < 1e-9 and abs(T * 48000 / 1024 - round(T * 48000 / 1024)) < 1e-9


def fingerprint(c):
    lib = LIBRARY[c["mechanism"]]
    p = c["params"]
    return {
        "mechanism": c["mechanism"],
        "objects": lib["objects"],
        "palette": c["palette_name"],
        "layout": json.dumps({k: p[k] for k in sorted(p) if k not in ("palette", "colors")}, sort_keys=True),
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


# Owner rule (2026-12-17): a stage (mechanism) is never used twice. These were all
# published before the rule was enforced in code.
RETIRED = {"button_drop", "tile_slide", "gear_stack"}

# Replaced by the longer cup_guess / glass_dare / domino_giant (owner, 2026-12-29).
ON_HOLD = {"cup_shuffle", "shatter_glass", "domino_ring"}


def used_mechanisms(history):
    return RETIRED | ON_HOLD | {h.get("mechanism") for h in history}


def stock_left(history):
    """Stages in the library that have never been used."""
    return [mm for mm in LIBRARY if mm not in used_mechanisms(history)]


def plan_day(date_str, history, n=3, min_distance=4):
    """history: list of fingerprints (published + queued). Returns n concepts,
    each from a stage that has never been used, searched in a date-seeded order."""
    rng = random.Random(int(hashlib.sha1(date_str.encode()).hexdigest(), 16))
    used = used_mechanisms(history)
    mechs = [mm for mm in LIBRARY if mm not in used]
    rng.shuffle(mechs)
    mechs.sort(key=lambda mm: LIBRARY[mm].get("story", 99))        # story batches first, in order (stable sort)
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
            params["colors"] = PALETTES[pal]
            c = {"mechanism": mech, "duration_s": combo[len(keys)], "params": params, "palette_name": pal}
            fp = fingerprint(c)
            if all(distance(fp, h) >= min_distance for h in history + [x["fingerprint"] for x in out]):
                c["fingerprint"] = fp
                out.append(c)
                used_palettes.add(pal)
                break
    while len(out) < n:
        out.append({"mechanism": None, "blocked": "no unused stage left - library must grow"})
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
