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


def _clear_mat(name, tint=(0.92, 0.97, 1.0), opacity=0.22):
    """See-through glass that stays bright: mostly a transparent BSDF with a glossy coat
    (true transmission renders the contents dark at the pipeline's low sample counts)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1)
    gl = nt.nodes.new("ShaderNodeBsdfPrincipled")
    gl.inputs["Base Color"].default_value = (*tint, 1)
    gl.inputs["Roughness"].default_value = 0.05
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = opacity
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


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
        b = _box((0, 0, 0.62), (0.28, 0.03, 0.95), 0.015)
        spar = _box((0, 0, 0.56), (0.05, 0.05, 1.12), 0.01)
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
    C0 = F + Vector((-0.1, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.05
    scene.camera.data.shift_x = -0.14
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
    glass = _clear_mat("HGGlass")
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
                  for a in (math.radians(45), math.radians(135), math.radians(225), math.radians(315))])   # symmetric under the flip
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
    D0 = params.get("dist", 6.4)
    C0 = F + Vector((0.32, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = 0.14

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


def _beam_mat(name, color, strength=3.0, alpha=0.35):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = alpha
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try:
        m.blend_method = "BLEND"
    except Exception:
        pass
    return m


def _mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


# --------------------------------------------------------------------------
# C1. Gyro Rings: a gimbal of three rings turning on crossed axes; a smaller
#     gimbal floats at the centre of each. Zoom in through the rings.
# --------------------------------------------------------------------------
def build_gyro_rings(scene, params, N):
    m = 3
    k = params.get("k", 2.0)
    s = 1.0 / k
    pal = params.get("colors", ["red", "yellow", "blue", "lime", "magenta", "orange"])
    cols = [PRIMARY[c] for c in pal]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(30)))
    TUBE = 0.045
    radii = [1.0, 0.84, 0.68]
    rings = []
    for j in range(m):
        per = []
        for q, r in enumerate(radii):
            bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=TUBE, major_segments=96, minor_segments=16)
            o = bpy.context.object
            if q != 1:
                o.rotation_euler = (math.radians(90), 0, 0)          # vertical ring (XZ plane)
                bpy.ops.object.transform_apply(rotation=True)
            per.append(_finish(o, _plastic(f"Gyro{j}_{q}", cols[(2 * j + q) % len(cols)], 0.2)))
        rings.append(per)
    pins = _finish(_join([_rod((0, 0, 0.84 - 0.02), (0, 0, 1.0 + 0.02), 0.03, 12),
                          _rod((0, 0, -1.0 - 0.02), (0, 0, -0.84 + 0.02), 0.03, 12)]),
                   _plastic("GyroPin", PRIMARY["white"], 0.2))
    F = Vector((0, 0, 0))
    sp = [float(params.get("spin", 0.5)), 0.75, 1.0]

    levels = list(range(-5, 9))
    lv = {i: _level_objs(scene, "GY", i, rings[i % m] + [pins]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 24))
    D0 = params.get("dist", 1.18)
    C0 = F + Vector((0.35, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=20, fstop0=params.get("fstop", 0.6))
    # The camera crosses each ring's sphere once per level, at a fixed local phase.
    # Pick constant phase offsets so every ring is far from the camera's line of
    # sight at its crossing (otherwise a ring sweeps through the lens: black frames).
    cdir = (C0 - F).normalized()
    tq = [math.log(D0 / r) / math.log(k) for r in radii]

    def rings_at(t, ph):
        A = Matrix.Rotation(2 * math.pi * sp[0] * t + ph[0], 3, "Z")
        B = A @ Matrix.Rotation(2 * math.pi * sp[1] * t + ph[1], 3, "X")
        C = B @ Matrix.Rotation(2 * math.pi * sp[2] * t + ph[2], 3, "Z")
        return A, B, C

    def clearance(ph):
        worst = 9.0
        for q, tc in enumerate(tq):
            M = rings_at(tc, ph)[q]
            nrm = M @ (Vector((0, 0, 1)) if q == 1 else Vector((0, 1, 0)))
            worst = min(worst, abs(nrm.dot(cdir)))
        return worst
    grid = [math.pi * n / 24 for n in range(24)]
    phase = max(((a0, a1, 0.0) for a0 in grid for a1 in grid), key=clearance)
    phase = max(((phase[0], phase[1], a2) for a2 in grid), key=clearance)

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (r1, r2, r3, pn) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            A3, B3, C3 = rings_at(t, phase)
            A, B, C = S @ A3.to_4x4(), S @ B3.to_4x4(), S @ C3.to_4x4()
            r1.matrix_world = A
            pn.matrix_world = A
            r2.matrix_world = B
            r3.matrix_world = C
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.0, "tick", 0.5), (0.5, "tick", 0.35)]) + [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# C2. Lighthouse Beam: a lighthouse on an island tray sweeps its beam round; a
#     smaller tray sits on a flat rock in the water. Zoom out.
# --------------------------------------------------------------------------
def build_lighthouse_beam(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["orange", "magenta", "lime"])]
    _bright_world(scene, sun_rot=(math.radians(38), 0, math.radians(-28)))
    sea = _plastic("Sea", (0.12, 0.45, 0.85), 0.12)
    rock = _plastic("Rock", (0.55, 0.52, 0.5), 0.6)
    white = _plastic("LHWhite", PRIMARY["white"], 0.3)
    red = _plastic("LHRed", PRIMARY["red"], 0.25)
    lamp = sc.mat_principled("Lamp", (1.0, 0.9, 0.5), rough=0.3, emission=(1.0, 0.85, 0.4), emission_strength=4.0)
    beam_m = _beam_mat("Beam", (1.0, 0.78, 0.3), 1.6, 0.32)
    TR = 2.4
    trays = []
    for j, c in enumerate(cols):
        rim = _rod((0, 0, 0), (0, 0, 0.22), TR, 96)
        _bevel_apply(rim, 0.05, 3)
        trays.append(_finish(rim, _plastic(f"Tray{j}", c, 0.3), 30))
    water = _finish(_rod((0, 0, 0.18), (0, 0, 0.24), TR - 0.12, 96), sea)
    IX, IY = -0.75, 0.55
    bpy.ops.mesh.primitive_cone_add(vertices=9, radius1=1.05, radius2=0.8, depth=0.5, location=(IX, IY, 0.45))
    isl = bpy.context.object
    _bevel_apply(isl, 0.08, 2)
    RX, RY, RZ = 1.05, -0.75, 0.42
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.95, radius2=0.84, depth=RZ - 0.15, location=(RX, RY, (RZ + 0.15) / 2))
    flat = bpy.context.object
    _bevel_apply(flat, 0.04, 2)
    rocks = _finish(_join([isl, flat]), rock, 20)
    TB, TH = 0.7, 1.7
    bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=0.32, radius2=0.22, depth=TH, location=(IX, IY, TB + TH / 2))
    tower = _finish(bpy.context.object, white, 30)
    stripes = _finish(_join([_rod((IX, IY, TB + z), (IX, IY, TB + z + 0.22), 0.325 - 0.1 * z / TH + 0.012, 40)
                             for z in (0.3, 0.9)]), red)
    LZ = TB + TH + 0.2
    lamp_me = _finish(_rod((IX, IY, TB + TH), (IX, IY, LZ + 0.18), 0.2, 32), lamp)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.27, radius2=0.0, depth=0.3, location=(IX, IY, LZ + 0.33))
    roof = _finish(_join([bpy.context.object, _rod((IX, IY, TB + TH - 0.04), (IX, IY, TB + TH + 0.04), 0.3, 32)]), red)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.42, radius2=0.03, depth=2.6, location=(0, 0, 0))
    b1 = bpy.context.object
    b1.rotation_euler = (0, math.radians(-90), 0)
    b1.location = (1.3 + 0.12, 0, 0)
    bpy.ops.object.transform_apply(location=True, rotation=True)
    beam = _finish(b1, beam_m)
    CH = Vector((RX, RY, RZ))
    F = CH / (1 - s)

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "LH", i, [trays[i % m], water, rocks, tower, stripes, lamp_me, roof, beam])
          for i in levels}
    pitch = math.radians(params.get("pitch_deg", 26))
    D0 = params.get("dist", 6.4)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = 0.04
    scene.camera.data.shift_x = -0.1

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, objs in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            for o in objs[:-1]:
                o.matrix_world = S
            objs[-1].matrix_world = S @ Matrix.Translation((IX, IY, LZ)) @ \
                Matrix.Rotation(-2 * math.pi * float(params.get("turns", 0.5)) * t, 4, "Z")
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.0, "tick", 0.3)]) + [{"kind": "roll", "gain": 0.09}]


# --------------------------------------------------------------------------
# C3. Folding Fan: a paper fan opens wide and snaps shut on its stand; a smaller
#     stand waits on the front step. Zoom in.
# --------------------------------------------------------------------------
def build_folding_fan(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "red", "lime"])]
    pleat_cols = [PRIMARY[c] for c in params.get("pleats", ["magenta", "yellow"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(26)))
    wood = _plastic("FanWood", (0.6, 0.38, 0.2), 0.4)
    PW, PD, PH = 2.2, 0.7, 0.55
    stands = []
    for j, c in enumerate(cols):
        plinth = _box((0, 0.2, PH / 2), (PW, PD, PH), 0.05)
        step = _box((0, -0.55, 0.1), (1.6, 0.8, 0.2), 0.04)
        stands.append(_finish(_join([plinth, step]), _plastic(f"FanStand{j}", c, 0.3)))
    NB, L, R0 = 12, 1.35, 0.18
    SPREAD = math.radians(params.get("spread_deg", 160))
    half = SPREAD / NB / 2 * 1.15
    blades = []
    for q in range(2):
        v = [(R0 * math.sin(-half), 0, R0 * math.cos(-half)), (L * math.sin(-half), 0, L * math.cos(-half)),
             (L * math.sin(half), 0, L * math.cos(half)), (R0 * math.sin(half), 0, R0 * math.cos(half))]
        o = _mesh_obj(f"Pleat{q}", v, [(0, 1, 2, 3)])
        sol = o.modifiers.new("t", "SOLIDIFY")
        sol.thickness = 0.012
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.modifier_apply(modifier="t")
        blades.append(_finish(o, _plastic(f"PleatM{q}", pleat_cols[q], 0.35)))
    rib = _finish(_box((0, 0, L / 2), (0.035, 0.02, L), 0), wood)
    hub = _finish(_rod((0, 0.06, 0), (0, -0.12, 0), 0.07, 24), wood)
    PIV = Vector((0, 0.2, PH + 0.08))
    STEP = Vector((0, -0.55, 0.2))
    F = STEP / (1 - s)

    def opening(t):
        u = t - math.floor(t)
        if u < 0.45:
            return 0.06 + 0.94 * sc.ease_back(u / 0.45, 1.1)
        if u < 0.75:
            return 1.0
        return 1.0 - 0.94 * _smooth((u - 0.75) / 0.22)

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        st = _level_objs(scene, "FS", i, [stands[i % m], hub])
        bl = [_level_objs(scene, f"FB{q}_", i, [blades[q % 2], rib]) for q in range(NB)]
        lv[i] = (st, bl)
    pitch = math.radians(params.get("pitch_deg", 24))
    D0 = params.get("dist", 5.4)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = 0.12

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (st, bl) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            o_ = opening(t)
            st[0].matrix_world = S
            P = S @ Matrix.Translation(PIV)
            st[1].matrix_world = P
            for q, (b, r) in enumerate(bl):
                a = (q - (NB - 1) / 2) / ((NB - 1) / 2) * SPREAD / 2 * o_
                M = P @ Matrix.Translation((0, -0.01 - 0.005 * q, 0)) @ Matrix.Rotation(a, 4, "Y")
                b.matrix_world = M
                r.matrix_world = M @ Matrix.Translation((0, -0.012, 0))
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.05, "click", 0.5), (0.42, "impact", 0.6), (0.96, "click", 0.7)]) + \
        [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# C4. Zigzag Run: balls roll down a zigzag of ramps on the front of a tower and
#     drop into the base; a smaller tower stands on the roof. Zoom in.
# --------------------------------------------------------------------------
def build_zigzag_run(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["magenta", "lime", "orange"])]
    ball_cols = [PRIMARY[c] for c in ("yellow", "blue")]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-30)))
    rail_m = _plastic("ZZRail", PRIMARY["white"], 0.25)
    W, D, H = 1.9, 0.7, 2.2
    BR = 0.1
    towers = []
    for j, c in enumerate(cols):
        body = _box((0, 0, H / 2), (W, D, H), 0.05)
        base = _box((0, -0.25, 0.08), (W + 0.4, D + 0.8, 0.16), 0.04)
        towers.append(_finish(_join([body, base]), _plastic(f"ZZTower{j}", c, 0.3)))
    YR = -D / 2 - 0.16
    pts = [(-0.75, H - 0.35), (0.75, H - 0.85), (-0.75, H - 1.35), (0.75, H - 1.85)]
    parts = []
    for a, b in zip(pts[:-1], pts[1:]):
        A = Vector((a[0] * 1.08, YR, a[1] - BR - 0.03))
        B = Vector((b[0] * 1.08, YR, b[1] - BR - 0.03))
        d = B - A
        o = _box((0, 0, 0), (d.length, 0.3, 0.05), 0.015)
        o.rotation_euler = (0, -math.atan2(d.z, d.x), 0)
        o.location = (A + B) / 2
        parts.append(o)
        for side in (-1, 1):
            r = _box((0, 0, 0), (d.length, 0.03, 0.08), 0.01)
            r.rotation_euler = (0, -math.atan2(d.z, d.x), 0)
            r.location = (A + B) / 2 + Vector((0, side * 0.15, 0.05))
            parts.append(r)
    ramps = _finish(_join(parts), rail_m)
    hole = _finish(_rod((-0.75, -D / 2 + 0.01, H - 0.35), (-0.75, -D / 2 - 0.03, H - 0.35), BR + 0.05, 32),
                   _plastic("ZZHole", (0.08, 0.08, 0.1), 0.5))
    cup = _finish(_rod((0.81, YR, 0.16), (0.81, YR, 0.3), 0.18, 32), _plastic("ZZCup", (0.08, 0.08, 0.1), 0.5))
    balls = []
    for q in range(2):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=BR)
        balls.append(_finish(bpy.context.object, _plastic(f"ZZBall{q}", ball_cols[q], 0.12)))
    F = Vector((0, 0, H / (1 - s)))
    segs = [(Vector((pts[q][0], YR, pts[q][1])), Vector((pts[q + 1][0], YR, pts[q + 1][1]))) for q in range(3)]

    def ball_pos(u):
        if u < 0.06:                                    # rolls out of the hole
            return Vector((pts[0][0], -D / 2 - 0.16 * (u / 0.06), pts[0][1])), u / 0.06
        u2 = (u - 0.06) / 0.84
        if u2 < 1.0:
            q = min(2, int(u2 * 3))
            f = u2 * 3 - q
            f = 0.35 * f + 0.65 * f * f                 # speeds up down each ramp
            a, b = segs[q]
            return a + (b - a) * f, 1.0
        f = (u - 0.9) / 0.1                             # drops into the cup
        return Vector((0.81, YR, pts[-1][1] - f * f * (pts[-1][1] - 0.2))), 1.0

    levels = list(range(-4, 6))
    lv = {i: _level_objs(scene, "ZZ", i, [towers[i % m], ramps, hole, cup, balls[0], balls[1]]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 22))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.2

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (tw, rp, hl, cp, b0, b1) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            for o in (tw, rp, hl, cp):
                o.matrix_world = S
            for q, b in enumerate((b0, b1)):
                u = (t + 0.5 * q) % 1.0
                pos, sc_ = ball_pos(u)
                sc_ = max(1e-3, sc_)
                b.matrix_world = S @ Matrix.Translation(pos) @ Matrix.Diagonal((sc_, sc_, sc_, 1))
    _apply(handler)
    T = N / sc.FPS
    beats = []
    for q in range(2):
        beats += [((0.06 + 0.84 / 3 * r + 0.5 * q) % 1.0, "click", 0.5) for r in (1, 2)]
        beats.append(((0.99 + 0.5 * q) % 1.0, "impact", 0.6))
    return _ev(m, T, beats) + [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# D1. Carousel: the platform turns, the horses bob, the canopy turns with it; a
#     smaller carousel stands on the still top of the centre column. Zoom out.
# --------------------------------------------------------------------------
def build_carousel(scene, params, N):
    m = 3
    k = params.get("k", 3.0)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "blue", "magenta"])]
    horse_cols = [PRIMARY[c] for c in ("yellow", "white", "lime", "orange", "white", "yellow")]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-30)))
    gold = sc.mat_principled("CarGold", (0.95, 0.75, 0.3), rough=0.2, metal=1.0)
    cream = _plastic("CarCream", (0.96, 0.92, 0.82), 0.3)
    bases, canopies = [], []
    for j, c in enumerate(cols):
        b = _rod((0, 0, 0), (0, 0, 0.2), 1.5, 72)
        _bevel_apply(b, 0.05, 3)
        col = _rod((0, 0, 0.2), (0, 0, 2.15), 0.26, 40)
        top = _rod((0, 0, 2.15), (0, 0, 2.23), 0.52, 48)
        bases.append(_finish(_join([b, col, top]), _plastic(f"CarBase{j}", c, 0.3), 30))
        bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=1.55, radius2=0.42, depth=0.5, location=(0, 0, 1.8))
        cn = bpy.context.object
        _bevel_apply(cn, 0.03, 2)
        canopies.append(_finish(cn, _plastic(f"CarCanopy{j}", cols[(j + 1) % m], 0.3), 20))
    plat = _rod((0, 0, 0.2), (0, 0, 0.32), 1.38, 72)
    trim = []
    for q in range(12):
        a = 2 * math.pi * (q + 0.5) / 12
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.16,
                                             location=(1.48 * math.cos(a), 1.48 * math.sin(a), 1.52))
        trim.append(bpy.context.object)
    deck = _finish(_join([plat] + trim), cream, 30)
    poles = _finish(_join([_rod((1.0 * math.cos(2 * math.pi * q / 6), 1.0 * math.sin(2 * math.pi * q / 6), 0.32),
                                 (1.0 * math.cos(2 * math.pi * q / 6), 1.0 * math.sin(2 * math.pi * q / 6), 1.56),
                                 0.03, 12) for q in range(6)]), gold)
    horses = []
    for q in range(6):
        body = _box((0, 0, 0), (0.18, 0.42, 0.2), 0.08)
        head = _box((0, -0.2, 0.15), (0.14, 0.14, 0.24), 0.06)
        horses.append(_finish(_join([body, head]), _plastic(f"Horse{q}", horse_cols[q], 0.25)))
    F = Vector((0, 0, 2.23 / (1 - s)))

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        objs = _level_objs(scene, "CR", i, [bases[i % m], canopies[i % m], deck, poles])
        hs = [_level_objs(scene, f"CH{q}_", i, [horses[q]])[0] for q in range(6)]
        lv[i] = (objs, hs)
    pitch = math.radians(params.get("pitch_deg", 16))
    D0 = params.get("dist", 6.6)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.2
    spin = float(params.get("turns", 0.25))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, ((bs, cn, dk, pl), hs) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            R = S @ Matrix.Rotation(2 * math.pi * spin * t, 4, "Z")
            bs.matrix_world = S
            for o in (cn, dk, pl):
                o.matrix_world = R
            for q, h in enumerate(hs):
                a = 2 * math.pi * q / 6
                z = 0.85 + 0.16 * math.sin(2 * math.pi * (2 * t + q / 3))
                h.matrix_world = R @ Matrix.Translation((math.cos(a), math.sin(a), z)) @ Matrix.Rotation(a, 4, "Z")
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.0, "tick", 0.35), (0.5, "tick", 0.3)]) + [{"kind": "roll", "gain": 0.09}]


# --------------------------------------------------------------------------
# D2. Gumball Machine: the knob turns, a gumball rolls down the chute into the
#     tray; a smaller machine stands on the lid. Zoom out.
# --------------------------------------------------------------------------
def build_gumball_machine(scene, params, N):
    import random
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "blue", "lime"])]
    gum_cols = [PRIMARY[c] for c in ("yellow", "magenta", "orange", "blue", "lime", "white")]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(28)))
    glass = _clear_mat("GBGlass")
    metal = sc.mat_principled("GBMetal", (0.85, 0.86, 0.9), rough=0.18, metal=1.0)
    dark = _plastic("GBDark", (0.06, 0.06, 0.08), 0.5)
    GR, GZ = 0.72, 1.75
    bodies = []
    for j, c in enumerate(cols):
        foot = _rod((0, 0, 0), (0, 0, 0.16), 0.75, 48)
        box = _box((0, 0, 0.6), (0.95, 0.95, 0.88), 0.08)
        collar = _rod((0, 0, 1.03), (0, 0, 1.12), 0.55, 48)
        lid = _rod((0, 0, GZ + GR - 0.08), (0, 0, GZ + GR + 0.1), 0.46, 48)
        bodies.append(_finish(_join([foot, box, collar, lid]), _plastic(f"GBBody{j}", c, 0.25), 30))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=GR, location=(0, 0, GZ))
    globe = _finish(bpy.context.object, glass)
    rng = random.Random(7)
    pts, gums = [], [[] for _ in gum_cols]
    GB = 0.12
    while len(pts) < 46:
        v = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 0.25))) * (GR - GB - 0.03)
        if v.length > GR - GB - 0.03 or any((v - q).length < 2 * GB * 0.98 for q in pts):
            continue
        pts.append(v)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=GB, location=Vector((0, 0, GZ)) + v)
        gums[len(pts) % len(gum_cols)].append(bpy.context.object)
    gum_me = [_finish(_join(g), _plastic(f"Gum{q}", gum_cols[q], 0.2)) for q, g in enumerate(gums)]
    chute = _finish(_box((0, -0.48, 0.45), (0.34, 0.04, 0.3), 0.02), dark)
    tray = _join([_box((0, -0.62, 0.22), (0.4, 0.3, 0.04), 0.01),
                  _box((0, -0.77, 0.27), (0.4, 0.03, 0.12), 0.01),
                  _box((-0.2, -0.62, 0.27), (0.03, 0.3, 0.12), 0.01),
                  _box((0.2, -0.62, 0.27), (0.03, 0.3, 0.12), 0.01)])
    tray_me = _finish(tray, metal)
    knob = _finish(_join([_rod((0, -0.47, 0.0), (0, -0.62, 0.0), 0.17, 32),
                          _box((0, -0.65, 0), (0.36, 0.06, 0.07), 0.02)]), metal)
    KZ = 0.82
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=GB)
    ball = _finish(bpy.context.object, _plastic("GumOut", PRIMARY["magenta"], 0.2))
    F = Vector((0, 0, (GZ + GR + 0.1) / (1 - s)))

    def ball_pos(u):
        if u < 0.38:
            return None
        if u < 0.62:                                   # out of the chute and down into the tray
            f = (u - 0.38) / 0.24
            return Vector((0, -0.5 - 0.17 * f, 0.5 - 0.24 * f * f)), 1.0
        if u < 0.85:
            return Vector((0, -0.67, 0.26)), 1.0
        f = (u - 0.85) / 0.15                          # sinks into the tray slot
        return Vector((0, -0.67, 0.26 - 0.2 * f)), max(1e-3, 1 - f)

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "GB", i, [bodies[i % m], globe, chute, tray_me] + gum_me + [knob, ball])
          for i in levels}
    pitch = math.radians(params.get("pitch_deg", 22))
    D0 = params.get("dist", 6.2)
    C0 = F + Vector((0.32, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.2

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, objs in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            u = t - math.floor(t)
            for o in objs[:-2]:
                o.matrix_world = S
            objs[-2].matrix_world = S @ Matrix.Translation((0, 0, KZ)) @ \
                Matrix.Rotation(math.pi / 2 * _step_ease(t, 0.1), 4, "Y")
            bp = ball_pos(u)
            if bp is None:
                objs[-1].matrix_world = S @ Matrix.Translation((0, -0.3, 0.45)) @ Matrix.Diagonal((1e-3, 1e-3, 1e-3, 1))
            else:
                v, sc_ = bp
                objs[-1].matrix_world = S @ Matrix.Translation(v) @ Matrix.Diagonal((sc_, sc_, sc_, 1))
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.3, "click", 0.7), (0.6, "impact", 0.5), (0.66, "tick", 0.4)]) + \
        [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# D3. Cube Unfold: a cube's sides fold flat into a cross net and fold back up; a
#     smaller tray sits on a pedestal in front. Zoom out.
# --------------------------------------------------------------------------
def build_cube_unfold(scene, params, N):
    m = 3
    k = params.get("k", 3.6)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "orange", "lime"])]
    face_cols = [PRIMARY[c] for c in ("red", "yellow", "blue", "lime", "magenta", "orange")]
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(-24)))
    E, TH, Z0 = 1.0, 0.05, 0.16
    C = Vector((-0.4, 0.6, Z0))
    trays = []
    for j, c in enumerate(cols):
        tray = _box((-0.2, 0.92, Z0 / 2), (3.8, 4.6, Z0), 0.05)
        ped = _box((0.9, -0.65, 0.2), (1.25, 1.25, 0.4), 0.04)
        trays.append(_finish(_join([tray, ped]), _plastic(f"CUTray{j}", c, 0.3)))
    dirs = [Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0))]
    base = _finish(_box(C + Vector((0, 0, TH / 2)), (E, E, TH), 0.012), _plastic("Face0", face_cols[0], 0.25))
    sides = []
    for q, d in enumerate(dirs):
        ctr = C + d * E + Vector((0, 0, TH / 2))
        size = (E, E, TH)
        sides.append(_finish(_box(ctr, size, 0.012), _plastic(f"Face{q + 1}", face_cols[q + 1], 0.25)))
    topf = _finish(_box(C + dirs[3] * 2 * E + Vector((0, 0, TH / 2)), (E, E, TH), 0.012),
                   _plastic("Face5", face_cols[5], 0.25))
    PED = Vector((0.9, -0.65, 0.4))
    F = PED / (1 - s)

    def closed(t):
        u = t - math.floor(t)
        if u < 0.35:
            return 1.0 - _smooth(u / 0.33)
        if u < 0.55:
            return 0.0
        if u < 0.92:
            return sc.ease_back((u - 0.55) / 0.37, 1.1)
        return 1.0

    def hinge(Hp, d, ang):
        axis = d.cross(Vector((0, 0, 1)))
        return Matrix.Translation(Hp) @ Matrix.Rotation(ang, 4, axis) @ Matrix.Translation(-Hp)

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "CU", i, [trays[i % m], base] + sides + [topf]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 30))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.45, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = 0.06
    scene.camera.data.shift_x = -0.08

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, objs in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            th = math.pi / 2 * closed(t) * 0.995
            objs[0].matrix_world = S
            objs[1].matrix_world = S
            for q, d in enumerate(dirs):
                Hp = C + d * (E / 2)
                M = hinge(Hp, d, th)
                objs[2 + q].matrix_world = S @ M
                if q == 3:
                    objs[6].matrix_world = S @ M @ hinge(C + d * (1.5 * E), d, th)
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.02, "click", 0.5), (0.34, "impact", 0.6), (0.9, "impact", 0.7)]) + \
        [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# D4. Cup Shuffle: three cups swap places along arcs, one hides a ball and lifts
#     to show it; a smaller counter sits on the front ledge. Zoom out.
# --------------------------------------------------------------------------
def build_cup_shuffle(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["lime", "magenta", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(30)))
    felt = _plastic("Felt", (0.1, 0.45, 0.28), 0.7)
    CW, CD, CH = 2.5, 1.8, 0.6
    counters = []
    for j, c in enumerate(cols):
        back = _box((0, 0.5, CH / 2), (CW, CD, CH), 0.05)
        ledge = _box((0, -0.85, 0.13), (1.9, 0.95, 0.26), 0.04)
        counters.append(_finish(_join([back, ledge]), _plastic(f"Counter{j}", c, 0.3)))
    felt_me = _finish(_box((0, 0.5, CH + 0.005), (CW - 0.2, CD - 0.2, 0.02), 0.005), felt)
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.27, radius2=0.19, depth=0.5, location=(0, 0, 0.25))
    cup = bpy.context.object
    band = _rod((0, 0, 0.18), (0, 0, 0.26), 0.245, 48)
    cup_me = _finish(_join([cup, band]), _plastic("Cup", PRIMARY["red"], 0.25))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.1)
    ball = _finish(bpy.context.object, _plastic("CupBall", PRIMARY["yellow"], 0.15))
    XS = [-0.75, 0.0, 0.75]
    YC, ZC = 0.5, CH + 0.015
    SW = [(0, 1), (1, 2), (0, 2), (1, 2), (0, 1), (0, 2)]          # 6-beat cycle, identity overall
    LEDGE = Vector((0, -0.85, 0.26))
    F = LEDGE / (1 - s)

    def slots_at(n):
        sl = [0, 1, 2]
        for b in range(n % 6):
            a, c = SW[b]
            ia, ic = sl.index(a), sl.index(c)
            sl[ia], sl[ic] = c, a
        return sl                                    # sl[cup] = slot

    def cup_xy(cup_i, t):
        n = math.floor(t)
        u = t - n
        a = slots_at(n)[cup_i]
        b = slots_at(n + 1)[cup_i]
        f = _smooth(u / 0.7)
        if a == b:
            return Vector((XS[a], YC, 0))
        mid = (XS[a] + XS[b]) / 2
        r = abs(XS[b] - XS[a]) / 2
        side = 1 if XS[b] > XS[a] else -1
        ang = math.pi * f
        return Vector((mid - side * r * math.cos(ang), YC - side * 0.8 * r * math.sin(ang), 0))

    levels = list(range(-6, 4))
    lv = {i: _level_objs(scene, "CS", i, [counters[i % m], felt_me, cup_me, cup_me, cup_me, ball]) for i in levels}
    pitch = math.radians(params.get("pitch_deg", 28))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = 0.04

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (ct, fl, c0, c1, c2, bl) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            u = t - math.floor(t)
            ct.matrix_world = S
            fl.matrix_world = S
            for q, o in enumerate((c0, c1, c2)):
                v = cup_xy(q, t)
                lift = 0.0
                if q == 0 and u > 0.76:
                    lift = 0.42 * math.sin(math.pi * min(1.0, (u - 0.76) / 0.22))
                o.matrix_world = S @ Matrix.Translation(v + Vector((0, 0, ZC + lift)))
            bl.matrix_world = S @ Matrix.Translation(cup_xy(0, t) + Vector((0, 0, ZC + 0.1)))
    _apply(handler)
    T = N / sc.FPS
    return _ev(m, T, [(0.02, "tick", 0.4), (0.7, "click", 0.6), (0.98, "impact", 0.5)]) + \
        [{"kind": "roll", "gain": 0.08}]
