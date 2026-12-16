"""English titles/captions (all viewer-facing text is English)."""
import random

HOOKS = {
    "button_drop": ["Every button lands on a bigger one.", "Drop. Bounce. Zoom. Forever.",
                    "It never stops falling."],
    "tile_slide": ["Slide. Click. Zoom out. Repeat forever.", "Every board sits on a bigger board.",
                   "The puzzle that never ends."],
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
