"""More non-zoom loop formats (set 3): mechanisms whose motion is periodic in the loop
phase p in [0, 1), filmed by a fixed camera with a gentle periodic sway."""
import math
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world
from zoom_loops2 import _finish, _bevel_apply
from zoom_loops3 import _join, _rod, _box
from zoom_loops4 import _smooth, _clear_mat, _mesh_obj
from loop_formats import _cols, _put, _fixed_cam, _apply_f, _floor, _beats, _hide


# --------------------------------------------------------------------------
# G1. Pendulum Wave: a row of pendulums of falling lengths; each swings a whole
#     number of times per loop, so snakes and waves form and it all lines up again.
# --------------------------------------------------------------------------
def build_pendulum_wave(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    _bright_world(scene, sun_rot=(math.radians(46), 0, math.radians(-32)))
    _floor(color=(0.93, 0.92, 0.9))
    NP = int(params.get("count", 12))
    C0 = int(params.get("base_cycles", 6))
    A = math.radians(params.get("amp_deg", 24))
    SPAN = 2.6
    TOP = 2.55
    frame_m = _plastic("PWFrame", (0.2, 0.22, 0.26), 0.35)
    _put(_join([_box((0, 0, TOP + 0.05), (SPAN + 0.5, 0.12, 0.1), 0.02),
                _box((-(SPAN / 2 + 0.25), 0, TOP / 2), (0.1, 0.12, TOP + 0.1), 0.02),
                _box((SPAN / 2 + 0.25, 0, TOP / 2), (0.1, 0.12, TOP + 0.1), 0.02),
                _box((0, 0, 0.04), (SPAN + 0.8, 0.9, 0.08), 0.02)]), frame_m)
    string_m = _plastic("String", (0.9, 0.9, 0.9), 0.4)
    bobs = []
    for k in range(NP):
        c = C0 + k
        L = 2.05 * (C0 / c) ** 2
        x = -SPAN / 2 + SPAN * k / (NP - 1)
        s = _put(_rod((x, 0, 0), (x, 0, -L), 0.008, 6), string_m)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.085, location=(x, 0, -L))
        b = _put(bpy.context.object, _plastic(f"Bob{k}", cols[k % len(cols)], 0.15))
        bobs.append((s, b, c, x))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        for (s, b, c, x) in bobs:
            a = A * math.sin(2 * math.pi * c * p)
            M = Matrix.Translation((0, 0, TOP)) @ Matrix.Rotation(a, 4, "X")
            s.matrix_world = M
            b.matrix_world = M
    _apply_f(handler, N)
    _fixed_cam(scene, (4.2, -4.3, 2.4), (0, 0, 1.55), lens=32, fstop=0.35, sway_deg=3)
    T = N / sc.FPS
    return _beats(T, [(0.0, "tick", 0.6), (0.25, "tick", 0.3), (0.5, "tick", 0.5), (0.75, "tick", 0.3)]) + \
        [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# G2. Gear Train: five meshing gears turn on a wall; every gear moves the same
#     number of teeth per loop, so the seam is exact.
# --------------------------------------------------------------------------
def _gear_obj(T, mod, th, name):
    rp = mod * T / 2
    ra, rr = rp + mod, rp - 1.25 * mod
    pts = []
    for k in range(T):
        a0 = 2 * math.pi * k / T
        w = 2 * math.pi / T
        pts += [(a0 - 0.5 * w, rr), (a0 - 0.18 * w, ra), (a0 + 0.18 * w, ra), (a0 + 0.5 * w, rr)]
    cleaned = []
    for a, r in pts:
        cleaned.append((r * math.cos(a), r * math.sin(a)))
    n = len(cleaned)
    v = [(x, -th / 2, z) for x, z in cleaned] + [(x, th / 2, z) for x, z in cleaned]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    f += [(q, (q + 1) % n, n + (q + 1) % n, n + q) for q in range(n)]
    return _mesh_obj(name, v, f), rp


def build_gear_train(scene, params, N):
    NT = int(params.get("teeth_per_loop", 36))
    cols = _cols(params, ["orange", "blue", "lime"])
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(-25)))
    teeth = params.get("teeth", [24, 12, 18, 30, 15])
    mod = float(params.get("module", 0.05))
    th = 0.16
    wall = _put(_box((0, 0.25, 1.6), (6, 0.2, 5), 0.03), _plastic("Wall", (0.93, 0.9, 0.86), 0.5))
    dirs = [math.radians(a) for a in params.get("dirs", [62, 118, 58, 122])]
    centres = [Vector((-1.25, 0, 1.2))]
    gears = []
    for i, T in enumerate(teeth):
        o, rp = _gear_obj(T, mod, th, f"Gear{i}")
        g = _put(o, _plastic(f"GearM{i}", cols[i % len(cols)], 0.25), 1)
        for pl in g.data.polygons:
            pl.use_smooth = False
        hub = _put(_rod((0, -th / 2 - 0.05, 0), (0, th / 2 + 0.02, 0), 0.08 + 0.004 * T, 32),
                   _plastic(f"Hub{i}", PRIMARY["white"], 0.25))
        nd = next((d for d in range(2, 7) if (NT * d) % T == 0), 1)
        dots = []
        for k in range(nd):
            a = 2 * math.pi * k / nd
            rr = rp * 0.55
            dots.append(_rod((rr * math.cos(a), -th / 2 - 0.03, rr * math.sin(a)),
                             (rr * math.cos(a), -th / 2 + 0.01, rr * math.sin(a)), 0.05 + 0.002 * T, 20))
        dm = _put(_join(dots), _plastic(f"Dot{i}", PRIMARY["white"], 0.25))
        gears.append([T, rp, g, hub, dm])
    for i in range(1, len(teeth)):
        phi = dirs[(i - 1) % len(dirs)]
        d = gears[i - 1][1] + gears[i][1]
        centres.append(centres[-1] + Vector((math.cos(phi) * d, 0, math.sin(phi) * d)))
    xs = [c.x - g_[1] for c, g_ in zip(centres, gears)] + [c.x + g_[1] for c, g_ in zip(centres, gears)]
    zs = [c.z - g_[1] for c, g_ in zip(centres, gears)] + [c.z + g_[1] for c, g_ in zip(centres, gears)]
    mid = Vector(((min(xs) + max(xs)) / 2, 0, (min(zs) + max(zs)) / 2))
    centres = [c - Vector((mid.x, 0, mid.z - 1.55)) for c in centres]
    # meshing phases
    r0 = [0.0]
    for i in range(1, len(teeth)):
        Ti, Tj = teeth[i - 1], teeth[i]
        dv = centres[i] - centres[i - 1]
        phi = math.atan2(dv.z, dv.x)
        si = (phi - r0[i - 1]) * Ti / (2 * math.pi)
        r0.append(phi + math.pi - (0.5 - si) * 2 * math.pi / Tj)
    sign = [(-1) ** i for i in range(len(teeth))]

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        for i, (T, rp, g, hub, dm) in enumerate(gears):
            a = r0[i] + sign[i] * 2 * math.pi * NT * p / T
            M = Matrix.Translation(centres[i]) @ Matrix.Rotation(-a, 4, "Y")
            g.matrix_world = M
            dm.matrix_world = M
            hub.matrix_world = Matrix.Translation(centres[i])
    _apply_f(handler, N)
    _fixed_cam(scene, (0.9, -6.2, 2.0), (0, 0, 1.55), lens=28, fstop=0.35, sway_deg=4)
    T_ = N / sc.FPS
    return _beats(T_, [((k + 0.5) / 12, "tick", 0.35) for k in range(12)]) + [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# G3. Tile Flip Wave: a board of two-coloured tiles flips in a ripple from the
#     centre, then ripples back to the first colour.
# --------------------------------------------------------------------------
def build_tile_flip(scene, params, N):
    cols = _cols(params, ["magenta", "yellow", "blue"])
    _bright_world(scene, sun_rot=(math.radians(50), 0, math.radians(30)))
    _floor(color=(0.9, 0.9, 0.92))
    NX, NY = int(params.get("nx", 7)), int(params.get("ny", 9))
    S = 0.34
    _put(_box((0, 0, 0.06), (NX * S + 0.3, NY * S + 0.3, 0.12), 0.04), _plastic("TFBoard", cols[2], 0.35))
    top = _finish(_box((0, 0, 0.018), (S - 0.04, S - 0.04, 0.036), 0.01), _plastic("TFA", cols[0], 0.25))
    bot = _finish(_box((0, 0, -0.018), (S - 0.04, S - 0.04, 0.036), 0.01), _plastic("TFB", cols[1], 0.25))
    mode = params.get("wave", "ring")
    tiles = []
    dmax = 0.0
    for ix in range(NX):
        for iy in range(NY):
            x = (ix - (NX - 1) / 2) * S
            y = (iy - (NY - 1) / 2) * S
            d = math.hypot(x, y) if mode == "ring" else (x + y + (NX + NY) * S / 2)
            dmax = max(dmax, d)
            a = bpy.data.objects.new("TA", top)
            b = bpy.data.objects.new("TB", bot)
            scene.collection.objects.link(a)
            scene.collection.objects.link(b)
            tiles.append((a, b, x, y, d))
    DL, FD = 0.36, 0.11

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        for (a, b, x, y, d) in tiles:
            dl = DL * d / dmax
            f1 = (p - dl) / FD
            f2 = (p - 0.5 - dl) / FD
            ang = math.pi * (_smooth(f1) + _smooth(f2))
            lift = 0.18 * (math.sin(math.pi * min(1, max(0, f1))) + math.sin(math.pi * min(1, max(0, f2))))
            M = Matrix.Translation((x, y, 0.16 + lift)) @ Matrix.Rotation(ang, 4, "X")
            a.matrix_world = M
            b.matrix_world = M
    _apply_f(handler, N)
    _fixed_cam(scene, (1.2, -4.0, 4.0), (0, 0.1, 0.1), lens=34, fstop=0.35, sway_deg=5)
    T = N / sc.FPS
    beats = [(FD * 0.5 + DL * q / 6, "click", 0.35) for q in range(7)]
    beats += [(0.5 + FD * 0.5 + DL * q / 6, "click", 0.35) for q in range(7)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# G4. Piston Row: six pistons pump in their sleeves off one crankshaft while the
#     flywheel spins.
# --------------------------------------------------------------------------
def build_piston_row(scene, params, N):
    cols = _cols(params, ["red", "blue", "yellow"])
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(-28)))
    _floor(color=(0.92, 0.9, 0.88))
    NPs = int(params.get("pistons", 6))
    REV = int(params.get("revs", 6))                  # crank turns per loop
    R, PX = 0.2, 0.42
    W = PX * (NPs - 1)
    body_m = _plastic("Block", (0.25, 0.27, 0.32), 0.35)
    _put(_box((0, 0, 0.45), (W + 0.7, 0.8, 0.9), 0.06), body_m)
    steel = sc.mat_principled("PSteel", (0.85, 0.86, 0.9), rough=0.15, metal=1.0)
    sleeves, pistons = [], []
    for k in range(NPs):
        x = -W / 2 + PX * k
        sl = _rod((x, 0, 0.9), (x, 0, 1.35), 0.17, 40)
        inner = _rod((x, 0, 1.0), (x, 0, 1.36), 0.145, 40)
        sleeves.append(_put(sl, _plastic(f"Sleeve{k}", cols[k % len(cols)], 0.3)))
        _put(inner, sc.mat_principled("SleeveIn", (0.05, 0.05, 0.06), rough=0.6))
        pc = _rod((x, 0, -0.12), (x, 0, 0.12), 0.14, 40)
        ring = _rod((x, 0, 0.06), (x, 0, 0.08), 0.142, 40)
        pistons.append((_put(_join([pc, ring]), steel), x, k))
    fw = _rod((W / 2 + 0.38, 0, 0), (W / 2 + 0.5, 0, 0), 0.42, 64)
    spokes = [_box((W / 2 + 0.44, 0, 0), (0.1, 0.7, 0.08), 0.01)]
    flywheel = _put(fw, _plastic("Fly", cols[0], 0.25))
    spoke = _put(_join(spokes), _plastic("Spoke", PRIMARY["white"], 0.25))
    order = [0, 3, 1, 4, 2, 5][:NPs] if NPs == 6 else list(range(NPs))
    ZC, LR = 1.18, 0.5

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        th = 2 * math.pi * REV * p
        for (o, x, k) in pistons:
            ph = th + 2 * math.pi * order[k] / NPs
            z = ZC + R * math.cos(ph) + math.sqrt(LR * LR - (R * math.sin(ph)) ** 2) - LR
            o.matrix_world = Matrix.Translation((0, 0, z))
        M = Matrix.Translation((W / 2 + 0.44, 0, 0.5)) @ Matrix.Rotation(th, 4, "X") @ \
            Matrix.Translation((-(W / 2 + 0.44), 0, 0))
        flywheel.matrix_world = M
        spoke.matrix_world = M
    _apply_f(handler, N)
    _fixed_cam(scene, (2.6, -6.0, 3.4), (0.2, 0, 0.8), lens=30, fstop=0.35, sway_deg=4)
    T = N / sc.FPS
    beats = [((r + q / NPs) / REV, "tick", 0.3) for r in range(REV) for q in range(NPs) if q % 2 == 0]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# G5. Conveyor Paint: blank blocks step along a belt, a press stamps each one a
#     new colour, and they ride off into the tunnel.
# --------------------------------------------------------------------------
def build_conveyor_paint(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(30)))
    _floor(color=(0.93, 0.92, 0.9))
    STEPS = int(params.get("steps", 6))            # slots moved per loop (multiple of 3)
    D = 0.62
    NB = 12
    belt_z = 0.62
    dark = _plastic("Belt", (0.12, 0.12, 0.14), 0.6)
    _put(_box((0, 0, belt_z - 0.06), (NB * D * 0.62, 0.9, 0.1), 0.02), dark)
    _put(_join([_box((sx * 1.6, 0, belt_z / 2), (0.12, 0.7, belt_z - 0.1), 0.02) for sx in (-1, 1)]),
         _plastic("Legs", (0.3, 0.32, 0.36), 0.4))
    ribs_me = _finish(_box((0, 0, belt_z), (0.04, 0.88, 0.012), 0.004), _plastic("Rib", (0.3, 0.3, 0.33), 0.5))
    ribs = []
    for q in range(14):
        ob = bpy.data.objects.new("Rib", ribs_me)
        scene.collection.objects.link(ob)
        ribs.append(ob)
    tun_m = _plastic("Tunnel", (0.85, 0.86, 0.9), 0.35)
    XL, XR = -1.9, 1.9
    for x in (XL, XR):
        _put(_join([_box((x, 0, belt_z + 0.34), (0.5, 0.95, 0.08), 0.02),
                    _box((x, -0.46, belt_z + 0.15), (0.5, 0.06, 0.45), 0.02),
                    _box((x, 0.46, belt_z + 0.15), (0.5, 0.06, 0.45), 0.02)]), tun_m)
    press_m = _plastic("Press", (0.25, 0.27, 0.32), 0.35)
    _put(_join([_box((0, 0.62, belt_z + 0.7), (0.2, 0.2, 1.5), 0.03),
                _box((0, 0.3, belt_z + 1.35), (0.5, 0.8, 0.2), 0.03)]), press_m)
    head = _put(_join([_rod((0, 0, 0.25), (0, 0, 0.0), 0.05, 16), _box((0, 0, -0.04), (0.42, 0.42, 0.08), 0.02)]),
                _plastic("Head", PRIMARY["white"], 0.3))
    plain = _finish(_box((0, 0, 0.17), (0.34, 0.34, 0.34), 0.05), _plastic("Plain", (0.9, 0.9, 0.88), 0.35))
    painted = [_finish(_box((0, 0, 0.17), (0.34, 0.34, 0.34), 0.05), _plastic(f"Paint{j}", c, 0.25))
               for j, c in enumerate(cols)]
    blocks = []
    for q in range(NB):
        a = bpy.data.objects.new("BP", plain)
        b = bpy.data.objects.new("BC", painted[q % len(cols)])
        scene.collection.objects.link(a)
        scene.collection.objects.link(b)
        blocks.append((a, b, q))
    MOVE = 0.55                                      # part of each step spent moving

    def slot_pos(p):
        x = STEPS * p
        n = math.floor(x)
        u = x - n
        return n + sc.ease_back(min(1.0, u / MOVE), 1.15) if u < MOVE else n + 1.0

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        s = slot_pos(p)
        x = STEPS * p
        u = x - math.floor(x)
        stamp = 0.0
        if u > MOVE + 0.05:
            w = (u - MOVE - 0.05) / (1 - MOVE - 0.05)
            stamp = math.sin(math.pi * min(1.0, w))
        head.matrix_world = Matrix.Translation((0, 0, belt_z + 0.34 + 0.52 - 0.5 * stamp))
        for (a, b, q) in blocks:
            xb = (q - s) % NB                      # slot index along the belt
            X = (xb - 6) * D
            if abs(X) > XR:
                _hide(a)
                _hide(b)
                continue
            M = Matrix.Translation((-X, 0, belt_z))
            painted_now = (-X) > 0.02 or (abs(X) < 0.02 and stamp > 0.5 and u > MOVE + 0.05 + 0.5 * (1 - MOVE - 0.05))
            if painted_now:
                b.matrix_world = M
                _hide(a)
            else:
                a.matrix_world = M
                _hide(b)
        for q, r in enumerate(ribs):
            xr = ((q * D / 2 + s * D) % (14 * D / 2)) - 7 * D / 2
            r.matrix_world = Matrix.Translation((xr, 0, 0.0))
    _apply_f(handler, N)
    _fixed_cam(scene, (1.2, -4.6, 2.6), (0, 0, 0.9), lens=34, fstop=0.35, sway_deg=4)
    T = N / sc.FPS
    beats = []
    for q in range(STEPS):
        beats += [((q + MOVE) / STEPS, "tick", 0.4), ((q + MOVE + 0.05 + 0.5 * (1 - MOVE - 0.05)) / STEPS, "impact", 0.7)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.07}]


# --------------------------------------------------------------------------
# G6. Ball Lift Wheel: a wheel of cups scoops balls from the bottom, carries them
#     to the top, and they roll down a zigzag track back to the bottom.
# --------------------------------------------------------------------------
def build_ball_lift(scene, params, N):
    cols = _cols(params, ["blue", "orange", "lime"])
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(-30)))
    _floor(color=(0.93, 0.92, 0.9))
    NB = 12                                          # balls = cups
    ROUNDS = int(params.get("rounds", 1))            # each ball's trips per loop
    WR, ZC = 0.95, 1.35
    BR = 0.09
    white = _plastic("BLWhite", PRIMARY["white"], 0.3)
    _put(_join([_box((0, 0.3, ZC / 2), (0.14, 0.12, ZC), 0.02), _box((0, 0, 0.05), (3.2, 1.2, 0.1), 0.02)]),
         _plastic("BLStand", (0.25, 0.27, 0.32), 0.35))
    bpy.ops.mesh.primitive_torus_add(major_radius=WR, minor_radius=0.035, major_segments=64, minor_segments=12,
                                     rotation=(math.radians(90), 0, 0))
    rim = bpy.context.object
    spokes = [_rod((0, 0, 0), (WR * math.cos(2 * math.pi * k / 6), 0, WR * math.sin(2 * math.pi * k / 6)), 0.025, 8)
              for k in range(6)]
    hubw = _rod((0, 0.12, 0), (0, -0.1, 0), 0.1, 24)
    wheel = _put(_join([rim, hubw] + spokes), _plastic("Wheel", cols[0], 0.3))
    cups_l = []
    for k in range(NB):
        a = 2 * math.pi * k / NB
        cx, cz = (WR + 0.03) * math.cos(a), (WR + 0.03) * math.sin(a)
        c = _box((cx, -0.09, cz), (0.12, 0.2, 0.12), 0.02)
        cups_l.append(c)
    cups = _put(_join(cups_l), _plastic("Cups", cols[1], 0.3))
    # rising part: ball in a cup from angle -90 to +90 on the right side (wheel turns CCW
    # seen from the camera). Track: from the top, zigzag down on the left, back to the bottom.
    YT = -0.38
    top = Vector((0.0, -0.09, ZC + WR + 0.03 + BR))
    pts = [top, Vector((-0.35, YT, ZC + WR - 0.05)), Vector((-1.45, YT, ZC + 0.35)),
           Vector((-0.5, YT, ZC - 0.25)), Vector((-1.45, YT, ZC - 0.75)),
           Vector((-0.2, YT, ZC - WR - 0.08 + BR)), Vector((0.0, -0.09, ZC - WR - 0.03 + BR))]
    segs = list(zip(pts[:-1], pts[1:]))
    lens = [(b - a).length for a, b in segs]
    tot = sum(lens)
    parts = []
    for (a, b) in segs[1:-1]:
        d = b - a
        mid = (a + b) / 2 - Vector((0, 0, BR + 0.02))
        o = _box((0, 0, 0), (d.length + 0.1, 0.18, 0.03), 0.01)
        o.rotation_euler = (0, -math.atan2(d.z, d.x), 0)
        o.location = mid
        parts.append(o)
    _put(_join(parts), white)
    ball_mes = [_finish(_uv(BR), _plastic(f"BLBall{j}", c, 0.15)) for j, c in enumerate(cols)]
    balls = []
    for j in range(NB):
        ob = bpy.data.objects.new("BLB", ball_mes[j % len(cols)])
        scene.collection.objects.link(ob)
        balls.append(ob)
    A_RISE = 0.5

    def track(f):
        dist = f * tot
        for (a, b), L in zip(segs, lens):
            if dist <= L:
                return a + (b - a) * (dist / L)
            dist -= L
        return pts[-1]

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        w = 2 * math.pi * ROUNDS * p                 # wheel angle (one cup pitch per ball spacing)
        R = Matrix.Translation((0, 0, ZC)) @ Matrix.Rotation(-w, 4, "Y")
        wheel.matrix_world = R
        cups.matrix_world = R
        for j, ob in enumerate(balls):
            s = (ROUNDS * p + j / NB) % 1.0
            if s < A_RISE:
                a = -math.pi / 2 + math.pi * s / A_RISE
                pos = Vector(((WR + 0.03) * math.cos(a), -0.09, ZC + (WR + 0.03) * math.sin(a) + 0.02 + BR))
            else:
                f = (s - A_RISE) / (1 - A_RISE)
                pos = track(f)
            ob.matrix_world = Matrix.Translation(pos)
    _apply_f(handler, N)
    _fixed_cam(scene, (0.5, -6.0, 2.1), (-0.5, 0, 1.3), lens=28, fstop=0.35, sway_deg=4)
    T = N / sc.FPS
    beats = [(((j / NB) + ROUNDS * 0) % 1.0, "tick", 0.3) for j in range(NB)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.08}]


def _uv(r):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r)
    return bpy.context.object
