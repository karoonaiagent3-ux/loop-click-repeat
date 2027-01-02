"""Render one loop clip: concept JSON -> PNG frames [0, N) -> silent MP4.

usage: python render_clip.py concept.json out_dir [--percent 100] [--samples 24] [--frames a:b]
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import scene_common as sc
import concepts
import zoom_loops
import zoom_loops2
import zoom_loops3
import zoom_loops4
import loop_formats
import loop_formats2
import loop_formats3
import story_loops
import story_loops2

BUILDERS = {**concepts.BUILDERS, **story_loops.BUILDERS, **story_loops2.BUILDERS, "button_drop": zoom_loops.build_button_drop,
            "tile_slide": zoom_loops.build_tile_slide, "gear_stack": zoom_loops.build_gear_stack,
            "nest_box": zoom_loops2.build_nest_box, "die_tumble": zoom_loops2.build_die_tumble,
            "peg_pop": zoom_loops2.build_peg_pop,
            "brick_snap": zoom_loops2.build_brick_snap, "newton_cradle": zoom_loops2.build_newton_cradle,
            "ferris_wheel": zoom_loops3.build_ferris_wheel,
            "cake_turntable": zoom_loops3.build_cake_turntable,
            "tiny_planets": zoom_loops3.build_tiny_planets,
            "spiral_steps": zoom_loops3.build_spiral_steps,
            "stamp_press": zoom_loops3.build_stamp_press,
            "ripple_pool": zoom_loops3.build_ripple_pool,
            "origami_bloom": zoom_loops3.build_origami_bloom,
            "honeycomb_drip": zoom_loops3.build_honeycomb_drip,
            "domino_ring": zoom_loops3.build_domino_ring,
            "spring_launch": zoom_loops3.build_spring_launch,
            "capsule_split": zoom_loops3.build_capsule_split,
            "marble_funnel": zoom_loops3.build_marble_funnel,
            "piano_wave": zoom_loops3.build_piano_wave,
            "jelly_stack": zoom_loops3.build_jelly_stack,
            "pendulum_clock": zoom_loops4.build_pendulum_clock,
            "seesaw_hop": zoom_loops4.build_seesaw_hop,
            "drawer_cabinet": zoom_loops4.build_drawer_cabinet,
            "metronome": zoom_loops4.build_metronome,
            "windmill_hill": zoom_loops4.build_windmill_hill,
            "pinwheel_garden": zoom_loops4.build_pinwheel_garden,
            "hourglass_flip": zoom_loops4.build_hourglass_flip,
            "abacus_beads": zoom_loops4.build_abacus_beads,
            "gyro_rings": zoom_loops4.build_gyro_rings,
            "lighthouse_beam": zoom_loops4.build_lighthouse_beam,
            "folding_fan": zoom_loops4.build_folding_fan,
            "zigzag_run": zoom_loops4.build_zigzag_run,
            "carousel": zoom_loops4.build_carousel,
            "gumball_machine": zoom_loops4.build_gumball_machine,
            "cube_unfold": zoom_loops4.build_cube_unfold,
            "cup_shuffle": zoom_loops4.build_cup_shuffle,
            "morph_shape": loop_formats.build_morph_shape,
            "endless_stairs": loop_formats.build_endless_stairs,
            "portal_drop": loop_formats.build_portal_drop,
            "fill_drain": loop_formats.build_fill_drain,
            "shatter_glass": loop_formats.build_shatter_glass,
            "slice_rejoin": loop_formats.build_slice_rejoin,
            "colour_sort": loop_formats.build_colour_sort,
            "paper_fold": loop_formats.build_paper_fold,
            "pendulum_wave": loop_formats2.build_pendulum_wave,
            "gear_train": loop_formats2.build_gear_train,
            "tile_flip": loop_formats2.build_tile_flip,
            "piston_row": loop_formats2.build_piston_row,
            "conveyor_paint": loop_formats2.build_conveyor_paint,
            "ball_lift": loop_formats2.build_ball_lift,
            "ring_stack": loop_formats3.build_ring_stack,
            "orrery": loop_formats3.build_orrery,
            "jelly_hop": loop_formats3.build_jelly_hop,
            "cube_twist": loop_formats3.build_cube_twist,
            "scissor_lift": loop_formats3.build_scissor_lift,
            "spinning_plates": loop_formats3.build_spinning_plates}


def _is_black(path):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        px = img.pixels[:]
        step = max(4, (len(px) // 4 // 2000) * 4)
        vals = [px[n] + px[n + 1] + px[n + 2] for n in range(0, len(px) - 3, step)]
        return sum(vals) / (3 * len(vals)) < 0.01
    finally:
        bpy.data.images.remove(img)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("concept")
    ap.add_argument("out")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--frames", default=None, help="a:b subset for tests")
    a = ap.parse_args()
    c = json.load(open(a.concept))
    N = int(round(c["duration_s"] * sc.FPS))
    scene = sc.reset_scene()
    t0 = time.time()
    events = BUILDERS[c["mechanism"]](scene, c.get("params", {}), N)
    sc.setup_render(scene, samples=a.samples, percentage=a.percent)
    if "lcr_look" in scene:                              # builder may ask for a different AgX look
        scene.view_settings.look = scene["lcr_look"]
    scene.frame_start, scene.frame_end = 0, N - 1       # render [0, T): no duplicated seam frame
    os.makedirs(os.path.join(a.out, "frames"), exist_ok=True)
    json.dump({"N": N, "fps": sc.FPS, "events": events}, open(os.path.join(a.out, "events.json"), "w"), indent=1)
    rng = range(N)
    if a.frames:
        x, y = map(int, a.frames.split(":"))
        rng = range(x, y)
    for f in rng:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(a.out, "frames", f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        seed0 = scene.cycles.seed
        for retry in range(2):                           # a rare all-black frame (NaN spread by the
            if not _is_black(scene.render.filepath):     # denoiser) re-renders with another seed
                break
            print(f"frame {f} came out black: re-render {retry + 1}", flush=True)
            scene.cycles.seed = seed0 + 101 * (retry + 1)
            bpy.ops.render.render(write_still=True)
        scene.cycles.seed = seed0
    print(json.dumps({"frames": len(rng), "seconds": round(time.time() - t0, 1)}), flush=True)
    # frame handlers (zoom loops) can crash bpy's teardown after all frames are saved: exit hard
    bpy.app.handlers.frame_change_pre.clear()
    os._exit(0)


if __name__ == "__main__":
    main()
