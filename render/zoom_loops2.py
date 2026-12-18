"""More scale-recursive zoom-loop stages (same exact-seam method as zoom_loops.py).

D. Nest Box   - a box lid rattles, flips open, and a smaller closed box waits inside (zoom in)
E. Die Tumble - a die rolls over one edge onto the centre of a bigger die (zoom in)
F. Peg Pop    - pegs around a round board pop up and drop back; the board sits on the
                centre pedestal of a bigger board (zoom out)
"""
import math
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world, _scale_about, _camera, _apply, _rounded_box


def _finish(o, mat, smooth_angle=40):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)   # mesh keeps its placement
    bpy.ops.object.shade_smooth()
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(smooth_angle))
    except Exception:
        pass
    o.data.materials.clear()
    o.data.materials.append(mat)
    me = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    return me


def _bevel_apply(o, width, segments=4):
    b = o.modifiers.new("bev", "BEVEL")
    b.width = width
    b.segments = segments
    b.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=b.name)


# --------------------------------------------------------------------------
# D. Nest Box
# --------------------------------------------------------------------------
BOX_W, BOX_H, WALL, FLOOR, LID_T = 2.0, 0.9, 0.12, 0.12, 0.12


def _open_box_mesh(name, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, BOX_H / 2))
    o = bpy.context.object
    o.scale = (BOX_W, BOX_W, BOX_H)
    bpy.ops.object.transform_apply(scale=True)
    iw = BOX_W - 2 * WALL
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, FLOOR + BOX_H / 2 + 0.01))
    cut = bpy.context.object
    cut.scale = (iw, iw, BOX_H)
    bpy.ops.object.transform_apply(scale=True)
    m = o.modifiers.new("cut", "BOOLEAN")
    m.object = cut
    m.operation = "DIFFERENCE"
    m.solver = "EXACT"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cut, do_unlink=True)
    _bevel_apply(o, 0.035)
    return _finish(o, mat)


def _lid_mesh(name, mat, knob_mat):
    # hinge line is the local X axis; the lid extends toward -Y
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -BOX_W / 2, LID_T / 2))
    o = bpy.context.object
    o.scale = (BOX_W + 0.04, BOX_W + 0.04, LID_T)
    bpy.ops.object.transform_apply(scale=True)
    _bevel_apply(o, 0.04)
    me = _finish(o, mat)
    me.materials.append(knob_mat)
    # knob near the front edge
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.13,
                                         location=(0, -BOX_W + 0.22, LID_T + 0.05))
    k = bpy.context.object
    k.scale = (1, 1, 0.6)
    bpy.ops.object.transform_apply(scale=True)
    k.data.materials.append(knob_mat)
    lid = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(lid)
    bpy.ops.object.select_all(action="DESELECT")
    k.select_set(True)
    lid.select_set(True)
    bpy.context.view_layer.objects.active = lid
    bpy.ops.object.join()
    bpy.ops.object.shade_smooth()
    me = lid.data
    bpy.data.objects.remove(lid, do_unlink=True)
    return me


OPEN_DEG = 112.0


def _lid_angle(t):
    """Closed (0) until 0.08, two rattles, flips open 0.20..0.46 with an overshoot."""
    if t < 0.08:
        return 0.0
    if t < 0.20:
        x = (t - 0.08) / 0.12
        return math.radians(6.0) * abs(math.sin(2 * math.pi * x))
    if t < 0.46:
        x = (t - 0.20) / 0.26
        return math.radians(OPEN_DEG) * sc.ease_back(x, 1.3)
    return math.radians(OPEN_DEG)


def build_nest_box(scene, params, N):
    m = 3
    k = params.get("k", 3.0)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-24)))
    white = _plastic("Knob", PRIMARY["white"], 0.3)
    box_me = [_open_box_mesh(f"Box{j}", _plastic(f"BoxMat{j}", c)) for j, c in enumerate(cols)]
    lid_me = [_lid_mesh(f"Lid{j}", _plastic(f"LidMat{j}", c, 0.2), white) for j, c in enumerate(cols)]
    F = Vector((0, 0, FLOOR / (1 - s)))          # child box stands on the parent's floor
    hinge = Matrix.Translation((0, BOX_W / 2, BOX_H))
    levels = list(range(-4, 6))
    objs = {}
    for i in levels:
        b = bpy.data.objects.new(f"B{i}", box_me[i % m])
        l = bpy.data.objects.new(f"L{i}", lid_me[i % m])
        scene.collection.objects.link(b)
        scene.collection.objects.link(l)
        objs[i] = (b, l)
    pitch = math.radians(params.get("pitch_deg", 56))
    D0 = params.get("dist", 6.4)
    C0 = F + Vector((0.32, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.22))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (b, l) in objs.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            b.matrix_world = S
            l.matrix_world = S @ hinge @ Matrix.Rotation(-_lid_angle(t), 4, "X")
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for (tt, kind, g) in ((0.11, "tick", 0.4), (0.17, "tick", 0.35), (0.26, "click", 0.6),
                              (0.40, "impact", 0.8), (0.46, "click", 0.9)):
            ev.append({"t": round(((tt + n) / m % 1.0) * T, 4), "kind": kind, "gain": g})
    return ev


# --------------------------------------------------------------------------
# E. Die Tumble
# --------------------------------------------------------------------------
PIPS = {   # face normal -> pip positions on that face (u, v in -1..1)
    (0, 0, 1): [(0, 0)],
    (0, 0, -1): [(-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1)],
    (1, 0, 0): [(-1, -1), (1, 1)],
    (-1, 0, 0): [(-1, -1), (-1, 1), (1, -1), (1, 1), (0, 0)],
    (0, 1, 0): [(-1, -1), (0, 0), (1, 1)],
    (0, -1, 0): [(-1, -1), (-1, 1), (1, -1), (1, 1)],
}


def _die_mesh(name, mat, pip_mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
    o = bpy.context.object
    _bevel_apply(o, 0.12, 6)
    me = _finish(o, mat, 50)
    me.materials.append(pip_mat)
    die = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(die)
    pips = []
    for nrm, pts in PIPS.items():
        n = Vector(nrm)
        a = Vector((1, 0, 0)) if abs(n.x) < 0.5 else Vector((0, 1, 0))
        b = n.cross(a)
        for (u, v) in pts:
            c = Vector((0, 0, 0.5)) + n * 0.5 + a * (u * 0.25) + b * (v * 0.25)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=0.085, location=c)
            pp = bpy.context.object
            sc_v = [1.0, 1.0, 1.0]
            sc_v[[abs(x) for x in nrm].index(1)] = 0.18
            pp.scale = sc_v
            bpy.ops.object.transform_apply(scale=True)
            pp.data.materials.append(pip_mat)
            pips.append(pp)
    bpy.ops.object.select_all(action="DESELECT")
    for pp in pips:
        pp.select_set(True)
    die.select_set(True)
    bpy.context.view_layer.objects.active = die
    bpy.ops.object.join()
    bpy.ops.object.shade_smooth()
    me = die.data
    bpy.data.objects.remove(die, do_unlink=True)
    return me


def _tumble(t):
    """Local pose of a die at level time t: waits at x = -1, wobbles, rolls 90 degrees
    over its +X bottom edge onto the centre (0.22..0.50), small settle hop after."""
    if t < 0.10:
        return Matrix.Translation((-1.0, 0, 0))
    if t < 0.22:
        x = (t - 0.10) / 0.12
        a = math.radians(7.0) * math.sin(math.pi * x)          # rocks onto the edge and back
        piv = Vector((-0.5, 0, 0))
        return (Matrix.Translation(piv) @ Matrix.Rotation(a, 4, "Y")
                @ Matrix.Translation(-piv) @ Matrix.Translation((-1.0, 0, 0)))
    if t < 0.50:
        x = (t - 0.22) / 0.28
        e = x * x * (3 - 2 * x)
        a = math.radians(90.0) * e
        piv = Vector((-0.5, 0, 0))
        return (Matrix.Translation(piv) @ Matrix.Rotation(a, 4, "Y")
                @ Matrix.Translation(-piv) @ Matrix.Translation((-1.0, 0, 0)))
    roll = Matrix.Rotation(math.radians(90.0), 4, "Y")
    centre = Vector((0, 0, 0.5))
    R = Matrix.Translation(centre) @ roll @ Matrix.Translation(-centre)
    if t < 0.62:
        x = (t - 0.50) / 0.12
        return Matrix.Translation((0, 0, 0.12 * 4 * x * (1 - x))) @ R
    return R


def build_die_tumble(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(32)))
    pip = _plastic("Pip", PRIMARY["white"], 0.25)
    dies = [_die_mesh(f"Die{j}", _plastic(f"DieMat{j}", c, 0.18), pip) for j, c in enumerate(cols)]
    F = Vector((0, 0, 1.0 / (1 - s)))          # child rests centred on the parent's top face
    levels = list(range(-4, 7))
    objs = {}
    for i in levels:
        o = bpy.data.objects.new(f"D{i}", dies[i % m])
        scene.collection.objects.link(o)
        objs[i] = o
    pitch = math.radians(params.get("pitch_deg", 70))
    D0 = params.get("dist", 5.2)
    C0 = F + Vector((0.20, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 1.0))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, o in objs.items():
            o.matrix_world = _scale_about(F, s ** i) @ _tumble(m * p - i)
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for (tt, kind, g) in ((0.13, "tick", 0.35), (0.20, "tick", 0.3), (0.50, "impact", 1.0),
                              (0.50, "click", 0.7), (0.62, "tick", 0.4)):
            ev.append({"t": round(((tt + n) / m % 1.0) * T, 4), "kind": kind, "gain": g})
    return ev


# --------------------------------------------------------------------------
# F. Peg Pop
# --------------------------------------------------------------------------
def build_peg_pop(scene, params, N):
    m = 3
    k = params.get("k", 3.4)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["green", "magenta", "orange"])]
    _bright_world(scene, sun_rot=(math.radians(36), 0, math.radians(-38)))
    R, base_h = 1.6, 0.26
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=R, depth=base_h, location=(0, 0, base_h / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.05)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    base_tpl = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    ped_r, ped_h = 0.62, 0.30
    peg_r, peg_h = 0.26, 0.55
    peg_me, base_me = [], []
    for j, c in enumerate(cols):
        bo = bpy.data.objects.new(f"BaseTpl{j}", base_tpl.copy())
        scene.collection.objects.link(bo)
        base_me.append(_finish(bo, _plastic(f"PegBase{j}", c, 0.28)))
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=peg_r, depth=peg_h, location=(0, 0, peg_h / 2))
        o = bpy.context.object
        _bevel_apply(o, 0.08, 5)
        peg_me.append(_finish(o, _plastic(f"Peg{j}", c, 0.18)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=ped_r, depth=ped_h, location=(0, 0, ped_h / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    ped_white = _finish(o, _plastic("PedWhite", PRIMARY["white"], 0.3))
    h0 = base_h + ped_h
    F = Vector((0, 0, h0 / (1 - s)))
    n_pegs, ring_r = 6, 1.06
    order = params.get("order", [0, 2, 4])            # pegs that pop, one after another
    starts = (0.06, 0.38, 0.70)
    sink = peg_h - 0.10                               # resting pegs stick out 0.10 above the board

    def peg_z(q, t):
        z = base_h - sink
        for j, st in enumerate(starts):
            if order[j] != q:
                continue
            x = (t - st) / 0.24
            if 0 <= x < 0.45:
                z += sink * sc.ease_back(x / 0.45, 1.5)
            elif 0.45 <= x < 1:
                y = (x - 0.45) / 0.55
                z += sink * (1 - y * y)
        return z

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        b = bpy.data.objects.new(f"PB{i}", base_me[i % m])
        scene.collection.objects.link(b)
        ped = bpy.data.objects.new(f"PP{i}", ped_white)
        scene.collection.objects.link(ped)
        pegs = []
        for q in range(n_pegs):
            g = bpy.data.objects.new(f"PG{i}_{q}", peg_me[(i + 1 + q % 2) % m])
            scene.collection.objects.link(g)
            pegs.append(g)
        lv[i] = (b, ped, pegs)
    pitch = math.radians(params.get("pitch_deg", 58))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.28, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.22))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, ped, pegs) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            b.matrix_world = S
            ped.matrix_world = S @ Matrix.Translation((0, 0, base_h))
            for q, g in enumerate(pegs):
                a = 2 * math.pi * q / n_pegs + math.radians(15)
                g.matrix_world = S @ Matrix.Translation((ring_r * math.cos(a), ring_r * math.sin(a), peg_z(q, t)))
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for j in range(m):
        for st in starts:
            ev.append({"t": round(((st + j) / m % 1.0) * T, 4), "kind": "click", "gain": 0.9})
            ev.append({"t": round(((st + 0.24 + j) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.45})
    ev.append({"kind": "roll", "gain": 0.12})
    return ev

# --------------------------------------------------------------------------
# G. Brick Snap: two small toy bricks drop onto the end studs of a long brick
#    and snap in; the next level's long brick sits on the middle studs. Zoom out.
# --------------------------------------------------------------------------
def _brick_mesh(name, nx, ny, h, mat, pitch=1.0, stud_r=0.3, stud_h=0.2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, h / 2))
    o = bpy.context.object
    o.scale = (nx * pitch - 0.04, ny * pitch - 0.04, h)
    bpy.ops.object.transform_apply(scale=True)
    _bevel_apply(o, 0.05, 4)
    studs = []
    for ix in range(nx):
        for iy in range(ny):
            x = (ix - (nx - 1) / 2) * pitch
            y = (iy - (ny - 1) / 2) * pitch
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=stud_r, depth=stud_h,
                                                location=(x, y, h + stud_h / 2))
            st = bpy.context.object
            _bevel_apply(st, 0.04, 3)
            studs.append(st)
    bpy.ops.object.select_all(action="DESELECT")
    for st in studs:
        st.select_set(True)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.join()
    return _finish(o, mat, 35)


def build_brick_snap(scene, params, N):
    m = 3
    k = params.get("k", 2.8)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(38), 0, math.radians(30)))
    H, SH = 1.2, 0.2
    big = [_brick_mesh(f"Big{j}", 4, 2, H, _plastic(f"BigMat{j}", c, 0.2)) for j, c in enumerate(cols)]
    small = [_brick_mesh(f"Small{j}", 1, 2, 0.6, _plastic(f"SmallMat{j}", c, 0.2)) for j, c in enumerate(cols)]
    F = Vector((0, 0, (H + SH) / (1 - s)))          # child stands on the middle studs
    drops = ((0.08, -1.5), (0.42, 1.5))              # (start, x) of the two small bricks
    dur = 0.26
    Z0 = 7.0

    def small_pose(t, st, x):
        if t < st:
            return None
        u = (t - st) / dur
        if u < 0.62:
            v = u / 0.62
            z = Z0 * (1 - v * v)
        elif u < 1.0:
            v = (u - 0.62) / 0.38
            z = 0.25 * 4 * v * (1 - v)              # one small bounce, then snapped
        else:
            z = 0.0
        return Matrix.Translation((x, 0, H + z))

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        b = bpy.data.objects.new(f"BB{i}", big[i % m])
        scene.collection.objects.link(b)
        sm = []
        for j in range(2):
            o = bpy.data.objects.new(f"SB{i}_{j}", small[(i + 1 + j) % m])
            scene.collection.objects.link(o)
            sm.append(o)
        lv[i] = (b, sm)
    pitch = math.radians(params.get("pitch_deg", 60))
    D0 = params.get("dist", 7.0)
    C0 = F + Vector((0.45, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, sm) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            b.matrix_world = S
            for o, (st, x) in zip(sm, drops):
                M = small_pose(t, st, x)
                o.hide_render = M is None
                o.hide_viewport = M is None
                o.matrix_world = S @ (M if M is not None else Matrix.Translation((x, 0, H + Z0)))
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for j in range(m):
        for st, _x in drops:
            ev.append({"t": round(((st + dur * 0.62 + j) / m % 1.0) * T, 4), "kind": "impact", "gain": 0.8})
            ev.append({"t": round(((st + dur + j) / m % 1.0) * T, 4), "kind": "click", "gain": 1.0})
    return ev


# --------------------------------------------------------------------------
# H. Newton Cradle: the end balls swing and knock; a smaller cradle stands on a
#    plate on top of the frame. Zoom in.
# --------------------------------------------------------------------------
def build_newton_cradle(scene, params, N):
    m = 3
    k = params.get("k", 3.4)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "orange", "lime"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-30)))
    metal = sc.mat_principled("Chrome", (0.82, 0.84, 0.88), rough=0.12, metal=1.0)
    dark = _plastic("String", (0.05, 0.05, 0.06), 0.5)
    BAR_Z, L, R = 2.2, 1.3, 0.25
    xs = [-1.0, -0.5, 0.0, 0.5, 1.0]
    frames = []
    for j, c in enumerate(cols):
        parts = []
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.09))
        o = bpy.context.object
        o.scale = (3.8, 1.8, 0.18)
        bpy.ops.object.transform_apply(scale=True)
        _bevel_apply(o, 0.05)
        parts.append(o)
        for x in (-1.65, 1.65):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.08, depth=BAR_Z, location=(x, 0, BAR_Z / 2))
            parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.08, depth=3.38, location=(0, 0, BAR_Z),
                                            rotation=(0, math.radians(90), 0))
        parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, BAR_Z + 0.12))
        pl = bpy.context.object
        pl.scale = (1.3, 1.0, 0.08)
        bpy.ops.object.transform_apply(scale=True)
        _bevel_apply(pl, 0.03)
        parts.append(pl)
        bpy.ops.object.select_all(action="DESELECT")
        for q in parts:
            q.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        frames.append(_finish(parts[0], _plastic(f"Frame{j}", c, 0.25)))
    # one pendulum (string + ball) with its pivot at the origin
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=R, location=(0, 0, -L))
    ball = bpy.context.object
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.012, depth=L - R, location=(0, 0, -(L - R) / 2))
    st = bpy.context.object
    st.data.materials.append(dark)
    ball.data.materials.append(metal)
    bpy.ops.object.select_all(action="DESELECT")
    st.select_set(True)
    ball.select_set(True)
    bpy.context.view_layer.objects.active = ball
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)   # pivot at the origin
    bpy.ops.object.shade_smooth()
    pend = ball.data
    bpy.data.objects.remove(ball, do_unlink=True)
    top = BAR_Z + 0.16
    F = Vector((0, 0, top / (1 - s)))
    A = math.radians(params.get("swing_deg", 38))

    def angles(t):
        u = t % 1.0
        aL = A * math.sin(math.pi * u / 0.5) if u < 0.5 else 0.0
        aR = -A * math.sin(math.pi * (u - 0.5) / 0.5) if u >= 0.5 else 0.0
        return aL, aR

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        f = bpy.data.objects.new(f"NF{i}", frames[i % m])
        scene.collection.objects.link(f)
        ps = []
        for x in xs:
            o = bpy.data.objects.new(f"NP{i}_{x}", pend)
            scene.collection.objects.link(o)
            ps.append((x, o))
        lv[i] = (f, ps)
    pitch = math.radians(params.get("pitch_deg", 42))
    D0 = params.get("dist", 4.6)
    C0 = F + Vector((0.35, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.24          # frame the cradle under the zoom point, not the sky

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (f, ps) in lv.items():
            S = _scale_about(F, s ** i)
            aL, aR = angles(m * p - i)
            f.matrix_world = S
            for x, o in ps:
                a = aL if x == xs[0] else aR if x == xs[-1] else 0.0
                o.matrix_world = S @ Matrix.Translation((x, 0, BAR_Z)) @ Matrix.Rotation(a, 4, "Y")
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for tt in (0.0, 0.5):
            ev.append({"t": round(((tt + n) / m % 1.0) * T, 4), "kind": "click", "gain": 1.0})
            ev.append({"t": round(((tt + 0.01 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.5})
    return ev
