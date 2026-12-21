"""Stage catalogue set 2: more scale-recursive zoom-loop stages (same exact-seam
method as zoom_loops.py: level i is scaled by s**i about the fixed point F, the
child level stands on a part of its parent that never moves)."""
import math
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world, _scale_about, _camera, _apply
from zoom_loops2 import _finish, _bevel_apply
from zoom_loops3 import _join, _rod, _box, _step_ease


def _level_objs(scene, prefix, i, meshes):
    out = []
    for n, me in enumerate(meshes):
        o = bpy.data.objects.new(f"{prefix}{i}_{n}", me)
        scene.collection.objects.link(o)
        out.append(o)
    return out


def _ev(m, T, beats):
    """beats: list of (u in [0,1) of a level beat, kind, gain) -> loop events."""
    ev = []
    for n in range(m):
        for (u, kind, g) in beats:
            ev.append({"t": round(((u + n) / m % 1.0) * T, 4), "kind": kind, "gain": g})
    return ev


# --------------------------------------------------------------------------
# W. Pendulum Clock: the pendulum swings, the minute hand ticks round one step
#    per beat; a smaller clock stands on the flat roof. Zoom out.
# --------------------------------------------------------------------------
def build_pendulum_clock(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-30)))
    face_m = _plastic("ClockFace", (0.95, 0.94, 0.9), 0.3)
    ink = _plastic("ClockInk", (0.05, 0.05, 0.06), 0.3)
    brass = sc.mat_principled("Brass", (0.95, 0.72, 0.3), rough=0.2, metal=1.0)
    BW, BD, BH, FZ, FR = 1.4, 0.8, 2.6, 1.95, 0.5
    bodies = []
    for j, c in enumerate(cols):
        body = _box((0, 0, BH / 2), (BW, BD, BH), 0.06)
        trim = _box((0, 0, BH - 0.06), (BW + 0.12, BD + 0.12, 0.12), 0.03)
        win = _box((0, -BD / 2 - 0.01, 0.85), (0.8, 0.04, 1.0), 0.03)
        bodies.append(_finish(_join([body, trim, win]), _plastic(f"ClockBody{j}", c, 0.25)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=FR, depth=0.06, location=(0, -BD / 2 - 0.03, FZ),
                                        rotation=(math.radians(90), 0, 0))
    face = bpy.context.object
    marks = []
    for q in range(12):
        a = 2 * math.pi * q / 12
        marks.append(_box((0.4 * math.sin(a), -BD / 2 - 0.065, FZ + 0.4 * math.cos(a)), (0.04, 0.02, 0.09), 0))
        marks[-1].rotation_euler = (0, a, 0)
        bpy.ops.object.transform_apply(rotation=True)
    face_me = _finish(face, face_m)
    marks_me = _finish(_join(marks), ink)
    minute = _finish(_box((0, 0, 0.18), (0.04, 0.02, 0.4), 0), ink)
    hour = _finish(_box((0, 0, 0.12), (0.06, 0.02, 0.26), 0), ink)
    pend = _finish(_join([_rod((0, 0, 0), (0, 0, -0.75), 0.02, 12),
                          _rod((0, 0.01, -0.82), (0, -0.01, -0.82), 0.17, 48)]), brass)
    F = Vector((0, 0, BH / (1 - s)))
    A = math.radians(params.get("swing_deg", 22))

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "PC", i, [bodies[i % m], face_me, marks_me, minute, hour, pend]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 22))
    D0 = params.get("dist", 6.2)
    C0 = F + Vector((0.32, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.2

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, fc, mk, mn, hr, pd) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            for o in (b, fc, mk):
                o.matrix_world = S
            C = S @ Matrix.Translation((0, -BD / 2 - 0.08, FZ))
            mn.matrix_world = C @ Matrix.Rotation(2 * math.pi / 12 * _step_ease(t, 0.7), 4, "Y")
            hr.matrix_world = C @ Matrix.Translation((0, -0.005, 0)) @ \
                Matrix.Rotation(2 * math.pi / 144 * _step_ease(t, 0.7) + 1.0, 4, "Y")
            pd.matrix_world = S @ Matrix.Translation((0, -BD / 2 - 0.08, 1.4)) @ \
                Matrix.Rotation(A * math.sin(2 * math.pi * t), 4, "Y")
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.25, "tick", 0.6), (0.75, "tick", 0.45), (0.85, "click", 0.8)])


# --------------------------------------------------------------------------
# X. Seesaw Hop: a ball arcs from one end of a seesaw to the other and back; a
#    smaller seesaw stands on a pad behind it. Zoom out.
# --------------------------------------------------------------------------
def build_seesaw_hop(scene, params, N):
    m = 3
    k = params.get("k", 3.0)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["green", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(28)))
    white = _plastic("SeeW", PRIMARY["white"], 0.3)
    L, HP = 1.25, 0.62
    base = _finish(_box((0, -0.35, 0.06), (3.2, 2.2, 0.12), 0.04), white)
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.42, depth=0.5, location=(0, 0, 0),
                                        rotation=(math.radians(90), 0, math.radians(90)))
    o = bpy.context.object
    o.rotation_euler = (math.radians(90), math.radians(-90), 0)
    bpy.ops.object.transform_apply(rotation=True)
    o.location = (0, 0, HP - 0.42)
    _bevel_apply(o, 0.03)
    pivots, planks, balls = [], [], []
    for j, c in enumerate(cols):
        po = bpy.data.objects.new("pv", o.data.copy())
        scene.collection.objects.link(po)
        po.location = o.location
        pivots.append(_finish(po, _plastic(f"Pivot{j}", c, 0.25)))
        planks.append(_finish(_box((0, 0, 0.05), (2 * L + 0.2, 0.5, 0.1), 0.04),
                              _plastic(f"Plank{j}", cols[(j + 1) % m], 0.22)))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.17)
        balls.append(_finish(bpy.context.object, _plastic(f"SeeBall{j}", cols[(j + 2) % m], 0.15)))
    bpy.data.objects.remove(o, do_unlink=True)
    pad = _finish(_box((0, 0, 0.06), (1.1, 0.8, 0.12), 0.03), white)
    PAD = Vector((0, -1.0, 0.12))   # in front: the parent seesaw stays behind the camera's target
    F = (PAD + Vector((0, 0, 0.12))) / (1 - s)
    A = math.radians(params.get("tilt_deg", 13))
    H = float(params.get("hop", 1.3))

    def tilt(t):
        return A * math.cos(2 * math.pi * t)              # + : left end down

    def ball(t):
        u = (t % 1.0) * 2
        v = u - math.floor(u)
        side = -1 if math.floor(u) == 0 else 1            # leaves the left end first
        x0, x1 = side * (L - 0.15), -side * (L - 0.15)
        zl = HP + 0.1 - (L - 0.15) * math.sin(A) + 0.17
        return Vector((x0 + (x1 - x0) * v, 0, zl + H * 4 * v * (1 - v)))

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "SH", i, [base, pivots[i % m], planks[i % m], balls[i % m], pad]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 26))
    D0 = params.get("dist", 6.4)
    C0 = F + Vector((0.25, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = 0.08

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, pv, pl, bl, pd) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            b.matrix_world = S
            pv.matrix_world = S
            pl.matrix_world = S @ Matrix.Translation((0, 0, HP)) @ Matrix.Rotation(tilt(t), 4, "Y")
            bl.matrix_world = S @ Matrix.Translation(ball(t))
            pd.matrix_world = S @ Matrix.Translation(PAD)
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.0, "impact", 0.8), (0.5, "impact", 0.8), (0.02, "click", 0.5), (0.52, "click", 0.5)])


# --------------------------------------------------------------------------
# Y. Drawer Cabinet: drawers slide out and back one after another; a smaller
#    cabinet stands on top. Zoom out.
# --------------------------------------------------------------------------
def build_drawer_cabinet(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "orange", "lime"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-34)))
    knob_m = _plastic("Knob", PRIMARY["white"], 0.2)
    ND = int(params.get("drawers", 4))
    BW, BD, DH = 1.5, 1.1, 0.42
    BH = ND * DH + 0.2
    bodies = [_finish(_box((0, 0, BH / 2), (BW, BD, BH), 0.06), _plastic(f"Cab{j}", c, 0.25))
              for j, c in enumerate(cols)]
    drawers = []
    for j, c in enumerate(cols):
        front = _box((0, -0.02, 0), (BW - 0.16, 0.06, DH - 0.06), 0.025)
        tray = _box((0, BD / 2 - 0.05, -0.04), (BW - 0.24, BD - 0.1, DH - 0.16), 0.02)
        me = _finish(_join([front, tray]), _plastic(f"Drawer{j}", cols[(j + 1) % m], 0.22))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.06, location=(0, -0.09, 0))
        kn = bpy.context.object
        kn.data.materials.append(knob_m)
        d_o = bpy.data.objects.new("d", me)
        scene.collection.objects.link(d_o)
        me.materials.append(knob_m)
        kn.data.materials.clear()
        kn.data.materials.append(knob_m)
        jn = _join([d_o, kn])
        drawers.append(jn.data)
        bpy.data.objects.remove(jn, do_unlink=True)
    F = Vector((0, 0, BH / (1 - s)))
    OUT = float(params.get("slide", 0.55))

    def slide(q, t):
        x = (t - q / ND) % 1.0
        if x < 0.12:
            return OUT * sc.ease_back(x / 0.12, 1.3)
        if x < 0.22:
            return OUT
        if x < 0.32:
            u = (x - 0.22) / 0.1
            return OUT * (1 - u * u)
        return 0.0

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        objs = _level_objs(scene, "DC", i, [bodies[i % m]] + [drawers[(i + q) % m] for q in range(ND)])
        lv[i] = objs
    pitch = math.radians(params.get("pitch_deg", 26))
    D0 = params.get("dist", 6.4)
    C0 = F + Vector((0.4, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.16

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, objs in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            objs[0].matrix_world = S
            for q, o in enumerate(objs[1:]):
                z = 0.1 + DH * (ND - 1 - q) + DH / 2
                o.matrix_world = S @ Matrix.Translation((0, -BD / 2 - slide(q, t), z))
    _apply(handler)
    T = N / sc.FPS
    beats = []
    for q in range(ND):
        beats += [(q / ND + 0.11, "click", 0.7), (q / ND + 0.32, "impact", 0.6)]
    ev = _ev(m, T, beats)
    ev.append({"kind": "roll", "gain": 0.06})
    return ev


# --------------------------------------------------------------------------
# Z. Metronome: the arm swings and ticks at each end; a smaller metronome stands
#    on the flat top. Zoom out.
# --------------------------------------------------------------------------
def build_metronome(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["magenta", "orange", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(30)))
    cream = _plastic("Cream", (0.95, 0.9, 0.78), 0.3)
    metal = sc.mat_principled("ArmMetal", (0.85, 0.86, 0.9), rough=0.15, metal=1.0)
    H, R1, R2 = 2.2, 0.95, 0.46
    bodies = []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=R1, radius2=R2, depth=H, location=(0, 0, H / 2),
                                        rotation=(0, 0, math.radians(45)))
        o = bpy.context.object
        bpy.ops.object.transform_apply(rotation=True)
        _bevel_apply(o, 0.04, 3)
        bodies.append(_finish(o, _plastic(f"Metro{j}", c, 0.25), 30))
    plate = _finish(_box((0, -0.62, 0.42), (0.7, 0.04, 0.5), 0.02), cream)
    arm = _finish(_join([_rod((0, 0, 0), (0, 0, 1.55), 0.025, 12),
                         _box((0, 0, 1.05), (0.2, 0.08, 0.14), 0.03)]), metal)
    hub = _finish(_rod((0, -0.62, 0.3), (0, -0.76, 0.3), 0.06, 24), cream)
    F = Vector((0, 0, H / (1 - s)))
    A = math.radians(params.get("swing_deg", 28))

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "MT", i, [bodies[i % m], plate, hub, arm]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 24))
    D0 = params.get("dist", 5.6)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.18

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, pl, hb, ar) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            b.matrix_world = S
            pl.matrix_world = S
            hb.matrix_world = S
            ar.matrix_world = S @ Matrix.Translation((0, -0.8, 0.3)) @ \
                Matrix.Rotation(A * math.sin(2 * math.pi * t), 4, "Y")
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.25, "tick", 0.9), (0.75, "tick", 0.7)]) + [{"kind": "roll", "gain": 0.05}]


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# --------------------------------------------------------------------------
# B1. Windmill Hill: a round mesa with a windmill whose four sails turn; a smaller
#     mesa stands on the top beside it. Zoom out.
# --------------------------------------------------------------------------
def build_windmill_hill(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["lime", "orange", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-32)))
    white = _plastic("MillWhite", PRIMARY["white"], 0.3)
    roof_m = _plastic("MillRoof", PRIMARY["red"], 0.25)
    sail_m = _plastic("Sail", (0.96, 0.93, 0.85), 0.35)
    MR, MH = 1.6, 0.5
    WX, TH = -0.6, 1.5
    mesas = []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_cylinder_add(vertices=72, radius=MR, depth=MH, location=(0, 0, MH / 2))
        o = bpy.context.object
        _bevel_apply(o, 0.12, 4)
        mesas.append(_finish(o, _plastic(f"Mesa{j}", c, 0.3), 30))
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.42, radius2=0.28, depth=TH,
                                    location=(WX, 0.1, MH + TH / 2))
    tw = bpy.context.object
    _bevel_apply(tw, 0.03)
    tower = _finish(tw, white, 30)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.38, radius2=0.0, depth=0.5,
                                    location=(WX, 0.1, MH + TH + 0.25))
    roof = _finish(bpy.context.object, roof_m, 30)
    blades = []
    for q in range(4):
        b = _box((0, 0, 0.55), (0.24, 0.03, 0.8), 0.015)
        spar = _box((0, 0, 0.5), (0.05, 0.05, 1.0), 0.01)
        b = _join([b, spar])
        b.rotation_euler = (0, q * math.pi / 2, 0)
        bpy.ops.object.transform_apply(rotation=True)
        blades.append(b)
    hubp = _rod((0, 0.1, 0), (0, -0.12, 0), 0.08, 24)
    sails = _finish(_join(blades + [hubp]), sail_m)
    HUB = Vector((WX, -0.32, MH + TH - 0.05))
    CH = Vector((0.75, -0.15, MH))
    F = CH / (1 - s)

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "WM", i, [mesas[i % m], tower, roof, sails]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 24))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.35, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.05
    spd = float(params.get("turns", 0.5))       # quarter-turn multiples per beat keep 4-fold symmetry

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (me, tw_, rf, sl) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            for o in (me, tw_, rf):
                o.matrix_world = S
            sl.matrix_world = S @ Matrix.Translation(HUB) @ Matrix.Rotation(2 * math.pi * spd * t, 4, "Y")
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.0, "tick", 0.4), (0.5, "tick", 0.3)]) + [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# B2. Pinwheel Garden: a flowerpot with three pinwheels spinning on sticks; a
#     smaller pot sits in the middle of the soil. Zoom in.
# --------------------------------------------------------------------------
def build_pinwheel_garden(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["orange", "blue", "magenta"])]
    wheel_cols = [PRIMARY[c] for c in ("yellow", "lime", "red", "blue")]
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(28)))
    soil = _plastic("Soil", (0.32, 0.2, 0.12), 0.8)
    stick_m = _plastic("Stick", PRIMARY["white"], 0.3)
    PH, R0, R1 = 1.0, 0.62, 0.9
    pots = []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=R0, radius2=R1, depth=PH, location=(0, 0, PH / 2))
        o = bpy.context.object
        rim = _rod((0, 0, PH - 0.08), (0, 0, PH + 0.02), R1 + 0.06, 64)
        o = _join([o, rim])
        _bevel_apply(o, 0.03)
        pots.append(_finish(o, _plastic(f"Pot{j}", c, 0.3), 30))
    soil_me = _finish(_rod((0, 0, PH - 0.12), (0, 0, PH - 0.05), R1 - 0.02, 64), soil)
    TOP = PH - 0.05
    spots = [(0.58, 0.32, 1.25), (-0.58, 0.32, 1.05), (0.0, 0.66, 1.5)]
    sticks = _finish(_join([_rod((x, y, TOP), (x, y, TOP + h), 0.025, 12) for x, y, h in spots]), stick_m)
    wheels = []
    for q in range(4):
        bl = _box((0.16, 0, 0.1), (0.3, 0.02, 0.2), 0.01)
        bl.rotation_euler = (math.radians(12), q * math.pi / 2, 0)
        bpy.ops.object.transform_apply(rotation=True)
        wheels.append(_finish(bl, _plastic(f"Blade{q}", wheel_cols[q], 0.25)))
    pin = _finish(_rod((0, 0.03, 0), (0, -0.05, 0), 0.035, 16), stick_m)
    F = Vector((0, 0, TOP / (1 - s)))
    spd = [0.5, 0.75, 0.25]

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        objs = _level_objs(scene, "PG", i, [pots[i % m], soil_me, sticks])
        ws = [_level_objs(scene, f"PW{w}_", i, wheels + [pin]) for w in range(3)]
        lv[i] = (objs, ws)
    pitch = math.radians(params.get("pitch_deg", 38))
    D0 = params.get("dist", 5.4)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.08

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (objs, ws) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            for o in objs:
                o.matrix_world = S
            for w, parts in enumerate(ws):
                x, y, h = spots[w]
                M = S @ Matrix.Translation((x, y - 0.04, TOP + h)) @ \
                    Matrix.Rotation(-2 * math.pi * spd[w] * t, 4, "Y")
                for o in parts:
                    o.matrix_world = M
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.0, "click", 0.4), (0.5, "tick", 0.3)]) + [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# B3. Hourglass Flip: sand runs down, then the hourglass flips in its stand; a
#     smaller stand waits on the front step. Zoom out.
# --------------------------------------------------------------------------
def build_hourglass_flip(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "magenta", "orange"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(-26)))
    wood = _plastic("HGWood", (0.78, 0.55, 0.32), 0.45)
    glass = sc.mat_principled("HGGlass", (0.9, 0.97, 1.0), rough=0.05, transmission=0.9, ior=1.2)
    sand_m = _plastic("Sand", PRIMARY["yellow"], 0.6)
    GH, GR, NZ = 0.7, 0.36, 1.35          # half height, bulb radius, axis height
    stands = []
    for j, c in enumerate(cols):
        base = _box((0, 0.15, 0.15), (1.6, 1.5, 0.3), 0.05)
        step = _box((0, -0.85, 0.08), (1.3, 0.7, 0.16), 0.04)
        up1 = _box((-0.62, 0.15, 0.3 + NZ / 2 - 0.1), (0.16, 0.3, NZ + 0.1), 0.03)
        up2 = _box((0.62, 0.15, 0.3 + NZ / 2 - 0.1), (0.16, 0.3, NZ + 0.1), 0.03)
        stands.append(_finish(_join([base, step, up1, up2]), _plastic(f"HGStand{j}", c, 0.3)))
    AX = Vector((0, 0.15, NZ))
    # hourglass in its own frame, centred on the axis
    caps = _join([_rod((0, 0, GH), (0, 0, GH + 0.1), GR + 0.08, 48),
                  _rod((0, 0, -GH - 0.1), (0, 0, -GH), GR + 0.08, 48),
                  _rod((-0.62, 0, 0), (0.62, 0, 0), 0.05, 16)] +
                 [_rod((GR * math.cos(a), GR * math.sin(a), -GH), (GR * math.cos(a), GR * math.sin(a), GH), 0.03, 10)
                  for a in (math.radians(45), math.radians(165), math.radians(285))])
    caps_me = _finish(caps, wood)
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=GR - 0.03, radius2=0.04, depth=GH, location=(0, 0, GH / 2),
                                    rotation=(math.pi, 0, 0))
    g1 = bpy.context.object
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=GR - 0.03, radius2=0.04, depth=GH, location=(0, 0, -GH / 2))
    g2 = bpy.context.object
    glass_me = _finish(_join([g1, g2]), glass)
    # top sand: inverted cone with apex at the neck; bottom sand: pile on the floor
    bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=GR - 0.07, radius2=0.0, depth=GH - 0.08,
                                    location=(0, 0, (GH - 0.08) / 2), rotation=(math.pi, 0, 0))
    bpy.ops.object.transform_apply(location=True, rotation=True)
    top_sand = _finish(bpy.context.object, sand_m)
    bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=GR - 0.06, radius2=0.0, depth=0.42,
                                    location=(0, 0, 0.21))
    pile = _finish(bpy.context.object, sand_m)
    stream = _finish(_rod((0, 0, 0), (0, 0, -1), 0.012, 8), sand_m)
    STEP = Vector((0, -0.85, 0.16))
    F = STEP / (1 - s)
    FLOW = 0.72

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "HG", i, [stands[i % m], caps_me, glass_me, top_sand, pile, stream]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 22))
    D0 = params.get("dist", 5.6)
    C0 = F + Vector((0.32, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.16

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (st, cp, gl, ts, pl, sr) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            u = t - math.floor(t)
            f = min(1.0, u / FLOW)
            flip = math.pi * sc.ease_back(max(0.0, (u - FLOW) / (1 - FLOW)), 1.2) if u > FLOW else 0.0
            st.matrix_world = S
            G = S @ Matrix.Translation(AX) @ Matrix.Rotation(flip, 4, "X")
            cp.matrix_world = G
            gl.matrix_world = G
            a = max(1e-3, (1 - f)) ** (1 / 3)
            ts.matrix_world = G @ Matrix.Translation((0, 0, 0.04)) @ Matrix.Diagonal((a, a, a, 1))
            b = max(1e-3, f) ** (1 / 3)
            pl.matrix_world = G @ Matrix.Translation((0, 0, -GH)) @ Matrix.Diagonal((b, b, b, 1))
            on = 1.0 if 0.02 < f < 0.98 else 1e-3
            sr.matrix_world = G @ Matrix.Translation((0, 0, 0.04)) @ \
                Matrix.Diagonal((on, on, max(1e-3, GH + 0.04 - 0.42 * b), 1))
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(FLOW + 0.02, "click", 0.6), (0.99, "impact", 0.7)]) + [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# B4. Abacus Beads: bead groups slide across the rods one row after another and
#     slide back together; a smaller abacus stands on the top bar. Zoom out.
# --------------------------------------------------------------------------
def build_abacus_beads(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "blue", "lime"])]
    bead_cols = [PRIMARY[c] for c in ("yellow", "magenta", "orange", "blue")]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(30)))
    rod_m = sc.mat_principled("AbRod", (0.85, 0.86, 0.9), rough=0.15, metal=1.0)
    W, H, NR = 2.4, 1.9, 4
    frames = []
    for j, c in enumerate(cols):
        base = _box((0, 0, 0.1), (W + 0.3, 0.6, 0.2), 0.04)
        top = _box((0, 0, H - 0.08), (W + 0.3, 0.6, 0.16), 0.04)
        l = _box((-W / 2, 0, H / 2), (0.16, 0.3, H), 0.03)
        r = _box((W / 2, 0, H / 2), (0.16, 0.3, H), 0.03)
        frames.append(_finish(_join([base, top, l, r]), _plastic(f"AbFrame{j}", c, 0.3)))
    zs = [0.42 + q * (H - 0.75) / (NR - 1) for q in range(NR)]
    rods = _finish(_join([_rod((-W / 2, 0, z), (W / 2, 0, z), 0.025, 12) for z in zs]), rod_m)
    NB, BR = 3, 0.13
    beads = []
    for q in range(NR):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=BR)
        o = bpy.context.object
        o.scale = (0.75, 1.0, 1.0)
        beads.append(_finish(o, _plastic(f"Bead{q}", bead_cols[q], 0.15)))
    XL = -W / 2 + 0.1 + 0.75 * BR
    XR = W / 2 - 0.1 - 0.75 * BR - 2 * 1.5 * BR
    F = Vector((0, 0, H / (1 - s)))

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        fr = _level_objs(scene, "AB", i, [frames[i % m], rods])
        bs = [[_level_objs(scene, f"AD{q}_{b}_", i, [beads[q]])[0] for b in range(NB)] for q in range(NR)]
        lv[i] = (fr, bs)
    pitch = math.radians(params.get("pitch_deg", 20))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.18
    SL = 0.14

    def pos(q, u):
        a = 0.06 + q * 0.16
        go = sc.ease_back(min(1.0, max(0.0, (u - a) / SL)), 1.2) if u > a else 0.0
        back = _smooth((u - 0.8) / 0.15)
        return go * (1 - back)

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (fr, bs) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            u = t - math.floor(t)
            for o in fr:
                o.matrix_world = S
            for q in range(NR):
                g = pos(NR - 1 - q, u)
                for b, o in enumerate(bs[q]):
                    x = XL + 1.5 * BR * b + (XR - XL) * g
                    o.matrix_world = S @ Matrix.Translation((x, 0, zs[q]))
    _apply(handler)
    T = N / sc.FPS
    beats = [(0.06 + q * 0.16 + SL * 0.6, "click", 0.7) for q in range(NR)] + [(0.93, "impact", 0.6)]
    return _ev(m, T, beats) + [{"kind": "roll", "gain": 0.06}]
