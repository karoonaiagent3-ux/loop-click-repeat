"""Stage formats that are not zoom loops: a fixed camera (or a world that moves under
a fixed camera) and motion that is a periodic function of the loop phase p in [0, 1),
so frame N equals frame 0 exactly."""
import math
import random
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world, _camera, _apply
from zoom_loops2 import _finish, _bevel_apply
from zoom_loops3 import _join, _rod, _box
from zoom_loops4 import _smooth, _clear_mat, _mesh_obj


def _cols(params, default):
    return [PRIMARY[c] for c in params.get("colors", default)]


def _put(o, mat, smooth=40):
    """Finish a mesh and keep it in the scene as an object (returns the object)."""
    me = _finish(o, mat, smooth)
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


_SWAY = {}


def _fixed_cam(scene, C0, F, lens=35, fstop=0.3, shift_y=0.0, sway_deg=4.0, bob=0.06):
    """Camera on a target, with a gentle periodic sway so no two frames are identical
    (QC rejects frozen stretches); the sway is periodic in the loop phase."""
    C0, F = Vector(C0), Vector(F)
    place = _camera(scene, C0, F, lens=lens, fstop0=fstop)
    place(1.0)
    cam = scene.camera
    cam.data.shift_y = shift_y

    def sway(p):
        a = math.radians(sway_deg) * math.sin(2 * math.pi * p)
        C = F + Matrix.Rotation(a, 3, "Z") @ (C0 - F) + Vector((0, 0, bob * math.sin(4 * math.pi * p)))
        cam.matrix_world = Matrix.Translation(C) @ (F - C).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    _SWAY["f"] = sway
    return place


def _apply_f(handler, N):

    def h(scn, *a):
        handler(scn, *a)
        f = _SWAY.get("f")
        if f:
            f((scn.frame_current % N) / N)
    _apply(h)


def _floor(color=(0.93, 0.9, 0.86), z=0.0, size=60):
    o = _box((0, 0, z - 0.05), (size, size, 0.1), 0)
    return _put(o, _plastic("Floor", color, 0.5))


def _hide(o):
    o.matrix_world = Matrix.Translation((0, 0, -500)) @ Matrix.Diagonal((1e-4, 1e-4, 1e-4, 1))


def _beats(T, beats):
    return [{"t": round((u % 1.0) * T, 4), "kind": k, "gain": g} for (u, k, g) in beats]


def _set_color(mat, c):
    p = mat.node_tree.nodes.get("Principled BSDF")
    if p:
        p.inputs["Base Color"].default_value = (*c, 1)


# --------------------------------------------------------------------------
# E1. Morph: a die morphs into a ball, the ball into a gear, the gear back into
#     the die, turning slowly above a plinth.
# --------------------------------------------------------------------------
def build_morph_shape(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    order = params.get("order", "die_ball_gear")
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(-30)))
    _floor()
    plinth = _rod((0, 0, 0), (0, 0, 0.35), 0.9, 64)
    _bevel_apply(plinth, 0.05, 3)
    _put(plinth, _plastic("MPlinth", PRIMARY["white"], 0.3), 30)
    R = 0.62
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=R)
    o = bpy.context.object
    o.name = "Morph"
    me = o.data
    dirs = [v.co.normalized() for v in me.vertices]

    def cube_pt(v):
        n = 10.0
        d = (abs(v.x) ** n + abs(v.y) ** n + abs(v.z) ** n) ** (1 / n)
        return v / d * 0.55

    teeth = int(params.get("teeth", 10))

    def gear_pt(v):
        c = math.hypot(v.x, v.y)
        th = math.atan2(v.y, v.x)
        n, h = 8.0, 0.2
        d = (c ** n + (abs(v.z) / h) ** n) ** (1 / n)
        tooth = max(-1.0, min(1.0, 2.5 * math.sin(teeth * th)))
        r = 0.7 * (1 + 0.13 * tooth)
        rad = (c / d) * r if c > 1e-6 else 0.0
        return Vector((math.cos(th) * rad, math.sin(th) * rad, v.z / d))

    o.shape_key_add(name="Basis")
    kc = o.shape_key_add(name="cube")
    kg = o.shape_key_add(name="gear")
    for q, v in enumerate(dirs):
        kc.data[q].co = cube_pt(v)
        kg.data[q].co = gear_pt(v)
    bpy.ops.object.shade_smooth()
    mat = _plastic("MorphMat", cols[0], 0.2)
    me.materials.append(mat)
    # die pips: only visible while it is a die
    pips = []
    pat = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)],
           4: [(-1, -1), (-1, 1), (1, -1), (1, 1)], 5: [(-1, -1), (-1, 1), (0, 0), (1, -1), (1, 1)],
           6: [(-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1)]}
    faces = [(Vector((0, 0, 1)), 1), (Vector((0, 0, -1)), 6), (Vector((1, 0, 0)), 3),
             (Vector((-1, 0, 0)), 4), (Vector((0, 1, 0)), 5), (Vector((0, -1, 0)), 2)]
    for nrm, cnt in faces:
        a = Vector((0, 1, 0)) if abs(nrm.z) > 0.5 else Vector((0, 0, 1))
        b = nrm.cross(a)
        for (x, y) in pat[cnt]:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.075,
                                                 location=nrm * 0.545 + a * 0.24 * x + b * 0.24 * y)
            bpy.context.object.scale = (1, 1, 1)
            pips.append(bpy.context.object)
    pip_me = _finish(_join(pips), _plastic("Pip", PRIMARY["white"], 0.3))
    pip = bpy.data.objects.new("Pips", pip_me)
    scene.collection.objects.link(pip)
    _fixed_cam(scene, (1.2, -4.6, 2.4), (0, 0, 1.15), lens=42, fstop=0.35, shift_y=-0.02)
    names = order.split("_")                         # three shapes in a cycle
    wts = {"die": (1.0, 0.0), "ball": (0.0, 0.0), "gear": (0.0, 1.0)}
    hold = 0.42

    def state(p):
        seg = p * 3
        n = int(seg) % 3
        u = seg - math.floor(seg)
        a, b = names[n], names[(n + 1) % 3]
        e = 0.0 if u < hold else sc.ease_back((u - hold) / (1 - hold), 1.25)
        ca, cb = wts[a], wts[b]
        w = (ca[0] + (cb[0] - ca[0]) * e, ca[1] + (cb[1] - ca[1]) * e)
        ia, ib = names.index(a), names.index(b)
        ef = max(0.0, min(1.0, e))
        col = tuple(cols[ia][j] + (cols[ib][j] - cols[ia][j]) * ef for j in range(3))
        return w, col, u, e

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        (wc, wg), col, u, e = state(p)
        kc.value, kg.value = wc, wg
        _set_color(mat, col)
        hop = 0.12 * math.sin(math.pi * min(1.0, max(0.0, (u - hold) / (1 - hold))))
        bob = 0.07 * math.sin(2 * math.pi * 6 * p)          # never still, even as a ball
        M = Matrix.Translation((0, 0, 1.15 + hop + bob)) @ Matrix.Rotation(2 * math.pi * p, 4, "Z") @ \
            Matrix.Rotation(math.radians(16) * math.sin(2 * math.pi * p * 3), 4, "X") @ Matrix.Rotation(math.radians(10) * math.sin(2 * math.pi * p * 4), 4, "Y")
        o.matrix_world = M
        ps = max(1e-4, wc ** 4)
        pip.matrix_world = M @ Matrix.Diagonal((ps, ps, ps, 1)) if wc > 0.02 else \
            Matrix.Translation((0, 0, -500)) @ Matrix.Diagonal((1e-4, 1e-4, 1e-4, 1))
    _apply_f(handler, N)
    T = N / sc.FPS
    beats = []
    for n in range(3):
        beats += [((n + hold) / 3, "tick", 0.4), ((n + 0.86) / 3, "impact", 0.6)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# E2. Endless Stairs: a marble hops up a spiral staircase that never ends; the
#     staircase turns and sinks under a fixed camera so the view repeats exactly.
# --------------------------------------------------------------------------
def build_endless_stairs(scene, params, N):
    cols = _cols(params, ["orange", "blue", "lime"])
    steps_per_turn = int(params.get("steps_per_turn", 16))
    M = int(params.get("hops", 9))                   # hops per loop
    _bright_world(scene, sun_rot=(math.radians(48), 0, math.radians(-35)))
    A = 2 * math.pi / steps_per_turn
    H = float(params.get("rise", 0.2))
    R0, R1, TH = 0.32, 1.45, 0.12
    ncol = len(cols)
    groups = [[] for _ in range(ncol)]
    for n in range(-36, 44):
        a0, a1 = n * A, (n + 1) * A + 0.01
        v, f = [], []
        segs = 6
        for q in range(segs + 1):
            a = a0 + (a1 - a0) * q / segs
            for r in (R0, R1):
                v.append((r * math.cos(a), r * math.sin(a), n * H))
                v.append((r * math.cos(a), r * math.sin(a), n * H - TH))
        for q in range(segs):
            b = 4 * q
            c = b + 4
            f += [(b, b + 2, c + 2, c), (b + 1, c + 1, c + 3, b + 3), (b + 2, b + 3, c + 3, c + 2),
                  (b, c, c + 1, b + 1)]
        f += [(0, 1, 3, 2), (4 * segs, 4 * segs + 2, 4 * segs + 3, 4 * segs + 1)]
        ob = _mesh_obj(f"Step{n}", v, f)
        groups[n % ncol].append(ob)
    step_objs = [_put(_join(g), _plastic(f"StepM{j}", cols[j], 0.3), 20) for j, g in enumerate(groups)]
    column = _put(_rod((0, 0, -36 * H - 2), (0, 0, 44 * H + 2), R0 + 0.01, 48),
                     _plastic("Column", PRIMARY["white"], 0.3))
    posts = []
    for n in range(-36, 44):
        a = (n + 0.5) * A
        posts.append(_rod((1.38 * math.cos(a), 1.38 * math.sin(a), n * H),
                          (1.38 * math.cos(a), 1.38 * math.sin(a), n * H + 0.5), 0.022, 8))
    rail_pts = []
    rail = _put(_join(posts), _plastic("Posts", PRIMARY["white"], 0.3))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.14)
    marble = _put(bpy.context.object, sc.mat_principled("Marble", PRIMARY["magenta"], rough=0.08, coat=1.0))
    world_objs = step_objs + [column, rail]
    RM = 0.95
    _fixed_cam(scene, (1.1, -4.3, 1.25), (0.05, -0.9, 0.35), lens=27, fstop=0.3)
    base_a = -math.pi / 2 - 0.5 * A            # the marble's step faces the camera

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        x = M * p
        n = math.floor(x)
        u = x - n
        Wm = Matrix.Rotation(base_a - x * A, 4, "Z") @ Matrix.Translation((0, 0, -x * H))
        for ob in world_objs:
            ob.matrix_world = Wm
        f = _smooth(min(1.0, u / 0.55))
        k = n + f
        arc = 0.32 * 4 * f * (1 - f)
        squash = 1.0
        if u > 0.55:
            w = (u - 0.55) / 0.45
            squash = 1 - 0.12 * math.sin(math.pi * min(1.0, w * 3)) * (1 - w)
        a = (k + 0.5) * A
        pos = Vector((RM * math.cos(a), RM * math.sin(a), k * H + 0.14 * squash + arc))
        marble.matrix_world = Wm @ Matrix.Translation(pos) @ Matrix.Diagonal((1 / squash ** 0.5, 1 / squash ** 0.5, squash, 1))
    _apply_f(handler, N)
    T = N / sc.FPS
    return _beats(T, [((q + 0.55) / M, "tick", 0.7) for q in range(M)]) + [{"kind": "roll", "gain": 0.06}]


# --------------------------------------------------------------------------
# E3. Portal: shapes fall into a portal on the floor block and drop out of the
#     portal in the ceiling block, falling forever.
# --------------------------------------------------------------------------
def build_portal_drop(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    _bright_world(scene, sun_rot=(math.radians(45), 0, math.radians(28)))
    _floor(z=-0.8)
    L = 3.1
    blk = _plastic("PortalBlock", (0.9, 0.9, 0.92), 0.35)
    _put(_box((0, 0, -0.4), (2.2, 2.2, 0.8), 0.06), blk)
    _put(_box((0, 0.2, L + 0.3), (2.2, 2.2, 0.6), 0.06), blk)
    orange = sc.mat_principled("PortalO", (1.0, 0.45, 0.05), rough=0.3, emission=(1.0, 0.45, 0.05), emission_strength=6)
    blue = sc.mat_principled("PortalB", (0.1, 0.5, 1.0), rough=0.3, emission=(0.1, 0.5, 1.0), emission_strength=6)
    hole = sc.mat_principled("PortalHole", (0.02, 0.02, 0.04), rough=0.5, emission=(0.05, 0.05, 0.18), emission_strength=1.0)
    PR = 0.58
    bpy.ops.mesh.primitive_torus_add(major_radius=PR, minor_radius=0.05, major_segments=64, minor_segments=12, location=(0, 0, 0.0))
    _put(bpy.context.object, orange)
    _put(_rod((0, 0, 0.0), (0, 0, 0.012), PR, 64), hole)
    bpy.ops.mesh.primitive_torus_add(major_radius=PR, minor_radius=0.05, major_segments=64, minor_segments=12, location=(0, 0, L))
    _put(bpy.context.object, blue)
    _put(_rod((0, 0, L - 0.012), (0, 0, L), PR, 64), hole)
    shapes = []
    kinds = params.get("shapes", ["cube", "ball", "ring"])
    for q, kd in enumerate(kinds):
        if kd == "cube":
            o = _box((0, 0, 0), (0.42, 0.42, 0.42), 0.06)
        elif kd == "ball":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.24)
            o = bpy.context.object
        else:
            bpy.ops.mesh.primitive_torus_add(major_radius=0.22, minor_radius=0.08, major_segments=48, minor_segments=12)
            o = bpy.context.object
        shapes.append(_put(o, _plastic(f"Shape{q}", cols[q % len(cols)], 0.2)))
    _fixed_cam(scene, (1.6, -6.4, 1.45), (0, 0, 1.5), lens=36, fstop=0.4)
    passes = int(params.get("passes", 2))           # passes per shape per loop
    K = len(shapes)
    PAD = 0.35
    span = L + 2 * PAD

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        for q, o in enumerate(shapes):
            ph = (p * passes + q / K) % 1.0
            z = L + PAD - span * ph
            spin = 2 * math.pi * (ph * 1.0 + q * 0.3)
            o.matrix_world = Matrix.Translation((0.06 * (q - 1), 0.05 * (q - 1), z)) @ \
                Matrix.Rotation(spin, 4, Vector((0.4, 1, 0.2)).normalized())
    _apply_f(handler, N)
    T = N / sc.FPS
    beats = []
    for q in range(K):
        for n in range(passes):
            beats.append((((n - q / K) + (PAD) / span) / passes, "tick", 0.45))
            beats.append((((n - q / K) + (L + PAD) / span) / passes, "click", 0.6))
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.09}]


# --------------------------------------------------------------------------
# E4. Fill and Drain: balls pour from a tube into a clear box, the trapdoor floor
#     opens and they drop away into the plinth, then it closes for the next fill.
# --------------------------------------------------------------------------
def build_fill_drain(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    ball_cols = cols + [PRIMARY[c] for c in ("lime", "magenta", "orange")]
    _bright_world(scene, sun_rot=(math.radians(46), 0, math.radians(-26)))
    _floor()
    BW, BD, BH, Z0 = 1.6, 1.0, 1.3, 1.05
    frame_m = _plastic("BoxFrame", PRIMARY["white"], 0.3)
    plinth = _box((0, 0, 0.15), (2.6, 2.0, 0.3), 0.05)
    legs = [_box((sx * (BW / 2 + 0.05), sy * (BD / 2 + 0.05), (0.3 + Z0) / 2), (0.08, 0.08, Z0 - 0.3), 0.02)
            for sx in (-1, 1) for sy in (-1, 1)]
    _put(_join([plinth] + legs), _plastic("FDPlinth", cols[0], 0.3))
    _put(_rod((0, 0, 0.3), (0, 0, 0.312), 1.02, 64), sc.mat_principled("FDHole", (0.02, 0.02, 0.03), rough=0.6))
    edges = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            edges.append(_box((sx * BW / 2, sy * BD / 2, Z0 + BH / 2), (0.05, 0.05, BH), 0.01))
    for sy in (-1, 1):
        for z in (Z0, Z0 + BH):
            edges.append(_box((0, sy * BD / 2, z), (BW + 0.05, 0.05, 0.05), 0.01))
    for sx in (-1, 1):
        for z in (Z0, Z0 + BH):
            edges.append(_box((sx * BW / 2, 0, z), (0.05, BD + 0.05, 0.05), 0.01))
    _put(_join(edges), frame_m)
    glass = _clear_mat("FDGlass", opacity=0.14)
    walls = [_box((0, sy * BD / 2, Z0 + BH / 2), (BW, 0.02, BH), 0) for sy in (-1, 1)] + \
            [_box((sx * BW / 2, 0, Z0 + BH / 2), (0.02, BD, BH), 0) for sx in (-1, 1)]
    _put(_join(walls), glass)
    doors = []
    for sx in (-1, 1):
        d = _box((-sx * BW / 4, 0, -0.02), (BW / 2 - 0.01, BD - 0.02, 0.04), 0.01)
        doors.append(_finish(d, _plastic(f"Door{sx}", cols[1], 0.3)))
    door_obj = []
    for q, me in enumerate(doors):
        ob = bpy.data.objects.new(f"DoorO{q}", me)
        scene.collection.objects.link(ob)
        door_obj.append(ob)
    TZ = Z0 + BH + 0.95
    _put(_rod((0, 0, TZ - 0.3), (0, 0, TZ + 2.5), 0.2, 32), _plastic("Tube", cols[2], 0.25))
    BR = 0.11
    rng = random.Random(int(params.get("seed", 3)))
    rest = []
    nx, ny = 6, 4
    for layer in range(4):
        off = 0.5 if layer % 2 else 0.0
        for iy in range(ny):
            for ix in range(nx):
                x = -BW / 2 + 0.16 + (ix + off * 0.5) * (BW - 0.32) / (nx - 0.5)
                y = -BD / 2 + 0.16 + (iy + off * 0.5) * (BD - 0.32) / (ny - 0.5)
                z = Z0 + BR + layer * BR * 1.75
                rest.append(Vector((x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.03, 0.03), z)))
    NB = len(rest)
    rng.shuffle(rest)
    rest.sort(key=lambda v: v.z)
    meshes = []
    for c in range(len(ball_cols)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=BR)
        meshes.append(_finish(bpy.context.object, _plastic(f"FDBall{c}", ball_cols[c], 0.15)))
    balls = []
    for q in range(NB):
        ob = bpy.data.objects.new(f"FDB{q}", meshes[q % len(meshes)])
        scene.collection.objects.link(ob)
        balls.append(ob)
    _fixed_cam(scene, (1.3, -5.6, 3.0), (0, 0, 1.55), lens=38, fstop=0.35)
    T = N / sc.FPS
    F0, F1, OPEN, CLOSE = 0.02, 0.6, 0.72, 0.9
    t_in = [F0 + (F1 - F0) * q / NB for q in range(NB)]
    g = 9.8
    FALL = 0.55                                       # seconds from the tube to the rest spot

    def door_angle(u):
        if u < OPEN:
            return 0.0
        if u < CLOSE:
            return math.radians(88) * _smooth((u - OPEN) / 0.05)
        return math.radians(88) * (1 - _smooth((u - CLOSE) / 0.06))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        a = door_angle(p)
        for q, sx in enumerate((-1, 1)):
            Hx = Vector((sx * BW / 2, 0, Z0))
            door_obj[q].matrix_world = Matrix.Translation(Hx) @ Matrix.Rotation(-sx * a, 4, "Y")
        for q, ob in enumerate(balls):
            ts = (p - t_in[q]) * T
            if ts < 0:
                _hide(ob)
                continue
            r = rest[q]
            src = Vector((0, 0, TZ))
            if ts < FALL:
                f = ts / FALL
                pos = src + (r - src) * f
                pos.z = src.z + (r.z - src.z) * f * f
            else:
                pos = r.copy()
                b = ts - FALL
                if b < 0.25:
                    pos.z += 0.06 * abs(math.sin(math.pi * b / 0.125)) * (1 - b / 0.25)
            td = (p - OPEN) * T - 0.02 * (r.z - Z0) / BR
            if td > 0:
                pos.z -= 0.5 * g * td * td
            if pos.z < 0.0:
                _hide(ob)
                continue
            ob.matrix_world = Matrix.Translation(pos)
    _apply_f(handler, N)
    beats = [((t_in[q] + FALL / T) % 1.0, "tick", 0.25) for q in range(0, NB, 2)]
    beats += [(OPEN, "click", 0.8), (OPEN + 0.06, "impact", 0.7), (CLOSE + 0.06, "click", 0.7)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# F1. Shatter and Reassemble: a crystal glass drops and shatters, then time runs
#     backwards: the shards fly home and the glass floats back up.
# --------------------------------------------------------------------------
def build_shatter_glass(scene, params, N):
    cols = _cols(params, ["blue", "magenta", "orange"])
    _bright_world(scene, sun_rot=(math.radians(50), 0, math.radians(30)))
    _floor(color=tuple(0.55 * v + 0.42 for v in cols[2]))
    rng = random.Random(int(params.get("seed", 11)))
    tint = tuple(0.45 * v + 0.5 for v in cols[0])
    glass = _clear_mat("Crystal", tint=tint, opacity=float(params.get("opacity", 0.42)))
    rim_m = _plastic("CrystalRim", cols[1], 0.2)
    RO, RI, GH = 0.46, 0.41, 0.95
    NA, NH = int(params.get("cols_a", 9)), 4
    a_cuts = sorted([2 * math.pi * (q + rng.uniform(-0.25, 0.25)) / NA for q in range(NA)])
    pieces = []

    def panel(a0, a1, z0, z1):
        v, f, segs = [], [], 4
        for q in range(segs + 1):
            a = a0 + (a1 - a0) * q / segs
            for (r, z) in ((RO, z0), (RO, z1), (RI, z1), (RI, z0)):
                v.append((r * math.cos(a), r * math.sin(a), z))
        for q in range(segs):
            b, c = 4 * q, 4 * q + 4
            for e in range(4):
                f.append((b + e, c + e, c + (e + 1) % 4, b + (e + 1) % 4))
        f += [(0, 1, 2, 3), (4 * segs + 3, 4 * segs + 2, 4 * segs + 1, 4 * segs)]
        return _mesh_obj("Shard", v, f)

    for ia in range(NA):
        a0, a1 = a_cuts[ia], a_cuts[(ia + 1) % NA] + (2 * math.pi if ia == NA - 1 else 0)
        hs = [0.06] + sorted(rng.uniform(0.12 + 0.2 * k, 0.28 + 0.2 * k) for k in range(NH - 1)) + [GH]
        for ih in range(NH):
            o = panel(a0, a1, hs[ih], hs[ih + 1])
            c = Vector((math.cos((a0 + a1) / 2) * (RO + RI) / 2, math.sin((a0 + a1) / 2) * (RO + RI) / 2,
                        (hs[ih] + hs[ih + 1]) / 2))
            pieces.append((_put(o, rim_m if ih == NH - 1 else glass, 20), c))
    for q in range(5):
        a0, a1 = 2 * math.pi * q / 5, 2 * math.pi * (q + 1) / 5
        v = [(0, 0, 0), (0, 0, 0.06)]
        f = []
        for s in range(5):
            a = a0 + (a1 - a0) * s / 4
            v += [(RO * math.cos(a), RO * math.sin(a), 0), (RO * math.cos(a), RO * math.sin(a), 0.06)]
        for s in range(4):
            b = 2 + 2 * s
            f += [(0, b, b + 2), (1, b + 3, b + 1), (b, b + 1, b + 3, b + 2)]
        o = _mesh_obj("Base", v, f)
        ca = (a0 + a1) / 2
        pieces.append((_put(o, rim_m, 20), Vector((0.25 * math.cos(ca), 0.25 * math.sin(ca), 0.03))))
    g = 9.8
    Z_TOP = float(params.get("drop", 1.7))
    S_DROP = 0.35
    S_HIT = S_DROP + math.sqrt(2 * Z_TOP / g)
    S_MAX = S_HIT + 2.2
    dyn = []
    for (ob, c) in pieces:
        d = Vector((c.x, c.y, 0))
        d = d.normalized() if d.length > 1e-6 else Vector((1, 0, 0))
        sp = rng.uniform(0.9, 2.3)
        v = d * sp + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0.6, 2.4) * (c.z / GH + 0.25)))
        axis = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
        w = rng.uniform(3, 11)
        zr = 0.03
        # landing time of the centre: c.z + v.z t - g t^2/2 = zr
        disc = v.z ** 2 + 2 * g * (c.z - zr)
        tl = (v.z + math.sqrt(max(0.0, disc))) / g
        dyn.append((ob, c, v, axis, w, tl, zr))
    T = N / sc.FPS
    U_FWD, U_BACK = 0.42, 0.6
    # forward real time over [0, U_FWD]; hold; then rewind with an ease
    u_hit = S_HIT / T

    def s_of(u):
        if u < U_FWD:
            return min(S_MAX, u * T)
        if u < U_BACK:
            return min(S_MAX, U_FWD * T)
        return min(S_MAX, U_FWD * T) * (1 - _smooth((u - U_BACK) / (1 - U_BACK - 0.03)))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        s = s_of(p)
        if s < S_HIT:
            fall = max(0.0, s - S_DROP)
            z = Z_TOP - 0.5 * g * fall * fall
            wob = math.radians(4) * math.sin(2 * math.pi * p * 2) if s < S_DROP + 0.01 else 0.0
            M = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(wob, 4, "X")
            for (ob, *_r) in dyn:
                ob.matrix_world = M
            return
        t = s - S_HIT
        for (ob, c, v, axis, w, tl, zr) in dyn:
            if t < tl:
                pos = c + v * t + Vector((0, 0, -0.5 * g * t * t))
                ang = w * t
            else:
                k = 5.0
                e = (1 - math.exp(-k * (t - tl))) / k
                pl = c + v * tl
                pos = Vector((pl.x + v.x * e, pl.y + v.y * e, zr))
                ang = w * (tl + e * 0.6)
            ob.matrix_world = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, axis) @ Matrix.Translation(-c)
    _apply_f(handler, N)
    _fixed_cam(scene, (0.4, -5.8, 2.3), (0.1, 0, 1.05), lens=31, fstop=0.35)
    return _beats(T, [(u_hit, "impact", 1.0), (u_hit + 0.01, "click", 0.8), (u_hit + 0.03, "tick", 0.6),
                      (u_hit + 0.06, "tick", 0.5), (U_BACK + 0.3, "click", 0.6), (0.985, "impact", 0.5)]) + \
        [{"kind": "roll", "gain": 0.06}]


# --------------------------------------------------------------------------
# F2. Slice and Rejoin: a knife cuts a layered sand block slice by slice, the
#     slices spread apart, then slide back into one block.
# --------------------------------------------------------------------------
def build_slice_rejoin(scene, params, N):
    cols = _cols(params, ["magenta", "lime", "orange"])
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(-30)))
    _floor(color=(0.95, 0.93, 0.9))
    board = _put(_box((0.35, 0, 0.05), (3.0, 1.6, 0.1), 0.04), _plastic("Board", (0.75, 0.55, 0.36), 0.5))
    NS = int(params.get("slices", 6))
    BW, BD, BH = 1.5, 0.95, 0.8
    sw = BW / NS
    sand = [sc.mat_principled(f"Sand{j}", c, rough=0.95) for j, c in enumerate(cols)]
    layers = int(params.get("layers", 3))
    lh = BH / layers
    slices = []
    for q in range(NS):
        x = -BW / 2 + sw * (q + 0.5)
        parts = []
        for L in range(layers):
            o = _box((x, 0, 0.1 + lh * (L + 0.5)), (sw - 0.004, BD, lh - 0.002), 0.01 if L == layers - 1 else 0.0)
            parts.append(_put(o, sand[(L + q * 0) % len(sand)], 20))
        slices.append((parts, x))
    steel = sc.mat_principled("Steel", (0.85, 0.86, 0.9), rough=0.12, metal=1.0)
    blade = _put(_box((0, 0, 0.55), (0.015, 1.25, 0.85), 0.004), steel)
    handle = _put(_box((0, 0, 1.12), (0.08, 1.35, 0.18), 0.04), _plastic("Handle", (0.08, 0.08, 0.1), 0.4))
    knife = [blade, handle]
    GAP = 0.16
    cuts = list(range(NS - 1, 0, -1))                # cut planes between q-1 and q, from the right
    C0, CD = 0.06, 0.1
    HOME = Vector((BW / 2 + 0.55, 0, 0.55))
    TOPZ = 0.55
    J0, J1 = 0.72, 0.92

    def knife_pos(p):
        if p < C0:
            return HOME
        n = int((p - C0) / CD)
        if n < len(cuts):
            u = (p - C0) / CD - n
            cx = -BW / 2 + sw * cuts[n] + GAP * (NS - cuts[n] - 1) * 0 
            off = sum(GAP for c in cuts[:n])
            cx = -BW / 2 + sw * cuts[n]
            prev = HOME if n == 0 else Vector((-BW / 2 + sw * cuts[n - 1], 0, TOPZ))
            if u < 0.3:
                f = _smooth(u / 0.3)
                return prev + (Vector((cx, 0, TOPZ)) - prev) * f
            if u < 0.62:
                return Vector((cx, 0, TOPZ - 0.82 * sc.smoothstep((u - 0.3) / 0.32)))
            return Vector((cx, 0, TOPZ - 0.82 * (1 - _smooth((u - 0.62) / 0.3))))
        last = Vector((-BW / 2 + sw * cuts[-1], 0, TOPZ))
        if p < J0:
            return last
        return last + (HOME - last) * _smooth((p - J0) / (J1 - J0))

    def offsets(p):
        off = [0.0] * NS
        for n, c in enumerate(cuts):
            tc = C0 + CD * (n + 0.62)
            f = sc.ease_back(min(1.0, max(0.0, (p - tc) / 0.06)), 1.3) if p > tc else 0.0
            for q in range(c, NS):
                off[q] += GAP * f
        back = sc.ease_back(min(1.0, max(0.0, (p - J0) / (J1 - J0))), 1.15) if p > J0 else 0.0
        return [o * (1 - back) for o in off]

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        off = offsets(p)
        for q, (parts, x) in enumerate(slices):
            lean = math.radians(7) * min(1.0, off[q] / GAP) * (1 if q > 0 else 0)
            piv = Vector((x + sw / 2, 0, 0.1))
            M = Matrix.Translation((off[q], 0, 0)) @ Matrix.Translation(piv) @ Matrix.Rotation(lean, 4, "Y") @ \
                Matrix.Translation(-piv)
            for o in parts:
                o.matrix_world = M
        kp = knife_pos(p)
        for o in knife:
            o.matrix_world = Matrix.Translation(kp - Vector((0, 0, 0.55)) + Vector((0, 0, 0.0)))
    _apply_f(handler, N)
    _fixed_cam(scene, (1.9, -4.4, 2.6), (0.3, 0, 0.45), lens=36, fstop=0.35)
    T = N / sc.FPS
    beats = [(C0 + CD * (n + 0.5), "click", 0.6) for n in range(len(cuts))]
    beats += [(C0 + CD * (n + 0.66), "tick", 0.4) for n in range(len(cuts))]
    beats += [(J1 - 0.02, "impact", 0.6)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.06}]


# --------------------------------------------------------------------------
# F3. Colour Sort: balls roll along a rail and drop into the tube of their colour;
#     when all are sorted the tube rack flips, empties into the bin and rights itself.
# --------------------------------------------------------------------------
def build_colour_sort(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(28)))
    _floor(color=(0.94, 0.92, 0.9))
    white = _plastic("CSWhite", PRIMARY["white"], 0.3)
    TX = [-0.62, 0.0, 0.62]
    ZC, TL, TR, BR = 1.05, 1.1, 0.17, 0.13
    ZT = 1.95
    _put(_box((0, 0, 0.17), (2.4, 0.9, 0.34), 0.05), _plastic("Bin", (0.2, 0.22, 0.26), 0.4))
    _put(_box((0, 0, 0.345), (1.9, 0.6, 0.01), 0), sc.mat_principled("BinHole", (0.02, 0.02, 0.03), rough=0.6))
    posts = _put(_join([_box((sx * 1.12, 0, (0.34 + ZC + 0.1) / 2), (0.1, 0.16, ZC + 0.1 - 0.34), 0.02)
                        for sx in (-1, 1)] +
                       [_box((sx * 1.12, 0, 1.4), (0.08, 0.12, 1.2), 0.02) for sx in (-1, 1)]), white)
    rail = _put(_join([_box((-0.42, 0, ZT - 0.04), (2.6, 0.3, 0.04), 0.01),
                       _box((-0.42, 0.15, ZT + 0.02), (2.6, 0.03, 0.09), 0.01),
                       _box((-0.42, -0.15, ZT + 0.02), (2.6, 0.03, 0.09), 0.01)]), white)
    _put(_rod((-2.9, 0, ZT + BR + 0.01), (-1.55, 0, ZT + BR + 0.01), BR + 0.05, 32), _plastic("Pipe", cols[1], 0.3))
    glass = _clear_mat("TubeGlass", opacity=0.18)
    rack_parts = []
    for q, x in enumerate(TX):
        tube = _rod((x, 0, ZC - TL / 2), (x, 0, ZC + TL / 2), TR, 40)
        rack_parts.append(_put(tube, glass, 30))
        cap = _rod((x, 0, ZC - TL / 2 - 0.05), (x, 0, ZC - TL / 2 + 0.02), TR + 0.03, 40)
        rack_parts.append(_put(cap, _plastic(f"Cap{q}", cols[q], 0.25)))
        rack_parts.append(_put(_rod((x, 0, ZC + TL / 2 - 0.04), (x, 0, ZC + TL / 2), TR + 0.02, 40), white))
    rack_parts.append(_put(_join([_box((0, 0, ZC), (2.15, 0.08, 0.08), 0.02)] +
                                 [_rod((sx * 1.07, 0, ZC), (sx * 1.14, 0, ZC), 0.07, 24) for sx in (-1, 1)]),
                           _plastic("RackBar", cols[2], 0.3)))
    rng = random.Random(int(params.get("seed", 5)))
    seq = [0, 1, 2] * 3
    rng.shuffle(seq)
    meshes = []
    for q, c in enumerate(cols):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=BR)
        meshes.append(_finish(bpy.context.object, _plastic(f"CSBall{q}", c, 0.12)))
    balls = []
    for q, ci in enumerate(seq):
        ob = bpy.data.objects.new(f"CSB{q}", meshes[ci])
        scene.collection.objects.link(ob)
        balls.append(ob)
    T = N / sc.FPS
    E0, ED, SPD = 0.03, 0.058, 2.2              # emit times, speed (units/s)
    X0 = -1.75
    g = 9.8
    stack = []
    cnt = [0, 0, 0]
    for q, ci in enumerate(seq):
        stack.append(cnt[ci])
        cnt[ci] += 1
    F0, F1, R0, R1 = 0.64, 0.71, 0.79, 0.88

    def flip(p):
        if p < F0:
            return 0.0
        if p < F1:
            return math.pi * sc.ease_back((p - F0) / (F1 - F0), 1.1)
        if p < R0:
            return math.pi
        if p < R1:
            return math.pi + math.pi * _smooth((p - R0) / (R1 - R0))
        return 0.0

    piv = Vector((0, 0, ZC))

    def rack_M(a):
        return Matrix.Translation(piv) @ Matrix.Rotation(a, 4, "X") @ Matrix.Translation(-piv)

    rel = F1 + 0.005

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        a = flip(p)
        RM = rack_M(a)
        for o in rack_parts:
            o.matrix_world = RM
        for q, ob in enumerate(balls):
            ci = seq[q]
            ts = (p - (E0 + ED * q)) * T
            x_t = TX[ci]
            rest_local = Vector((x_t, 0, ZC - TL / 2 + 0.02 + BR + stack[q] * 2 * BR))
            if ts < 0:
                _hide(ob)
                continue
            roll_t = (x_t - X0) / SPD
            if ts < roll_t:
                x = X0 + SPD * ts
                ob.matrix_world = Matrix.Translation((x, 0, ZT + BR)) @ Matrix.Rotation(-SPD * ts / BR, 4, "Y")
                continue
            tf = ts - roll_t
            zt = ZT + BR - 0.5 * g * tf * tf
            if p < F0 or zt > rest_local.z:
                z = max(zt, rest_local.z) if p < F0 else rest_local.z
                if p < F0:
                    ob.matrix_world = Matrix.Translation((x_t, 0, z))
                    continue
            if p < rel + 0.004 * stack[q]:
                ob.matrix_world = RM @ Matrix.Translation(rest_local)
                continue
            w0 = rack_M(math.pi) @ rest_local
            tr = (p - rel - 0.004 * stack[q]) * T
            z = w0.z - 0.5 * g * tr * tr
            if z < 0.3:
                _hide(ob)
            else:
                ob.matrix_world = Matrix.Translation((w0.x, w0.y, z))
    _apply_f(handler, N)
    _fixed_cam(scene, (0.9, -5.6, 2.2), (-0.2, 0, 1.15), lens=34, fstop=0.35)
    beats = []
    for q in range(9):
        ts = E0 + ED * q + ((TX[seq[q]] - X0) / SPD + math.sqrt(max(0.0, 2 * (ZT + BR - (ZC - TL / 2 + 0.02 + BR + stack[q] * 2 * BR)) / g))) / T
        beats.append((ts, "tick", 0.6))
    beats += [(F1, "click", 0.8), (F1 + 0.05, "impact", 0.6), (R1, "click", 0.6)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# F4. Paper Fold: a square sheet folds itself diagonally twice into a paper bird
#     that flaps its wings, then unfolds flat again.
# --------------------------------------------------------------------------
def build_paper_fold(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    _bright_world(scene, sun_rot=(math.radians(52), 0, math.radians(-28)))
    _floor(color=tuple(0.5 * v + 0.45 for v in cols[2]))
    S = 0.95
    O = Vector((0, 0, 0))
    A, B, C, D = Vector((-S, -S, 0)), Vector((S, -S, 0)), Vector((S, S, 0)), Vector((-S, S, 0))
    tris = {"S": (O, A, B), "E": (O, B, C), "N": (O, C, D), "W": (O, D, A)}
    back = _plastic("PaperFront", cols[0], 0.6)
    front = _plastic("PaperBack", (0.96, 0.94, 0.9), 0.6)
    lay = {"N": 0, "E": 1, "W": 2, "S": 3}           # stacking order once folded
    pieces = {}
    for k, (p0, p1, p2) in tris.items():
        objs = []
        for side, mat in ((1, front), (-1, back)):
            dz = side * 0.0025
            v = [tuple(p0 + Vector((0, 0, dz))), tuple(p1 + Vector((0, 0, dz))), tuple(p2 + Vector((0, 0, dz)))]
            f = [(0, 1, 2)] if side == 1 else [(0, 2, 1)]
            objs.append(_put(_mesh_obj(f"P{k}{side}", v, f), mat, 1))
        pieces[k] = objs
    AC = (C - A).normalized()
    OD = (D - O).normalized()

    def rot(axis, ang, through=O):
        return Matrix.Translation(through) @ Matrix.Rotation(ang, 4, axis) @ Matrix.Translation(-through)

    T1, T2, T3, FL, U1, U2 = 0.04, 0.2, 0.34, 0.42, 0.72, 0.84
    flaps = int(params.get("flaps", 4))

    def amounts(p):
        f1 = _smooth((p - T1) / 0.14) if p < U2 else 1 - _smooth((p - U2) / 0.12)
        f2 = _smooth((p - T2) / 0.13) if p < U1 else 1 - _smooth((p - U1) / 0.11)
        lift = _smooth((p - T3) / 0.08) if p < U1 else 1 - _smooth((p - U1) / 0.06)
        flap = 0.0
        if FL < p < U1 - 0.02:
            w = (p - FL) / (U1 - 0.02 - FL)
            flap = math.sin(2 * math.pi * flaps * w) * math.sin(math.pi * w)
        return f1, f2, lift, flap

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        f1, f2, lift, flap = amounts(p)
        R1 = rot(AC, -math.pi * f1 * 0.985)
        half = math.radians(48) + math.radians(26) * flap
        sg = float(params.get("wing_sign", -1))
        R2 = rot(OD, math.pi * f2 * 0.98 + sg * lift * (math.pi / 2 + half))
        Rb = rot(OD, sg * lift * (math.pi / 2 - half))
        G = Matrix.Translation((0, 0, 0.02 + 0.5 * lift + 0.08 * flap * lift)) @ \
            Matrix.Rotation(math.radians(-29) * lift, 4, "Z") @ Matrix.Translation((0.45 * lift, -0.5 * lift, 0))
        for k, objs in pieces.items():
            M = Matrix.Identity(4)
            if k in ("S", "E"):
                M = R1 @ M
            if k in ("W", "S"):
                M = R2 @ M
            else:
                M = Rb @ M
            M = Matrix.Translation((0, 0, 0.004 * lay[k] * (f1 + f2) / 2)) @ M
            for o in objs:
                o.matrix_world = G @ M
    _apply_f(handler, N)
    _fixed_cam(scene, (0.6, -4.8, 2.5), (0, 0.1, 0.55), lens=34, fstop=0.35)
    T = N / sc.FPS
    beats = [(T1 + 0.13, "click", 0.6), (T2 + 0.12, "click", 0.6), (T3 + 0.07, "tick", 0.5)]
    beats += [(FL + (U1 - 0.02 - FL) * (n + 0.25) / flaps, "tick", 0.35) for n in range(flaps)]
    beats += [(U1 + 0.1, "click", 0.5), (U2 + 0.11, "impact", 0.5)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.06}]
