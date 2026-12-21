"""English titles/captions (all viewer-facing text is English)."""
import random

HOOKS = {
    "button_drop": ["Every button lands on a bigger one.", "Drop. Bounce. Zoom. Forever.",
                    "It never stops falling."],
    "tile_slide": ["Slide. Click. Zoom out. Repeat forever.", "Every board sits on a bigger board.",
                   "The puzzle that never ends."],
    "nest_box": ["Every box holds a smaller box.", "Rattle. Flip. Zoom. Forever.",
                 "The box that never runs out."],
    "die_tumble": ["Every die lands on a bigger die.", "Rock. Roll. Zoom. Forever.",
                   "Dice all the way down."],
    "peg_pop": ["Pop. Drop. Zoom out. Forever.", "Each peg board rests on a bigger one.",
                "The peg board that never ends."],
    "brick_snap": ["Snap. Snap. Zoom out. Forever.", "Every brick sits on a bigger brick.",
                   "The build that never ends."],
    "newton_cradle": ["Swing. Knock. Zoom. Forever.", "A cradle on a cradle on a cradle.",
                      "The knock that never stops."],
    "ferris_wheel": ["Every wheel has a smaller wheel.", "Round and round. Zoom. Forever.",
                     "The ride that never ends."],
    "cake_turntable": ["A cake on a cake on a cake.", "Turn. Click. Zoom out. Forever.",
                       "The party that never ends."],
    "tiny_planets": ["Every planet has a smaller planet.", "Spin. Orbit. Zoom. Forever.",
                     "The universe that never ends."],
    "spiral_steps": ["Hop. Hop. Hop. Forever.", "Every tower stands on a bigger tower.",
                     "The stairs that never end."],
    "stamp_press": ["Stamp. Lift. Zoom. Forever.", "Every press sits on a bigger press.",
                    "The stamp that never stops."],
    "ripple_pool": ["Drop. Ripple. Zoom. Forever.", "A pool inside a pool inside a pool.",
                    "The ripple that never ends."],
    "origami_bloom": ["Fold. Bloom. Zoom. Forever.", "Every flower holds a smaller flower.",
                      "The bloom that never ends."],
    "honeycomb_drip": ["Drip. Dip. Zoom. Forever.", "Every honeycomb holds a smaller one.",
                       "The honey that never stops."],
    "domino_ring": ["The wave that never falls.", "Tip. Spring. Zoom out. Forever.",
                    "A ring around a ring around a ring."],
    "spring_launch": ["Load. Launch. Zoom. Forever.", "Every shot lands in a smaller world.",
                      "The launch that never ends."],
    "capsule_split": ["Pop. Peek. Zoom out. Forever.", "Every capsule hides a smaller world.",
                      "The surprise that never ends."],
    "marble_funnel": ["Round and round and down. Forever.", "Every funnel holds a smaller funnel.",
                      "The spiral that never ends."],
    "piano_wave": ["Every piano sits on a bigger piano.", "Up the keys. Down the keys. Forever.",
                   "The tune that never ends."],
    "jelly_stack": ["Wobble. Wobble. Zoom. Forever.", "A jelly stand on a jelly stand.",
                    "The wobble that never stops."],
    "pendulum_clock": ["Tick. Tock. Zoom. Forever.", "A clock on a clock on a clock.",
                       "The clock tower that never ends."],
    "seesaw_hop": ["Tilt. Hop. Land. Forever.", "A seesaw on a seesaw.",
                   "The bounce that never stops."],
    "drawer_cabinet": ["Open. Close. Zoom. Forever.", "A cabinet on a cabinet.",
                       "The drawers that never end."],
    "metronome": ["Tick. Tick. Zoom. Forever.", "A metronome on a metronome.",
                  "The beat that never stops."],
    "windmill_hill": ["Turn. Turn. Zoom. Forever.", "A windmill on a windmill hill.",
                      "The breeze that never ends."],
    "pinwheel_garden": ["Spin. Spin. Zoom. Forever.", "A garden inside a garden.",
                        "The pinwheels that never stop."],
    "abacus_beads": ["Slide. Click. Zoom. Forever.", "An abacus on an abacus.",
                     "The count that never ends."],
    "gear_stack": ["Gears all the way down.", "Click. Turn. Zoom. Forever.",
                   "The gear stack that never ends."],
}
TAGS = ["satisfying", "loop", "perfect loop", "3d animation", "oddly satisfying", "asmr", "shorts"]


def make(clip, seed):
    rng = random.Random(seed)
    hook = rng.choice(HOOKS[clip["mechanism"]])
    title = f"{hook} #shorts"
    body = (f"{hook}\nThe End Is the Beginning. Watch it loop.\n\n"
            "#satisfying #loop #3danimation #oddlysatisfying #LoopClickRepeat")
    return {
        "youtube": {"title": title[:100], "description": body + f"\n\n[{clip['id']}]", "tags": TAGS},
        "facebook": {"description": body},
        "highlight": hook,
    }
