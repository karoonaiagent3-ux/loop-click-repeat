"""Shared Blender scene helpers for Loop Click Repeat.

Everything is procedural (geometry, materials, motion) so we own all rights
and can control the loop seam exactly. Runs headless via the `bpy` wheel
(Blender 4.2 LTS, GPL; rendered output is ours to use commercially).
"""
import math
import bpy

BRAND = {
    "bg": (0.020, 0.090, 0.060),       # dark green from the profile image
    "magenta": (0.58, 0.03, 0.62),
    "lime": (0.62, 0.90, 0.04),
    "cream": (0.93, 0.88, 0.72),
    "pink_glass": (1.0, 0.45, 0.50),
    "ink": (0.015, 0.015, 0.02),
}

W, H, FPS = 1080, 1920, 30


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = W
    scene.render.resolution_y = H
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    return scene


def setup_render(scene, samples=24, percentage=100, engine="CYCLES"):
    scene.render.engine = engine
    scene.render.resolution_percentage = percentage
    if engine == "CYCLES":
        c = scene.cycles
        c.device = "CPU"
        c.samples = samples
        c.use_adaptive_sampling = True
        c.adaptive_threshold = 0.03
        c.use_denoising = True
        try:
            c.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
        c.max_bounces = 6
        c.glossy_bounces = 3
        c.transmission_bounces = 6
        c.diffuse_bounces = 2
        c.caustics_reflective = False
        c.caustics_refractive = False
        c.seed = 7                    # fixed seed: identical noise pattern each frame
        c.use_animated_seed = False
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False


def world(scene, color=None, strength=1.0):
    color = color or BRAND["bg"]
    w = bpy.data.worlds.new("World")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = strength


def mat_principled(name, color, rough=0.35, metal=0.0, transmission=0.0,
                   ior=1.45, coat=0.0, emission=None, emission_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["IOR"].default_value = ior
    for key in ("Transmission Weight", "Transmission"):
        if key in p.inputs:
            p.inputs[key].default_value = transmission
            break
    for key in ("Coat Weight", "Clearcoat"):
        if key in p.inputs:
            p.inputs[key].default_value = coat
            break
    if emission is not None:
        for key in ("Emission Color", "Emission"):
            if key in p.inputs:
                p.inputs[key].default_value = (*emission, 1)
                break
        if "Emission Strength" in p.inputs:
            p.inputs["Emission Strength"].default_value = emission_strength
    return m


def floor(color=None, size=60, z=0.0, rough=0.6):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    o = bpy.context.object
    o.name = "Floor"
    o.data.materials.append(mat_principled("FloorMat", color or BRAND["bg"], rough=rough))
    return o


def area_light(name, loc, rot, size, energy, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.size = size
    d.energy = energy
    d.color = color
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    return o


def three_point(key=900, fill=250, rim=500, scale=1.0):
    area_light("Key", (4 * scale, -5 * scale, 8 * scale), (math.radians(40), 0, math.radians(35)), 5 * scale, key)
    area_light("Fill", (-6 * scale, -3 * scale, 4 * scale), (math.radians(60), 0, math.radians(-60)), 6 * scale, fill,
               (0.85, 0.95, 1.0))
    area_light("Rim", (0, 7 * scale, 6 * scale), (math.radians(-50), 0, math.radians(180)), 4 * scale, rim,
               (1.0, 0.85, 1.0))


def camera(loc, look_at, lens=50):
    d = bpy.data.cameras.new("Cam")
    d.lens = lens
    d.sensor_fit = "VERTICAL"
    o = bpy.data.objects.new("Cam", d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    point_at(o, look_at)
    bpy.context.scene.camera = o
    return o


def point_at(obj, target):
    from mathutils import Vector
    direction = Vector(target) - Vector(obj.location)
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def key_loc(obj, frame, loc):
    obj.location = loc
    obj.keyframe_insert("location", frame=frame)


def key_rot(obj, frame, rot):
    obj.rotation_euler = rot
    obj.keyframe_insert("rotation_euler", frame=frame)


def set_linear(obj):
    """Make all keyframes linear: we bake per-frame values, so no smoothing."""
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_back(x, s=1.4):
    """Ease-out with a small overshoot that settles exactly at 1 (the 'lock')."""
    x = min(max(x, 0.0), 1.0)
    x -= 1
    return x * x * ((s + 1) * x + s) + 1
