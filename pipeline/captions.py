"""English titles/captions (all viewer-facing text is English)."""
import random

HOOKS = {
    "infinity_run": ["Two marbles. One infinite track.", "They never collide. They never stop.",
                     "The near miss that never ends."],
    "gear_lock": ["Click. Turn. Lock. Repeat.", "Every tick lands perfectly.",
                  "Gears that never finish turning."],
    "endless_tower": ["The tower that never tops out.", "Drop. Spin. Lock. Forever.",
                      "Every block lands right on time."],
    "flip_field": ["Watch the wave flip every tile.", "Flip. Flip. Back to the start.",
                   "A wave that never reaches the end."],
    "cradle_click": ["Click. Swing. Click. Forever.", "The cradle that never runs out of energy.",
                     "Perfectly timed clicks, on loop."],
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
