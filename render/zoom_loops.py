"""Scale-recursive zoom loops ("infinite zoom"), the format of the owner's references.

Idea: the scene is an endless chain of copies of one small set, level i being level 0
scaled by s**i about a fixed point F (s < 1). Each level plays the same short action
h(t) with its own time offset, pose_i(p) = h(m*p + dir*i). The camera moves along the
same similarity: C(p) = F + s**(dir*m*p) * (C0 - F), with a fixed orientation.

At p = 1 every level has the state level i - dir*m had at p = 0, and the camera has
been scaled by s**(dir*m) about F, so frame N is exactly frame 0 scaled about F: a
similarity of the whole world, which projects to the identical image. The loop seam
is therefore exact, with the camera moving at the same speed across the seam.

Everything that would break scale invariance is scaled with the camera: aperture
(f-stop), focus distance, clip range. Lighting is a sun (direction only) plus a
uniform world colour, both scale invariant.
"""
import math
import bpy
import bmesh
from mathutils import Matrix, Vector

import scene_common as sc

PRIMARY = {
    "red": (0.86, 0.06, 0.05), "yellow": (0.98, 0.70, 0.02), "blue": (0.03, 0.20, 0.90),
    "green": (0.10, 0.62, 0.12), "magenta": (0.62, 0.04, 0.66), "orange": (0.98, 0.32, 0.02),
    "lime": (0.55, 0.88, 0.04), "white": (0.85, 0.85, 0.85),
}


def _plastic(name, color, rough=0.22):
    return sc.mat_principled(name, color, rough=rough, coat=0.6)


def _bright_world(scene, sun_rot=(math.radians(38), 0, math.radians(28)), sun=3.6):
    scene["lcr_look"] = "AgX - Punchy"
    sc.world(scene, (0.80, 0.83, 0.88), 0.55)
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy = sun
    d.angle = math.radians(6)
    o = bpy.data.objects.new("Sun", d)
    scene.collection.objects.link(o)
    o.rotation_euler = sun_rot


def _scale_about(F, k):
    return Matrix.Translation(F) @ Matrix.Scale(k, 4) @ Matrix.Translation(-F)


def _camera(scene, C0, F, lens, fstop0):
    cam = sc.camera(tuple(C0), tuple(F), lens=lens)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_blades = 0
    rot = cam.rotation_euler.to_matrix().to_4x4()
    D0 = (C0 - F).length
    def place(scale):
        cam.matrix_world = Matrix.Translation(F + (C0 - F) * scale) @ rot
        cam.data.dof.focus_distance = D0 * scale
        cam.data.dof.aperture_fstop = fstop0 / scale        # aperture radius scales with the camera
        cam.data.clip_start = 0.02 * scale
        cam.data.clip_end = 4000.0
    return place


def _apply(handler):
    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(handler)


def _cyl_cutter(x, y, r, h):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=r, depth=h, location=(x, y, 0))
    return bpy.context.object


# --------------------------------------------------------------------------
# A. Button Drop: a plastic sewing button drops into the middle of a bigger
#    button, bounces twice and settles; the camera keeps zooming in, so the
#    new button becomes the floor for the next, smaller one. 3 drops per loop.
# --------------------------------------------------------------------------
def _button_mesh(name, mat):
    R, H = 1.0, 0.22
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=R, depth=H, location=(0, 0, H / 2))
    b = bpy.context.object
    b.name = name
    holes = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            holes.append(_cyl_cutter(sx * 0.36, sy * 0.36, 0.105, 1.0))
    for hcut in holes:
        m = b.modifiers.new("hole", "BOOLEAN")
        m.object = hcut
        m.operation = "DIFFERENCE"
        m.solver = "EXACT"
        bpy.context.view_layer.objects.active = b
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(hcut, do_unlink=True)
    bev = b.modifiers.new("bev", "BEVEL")
    bev.width = 0.035
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bpy.ops.object.modifier_apply(modifier=bev.name)
    # raised rim
    bpy.ops.mesh.primitive_torus_add(major_radius=0.88, minor_radius=0.075, major_segments=96,
                                     minor_segments=18, location=(0, 0, H))
    rim = bpy.context.object
    bpy.ops.object.select_all(action="DESELECT")
    rim.select_set(True)
    b.select_set(True)
    bpy.context.view_layer.objects.active = b
    bpy.ops.object.join()
    bpy.ops.object.shade_smooth()
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
    except Exception:
        pass
    b.data.materials.clear()
    b.data.materials.append(mat)
    me = b.data
    bpy.data.objects.remove(b, do_unlink=True)
    return me, H


def _drop_h(t, Z0):
    """Local pose of one dropping button at level time t (1 = one level period).
    Returns (visible, dz, spin, tilt). Fall 0..0.34, land, two bounces, settle by 0.56."""
    if t < 0:
        return False, Z0, -2.2, 0.55
    t_land = 0.34
    if t < t_land:
        x = t / t_land
        dz = Z0 * (1 - x * x)                       # gravity: starts at rest, accelerates
        spin = -2.2 * (1 - sc.smoothstep(x))
        tilt = 0.55 * (1 - x) ** 1.5
        return True, dz, spin, tilt
    for (a, b, hgt) in ((t_land, 0.46, 0.55), (0.46, 0.53, 0.14)):
        if t < b:
            x = (t - a) / (b - a)
            return True, hgt * 4 * x * (1 - x), 0.0, 0.05 * hgt * math.sin(math.pi * x)
    return True, 0.0, 0.0, 0.0


def build_button_drop(scene, params, N):
    m = 3                     # drops per loop
    k = params.get("k", 3.0)  # each button is k times smaller than the one below
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "yellow", "blue"])]
    _bright_world(scene)
    meshes = []
    for j, c in enumerate(cols):
        me, H = _button_mesh(f"Button{j}", _plastic(f"Plastic{j}", c))
        meshes.append(me)
    F = Vector((0, 0, H / (1 - s)))           # child sits centred on the parent's top face
    Z0 = 13.0                                 # drop height in the button's own units
    levels = list(range(-5, 5))
    objs = {}
    for i in levels:
        o = bpy.data.objects.new(f"Btn{i}", meshes[i % m])
        scene.collection.objects.link(o)
        objs[i] = o
    pitch = math.radians(params.get("pitch_deg", 52))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.35, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.22))
    pivot = Vector((0, 0, H / 2))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, o in objs.items():
            vis, dz, spin, tilt = _drop_h(m * p - i + 1, Z0)
            o.hide_render = not vis
            o.hide_viewport = not vis
            local = (Matrix.Translation((0, 0, dz)) @ Matrix.Translation(pivot)
                     @ Matrix.Rotation(spin, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
                     @ Matrix.Translation(-pivot))
            o.matrix_world = _scale_about(F, s ** i) @ local
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(1, m + 1):
        for (tt, kind, g) in ((0.34, "impact", 1.0), (0.34, "click", 0.8), (0.46, "click", 0.45),
                              (0.53, "tick", 0.35)):
            ev.append({"t": round(((tt + n - 1) / m % 1.0) * T, 4), "kind": kind, "gain": g})
    return ev


# --------------------------------------------------------------------------
# B. Tile Slide: a 3x3 sliding-tile board; three tiles slide one after another
#    into the gap and lock with a click. The camera pulls back the whole time:
#    each board turns out to sit on the centre tile of a bigger board.
# --------------------------------------------------------------------------
RING = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1)]   # border cells, in order


def _rounded_box(name, sx, sy, sz, mat, bevel=0.08):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, sz / 2))
    o = bpy.context.object
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new("bev", "BEVEL")
    b.width = bevel
    b.segments = 5
    bpy.ops.object.modifier_apply(modifier=b.name)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    me = o.data
    me.name = name
    bpy.data.objects.remove(o, do_unlink=True)
    return me


def build_tile_slide(scene, params, N):
    m = 3
    k = params.get("k", 3.6)
    s = 1.0 / k
    pitch_deg = params.get("pitch_deg", 58)
    cols = [PRIMARY[c] for c in params.get("colors", ["green", "magenta", "orange"])]
    base_col = PRIMARY["white"]
    _bright_world(scene, sun_rot=(math.radians(34), 0, math.radians(-32)))
    gap = 1.06                       # cell pitch
    base_h, tile_h, tile_w = 0.24, 0.34, 0.96
    base_w = 3 * gap + 0.22
    base_me = _rounded_box("Base", base_w, base_w, base_h, _plastic("BaseMat", base_col, 0.3), 0.07)
    tile_mes = [_rounded_box(f"Tile{j}", tile_w, tile_w, tile_h, _plastic(f"TileMat{j}", c), 0.09)
                for j, c in enumerate(cols)]
    centre_me = tile_mes  # centre tile uses the level colour as well
    h0 = base_h + tile_h
    F = Vector((0, 0, h0 / (1 - s)))

    def cell_xy(c):
        return Vector(((c[0] - 1) * gap, (c[1] - 1) * gap, base_h))

    # gap starts at RING[0]; slide j moves the tile at RING[j+1] into RING[j]
    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        base = bpy.data.objects.new(f"Base{i}", base_me)
        scene.collection.objects.link(base)
        tiles = []
        for ci, c in enumerate(RING[1:], start=1):
            o = bpy.data.objects.new(f"T{i}_{ci}", tile_mes[i % m])
            scene.collection.objects.link(o)
            tiles.append((ci, o))
        centre = bpy.data.objects.new(f"C{i}", tile_mes[(i + 1) % m])
        scene.collection.objects.link(centre)
        lv[i] = (base, tiles, centre)

    starts = (0.06, 0.38, 0.70)
    dur = 0.20

    def tile_pos(ci, t):
        """Ring cell index ci (1..8) of a tile; slides j=0..2 move ring tile j+1 to cell j."""
        j = ci - 1
        if j < len(starts):
            x = (t - starts[j]) / dur
            a, b = cell_xy(RING[ci]), cell_xy(RING[ci - 1])
            if x <= 0:
                return a
            if x >= 1:
                return b
            return a.lerp(b, sc.ease_back(x, 1.1))
        return cell_xy(RING[ci])

    pitch = math.radians(pitch_deg)
    D0 = params.get("dist", 6.2)
    C0 = F + Vector((-0.30, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.22))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (base, tiles, centre) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            base.matrix_world = S
            centre.matrix_world = S @ Matrix.Translation(cell_xy((1, 1)))
            for ci, o in tiles:
                o.matrix_world = S @ Matrix.Translation(tile_pos(ci, t))
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for j in range(m):                 # level -j is the dominant board during p in [j/m, (j+1)/m)
        for st in starts:
            ev.append({"t": round(((st + j) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.35})
            ev.append({"t": round(((st + dur * 0.62 + j) / m % 1.0) * T, 4), "kind": "click", "gain": 1.0})
    ev.append({"kind": "roll", "gain": 0.18})
    return ev


# --------------------------------------------------------------------------
# C. Gear Stack: a ratchet gear turns one notch at a time with a click; on its
#    hub sits a smaller gear doing the same, and so on. Neighbouring levels turn
#    opposite ways. The camera spirals in toward the top of the endless stack.
# --------------------------------------------------------------------------
def build_gear_stack(scene, params, N):
    from concepts import gear_mesh
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "orange", "lime"])]
    _bright_world(scene, sun_rot=(math.radians(36), 0, math.radians(40)))
    teeth = params.get("teeth", 16)
    depth = 0.30
    meshes = []
    r_out = 1.0
    for j, c in enumerate(cols):
        o, r_pitch, r_out0 = gear_mesh(f"G{j}", teeth, 2.0 / (teeth + 2), depth, 0)
        o.data.materials.append(_plastic(f"GearMat{j}", c))
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.modifier_apply(modifier="bev")
        # hub cap on top: the next (smaller) gear rests on it
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.42, depth=0.10, location=(0, 0, depth / 2 + 0.05))
        hub = bpy.context.object
        hub.data.materials.append(_plastic(f"HubMat{j}", PRIMARY["white"], 0.3))
        bpy.ops.object.select_all(action="DESELECT")
        hub.select_set(True)
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.join()
        bpy.ops.object.shade_smooth()
        try:
            bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
        except Exception:
            pass
        o.data.transform(Matrix.Translation((0, 0, depth / 2)))   # base at z = 0
        meshes.append(o.data)
        bpy.data.objects.remove(o, do_unlink=True)
    h0 = depth + 0.10
    F = Vector((0, 0, h0 / (1 - s)))
    step = 2 * math.pi / teeth
    notches = params.get("notches", 3)          # notches per level period
    spins = [1, -1, 1]

    def ang(t):
        """Ratchet: `notches` quick turns per unit of t, each with a small overshoot."""
        n = math.floor(t * notches)
        x = (t * notches - n) / 0.38
        frac = sc.ease_back(x, 1.6) if x < 1 else 1.0
        return (n + frac) * step

    levels = list(range(-5, 9))
    objs = {}
    for i in levels:
        o = bpy.data.objects.new(f"Gear{i}", meshes[i % m])
        scene.collection.objects.link(o)
        objs[i] = o
    pitch = math.radians(params.get("pitch_deg", 55))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.25, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.22))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, o in objs.items():
            t = m * p - i
            o.matrix_world = _scale_about(F, s ** i) @ Matrix.Rotation(spins[i % m] * ang(t), 4, "Z")
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for q in range(m * notches):               # one click per notch of the dominant gear
        ev.append({"t": round(((q + 0.38 * 0.7) / (m * notches)) % 1.0 * T, 4), "kind": "click", "gain": 1.0})
        ev.append({"t": round((q / (m * notches)) % 1.0 * T, 4), "kind": "tick", "gain": 0.3})
    return ev
