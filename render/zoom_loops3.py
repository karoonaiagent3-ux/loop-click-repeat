"""More scale-recursive zoom-loop stages (same exact-seam method as zoom_loops.py).

I. Ferris Wheel   - the wheel steps round one cabin at a time; a smaller wheel stands on a
                    deck in front of the hub (zoom in)
J. Cake Turntable - a two-tier cake turns on a turntable, candles flicker; a smaller
                    turntable cake sits on the top tier (zoom out)
K. Tiny Planets   - a planet spins, two moons orbit; a smaller planet rests on a landing
                    pad at the north pole (zoom in)
L. Spiral Steps   - steps around a column light up and press down one after another; a
                    smaller tower stands on top of the column (zoom out)
"""
import math
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world, _scale_about, _camera, _apply
from zoom_loops2 import _finish, _bevel_apply


def _join(parts):
    bpy.ops.object.select_all(action="DESELECT")
    for q in parts:
        q.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    return parts[0]


def _rod(a, b, r, verts=24):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return o


def _box(loc, size, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        _bevel_apply(o, bevel)
    return o


def _step_ease(t, hold=0.45):
    """Whole steps per unit time: rests for "hold", then eases (with a lock) to the next."""
    n = math.floor(t)
    x = t - n
    if x < hold:
        return float(n)
    return n + sc.ease_back((x - hold) / (1 - hold), 1.3)


# --------------------------------------------------------------------------
# I. Ferris Wheel
# --------------------------------------------------------------------------
def build_ferris_wheel(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(-32)))
    white = _plastic("WheelWhite", PRIMARY["white"], 0.25)
    ZH, R, NC = 2.6, 1.9, int(params.get("cabins", 6))
    DECK_Y, DECK_T = -0.72, 0.10
    deck_top = ZH - 0.32
    frames = []
    for j, c in enumerate(cols):
        parts = [_box((0, 0, 0.08), (3.0, 1.5, 0.16), 0.05)]
        for x0 in (-1.15, 1.15):
            for y0 in (-0.42, 0.42):
                parts.append(_rod((x0, y0, 0.12), (0, 0.3 if y0 > 0 else -0.3, ZH), 0.07))
        parts.append(_rod((0, 0.42, ZH), (0, -0.42, ZH), 0.12, 32))             # axle
        parts.append(_box((0, DECK_Y, deck_top - DECK_T / 2), (1.25, 0.62, DECK_T), 0.03))
        parts.append(_rod((0, -0.42, ZH), (0, DECK_Y + 0.2, deck_top - DECK_T), 0.06))  # deck strut
        frames.append(_finish(_join(parts), _plastic(f"FerrisFrame{j}", c, 0.25)))
    # wheel: two rims + spokes, centred on the axle (origin = hub)
    parts = []
    for y0 in (-0.2, 0.2):
        bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=0.045, major_segments=128,
                                         minor_segments=12, location=(0, y0, 0),
                                         rotation=(math.radians(90), 0, 0))
        parts.append(bpy.context.object)
        for q in range(NC * 2):
            a = 2 * math.pi * q / (NC * 2)
            parts.append(_rod((0, y0, 0), (R * math.cos(a), y0, R * math.sin(a)), 0.025, 12))
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.26, depth=0.5, location=(0, 0, 0),
                                        rotation=(math.radians(90), 0, 0))
    parts.append(bpy.context.object)
    wheel = _finish(_join(parts), white)
    cabins = []
    for j, c in enumerate(cols):
        cab = _box((0, 0, -0.36), (0.46, 0.36, 0.4), 0.09)
        rod = _rod((0, 0, 0), (0, 0, -0.18), 0.025, 12)
        cabins.append(_finish(_join([cab, rod]), _plastic(f"Cabin{j}", c, 0.2)))
    F = Vector((0, DECK_Y, deck_top)) / (1 - s)
    sway = math.radians(params.get("sway_deg", 9))

    def pose(t):
        ang = 2 * math.pi / NC * _step_ease(t)
        x = t - math.floor(t)
        sw = 0.0
        if x >= 0.45:
            u = (x - 0.45) / 0.55
            sw = -sway * math.sin(u * 3 * math.pi) * math.exp(-3 * u) if u > 0.25 else -sway * u / 0.25
        return ang, sw

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        f = bpy.data.objects.new(f"FF{i}", frames[i % m])
        scene.collection.objects.link(f)
        w = bpy.data.objects.new(f"FW{i}", wheel)
        scene.collection.objects.link(w)
        cs = []
        for q in range(NC):
            o = bpy.data.objects.new(f"FC{i}_{q}", cabins[(i + q) % m])
            scene.collection.objects.link(o)
            cs.append(o)
        lv[i] = (f, w, cs)
    pitch = math.radians(params.get("pitch_deg", 18))
    D0 = params.get("dist", 6.4)
    C0 = F + Vector((0.42, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = 0.10

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (f, w, cs) in lv.items():
            S = _scale_about(F, s ** i)
            ang, sw = pose(m * p - i)
            f.matrix_world = S
            H = S @ Matrix.Translation((0, 0, ZH))
            w.matrix_world = H @ Matrix.Rotation(-ang, 4, "Y")
            for q, o in enumerate(cs):
                a = 2 * math.pi * q / NC + ang
                o.matrix_world = H @ Matrix.Translation((R * math.cos(a), 0, R * math.sin(a))) @ \
                    Matrix.Rotation(sw, 4, "Y")
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        ev.append({"t": round(((0.45 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.4})
        ev.append({"t": round(((0.80 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 1.0})
    ev.append({"kind": "roll", "gain": 0.10})
    return ev


# --------------------------------------------------------------------------
# J. Cake Turntable
# --------------------------------------------------------------------------
def build_cake_turntable(scene, params, N):
    m = 3
    k = params.get("k", 3.4)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["magenta", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(34)))
    white = _plastic("Icing", (0.92, 0.9, 0.86), 0.35)
    NCD = int(params.get("candles", 5))
    BASE_H, PLATE_H, T1_R, T1_H, T2_R, T2_H = 0.16, 0.08, 1.2, 0.6, 0.72, 0.48
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.0, depth=BASE_H, location=(0, 0, BASE_H / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    stand = _finish(o, white)
    plates, cakes = [], []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.62, depth=PLATE_H,
                                            location=(0, 0, BASE_H + PLATE_H / 2))
        o = bpy.context.object
        _bevel_apply(o, 0.03)
        plates.append(_finish(o, _plastic(f"Plate{j}", cols[(j + 1) % m], 0.2)))
        z0 = BASE_H + PLATE_H
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=T1_R, depth=T1_H, location=(0, 0, z0 + T1_H / 2))
        t1 = bpy.context.object
        _bevel_apply(t1, 0.06, 5)
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=T2_R, depth=T2_H,
                                            location=(0, 0, z0 + T1_H + T2_H / 2))
        t2 = bpy.context.object
        _bevel_apply(t2, 0.05, 5)
        me = _finish(_join([t1, t2]), _plastic(f"Sponge{j}", c, 0.4))
        cakes.append(me)
    # icing rings (shared)
    z0 = BASE_H + PLATE_H
    rings = []
    for (rr, zz) in ((T1_R, z0 + T1_H), (T2_R, z0 + T1_H + T2_H), (T1_R, z0 + 0.04), (T2_R, z0 + T1_H + 0.04)):
        bpy.ops.mesh.primitive_torus_add(major_radius=rr - 0.02, minor_radius=0.055, major_segments=128,
                                         minor_segments=14, location=(0, 0, zz))
        rings.append(bpy.context.object)
    icing = _finish(_join(rings), white)
    # candle (stick + flame), base at origin
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.05, depth=0.34, location=(0, 0, 0.17))
    stick = bpy.context.object
    candle = _finish(stick, _plastic("CandleWax", (0.95, 0.93, 0.9), 0.3))
    flame_mat = sc.mat_principled("Flame", (1.0, 0.55, 0.12), rough=0.5,
                                  emission=(1.0, 0.6, 0.15), emission_strength=6.0)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.06, location=(0, 0, 0.06))
    fl = bpy.context.object
    fl.scale = (0.8, 0.8, 1.7)
    flame = _finish(fl, flame_mat)
    top = z0 + T1_H + T2_H
    F = Vector((0, 0, top / (1 - s)))
    ring_r = (T1_R + T2_R) / 2 + 0.02

    def spin(t):
        return 2 * math.pi / NCD * _step_ease(t, 0.35)

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        st = bpy.data.objects.new(f"CS{i}", stand)
        pl = bpy.data.objects.new(f"CP{i}", plates[i % m])
        ck = bpy.data.objects.new(f"CK{i}", cakes[i % m])
        ic = bpy.data.objects.new(f"CI{i}", icing)
        for o in (st, pl, ck, ic):
            scene.collection.objects.link(o)
        cds = []
        for q in range(NCD):
            a = bpy.data.objects.new(f"CC{i}_{q}", candle)
            b = bpy.data.objects.new(f"CF{i}_{q}", flame)
            scene.collection.objects.link(a)
            scene.collection.objects.link(b)
            cds.append((a, b))
        lv[i] = (st, pl, ck, ic, cds)
    pitch = math.radians(params.get("pitch_deg", 56))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.12

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (st, pl, ck, ic, cds) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            Rz = S @ Matrix.Rotation(spin(t), 4, "Z")
            st.matrix_world = S
            pl.matrix_world = Rz
            ck.matrix_world = Rz
            ic.matrix_world = Rz
            for q, (a, b) in enumerate(cds):
                ang = 2 * math.pi * q / NCD
                M = Rz @ Matrix.Translation((ring_r * math.cos(ang), ring_r * math.sin(ang), z0 + T1_H))
                a.matrix_world = M
                fz = 1.0 + 0.18 * math.sin(2 * math.pi * (2 * t + q * 0.37))     # flicker, period 1/2 in t
                b.matrix_world = M @ Matrix.Translation((0, 0, 0.36)) @ Matrix.Diagonal((1, 1, fz, 1))
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        ev.append({"t": round(((0.35 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.35})
        ev.append({"t": round(((0.72 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 0.9})
    ev.append({"kind": "roll", "gain": 0.08})
    return ev


# --------------------------------------------------------------------------
# K. Tiny Planets
# --------------------------------------------------------------------------
def build_tiny_planets(scene, params, N):
    m = 3
    k = params.get("k", 3.4)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "orange", "lime"])]
    _bright_world(scene, sun_rot=(math.radians(48), 0, math.radians(-40)))
    white = _plastic("PadWhite", PRIMARY["white"], 0.3)
    PR = 1.0
    planets, rings, moons = [], [], []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=PR, location=(0, 0, 0))
        sp = bpy.context.object
        parts = [sp]
        # a few craters so the spin reads
        for (lat, lon, rr) in ((20, 10, 0.22), (-15, 80, 0.16), (35, 150, 0.18), (-30, 220, 0.24),
                               (5, 290, 0.14), (-50, 330, 0.12)):
            la, lo = math.radians(lat), math.radians(lon)
            pos = Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))) * (PR - 0.01)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=rr, location=pos)
            cr = bpy.context.object
            cr.scale = (1, 1, 1)
            parts.append(cr)
        planet = _finish(parts[0], _plastic(f"Planet{j}", c, 0.35))
        crater_me = [_finish(cr, _plastic(f"Crater{j}", tuple(v * 0.6 for v in c), 0.5)) for cr in parts[1:]]
        # merge craters into the planet mesh as a second material
        po = bpy.data.objects.new("P", planet)
        scene.collection.objects.link(po)
        objs = [po]
        for cm in crater_me:
            co = bpy.data.objects.new("C", cm)
            scene.collection.objects.link(co)
            objs.append(co)
        joined = _join(objs)
        planets.append(joined.data)
        bpy.data.objects.remove(joined, do_unlink=True)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.55, minor_radius=0.05, major_segments=128,
                                         minor_segments=12, location=(0, 0, 0))
        r1 = bpy.context.object
        r1.scale = (1, 1, 0.5)
        rings.append(_finish(r1, _plastic(f"Ring{j}", cols[(j + 1) % m], 0.25)))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.17, location=(0, 0, 0))
        moons.append(_finish(bpy.context.object, _plastic(f"Moon{j}", cols[(j + 2) % m], 0.3)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.34, depth=0.10, location=(0, 0, 0.05))
    o = bpy.context.object
    _bevel_apply(o, 0.03)
    pad = _finish(o, white)
    top = 2 * PR + 0.08
    F = Vector((0, 0, top / (1 - s)))
    tilt = math.radians(params.get("tilt_deg", 18))

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        pl = bpy.data.objects.new(f"TP{i}", planets[i % m])
        rg = bpy.data.objects.new(f"TR{i}", rings[i % m])
        pd = bpy.data.objects.new(f"TD{i}", pad)
        mo = [bpy.data.objects.new(f"TM{i}_{q}", moons[(i + q) % m]) for q in range(2)]
        for o in (pl, rg, pd, *mo):
            scene.collection.objects.link(o)
        lv[i] = (pl, rg, pd, mo)
    pitch = math.radians(params.get("pitch_deg", 30))
    D0 = params.get("dist", 5.4)
    C0 = F + Vector((0.35, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.14

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (pl, rg, pd, mo) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            C = S @ Matrix.Translation((0, 0, PR))
            pl.matrix_world = C @ Matrix.Rotation(2 * math.pi * t / 2, 4, "Z")
            rg.matrix_world = C @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Rotation(-2 * math.pi * t / 6, 4, "Z")
            pd.matrix_world = S @ Matrix.Translation((0, 0, 2 * PR - 0.02))
            for q, o in enumerate(mo):
                a = 2 * math.pi * (t / 2 + q * 0.5)
                r = 2.05 + 0.25 * q
                o.matrix_world = C @ Matrix.Rotation(-tilt * 0.6, 4, "X") @ \
                    Matrix.Translation((r * math.cos(a), r * math.sin(a), 0))
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for tt in (0.0, 0.5):
            ev.append({"t": round(((tt + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.5})
    ev.append({"kind": "roll", "gain": 0.16})
    return ev


# --------------------------------------------------------------------------
# L. Spiral Steps
# --------------------------------------------------------------------------
def build_spiral_steps(scene, params, N):
    m = 3
    k = params.get("k", 3.0)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["green", "yellow", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(28)))
    white = _plastic("ColWhite", PRIMARY["white"], 0.3)
    NS, COL_R, STEP_R, RISE = int(params.get("steps", 8)), 0.42, 1.55, 0.36
    H = NS * RISE + 0.2
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=COL_R, depth=H, location=(0, 0, H / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    column = _finish(o, white)
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.9, depth=0.18, location=(0, 0, 0.09))
    o = bpy.context.object
    _bevel_apply(o, 0.05)
    base_me = [_finish(o, _plastic("BaseW", PRIMARY["white"], 0.3))]
    steps = []
    for j, c in enumerate(cols):
        # a wedge step from the column out to STEP_R, 40 deg wide, origin on the column axis
        span = 2 * math.pi / NS * 0.92
        verts, faces = [], []
        segs = 10
        for a_i in range(segs + 1):
            a = -span / 2 + span * a_i / segs
            for rr in (COL_R - 0.02, STEP_R):
                for zz in (0.0, 0.16):
                    verts.append((rr * math.cos(a), rr * math.sin(a), zz))
        def vid(a_i, r_i, z_i):
            return a_i * 4 + r_i * 2 + z_i
        for a_i in range(segs):
            faces.append((vid(a_i, 0, 1), vid(a_i, 1, 1), vid(a_i + 1, 1, 1), vid(a_i + 1, 0, 1)))   # top
            faces.append((vid(a_i, 0, 0), vid(a_i + 1, 0, 0), vid(a_i + 1, 1, 0), vid(a_i, 1, 0)))   # bottom
            faces.append((vid(a_i, 1, 0), vid(a_i + 1, 1, 0), vid(a_i + 1, 1, 1), vid(a_i, 1, 1)))   # outer
            faces.append((vid(a_i, 0, 0), vid(a_i, 0, 1), vid(a_i + 1, 0, 1), vid(a_i + 1, 0, 0)))   # inner
        faces.append((vid(0, 0, 0), vid(0, 1, 0), vid(0, 1, 1), vid(0, 0, 1)))
        faces.append((vid(segs, 0, 0), vid(segs, 0, 1), vid(segs, 1, 1), vid(segs, 1, 0)))
        me = bpy.data.meshes.new(f"Step{j}")
        me.from_pydata(verts, [], faces)
        me.update()
        so = bpy.data.objects.new(f"StepO{j}", me)
        scene.collection.objects.link(so)
        bpy.context.view_layer.objects.active = so
        _bevel_apply(so, 0.03, 3)
        steps.append(_finish(so, _plastic(f"StepMat{j}", c, 0.2), 30))
    # a ball that hops down the steps
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.17, location=(0, 0, 0.17))
    ball_me = [_finish(bpy.context.object, _plastic("BallW", PRIMARY["white"], 0.15))]
    top = H
    F = Vector((0, 0, top / (1 - s)))
    BR = (COL_R + STEP_R) / 2 + 0.1

    def step_z(q):
        return 0.2 + q * RISE - 0.16

    def press(q, t):
        """step q dips when the ball lands on it; the ball goes down one step per 1/NS of t."""
        x = (t * NS - (NS - 1 - q)) % NS
        if 0 <= x < 0.6:
            return -0.06 * math.sin(math.pi * x / 0.6)
        return 0.0

    def balls(t):
        """Two balls: one hops down steps NS-1 .. 0, then rolls into a tunnel in the column at
        the bottom while the next ball rolls out of a tunnel at the top step. Returns
        (angle, z, radius, scale) for each."""
        u = (t % 1.0) * NS
        seg = math.floor(u)
        f = u - seg
        if seg < NS - 1:
            q = NS - 1 - seg
            a0, a1 = 2 * math.pi * q / NS, 2 * math.pi * (q - 1) / NS
            z0, z1 = step_z(q) + 0.16, step_z(q - 1) + 0.16
            hop = (a0 + (a1 - a0) * f, z0 + (z1 - z0) * f + 0.35 * 4 * f * (1 - f), BR, 1.0)
            return hop, (0.0, 0.0, 0.0, 0.0)
        e = f * f * (3 - 2 * f)
        out = (0.0, step_z(0) + 0.16, BR - (BR - COL_R) * e, 1.0 - e)
        inn = (2 * math.pi * (NS - 1) / NS, step_z(NS - 1) + 0.16, COL_R + (BR - COL_R) * e, e)
        return out, inn

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        c = bpy.data.objects.new(f"SC{i}", column)
        b = bpy.data.objects.new(f"SBs{i}", base_me[0])
        scene.collection.objects.link(c)
        scene.collection.objects.link(b)
        ss = []
        for q in range(NS):
            o = bpy.data.objects.new(f"SS{i}_{q}", steps[(i + q) % m])
            scene.collection.objects.link(o)
            ss.append(o)
        bl = [bpy.data.objects.new(f"SBall{i}_{q}", ball_me[0]) for q in range(2)]
        for o in bl:
            scene.collection.objects.link(o)
        lv[i] = (c, b, ss, bl)
    pitch = math.radians(params.get("pitch_deg", 26))
    D0 = params.get("dist", 7.4)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.30

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (c, b, ss, bl) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            c.matrix_world = S
            b.matrix_world = S
            for q, o in enumerate(ss):
                o.matrix_world = S @ Matrix.Rotation(2 * math.pi * q / NS, 4, "Z") @ \
                    Matrix.Translation((0, 0, step_z(q) + press(q, t)))
            for o, (a, z, r, sc_) in zip(bl, balls(t)):
                o.hide_render = sc_ <= 1e-4
                o.matrix_world = S @ Matrix.Translation((r * math.cos(a), r * math.sin(a), z)) @ \
                    Matrix.Scale(max(sc_, 1e-4), 4)
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for q in range(NS):
            ev.append({"t": round(((q / NS + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.6})
    return ev


# --------------------------------------------------------------------------
# M. Stamp Press: a lever stamp swings down and inks a dot on a block; a smaller
#    press stands on a white pad in the back corner of the block. Zoom in.
# --------------------------------------------------------------------------
def build_stamp_press(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["orange", "blue", "lime"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-36)))
    white = _plastic("PadWhite", PRIMARY["white"], 0.3)
    dark = _plastic("Steel", (0.12, 0.12, 0.14), 0.3)
    BW, BH = 2.6, 0.5
    HX, HY, HZ, ARM = 0.72, 1.0, 1.05, 1.55
    blocks, heads, inks = [], [], []
    for j, c in enumerate(cols):
        blocks.append(_finish(_box((0, 0, BH / 2), (BW, BW, BH), 0.07), _plastic(f"Block{j}", c, 0.22)))
        hd = []
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.33, depth=0.22, location=(0, -ARM, -0.44))
        o = bpy.context.object
        _bevel_apply(o, 0.04)
        hd.append(o)
        hd.append(_rod((0, -ARM, -0.34), (0, -ARM, -0.06), 0.09))
        hd.append(_box((0, -ARM / 2 - 0.08, 0), (0.2, ARM + 0.2, 0.14), 0.04))     # arm
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.13, location=(0, -ARM - 0.05, 0.12))
        hd.append(bpy.context.object)
        heads.append(_finish(_join(hd), _plastic(f"Head{j}", cols[(j + 1) % m], 0.2)))
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.29, depth=0.012, location=(0, 0, 0.006))
        inks.append(_finish(bpy.context.object, _plastic(f"Ink{j}", cols[(j + 2) % m], 0.5)))
    post = _finish(_join([_rod((HX, HY, BH), (HX, HY, HZ), 0.08),
                          _rod((HX - 0.16, HY, HZ), (HX + 0.16, HY, HZ), 0.1)]), dark)
    pad = _finish(_box((0, 0, 0.06), (0.92, 0.92, 0.12), 0.03), white)
    PAD = Vector((-0.6, 0.45, BH))
    F = (PAD + Vector((0, 0, 0.12))) / (1 - s)
    UP = math.radians(-params.get("lift_deg", 38))

    def arm_angle(t):
        x = t - math.floor(t)
        if x < 0.3:
            return UP
        if x < 0.5:
            u = (x - 0.3) / 0.2
            return UP * (1 - u * u)
        if x < 0.6:
            return 0.0
        u = (x - 0.6) / 0.4
        return UP * (1 - (1 - u) ** 3)

    def ink_scale(t):
        x = (t - 0.5) - math.floor(t - 0.5)
        if x < 0.55:
            return min(1.0, x / 0.04)
        return max(0.0, 1 - (x - 0.55) / 0.35)

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        objs = [bpy.data.objects.new(f"SPb{i}", blocks[i % m]), bpy.data.objects.new(f"SPp{i}", post),
                bpy.data.objects.new(f"SPd{i}", pad), bpy.data.objects.new(f"SPh{i}", heads[i % m]),
                bpy.data.objects.new(f"SPi{i}", inks[i % m])]
        for o in objs:
            scene.collection.objects.link(o)
        lv[i] = objs
    pitch = math.radians(params.get("pitch_deg", 44))
    D0 = params.get("dist", 5.0)
    C0 = F + Vector((0.4, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.08

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (b, po, pd, hd, ik) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            b.matrix_world = S
            po.matrix_world = S
            pd.matrix_world = S @ Matrix.Translation(PAD)
            hd.matrix_world = S @ Matrix.Translation((HX, HY, HZ)) @ Matrix.Rotation(arm_angle(t), 4, "X")
            sc_ = ink_scale(t)
            ik.hide_render = sc_ <= 1e-4
            ik.matrix_world = S @ Matrix.Translation((HX, HY - ARM, BH)) @ \
                Matrix.Diagonal((max(sc_, 1e-4), max(sc_, 1e-4), 1, 1))
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        ev.append({"t": round(((0.5 + n) / m % 1.0) * T, 4), "kind": "impact", "gain": 1.0})
        ev.append({"t": round(((0.62 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.4})
    return ev


# --------------------------------------------------------------------------
# N. Ripple Pool: a drop falls into a round pool and ripples spread; a smaller
#    pool sits on the island in the middle. Zoom in.
# --------------------------------------------------------------------------
def build_ripple_pool(scene, params, N):
    m = 3
    k = params.get("k", 3.4)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["magenta", "yellow", "green"])]
    _bright_world(scene, sun_rot=(math.radians(46), 0, math.radians(30)))
    white = _plastic("IslandWhite", PRIMARY["white"], 0.3)
    water = sc.mat_principled("Water", (0.10, 0.55, 0.85), rough=0.06, coat=0.8)
    foam = _plastic("Foam", (0.85, 0.95, 1.0), 0.2)
    R, WH, WZ, IR, IH = 1.7, 0.42, 0.30, 0.6, 0.48
    walls = []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=R, depth=WH, location=(0, 0, WH / 2))
        o = bpy.context.object
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=R - 0.16, depth=WH, location=(0, 0, WH / 2 + 0.1))
        cut = bpy.context.object
        md = o.modifiers.new("cut", "BOOLEAN")
        md.object = cut
        md.operation = "DIFFERENCE"
        md.solver = "EXACT"
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.data.objects.remove(cut, do_unlink=True)
        _bevel_apply(o, 0.04)
        walls.append(_finish(o, _plastic(f"PoolWall{j}", c, 0.22)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=R - 0.15, depth=0.02, location=(0, 0, WZ))
    water_me = _finish(bpy.context.object, water)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=IR, depth=IH, location=(0, 0, IH / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    island = _finish(o, white)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.035, major_segments=96, minor_segments=10)
    ring = _finish(bpy.context.object, foam)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.1)
    o = bpy.context.object
    o.scale = (1, 1, 1.35)
    drop = _finish(o, water)
    F = Vector((0, 0, IH / (1 - s)))
    RD = (IR + R - 0.16) / 2
    Z0 = 1.8

    def drop_pos(t):
        n = math.floor(t)
        x = t - n
        a = math.radians(-60 + 137.5 * n)                  # where this beat's drop lands
        if x < 0.4:
            z = WZ + Z0 * (1 - (x / 0.4) ** 2)
            return a, z, 1.0
        return a, WZ, 0.0

    def ripples(t):
        out = []
        for back in (0, 1):
            n = math.floor(t) - back
            x = t - n - 0.4
            a = math.radians(-60 + 137.5 * n)
            for r_i in range(3):
                u = (x - 0.12 * r_i) / 0.9
                if 0 < u < 1:
                    out.append((a, 0.04 + 0.42 * u, 1 - u))
        return out

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        objs = [bpy.data.objects.new(f"RPw{i}", walls[i % m]), bpy.data.objects.new(f"RPa{i}", water_me),
                bpy.data.objects.new(f"RPi{i}", island), bpy.data.objects.new(f"RPd{i}", drop)]
        rs = [bpy.data.objects.new(f"RPr{i}_{q}", ring) for q in range(6)]
        for o in objs + rs:
            scene.collection.objects.link(o)
        lv[i] = (objs, rs)
    pitch = math.radians(params.get("pitch_deg", 48))
    D0 = params.get("dist", 5.2)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.1

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, ((w, wa, isl, dr), rs) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            w.matrix_world = S
            wa.matrix_world = S
            isl.matrix_world = S
            a, z, vis = drop_pos(t)
            dr.hide_render = vis < 0.5
            dr.matrix_world = S @ Matrix.Translation((RD * math.cos(a), RD * math.sin(a), z))
            rp = ripples(t)
            for q, o in enumerate(rs):
                if q < len(rp):
                    a, rr, fade = rp[q]
                    o.hide_render = False
                    o.matrix_world = S @ Matrix.Translation((RD * math.cos(a), RD * math.sin(a), WZ + 0.012)) @ \
                        Matrix.Diagonal((rr, rr, max(fade, 0.02), 1))
                else:
                    o.hide_render = True
                    o.matrix_world = S @ Matrix.Translation((0, 0, -1)) @ Matrix.Scale(1e-4, 4)
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        ev.append({"t": round(((0.4 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 0.8})
        ev.append({"t": round(((0.43 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.5})
    return ev


# --------------------------------------------------------------------------
# O. Origami Bloom: paper petals fold up and open in a wave around a centre
#    disc; a smaller flower sits on the disc. Zoom in.
# --------------------------------------------------------------------------
def build_origami_bloom(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "orange", "magenta"])]
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(-26)))
    white = _plastic("DiscWhite", PRIMARY["white"], 0.3)
    NP, DR, DH, PL = int(params.get("petals", 8)), 0.72, 0.2, 1.3
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=DR, depth=DH, location=(0, 0, DH / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    disc = _finish(o, white)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=DR + 0.12, depth=0.06, location=(0, 0, 0.03))
    o = bpy.context.object
    _bevel_apply(o, 0.02)
    stem = _finish(o, white)
    petals = []
    half = math.tan(math.pi / NP) * 0.98
    for j, c in enumerate(cols):
        # origami kite: hinge edge at x=0, tip at x=PL, crease ridge along x
        w0 = DR * half
        verts = [(0, -w0, 0), (0, w0, 0), (PL * 0.45, PL * 0.36, 0), (PL, 0, 0), (PL * 0.45, -PL * 0.36, 0),
                 (0, 0, 0.06), (PL * 0.45, 0, 0.12)]
        faces = [(0, 5, 6, 4), (5, 1, 2, 6), (6, 2, 3), (4, 6, 3)]
        me = bpy.data.meshes.new(f"Petal{j}")
        me.from_pydata(verts, [], faces)
        me.update()
        po = bpy.data.objects.new(f"PetalO{j}", me)
        scene.collection.objects.link(po)
        sol = po.modifiers.new("sol", "SOLIDIFY")
        sol.thickness = 0.035
        bpy.context.view_layer.objects.active = po
        bpy.ops.object.modifier_apply(modifier=sol.name)
        petals.append(_finish(po, _plastic(f"PetalMat{j}", c, 0.35), 20))
    F = Vector((0, 0, DH / (1 - s)))
    A = math.radians(params.get("fold_deg", 62))

    def fold(q, t):
        x = (t - q / NP * 0.5) % 1.0                        # wave goes half way round per beat
        if x < 0.35:
            return A * sc.ease_back(x / 0.35, 1.2)
        if x < 0.5:
            return A
        if x < 0.8:
            u = (x - 0.5) / 0.3
            return A * (1 - u) ** 2 * (1 + 2 * u) if u < 1 else 0.0
        return 0.0

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        d = bpy.data.objects.new(f"OBd{i}", disc)
        st = bpy.data.objects.new(f"OBs{i}", stem)
        scene.collection.objects.link(d)
        scene.collection.objects.link(st)
        ps = []
        for q in range(NP):
            o = bpy.data.objects.new(f"OBp{i}_{q}", petals[(i + q) % m])
            scene.collection.objects.link(o)
            ps.append(o)
        lv[i] = (d, st, ps)
    pitch = math.radians(params.get("pitch_deg", 50))
    D0 = params.get("dist", 4.6)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.06

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (d, st, ps) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            d.matrix_world = S
            st.matrix_world = S
            for q, o in enumerate(ps):
                a = 2 * math.pi * q / NP
                o.matrix_world = S @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((DR - 0.02, 0, 0.06)) @ \
                    Matrix.Rotation(-fold(q, t), 4, "Y")
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        ev.append({"t": round(((0.30 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.5})
        ev.append({"t": round(((0.75 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 0.6})
    ev.append({"kind": "roll", "gain": 0.06})
    return ev


# --------------------------------------------------------------------------
# P. Honeycomb Drip: honey drops fall onto a ring of hex cells, the hit cell dips
#    and bounces; a smaller honeycomb sits on the centre cell. Zoom in.
# --------------------------------------------------------------------------
def _hex_prism(r, h, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r, depth=h, location=(0, 0, h / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04, 3)
    return _finish(o, mat, 30)


def build_honeycomb_drip(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["yellow", "orange", "lime"])]
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(32)))
    white = _plastic("HexWhite", PRIMARY["white"], 0.3)
    honey = sc.mat_principled("Honey", (0.95, 0.55, 0.05), rough=0.08, coat=0.9)
    HR, HH, GAP = 0.62, 0.5, 0.06
    cell_me = [_hex_prism(HR, HH, _plastic(f"Hex{j}", c, 0.25)) for j, c in enumerate(cols)]
    centre = _hex_prism(HR, HH + 0.1, white)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.13)
    o = bpy.context.object
    o.scale = (1, 1, 1.4)
    drop = _finish(o, honey)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=HR * 0.7, depth=0.02, location=(0, 0, 0.01))
    puddle = _finish(bpy.context.object, honey)
    d = math.sqrt(3) * HR + GAP
    cells = [(d * math.cos(math.radians(30 + 60 * q)), d * math.sin(math.radians(30 + 60 * q))) for q in range(6)]
    F = Vector((0, 0, (HH + 0.1) / (1 - s)))
    Z0 = 2.2

    def beat(t):
        n = math.floor(t)
        return n, t - n, (n * 5) % 6                      # which cell this beat's drop hits

    def cell_dip(q, t):
        z = 0.0
        for back in (0, 1):
            n = math.floor(t) - back
            x = t - n - 0.42
            if (n * 5) % 6 == q and 0 <= x < 0.5:
                u = x / 0.5
                z += -0.12 * math.sin(math.pi * min(u * 2, 1)) if u < 0.5 else 0.03 * math.sin(math.pi * (u - 0.5) * 2)
        return z

    def puddle_scale(q, t):
        for back in (0, 1):
            n = math.floor(t) - back
            x = t - n - 0.42
            if (n * 5) % 6 == q and 0 <= x < 1.0:
                return min(1.0, x / 0.08) * (1 - max(0.0, (x - 0.6) / 0.4))
        return 0.0

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        c0 = bpy.data.objects.new(f"HCc{i}", centre)
        scene.collection.objects.link(c0)
        cs, ps = [], []
        for q in range(6):
            o = bpy.data.objects.new(f"HCs{i}_{q}", cell_me[(i + q) % m])
            pz = bpy.data.objects.new(f"HCp{i}_{q}", puddle)
            scene.collection.objects.link(o)
            scene.collection.objects.link(pz)
            cs.append(o)
            ps.append(pz)
        dr = bpy.data.objects.new(f"HCd{i}", drop)
        scene.collection.objects.link(dr)
        lv[i] = (c0, cs, ps, dr)
    pitch = math.radians(params.get("pitch_deg", 50))
    D0 = params.get("dist", 5.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.08

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (c0, cs, ps, dr) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            c0.matrix_world = S
            for q, (o, pz) in enumerate(zip(cs, ps)):
                x, y = cells[q]
                dz = cell_dip(q, t)
                o.matrix_world = S @ Matrix.Translation((x, y, dz))
                ps_ = puddle_scale(q, t)
                pz.hide_render = ps_ <= 1e-4
                pz.matrix_world = S @ Matrix.Translation((x, y, HH + dz)) @ \
                    Matrix.Diagonal((max(ps_, 1e-4), max(ps_, 1e-4), 1, 1))
            n, x, q = beat(t)
            cx, cy = cells[q]
            if x < 0.42:
                z = HH + Z0 * (1 - (x / 0.42) ** 2)
                dr.hide_render = False
                dr.matrix_world = S @ Matrix.Translation((cx, cy, z))
            else:
                dr.hide_render = True
                dr.matrix_world = S @ Matrix.Translation((cx, cy, HH)) @ Matrix.Scale(1e-4, 4)
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        ev.append({"t": round(((0.42 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 0.8})
        ev.append({"t": round(((0.46 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.4})
    return ev


# --------------------------------------------------------------------------
# Q. Domino Ring: a wave runs round a ring of dominoes, each tips outward and
#    springs back; a smaller ring stands on the centre drum. Zoom out.
# --------------------------------------------------------------------------
def build_domino_ring(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "red", "yellow"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-30)))
    white = _plastic("DrumWhite", PRIMARY["white"], 0.3)
    pip = _plastic("Pip", (0.95, 0.95, 0.95), 0.25)
    ND, RR, DW, DT, DH = int(params.get("dominoes", 12)), 1.35, 0.42, 0.14, 0.8
    DR_R, DR_H = 0.62, 0.36
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.85, depth=0.12, location=(0, 0, 0.06))
    o = bpy.context.object
    _bevel_apply(o, 0.03)
    base = _finish(o, white)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=DR_R, depth=DR_H, location=(0, 0, 0.12 + DR_H / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    drum = _finish(o, white)
    doms = []
    for j, c in enumerate(cols):
        # domino with its pivot on the outer bottom edge (x = +DT/2), facing the centre
        bx = _box((-DT / 2, 0, DH / 2), (DT, DW, DH), 0.035)
        me = _finish(bx, _plastic(f"Dom{j}", c, 0.2))
        me.materials.append(pip)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.045, location=(-DT - 0.005, 0, DH * 0.7))
        p1 = bpy.context.object
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.045, location=(-DT - 0.005, 0, DH * 0.3))
        p2 = bpy.context.object
        dob = bpy.data.objects.new("D", me)
        scene.collection.objects.link(dob)
        for pp in (p1, p2):
            pp.data.materials.clear()
            pp.data.materials.append(pip)
        joined = _join([dob, p1, p2])
        doms.append(joined.data)
        bpy.data.objects.remove(joined, do_unlink=True)
    F = Vector((0, 0, (0.12 + DR_H) / (1 - s)))
    A = math.radians(params.get("tip_deg", 62))

    def tip(q, t):
        x = (t - q / ND) % 1.0                              # one lap per beat
        if x < 0.12:
            return A * sc.ease_back(x / 0.12, 1.1)
        if x < 0.3:
            u = (x - 0.12) / 0.18
            return A * (1 - u * u)
        return 0.0

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        b = bpy.data.objects.new(f"DRb{i}", base)
        dm = bpy.data.objects.new(f"DRd{i}", drum)
        scene.collection.objects.link(b)
        scene.collection.objects.link(dm)
        ds = []
        for q in range(ND):
            o = bpy.data.objects.new(f"DRo{i}_{q}", doms[(i + q) % m])
            scene.collection.objects.link(o)
            ds.append(o)
        lv[i] = (b, dm, ds)
    pitch = math.radians(params.get("pitch_deg", 48))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.12

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, dm, ds) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            b.matrix_world = S
            dm.matrix_world = S
            for q, o in enumerate(ds):
                a = 2 * math.pi * q / ND
                o.matrix_world = S @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((RR + DT / 2, 0, 0.12)) @ \
                    Matrix.Rotation(tip(q, t), 4, "Y")
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for q in range(0, ND, 2):
            ev.append({"t": round(((q / ND + 0.12 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.5})
    ev.append({"kind": "roll", "gain": 0.08})
    return ev


# --------------------------------------------------------------------------
# R. Spring Launch: a spring plunger flicks a ball in an arc into a cup at the
#    back of a block; a smaller block stands on the front pad. Zoom in.
# --------------------------------------------------------------------------
def build_spring_launch(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["green", "magenta", "orange"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(-34)))
    white = _plastic("PadWhite2", PRIMARY["white"], 0.3)
    metal = sc.mat_principled("SpringMetal", (0.8, 0.82, 0.86), rough=0.2, metal=1.0)
    BW, BD, BH = 3.0, 2.4, 0.4
    LX, CX, BY = -1.05, 1.05, 0.65
    blocks, cups, balls = [], [], []
    for j, c in enumerate(cols):
        blocks.append(_finish(_box((0, 0, BH / 2), (BW, BD, BH), 0.06), _plastic(f"SLBlock{j}", c, 0.22)))
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.32, depth=0.34, location=(0, 0, 0.17))
        o = bpy.context.object
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.25, depth=0.34, location=(0, 0, 0.24))
        cut = bpy.context.object
        md = o.modifiers.new("cut", "BOOLEAN")
        md.object = cut
        md.operation = "DIFFERENCE"
        md.solver = "EXACT"
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.data.objects.remove(cut, do_unlink=True)
        _bevel_apply(o, 0.03)
        cups.append(_finish(o, _plastic(f"SLCup{j}", cols[(j + 1) % m], 0.2)))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.15)
        balls.append(_finish(bpy.context.object, _plastic(f"SLBall{j}", cols[(j + 2) % m], 0.15)))
    # spring: a helix of small spheres joined into one mesh (unit height, scaled in z)
    parts = []
    for q in range(48):
        a = 2 * math.pi * q / 12
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.035,
                                             location=(0.16 * math.cos(a), 0.16 * math.sin(a), q / 47))
        parts.append(bpy.context.object)
    spring = _finish(_join(parts), metal)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.22, depth=0.06, location=(0, 0, 0.03))
    o = bpy.context.object
    _bevel_apply(o, 0.02)
    plate = _finish(o, white)
    pad = _finish(_box((0, 0, 0.05), (1.05, 0.85, 0.1), 0.03), white)
    PAD = Vector((0, -0.55, BH))
    F = (PAD + Vector((0, 0, 0.1))) / (1 - s)
    SH, PEAK = 0.55, float(params.get("arc", 1.8))

    def spring_h(t):
        x = t - math.floor(t)
        if x < 0.3:
            return SH * (1 - 0.55 * (x / 0.3) ** 2)          # loads (compresses)
        if x < 0.36:
            u = (x - 0.3) / 0.06
            return SH * (0.45 + 0.75 * u)                     # fires past rest
        if x < 0.6:
            u = (x - 0.36) / 0.24
            return SH * (1 + 0.2 * math.cos(u * 3 * math.pi) * math.exp(-3 * u))
        return SH

    def ball(t):
        x = t - math.floor(t)
        if x < 0.36:
            return Vector((LX, BY, BH + spring_h(t) + 0.06 + 0.15)), 1.0
        if x < 0.78:
            u = (x - 0.36) / 0.42
            z0 = BH + SH * 1.2 + 0.21
            z1 = BH + 0.12 + 0.15
            z = z0 + (z1 - z0) * u + PEAK * 4 * u * (1 - u)
            return Vector((LX + (CX - LX) * u, BY, z)), 1.0
        if x < 0.9:                                           # sinks into the cup
            u = (x - 0.78) / 0.12
            return Vector((CX, BY, BH + 0.27 - 0.25 * u)), 1.0 - u
        u = (x - 0.9) / 0.1                                   # next ball pops up on the plate
        return Vector((LX, BY, BH + SH + 0.21)), u

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        objs = [bpy.data.objects.new(n, me) for n, me in (
            (f"SLb{i}", blocks[i % m]), (f"SLc{i}", cups[i % m]), (f"SLs{i}", spring),
            (f"SLp{i}", plate), (f"SLd{i}", pad), (f"SLo{i}", balls[i % m]))]
        for o in objs:
            scene.collection.objects.link(o)
        lv[i] = objs
    pitch = math.radians(params.get("pitch_deg", 36))
    D0 = params.get("dist", 5.4)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.02

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (b, cu, sp, pl, pd, bl) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            h = spring_h(t)
            b.matrix_world = S
            cu.matrix_world = S @ Matrix.Translation((CX, BY, BH))
            sp.matrix_world = S @ Matrix.Translation((LX, BY, BH)) @ Matrix.Diagonal((1, 1, h, 1))
            pl.matrix_world = S @ Matrix.Translation((LX, BY, BH + h))
            pd.matrix_world = S @ Matrix.Translation(PAD)
            pos, sc_ = ball(t)
            bl.hide_render = sc_ <= 1e-4
            bl.matrix_world = S @ Matrix.Translation(pos) @ Matrix.Scale(max(sc_, 1e-4), 4)
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        ev.append({"t": round(((0.33 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 0.9})
        ev.append({"t": round(((0.78 + n) / m % 1.0) * T, 4), "kind": "impact", "gain": 0.7})
    return ev


# --------------------------------------------------------------------------
# S. Capsule Split: three gacha capsules around a centre pedestal pop open one
#    after another (top half pops up and twists, a star peeks out); a smaller
#    set stands on the pedestal. Zoom out.
# --------------------------------------------------------------------------
def build_capsule_split(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["red", "blue", "yellow"])]
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(30)))
    white = _plastic("CapWhite", PRIMARY["white"], 0.3)
    star_m = sc.mat_principled("Star", (1.0, 0.8, 0.1), rough=0.3, emission=(1.0, 0.75, 0.1), emission_strength=1.5)
    CR, RING_R, PH = 0.42, 1.05, 0.4
    bases = []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.75, depth=0.14, location=(0, 0, 0.07))
        o = bpy.context.object
        _bevel_apply(o, 0.03)
        bases.append(_finish(o, _plastic(f"CapBase{j}", cols[(j + 2) % m], 0.25)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.58, depth=PH, location=(0, 0, 0.14 + PH / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    ped = _finish(o, white)
    bottoms, tops = [], []
    for j, c in enumerate(cols):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=CR, location=(0, 0, CR))
        o = bpy.context.object
        bpy.ops.mesh.primitive_cube_add(size=2 * CR + 0.1, location=(0, 0, CR + CR + 0.05))
        cut = bpy.context.object
        md = o.modifiers.new("cut", "BOOLEAN")
        md.object = cut
        md.operation = "DIFFERENCE"
        md.solver = "EXACT"
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.data.objects.remove(cut, do_unlink=True)
        bottoms.append(_finish(o, _plastic(f"CapBot{j}", c, 0.2)))
        # top half: hinge at the back edge (local origin), dome toward -y
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=CR, location=(0, -CR, 0))
        o = bpy.context.object
        bpy.ops.mesh.primitive_cube_add(size=2 * CR + 0.1, location=(0, -CR, -CR - 0.05))
        cut = bpy.context.object
        md = o.modifiers.new("cut", "BOOLEAN")
        md.object = cut
        md.operation = "DIFFERENCE"
        md.solver = "EXACT"
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.data.objects.remove(cut, do_unlink=True)
        tops.append(_finish(o, _plastic(f"CapTop{j}", tuple(0.5 * v + 0.45 for v in c), 0.15)))
    # a five-point star, standing up, base at origin
    verts = []
    for q in range(10):
        a = math.pi / 2 + q * math.pi / 5
        r = 0.2 if q % 2 == 0 else 0.085
        verts.append((r * math.cos(a), 0.0, 0.2 + r * math.sin(a)))
    me = bpy.data.meshes.new("StarM")
    me.from_pydata(verts, [], [tuple(range(10))])
    me.update()
    so = bpy.data.objects.new("StarO", me)
    scene.collection.objects.link(so)
    sol = so.modifiers.new("sol", "SOLIDIFY")
    sol.thickness = 0.06
    bpy.context.view_layer.objects.active = so
    bpy.ops.object.modifier_apply(modifier=sol.name)
    star = _finish(so, star_m, 10)
    F = Vector((0, 0, (0.14 + PH) / (1 - s)))
    starts = (0.05, 0.38, 0.71)
    OPEN = math.radians(params.get("open_deg", 105))

    def lid(q, t):
        x = (t - starts[q]) % 1.0
        if x < 0.08:
            return OPEN * sc.ease_back(x / 0.08, 1.4), min(1.0, x / 0.08)
        if x < 0.2:
            return OPEN, 1.0
        if x < 0.3:
            u = (x - 0.2) / 0.1
            return OPEN * (1 - u * u), 1.0 - u
        return 0.0, 0.0

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        b = bpy.data.objects.new(f"CSb{i}", bases[i % m])
        pd = bpy.data.objects.new(f"CSp{i}", ped)
        scene.collection.objects.link(b)
        scene.collection.objects.link(pd)
        caps = []
        for q in range(3):
            bo = bpy.data.objects.new(f"CSo{i}_{q}", bottoms[(i + q) % m])
            tp = bpy.data.objects.new(f"CSt{i}_{q}", tops[(i + q) % m])
            st = bpy.data.objects.new(f"CSs{i}_{q}", star)
            for o in (bo, tp, st):
                scene.collection.objects.link(o)
            caps.append((bo, tp, st))
        lv[i] = (b, pd, caps)
    pitch = math.radians(params.get("pitch_deg", 44))
    D0 = params.get("dist", 6.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.1

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, pd, caps) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            b.matrix_world = S
            pd.matrix_world = S
            for q, (bo, tp, st) in enumerate(caps):
                a = math.radians(90 + 120 * q)
                P = S @ Matrix.Translation((RING_R * math.cos(a), RING_R * math.sin(a), 0.14)) @ \
                    Matrix.Rotation(a + math.pi / 2, 4, "Z")
                ang, rise = lid(q, t)
                bo.matrix_world = P
                f_ = ang / OPEN                                   # lid pops straight up and twists
                tp.matrix_world = P @ Matrix.Translation((0, 0, CR + 0.34 * f_)) @ \
                    Matrix.Rotation(f_ * math.pi / 2, 4, "Z") @ Matrix.Translation((0, CR, 0))
                st.hide_render = rise <= 1e-3
                st.matrix_world = P @ Matrix.Translation((0, 0, CR * 0.6 + 0.25 * rise)) @ \
                    Matrix.Rotation(-(a + math.pi / 2), 4, "Z") @ Matrix.Scale(max(rise, 1e-3), 4)
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for st0 in starts:
            ev.append({"t": round(((st0 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 0.9})
            ev.append({"t": round(((st0 + 0.3 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.5})
    ev.append({"kind": "roll", "gain": 0.07})
    return ev


# --------------------------------------------------------------------------
# T. Marble Funnel: a marble spirals down a wide funnel and drops into a hole by
#    the centre column; a smaller funnel sits on the column. Zoom in.
# --------------------------------------------------------------------------
def build_marble_funnel(scene, params, N):
    m = 3
    k = params.get("k", 3.0)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["magenta", "lime", "blue"])]
    _bright_world(scene, sun_rot=(math.radians(46), 0, math.radians(-28)))
    white = _plastic("ColW", PRIMARY["white"], 0.3)
    R0, R1, Z0, Z1, COL_R, COL_H, MR = 1.75, 0.72, 0.78, 0.12, 0.58, 0.8, 0.16
    funnels, marbles = [], []
    for j, c in enumerate(cols):
        verts, faces = [], []
        seg = 128
        rings = [(R0 + 0.08, Z0 + 0.06), (R0, Z0), (R1, Z1), (R1, 0.08), (R0 + 0.08, 0.08)]
        for (r, z) in rings:
            for q in range(seg):
                a = 2 * math.pi * q / seg
                verts.append((r * math.cos(a), r * math.sin(a), z))
        for ri in range(len(rings)):
            r2 = (ri + 1) % len(rings)
            for q in range(seg):
                q2 = (q + 1) % seg
                faces.append((ri * seg + q, ri * seg + q2, r2 * seg + q2, r2 * seg + q))
        me = bpy.data.meshes.new(f"Funnel{j}")
        me.from_pydata(verts, [], faces)
        me.update()
        fo = bpy.data.objects.new(f"FunnelO{j}", me)
        scene.collection.objects.link(fo)
        bpy.context.view_layer.objects.active = fo
        _bevel_apply(fo, 0.02, 2)
        funnels.append(_finish(fo, _plastic(f"FunnelMat{j}", c, 0.25), 50))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=MR)
        marbles.append(_finish(bpy.context.object, sc.mat_principled(f"Marble{j}", cols[(j + 1) % m],
                                                                     rough=0.05, coat=1.0)))
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=COL_R, depth=COL_H, location=(0, 0, COL_H / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    column = _finish(o, white)
    F = Vector((0, 0, COL_H / (1 - s)))
    TURNS = float(params.get("turns", 2.5))

    def marble(t):
        x = t - math.floor(t)
        if x < 0.06:                                        # appears at the rim
            u = x / 0.06
            r, a, sc_ = R0 - 0.15, 0.0, u
            dz = 0.0
        elif x < 0.86:
            u = (x - 0.06) / 0.8
            e = u ** 1.6                                    # speeds up as it falls in
            r = (R0 - 0.15) + ((R1 + 0.12) - (R0 - 0.15)) * e
            a = 2 * math.pi * TURNS * e
            sc_, dz = 1.0, 0.0
        else:                                               # drops through the hole
            u = (x - 0.86) / 0.14
            r, a = R1 + 0.12, 2 * math.pi * TURNS
            sc_, dz = 1.0 - u, -0.3 * u
        zr = Z0 + (Z1 - Z0) * (R0 - r) / (R0 - R1)
        return Vector((r * math.cos(a), r * math.sin(a), zr + MR + dz)), sc_

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        f = bpy.data.objects.new(f"MFf{i}", funnels[i % m])
        c = bpy.data.objects.new(f"MFc{i}", column)
        mb = bpy.data.objects.new(f"MFm{i}", marbles[i % m])
        for o in (f, c, mb):
            scene.collection.objects.link(o)
        lv[i] = (f, c, mb)
    pitch = math.radians(params.get("pitch_deg", 50))
    D0 = params.get("dist", 5.2)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.08

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (f, c, mb) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            f.matrix_world = S
            c.matrix_world = S
            pos, sc_ = marble(t)
            mb.hide_render = sc_ <= 1e-3
            mb.matrix_world = S @ Matrix.Translation(pos) @ Matrix.Scale(max(sc_, 1e-3), 4)
    _apply(handler)
    T = N / sc.FPS
    ev = [{"kind": "roll", "gain": 0.22}]
    for n in range(m):
        ev.append({"t": round(((0.88 + n) / m % 1.0) * T, 4), "kind": "click", "gain": 0.8})
    return ev


# --------------------------------------------------------------------------
# U. Piano Wave: keys of a toy piano press down in a rippling arpeggio; a smaller
#    piano stands on the white lid behind the keys. Zoom out.
# --------------------------------------------------------------------------
def build_piano_wave(scene, params, N):
    m = 3
    k = params.get("k", 3.0)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["blue", "red", "green"])]
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(26)))
    ivory = _plastic("Ivory", (0.93, 0.92, 0.88), 0.25)
    ebony = _plastic("Ebony", (0.04, 0.04, 0.05), 0.2)
    lid_w = _plastic("LidWhite", PRIMARY["white"], 0.3)
    NW, KW = 10, 0.3
    BW = NW * KW + 0.3
    bodies = [_finish(_box((0, 0, 0.25), (BW, 1.9, 0.5), 0.06), _plastic(f"PianoBody{j}", c, 0.22))
              for j, c in enumerate(cols)]
    lid = _finish(_box((0, 0, 0.06), (BW - 0.2, 0.86, 0.12), 0.03), lid_w)
    wkey = _finish(_box((0, -0.45, 0.07), (KW - 0.03, 0.9, 0.14), 0.025), ivory)
    bkey = _finish(_box((0, -0.28, 0.2), (KW * 0.55, 0.56, 0.14), 0.02), ebony)
    LID = Vector((0, 0.45, 0.5))
    F = (LID + Vector((0, 0, 0.12))) / (1 - s)
    black_at = [0, 1, 3, 4, 5, 7, 8]                         # black key after these white keys
    order = list(range(NW)) + list(range(NW - 2, 0, -1))     # up and back down

    def press(q, t, n_keys):
        x = (t % 1.0) * len(order)
        d = 0.0
        for idx, kq in enumerate(order):
            if kq != q:
                continue
            y = (x - idx) % len(order)
            if y < 1.6:
                d = max(d, math.sin(math.pi * y / 1.6))
        return -0.09 * d

    levels = list(range(-6, 4))
    lv = {}
    for i in levels:
        b = bpy.data.objects.new(f"PWb{i}", bodies[i % m])
        ld = bpy.data.objects.new(f"PWl{i}", lid)
        scene.collection.objects.link(b)
        scene.collection.objects.link(ld)
        ws = []
        for q in range(NW):
            o = bpy.data.objects.new(f"PWw{i}_{q}", wkey)
            scene.collection.objects.link(o)
            ws.append(o)
        bs = []
        for q in black_at:
            o = bpy.data.objects.new(f"PWk{i}_{q}", bkey)
            scene.collection.objects.link(o)
            bs.append((q, o))
        lv[i] = (b, ld, ws, bs)
    pitch = math.radians(params.get("pitch_deg", 46))
    D0 = params.get("dist", 6.4)
    C0 = F + Vector((0.25, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.25))
    scene.camera.data.shift_y = -0.14

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (-m * p))
        for i, (b, ld, ws, bs) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p + i
            b.matrix_world = S
            ld.matrix_world = S @ Matrix.Translation(LID)
            for q, o in enumerate(ws):
                x = (q - (NW - 1) / 2) * KW
                o.matrix_world = S @ Matrix.Translation((x, 0.0, 0.5 + press(q, t, NW)))
            for q, o in bs:
                x = (q - (NW - 1) / 2) * KW + KW / 2
                o.matrix_world = S @ Matrix.Translation((x, 0.0, 0.5))
    _apply(handler)
    T = N / sc.FPS
    ev = []
    L = len(order)
    for n in range(m):
        for idx in range(L):
            ev.append({"t": round(((idx / L + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.45})
    ev.append({"kind": "roll", "gain": 0.06})
    return ev


# --------------------------------------------------------------------------
# V. Jelly Stack: four jelly cubes on a cake stand wobble one after another; a
#    smaller stand sits on the centre post. Zoom in.
# --------------------------------------------------------------------------
def build_jelly_stack(scene, params, N):
    m = 3
    k = params.get("k", 3.2)
    s = 1.0 / k
    cols = [PRIMARY[c] for c in params.get("colors", ["lime", "magenta", "orange"])]
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-30)))
    white = _plastic("StandW", PRIMARY["white"], 0.3)
    PR, PT, POST_R, POST_H, JS = 1.7, 0.1, 0.5, 0.55, 0.62
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=PR, depth=PT, location=(0, 0, PT / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.03)
    plate = _finish(o, white)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=POST_R, depth=POST_H, location=(0, 0, PT + POST_H / 2))
    o = bpy.context.object
    _bevel_apply(o, 0.04)
    post = _finish(o, white)
    jellies = []
    for j, c in enumerate(cols):
        jm = sc.mat_principled(f"Jelly{j}", c, rough=0.08, coat=1.0)
        jellies.append(_finish(_box((0, 0, JS / 2), (JS, JS, JS), 0.14), jm))
    F = Vector((0, 0, (PT + POST_H) / (1 - s)))
    starts = (0.0, 0.25, 0.5, 0.75)
    AMP = float(params.get("wobble", 0.32))

    def wobble(q, t):
        x = (t - starts[q]) % 1.0
        if x > 0.6:
            return 0.0, 1.0
        u = x / 0.6
        env = math.exp(-4.5 * u) * math.sin(math.pi * min(u / 0.08, 1.0) * 0.5) * (1 - u) ** 0.5
        w = math.sin(u * 7 * math.pi)
        return AMP * env * w, 1.0 - 0.12 * env * math.cos(u * 7 * math.pi)

    levels = list(range(-4, 6))
    lv = {}
    for i in levels:
        pl = bpy.data.objects.new(f"JSp{i}", plate)
        po = bpy.data.objects.new(f"JSo{i}", post)
        scene.collection.objects.link(pl)
        scene.collection.objects.link(po)
        js = []
        for q in range(4):
            o = bpy.data.objects.new(f"JSj{i}_{q}", jellies[(i + q) % m])
            scene.collection.objects.link(o)
            js.append(o)
        lv[i] = (pl, po, js)
    pitch = math.radians(params.get("pitch_deg", 40))
    D0 = params.get("dist", 5.0)
    C0 = F + Vector((0.3, -math.cos(pitch), math.sin(pitch))).normalized() * D0
    place_cam = _camera(scene, C0, F, lens=35, fstop0=params.get("fstop", 0.3))
    scene.camera.data.shift_y = -0.1
    RJ = 1.12

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        place_cam(s ** (m * p))
        for i, (pl, po, js) in lv.items():
            S = _scale_about(F, s ** i)
            t = m * p - i
            pl.matrix_world = S
            po.matrix_world = S
            for q, o in enumerate(js):
                a = math.radians(45 + 90 * q)
                sh, sq = wobble(q, t)
                shear = Matrix(((1, 0, sh, 0), (0, 1, 0, 0), (0, 0, sq, 0), (0, 0, 0, 1)))
                o.matrix_world = S @ Matrix.Translation((RJ * math.cos(a), RJ * math.sin(a), PT)) @ \
                    Matrix.Rotation(a, 4, "Z") @ shear @ Matrix.Rotation(-a, 4, "Z")
    _apply(handler)
    T = N / sc.FPS
    ev = []
    for n in range(m):
        for st0 in starts:
            ev.append({"t": round(((st0 + n) / m % 1.0) * T, 4), "kind": "tick", "gain": 0.55})
    ev.append({"kind": "roll", "gain": 0.07})
    return ev
