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
