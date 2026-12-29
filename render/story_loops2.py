"""Story stages, second set. Same rules as story_loops.py: one clip, one question, beats in
real seconds, every function of time periodic in T, first frame already moving."""
import math
import random
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world, _apply
from zoom_loops2 import _bevel_apply
from zoom_loops3 import _join, _rod, _box
from zoom_loops4 import _smooth, _mesh_obj
from loop_formats import _put
from story_loops import G, _keys, _backdrop, _cam, _ev

AWAY = Matrix.Translation((0, 0, -200))


def _ball(name, r, color, rough=0.12, seg=48):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r)
    return _put(bpy.context.object, _plastic(name, color, rough), 180)


def _drift(place, t, T, F, D, el_deg, az0=0.0, sway=0.11):
    """Elliptical camera drift: never at rest, so no frame is a still."""
    w = 2 * math.pi * t / T
    az, el = az0 + sway * math.sin(w), math.radians(el_deg) + 0.035 * math.cos(w)
    F = Vector(F)
    place(F + D * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))), F)


# --------------------------------------------------------------------------
# S4. When will it pop? A pump fills a balloon between two needles; it leaks once
#     (the fake-out), grows to a hair from the points, then pops into confetti that is
#     sucked back into the nozzle as the next balloon. 12.8 s.
# --------------------------------------------------------------------------
def build_balloon_pop(scene, params, N):
    T = N / sc.FPS
    scene.cycles.denoising_prefilter = "FAST"
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(30)), sun=3.2)
    _backdrop(scene, (0.20, 0.05, 0.55), (0.55, 0.25, 0.95))
    slab = _rod((0, 0, -0.3), (0, 0, 0), 2.1, 128)
    _bevel_apply(slab, 0.07, 4)
    _put(slab, _plastic("BSlab", (0.95, 0.90, 0.80), 0.35), 30)
    ZN = 0.50                                       # nozzle height
    ped = _rod((0, 0, 0), (0, 0, ZN - 0.12), 0.34, 64)
    _bevel_apply(ped, 0.04, 3)
    _put(ped, _plastic("BPed", PRIMARY["blue"], 0.25), 30)
    _put(_rod((0, 0, ZN - 0.14), (0, 0, ZN + 0.02), 0.09, 32), _plastic("BNoz", (0.92, 0.92, 0.92), 0.2), 30)
    XT, XP, ZT = 1.08, 1.44, ZN + 1.12                        # needle tips
    yel, steel = _plastic("BPost", PRIMARY["yellow"], 0.25), sc.mat_principled("Needle", (0.8, 0.82, 0.86), rough=0.15, metal=1.0)
    for s in (-1, 1):
        p = _rod((s * XP, 0, 0), (s * XP, 0, ZT + 0.22), 0.11, 48)
        _bevel_apply(p, 0.03, 3)
        _put(p, yel, 30)
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.085, radius2=0.004, depth=XP - XT)
        o = bpy.context.object
        o.matrix_world = Matrix.Translation((s * (XP + XT) / 2, 0, ZT)) @ Matrix.Rotation(-s * math.pi / 2, 4, "Y")
        _put(o, steel, 40)
    # hand pump, front right, with a hose to the pedestal
    PX, PY = 0.92, -1.45
    _put(_rod((PX, PY, 0), (PX, PY, 0.62), 0.15, 48), _plastic("Pump", PRIMARY["orange"], 0.2), 30)
    _put(_rod((PX, PY, 0.60), (PX, PY, 0.67), 0.17, 48), _plastic("PumpCap", (0.92, 0.92, 0.92), 0.2), 30)
    hose = [Vector((PX - 0.1, PY + 0.05, 0.07)).lerp(Vector((0.15, -0.28, 0.07)), q / 14)
            + Vector((-0.22 * math.sin(math.pi * q / 14), -0.10 * math.sin(math.pi * q / 14), 0)) for q in range(15)]
    _put(_join([_rod(hose[q], hose[q + 1], 0.045, 16) for q in range(14)]), _plastic("Hose", (0.10, 0.10, 0.14), 0.4), 60)
    handle = _put(_join([_rod((0, 0, 0), (0, 0, 0.62), 0.035, 24), _rod((-0.24, 0, 0.62), (0.24, 0, 0.62), 0.055, 24)]),
                  _plastic("Handle", PRIMARY["red"], 0.2), 40)
    # unit balloon: a sphere drawn down to the nozzle; its lowest point is the origin
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=1)
    bo = bpy.context.object
    for v in bo.data.vertices:
        z = v.co.z
        if z < 0:
            k = 1 - 0.20 * (-z) ** 2.4
            v.co.x *= k
            v.co.y *= k
            v.co.z = z * (1 + 0.12 * min(1.0, -z))
        v.co.z += 1.12
    red = _plastic("Balloon", (0.90, 0.03, 0.10), 0.08)
    balloon = _put(bo, red, 180)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.10, radius2=0.03, depth=0.10)
    knot = _put(bpy.context.object, red, 60)

    # (time, radius reached); the first two sit on either side of the loop point
    PUMP = [(-0.12, 0.42), (0.28, 0.54), (0.95, 0.63), (1.70, 0.70), (2.55, 0.76), (3.45, 0.83)]
    LEAK = (4.35, 5.25, 0.56)
    PUMP2 = [(5.55, 0.66), (6.00, 0.75), (6.42, 0.83), (6.80, 0.90), (7.15, 0.955), (7.48, 0.99)]
    LAST = 8.75
    POP = LAST + 0.20
    SUCK0, SUCK1 = POP + 1.35, POP + 2.35
    allp = PUMP + PUMP2
    pts = [(-0.95, 0.30)]
    for (s, r) in PUMP:
        pts += [(s, pts[-1][1]), (s + 0.30, r)]
    pts += [(LEAK[0], PUMP[-1][1]), (LEAK[1], LEAK[2])]
    for (s, r) in PUMP2:
        pts += [(s, pts[-1][1]), (s + 0.26, r)]
    pts += [(LAST, 0.99), (POP, 1.08)]

    def radius(t):
        if t > SUCK0:
            if t < T - 0.95:
                return _keys(t, [(SUCK0 + 0.25, 0.02), (T - 0.98, 0.30)])
            t -= T
        return _keys(t, pts)

    def since(t):
        """Seconds since the last pump stroke."""
        c = [t - s for (s, _r) in allp + [(LAST, 0), (T + PUMP[0][0], 0)] if t >= s]
        return min(c) if c else 9.0
    rng = random.Random(int(params.get("seed", 4)))
    cols = [PRIMARY[c] for c in ("red", "yellow", "blue", "green", "orange", "lime", "magenta")]
    mats = [_plastic(f"Conf{i}", c, 0.2) for i, c in enumerate(cols)]
    bits = []
    for i in range(110):
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0.15, 1))).normalized()
        p0 = Vector((0, 0, ZN + 1.12)) + d * rng.uniform(0.35, 0.95)
        v = d * rng.uniform(1.0, 2.7) + Vector((0, 0, rng.uniform(0.8, 2.4)))
        r = rng.uniform(0.045, 0.075)
        if i % 3 == 0:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=r)
            o = _put(bpy.context.object, mats[i % 7], 180)
        else:
            o = _put(_box((0, 0, 0), (2.2 * r, 1.5 * r, 0.014), 0), mats[i % 7], 30)
        ax = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
        tl = (v.z + math.sqrt(v.z ** 2 + 2 * G * (p0.z - 0.04))) / G
        q = Vector((p0.x + v.x * tl * 0.75, p0.y + v.y * tl * 0.75, 0))
        lim = rng.uniform(0.5, 1.95)
        if q.length > lim:
            q = q.normalized() * lim
        if q.length < 0.42:
            q = q.normalized() * (0.42 + 0.3 * rng.random())
        bits.append((o, p0, Vector((q.x, q.y, 0.03 if i % 3 else r)), tl, v.z, ax, rng.uniform(4, 13), rng.uniform(0, 0.55)))
    place = _cam(scene, 50, 2.0)

    def handler(scn, *_):
        t = (scn.frame_current % N) / sc.FPS
        popped = POP <= t < SUCK0 + 0.25
        u, r = since(t), radius(t)
        if popped:
            balloon.matrix_world = knot.matrix_world = AWAY
        else:
            a = 0.055 * math.exp(-4.5 * u) * math.sin(17 * u)
            if LEAK[0] < t < LEAK[1]:               # it flutters while the air escapes
                a = 0.035 * math.sin(38 * t)
            if 7.9 < t < LAST:                      # full: a nervous shiver
                a = 0.012 * math.sin(44 * t) * (t - 7.9) / 0.85
            tilt = 0.05 * math.sin(2 * math.pi * t / T * 5)
            balloon.matrix_world = Matrix.Translation((0, 0, ZN + 0.02)) @ Matrix.Rotation(tilt * (1.1 - r), 4, "Y") @ \
                Matrix.Diagonal((r * (1 + a), r * (1 + a), r * (1 - a), 1))
            knot.matrix_world = Matrix.Translation((0, 0, ZN + 0.05))
        for (o, p0, q, tl, vz, ax, w, dl) in bits:
            if not (POP <= t < SUCK1):
                o.matrix_world = AWAY
                continue
            s = t - POP
            k = min(1.0, s / tl)
            p = Vector((p0.x + (q.x - p0.x) * k, p0.y + (q.y - p0.y) * k, max(q.z, p0.z + vz * s - 0.5 * G * s * s) if s < tl else q.z))
            ang, sz = w * min(s, tl), 1.0
            flat = _smooth((s - tl) / 0.12)
            a0 = SUCK0 + dl * 0.7
            if t > a0 - 0.35:                       # the crumbs start to shiver, then fly to the nozzle
                p = p + Vector((0, 0, 0.012 * (1 + math.sin(41 * t + w))))
            if t > a0:
                f = min(1.0, (t - a0) / 0.45) ** 2
                p = p.lerp(Vector((0, 0, ZN + 0.06)), f) + Vector((0, 0, 0.75 * math.sin(math.pi * f)))
                sz, flat = 1 - 0.9 * f, 0
                ang += 8 * f
            R = Matrix.Rotation(ang * (1 - flat), 4, ax) if flat < 1 else Matrix.Rotation(w, 4, "Z")
            o.matrix_world = Matrix.Translation(p) @ R @ Matrix.Diagonal((sz, sz, sz, 1))
            if t > a0 + 0.45:
                o.matrix_world = AWAY
        # handle: up before a stroke, down on it
        strokes = sorted([s for s, _r in allp] + [LAST, T + PUMP[0][0], T - 0.95 - 0.45])
        z = 0.42
        for s in strokes:
            z = min(z, 0.42 - 0.38 * _keys(t, [(s - 0.02, 0), (s + 0.18, 1), (s + 0.24, 1), (s + 0.42, 0)]))
        if t < 0.3:
            z = min(z, 0.42 - 0.38 * _keys(t - PUMP[0][0], [(-0.02, 0), (0.18, 1), (0.24, 1), (0.42, 0)]))
        handle.matrix_world = Matrix.Translation((PX, PY, 0.28 + z)) @ Matrix.Rotation(0.5, 4, "Z")
        near = _keys(t, [(0, 0.5), (3.8, 0.4), (5.3, 0.2), (LAST, 1), (POP + 0.2, 0.0), (T, 0.5)])
        sh = 0.06 * math.exp(-6 * (t - POP)) * math.sin(70 * t) if t > POP else 0.0
        _drift(place, t, T, (0.05, 0, 1.12 + 0.25 * near + sh), 13.8 - 1.4 * near, 15)
    _apply(handler)
    ev = []
    for i, (s, r) in enumerate(allp):
        s = s % T
        ev += [_ev(s, "slide", 0.6, dur=0.3), _ev(s + 0.17, "wood", 0.5, f=170 + 14 * i), _ev(s + 0.05, "rise", 0.32, dur=0.3, f=200 + 34 * i)]
    ev += [_ev(T - 1.4, "slide", 0.5, dur=0.3)]
    ev += [_ev(LEAK[0], "slide", 1.0, dur=LEAK[1] - LEAK[0])]
    ev += [_ev(7.85 + 0.13 * i, "tick", 0.25 + 0.07 * i) for i in range(7)]
    ev += [_ev(LAST, "slide", 0.8, dur=0.2), _ev(POP, "pop", 1.5, f=300), _ev(POP, "impact", 1.2), _ev(POP, "crack", 0.9)]
    ev += [_ev(POP + 0.12 + 0.09 * i, "chime", 0.5, f=f) for i, f in enumerate((1047, 1319, 1568, 2093))]
    ev += [_ev(POP + 0.75 + 0.07 * i, "tick", 0.3) for i in range(7)]
    ev += [_ev(SUCK0, "rise", 0.8, dur=0.95, f=240), _ev(SUCK1, "pop", 0.7, f=700)]
    return ev + [{"kind": "pad", "gain": 0.45, "f": 164.8}]


# --------------------------------------------------------------------------
# S5. Will the little one stay up? A mallet knocks the discs out from under a round
#     figure one by one; the stack leans further every time; then every disc slides back
#     under it. 16 s.
# --------------------------------------------------------------------------
def build_tower_knock(scene, params, N):
    T = N / sc.FPS
    scene.cycles.denoising_prefilter = "FAST"
    _bright_world(scene, sun_rot=(math.radians(42), 0, math.radians(-34)), sun=3.2)
    _backdrop(scene, (0.02, 0.38, 0.26), (0.30, 0.85, 0.55))
    tab = _rod((0, 0, -0.3), (0, 0, 0), 2.75, 128)
    _bevel_apply(tab, 0.08, 4)
    _put(tab, _plastic("KTable", (0.96, 0.93, 0.86), 0.35), 30)
    _put(_rod((0, 0, -0.55), (0, 0, -0.3), 2.35, 96), _plastic("KFoot", PRIMARY["blue"], 0.3), 30)
    n, HD, RD = 5, 0.36, 0.48
    cols = ["red", "orange", "lime", "blue", "magenta"]           # bottom to top
    discs = []
    for i in range(n):
        o = _rod((0, 0, 0), (0, 0, HD - 0.004), RD, 96)
        _bevel_apply(o, 0.045, 4)
        discs.append(_put(o, _plastic(f"Disc{i}", PRIMARY[cols[i]], 0.18), 35))
    # the figure: a round body with a face, origin at its base
    RB = 0.50
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=40, radius=RB)
    b = bpy.context.object
    for v in b.data.vertices:
        v.co.z = max(v.co.z * 0.94, -0.36) + 0.36
    fig = [_put(b, _plastic("Fig", (0.86, 0.04, 0.05), 0.14), 60)]

    def on_face(az, z, out=0.0):
        zz = (z - 0.36) / 0.94
        r = math.sqrt(max(0.0, RB * RB - zz * zz)) + out
        return Vector((r * math.sin(az), -r * math.cos(az), z))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=0.31)
    fo = bpy.context.object
    fo.matrix_world = Matrix.Translation((0, -0.245, 0.45)) @ Matrix.Diagonal((1.12, 0.88, 0.80, 1))
    fig.append(_put(fo, _plastic("Face", (0.98, 0.90, 0.78), 0.3), 180))
    eyes = []
    for s in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.055, location=(s * 0.125, -0.485, 0.50))
        eyes.append(bpy.context.object)
    fig.append(_put(_join(eyes), _plastic("Eye", (0.02, 0.02, 0.03), 0.08), 180))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.035, location=(0, -0.51, 0.385))
    fig.append(_put(bpy.context.object, _plastic("Mouth", PRIMARY["red"], 0.2), 180))
    # mallet: origin at the pivot, head at -L
    L = 1.75
    head = _rod((-0.26, 0, -L), (0.26, 0, -L), 0.165, 64)
    _bevel_apply(head, 0.03, 3)
    mal = [_put(head, _plastic("Mallet", (0.70, 0.36, 0.12), 0.35), 35),
           _put(_rod((0, 0, -L), (0, 0, 0.05), 0.05, 24), _plastic("MHandle", (0.92, 0.74, 0.42), 0.4), 40)]
    HIT = [0.10, 1.75, 3.35, 4.95, 8.35]            # the last one comes after two feints
    ANG = [math.radians(a) for a in (188, 153, 223, 118, 258)]    # where each disc ends up
    REST = 1.78
    FT = math.sqrt(2 * HD / G)
    DEL = 0.07
    BACK = [10.75 + 0.80 * k for k in range(n)]     # disc n-1 first (it was on top)
    HOP = 0.62
    LEAN = [0.030, 0.055, 0.085, 0.135, 0.0]

    def base_z(t):
        """Height of the underside of everything that is still stacked, per event."""
        z = 0.0
        for h in HIT:
            u = t - h - DEL
            if u > 0:
                z -= min(HD, 0.5 * G * u * u)
        return z

    def lean(t):
        """Side lean (per level squared) and its direction."""
        for i in range(n - 1, -1, -1):
            u = t - HIT[i]
            if u > 0:
                f = 2.1 if i == 3 else 3.2
                return LEAN[i] * min(1, u / 0.15) * math.exp(-(1.0 if i == 3 else 1.5) * u) * math.cos(f * 2 * math.pi * u / 2.2), ANG[i]
        return 0.0, 0.0
    place = _cam(scene, 50, 2.0)

    def swing(t, h, wind=1.15):
        """Mallet angle around a hit at time h: wound up, strike, rebound."""
        return _keys(t, [(h - 0.85, 0.45), (h - 0.28, wind), (h - 0.24, wind)]) if t < h - 0.24 else \
            wind * (1 - ((t - h + 0.24) / 0.24) ** 2) if t < h else _keys(t, [(h, 0), (h + 0.35, 0.62), (h + 0.8, 0.45)])

    def handler(scn, *_):
        t = (scn.frame_current % N) / sc.FPS
        z0 = base_z(t)
        lk, la = lean(t)
        d = Vector((math.cos(la), math.sin(la), 0))
        # rebuild: the figure hops and a disc slides under it
        rebuilt, lift, sq = 0, 0.0, 0.0
        for k, s in enumerate(BACK):
            u = (t - s) / HOP
            if u >= 1:
                rebuilt += 1
                sq = 0.07 * math.exp(-9 * (t - s - HOP)) * math.cos(26 * (t - s - HOP))
            elif u > 0:
                lift = HD * _smooth(u * 1.6) + 0.30 * math.sin(math.pi * u)
        for i in range(n):
            if t < HIT[i]:
                lev = i - sum(1 for h in HIT if t >= h)
                zz = i * HD + z0
                off = d * (lk * max(0, zz / HD) ** 1.6 * 0.55)
                M = Matrix.Translation(off + Vector((0, 0, zz))) @ Matrix.Rotation(lk * max(0, zz / HD) * 0.5, 4, Vector((-d.y, d.x, 0)))
            else:
                s = BACK[n - 1 - i]
                D = Vector((math.cos(ANG[i]), math.sin(ANG[i]), 0))
                dist = REST * (1 - math.exp(-4.6 * (t - HIT[i])))
                zz, spin = 0.0, 2.2 * dist
                if t > s - 0.30:
                    dist += 0.10 * _smooth((t - s + 0.30) / 0.25) * (1 if t < s else 1 - _smooth((t - s) / 0.1))
                if t > s:
                    dist *= 1 - _smooth((t - s) / (0.52 * HOP + 0.06))
                for s2 in BACK[n - i:]:             # later discs come in below and lift this one
                    u = (t - s2) / HOP
                    zz += HD if u >= 1 else HD * _smooth(u * 1.6) + 0.30 * math.sin(math.pi * u) if u > 0 else 0
                M = Matrix.Translation(D * dist + Vector((0, 0, zz))) @ Matrix.Rotation(spin, 4, "Z")
            discs[i].matrix_world = M
        zf = n * HD + z0
        if t > HIT[-1]:
            zf = rebuilt * HD + lift
            u = t - HIT[-1] - DEL - FT
            if 0 < u < 0.42:                        # one little bounce on the table
                zf = max(zf, math.sqrt(2 * G * 0.2) * u - 0.5 * G * u * u)
            v = max(0.0, u)
            roll = 0.42 * min(1, v / 0.12) * math.exp(-1.25 * v) * math.sin(8.2 * v) if t < BACK[0] else 0.0
            M = Matrix.Translation((0.2 * roll, 0, max(0.0, zf) + 0.06 * abs(roll))) @ Matrix.Rotation(roll, 4, "Y") @ \
                Matrix.Diagonal((1 + sq, 1 + sq, 1 - sq, 1))
        else:
            q = max(0.0, zf / HD)
            M = Matrix.Translation(d * (lk * q ** 1.6 * 0.55) + Vector((0, 0, zf))) @ \
                Matrix.Rotation(lk * q * 0.62, 4, Vector((-d.y, d.x, 0)))
        for o in fig:
            o.matrix_world = M
        # mallet: travels round to face the next disc, always opposite to where it will fly
        hs = [HIT[-1] - T] + HIT + [HIT[0] + T]
        an = [ANG[-1]] + ANG + [ANG[0]]
        j = max(q for q in range(len(hs)) if q == 0 or t >= hs[q] + 0.0)
        go = _smooth((t - hs[j] - 0.4) / min(1.0, hs[min(j + 1, 6)] - hs[j] - 1.0)) if j < 6 else 0
        if j == 5:                                  # waits out of the way while the stack is rebuilt
            go = _smooth((t - 12.6) / 2.2)
        aa = an[j] + (an[min(j + 1, 6)] - an[j]) * go
        nxt = hs[min(j + 1, 6)]
        th = swing(t, nxt) if t > nxt - 0.85 else swing(t, hs[j]) if j else 0.45
        if 6.5 < t < HIT[-1] - 0.85:                # feints before the last disc
            th = _keys(t, [(6.5, 0.45), (6.75, 1.0), (6.95, 0.22), (7.15, 0.95), (7.32, 0.16), (7.5, 0.45)])
        far = 0.55 * _keys(t, [(HIT[-1] + 0.1, 0), (HIT[-1] + 0.9, 1), (T - 1.0, 1), (T + HIT[0] - 0.75, 0.0)])
        for h in HIT[:-1]:
            far = max(far, 0.35 * _keys(t, [(h + 0.05, 0), (h + 0.4, 1), (h + 1.0, 1), (h + 1.35, 0)]))
        D = Vector((-math.cos(aa), -math.sin(aa), 0))
        P = D * (RD + 0.26 + far) + Vector((0, 0, L + HD / 2 + 0.25 * far))
        X = Matrix.Rotation(math.atan2(D.y, D.x), 4, "Z")
        for o in mal:
            o.matrix_world = Matrix.Translation(P) @ X @ Matrix.Rotation(-th, 4, "Y")
        near = _keys(t, [(0, 1.3), (1.6, 0.4), (4.0, 0.3), (HIT[-1] + 0.2, 1), (10.4, 0.8), (14.2, 0.3), (T, 1.3)])
        zc = _keys(t, [(0, 1.05), (HIT[-1], 0.75), (10.5, 0.6), (15, 1.05), (T, 1.05)])
        sh = 0.0
        for h in HIT:
            if t > h:
                sh += 0.035 * math.exp(-9 * (t - h)) * math.sin(75 * t)
        _drift(place, t, T, (-0.48, 0, zc + sh), 14.8 - 1.5 * near, 30)
    _apply(handler)
    note = [523, 659, 784, 988, 1175]
    ev = []
    for i, h in enumerate(HIT):
        ev += [_ev(h - 0.24, "slide", 0.5, dur=0.22), _ev(h, "wood", 1.2, f=300 + 40 * i), _ev(h, "impact", 0.5),
               _ev(h + DEL + FT, "wood", 0.8, f=210), _ev(h + 0.02, "slide", 0.6, dur=0.5)]
    ev += [_ev(5.25 + 0.2 * i, "tick", 0.5 * 0.85 ** i) for i in range(6)]
    ev += [_ev(6.85, "slide", 0.6, dur=0.18), _ev(7.25, "slide", 0.6, dur=0.18), _ev(7.45, "rise", 0.55, dur=0.85, f=180)]
    ev += [_ev(HIT[-1] + 0.80 + 0.1 * i, "chime", 0.6, f=f) for i, f in enumerate((784, 988, 1175, 1568))]
    for k, s in enumerate(BACK):
        ev += [_ev(s, "slide", 0.5, dur=0.35), _ev(s + HOP, "wood", 0.8, f=note[k] / 2), _ev(s + HOP, "chime", 0.45, f=note[k])]
    return ev + [{"kind": "pad", "gain": 0.45, "f": 196}]


# --------------------------------------------------------------------------
# S6. Which colour wins? Four marbles race down four lanes; ribs slow them and arrow pads
#     speed them up, so the lead keeps changing and the last one wins by a nose. The board
#     then tips the other way and rolls them all back to the start. 16 s.
# --------------------------------------------------------------------------
def build_marble_race(scene, params, N):
    T = N / sc.FPS
    scene.cycles.denoising_prefilter = "FAST"
    _bright_world(scene, sun_rot=(math.radians(40), 0, math.radians(36)), sun=3.2)
    _backdrop(scene, (0.02, 0.30, 0.60), (0.30, 0.80, 0.95))
    LW, NL, R = 0.62, 4, 0.20
    LEN = 7.6                                       # board, start at +y (far), finish at -y (near)
    Y0, Y1 = 3.35, -3.35
    S = Y0 - Y1
    wd = NL * LW
    FIN = S - 0.75                                  # race distance at the finish line
    lx = [(i - (NL - 1) / 2) * LW for i in range(NL)]
    board = []
    b = _box((0, 0, -0.12), (wd + 0.24, LEN, 0.24), 0.05)
    board.append(_put(b, _plastic("RBoard", (0.96, 0.92, 0.82), 0.35), 30))
    walls = [_box((-wd / 2 + LW * i, 0, 0.07), (0.07, LEN - 0.1, 0.16), 0.02) for i in range(NL + 1)]
    walls += [_box((0, s * (LEN / 2 - 0.05), 0.11), (wd + 0.24, 0.14, 0.26), 0.03) for s in (-1, 1)]
    board.append(_put(_join(walls), _plastic("RWall", PRIMARY["blue"], 0.25), 30))
    chk = [[], []]
    for i in range(16):
        for j in range(2):
            x = -wd / 2 + (i + 0.5) * wd / 16
            chk[(i + j) % 2].append(_box((x, Y0 - FIN + (j - 0.5) * 0.155, 0.004), (wd / 16, 0.155, 0.012), 0))
    board.append(_put(_join(chk[0]), _plastic("Chk0", (0.02, 0.02, 0.02), 0.3), 30))
    board.append(_put(_join(chk[1]), _plastic("Chk1", (0.95, 0.95, 0.95), 0.3), 30))
    # (from, to) in race distance
    SLOW = [[(2.7, 3.3), (4.6, 5.4)], [(1.0, 1.6), (4.5, 5.3)], [(1.9, 2.5), (4.95, 5.65)], [(0.6, 1.3), (2.4, 3.1)]]
    FAST = [[(0.7, 1.4)], [(2.3, 3.0)], [(3.3, 4.0)], [(3.95, 5.5)]]
    ribs, arrows = [], []
    for i in range(NL):
        for (a, c) in SLOW[i]:
            m = 5
            for q in range(m):
                y = Y0 - a - (c - a) * (q + 0.5) / m
                ribs.append(_rod((lx[i] - LW / 2 + 0.05, y, 0.0), (lx[i] + LW / 2 - 0.05, y, 0.0), 0.035, 16))
        for (a, c) in FAST[i]:
            m = 3 if c - a < 1 else 6
            for q in range(m):
                y = Y0 - a - (c - a) * (q + 0.5) / m
                for s in (-1, 1):
                    o = _box((0, 0, 0), (0.24, 0.075, 0.014), 0)
                    o.matrix_world = Matrix.Translation((lx[i] + s * 0.085, y + 0.0, 0.006)) @ Matrix.Rotation(s * 0.75, 4, "Z")
                    arrows.append(o)
    board.append(_put(_join(ribs), _plastic("Ribs", PRIMARY["magenta"], 0.3), 40))
    board.append(_put(_join(arrows), _plastic("Arrows", (0.10, 0.62, 0.12), 0.3), 30))
    gate = _put(_box((0, 0, 0), (wd, 0.06, 0.24), 0.02), _plastic("Gate", PRIMARY["orange"], 0.25), 30)
    pole = _put(_rod((0, 0, 0), (0, 0, 0.95), 0.028, 16), _plastic("Pole", (0.95, 0.95, 0.95), 0.2), 40)
    fv = [(0, 0, 0.55), (-0.62, 0, 0.74), (0, 0, 0.93), (0, 0.02, 0.55), (-0.62, 0.02, 0.74), (0, 0.02, 0.93)]
    flag = _put(_mesh_obj("Flag", fv, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]),
                _plastic("FlagM", PRIMARY["yellow"], 0.25), 30)
    base = _rod((0, 0, -1.55), (0, 0, -0.75), 0.75, 96)
    _bevel_apply(base, 0.05, 3)
    _put(base, _plastic("RBase", PRIMARY["red"], 0.25), 30)
    _put(_rod((-wd / 2 - 0.2, 0, -0.62), (wd / 2 + 0.2, 0, -0.62), 0.26, 64), _plastic("RAxle", PRIMARY["yellow"], 0.25), 30)
    mc = [(0.86, 0.05, 0.05), (0.98, 0.70, 0.02), (0.04, 0.22, 0.92), (0.08, 0.66, 0.14)]
    marbles = []
    for i in range(NL):
        o = _ball(f"Mar{i}", R, mc[i], 0.08, 64)
        rings = []
        for ax in ("X", "Y"):
            bpy.ops.mesh.primitive_torus_add(major_radius=R * 0.985, minor_radius=0.018, major_segments=64, minor_segments=8)
            k = bpy.context.object
            k.matrix_world = Matrix.Rotation(math.pi / 2, 4, ax)
            rings.append(k)
        marbles.append((o, _put(_join(rings), _plastic(f"MarW{i}", (0.95, 0.95, 0.95), 0.15), 60)))
    # integrate each marble once; the pads and ribs set its target speed
    DT, V = 1 / 240, 0.80
    GO = 0.12
    tracks, win = [], []
    for i in range(NL):
        s, v, tr, hit = 0.0, 0.0, [0.0], None
        for k in range(int(12 / DT)):
            tt = k * DT
            tgt = V if tt > GO else 0.0
            if any(a <= s <= c for (a, c) in SLOW[i]):
                tgt = 0.42 * V
            if any(a <= s <= c + 0.15 for (a, c) in FAST[i]):
                tgt = 2.5 * V
            v += (tgt - v) * DT * (7.0 if tgt != V else 2.6)
            if s >= S:                              # end wall: a small bounce, then rest
                s, v = S, -0.35 * v if v > 0.25 else 0.0
            s = max(0.0, s + v * DT)
            tr.append(s)
            if hit is None and s >= FIN:
                hit = tt
        tracks.append(tr)
        win.append(hit)
    W = min(range(NL), key=lambda i: win[i])
    TW = win[W]
    print("race: finish", [round(x, 2) for x in win], "winner", W, flush=True)
    lead = [max(range(NL), key=lambda i: tracks[i][int(q / DT)]) for q in [0.5 * z for z in range(1, int(TW / 0.5) + 1)]]
    print("race: leader each 0.5 s", lead, flush=True)
    TIP = 11.9                                      # the board starts to tip back
    BACKT = 2.55
    TILT = math.radians(9)

    def tilt(t):
        if t > T - 0.75:                            # tips forward again, across the loop point
            return TILT * (-1 + 2 * _smooth((t - T + 0.75) / 0.75))
        return TILT * (1 - 2 * _smooth((t - TIP) / 0.7))

    def dist(i, t):
        s = tracks[i][min(len(tracks[i]) - 1, int(round(t / DT)))]
        a = TIP + 0.35 + 0.10 * ((i * 2 + 1) % NL)
        if t > a:
            f = min(1.0, (t - a) / BACKT)
            s *= 1 - (f * f * (1.6 - 0.6 * f))
        return s
    place = _cam(scene, 50, 3.2)
    HIDE = Matrix.Translation((0, 0, -200))

    def handler(scn, *_):
        t = (scn.frame_current % N) / sc.FPS
        B = Matrix.Translation((0, 0, -0.35)) @ Matrix.Rotation(tilt(t), 4, "X") @ Matrix.Translation((0, 0, 0.35))
        for o in board:
            o.matrix_world = B
        up = _keys(t, [(0, 0.0), (0.16, 1), (T - 1.0, 1), (T - 0.6, 0)])
        gate.matrix_world = B @ Matrix.Translation((0, Y0 - R - 0.05, 0.14 + 0.42 * up)) if up < 0.999 else HIDE
        for i, (o, w) in enumerate(marbles):
            s = dist(i, t)
            z = R
            for (a, c) in SLOW[i]:
                if a - 0.05 < s < c + 0.05:
                    z += 0.030 * abs(math.sin(math.pi * 5 * (s - a) / (c - a)))
            jig = 0.0
            if i == W and TW + 0.9 < t < TIP - 0.1:    # the winner hops
                z += 0.30 * abs(math.sin(math.pi * (t - TW - 0.9) / 0.42)) * _smooth((TIP - 0.1 - t) / 0.5)
            M = B @ Matrix.Translation((lx[i], Y0 - s, z)) @ Matrix.Rotation(s / R + 0.4 * i, 4, "X")
            o.matrix_world = M
            w.matrix_world = M @ Matrix.Rotation(0.5 + i, 4, "Z")
        fz = _keys(t, [(TW + 0.35, 0), (TW + 0.7, 1.12), (TW + 0.85, 1), (TIP - 0.35, 1), (TIP, 0)])
        FM = B @ Matrix.Translation((lx[W] + LW / 2 - 0.03, Y0 - FIN, -1.0 + 1.13 * fz)) @ Matrix.Rotation(0.22 * math.sin(9 * t), 4, "Z")
        FM = FM if fz > 0.02 else HIDE
        FM = FM @ Matrix.Diagonal((1.15, 1.15, 1.15, 1))
        pole.matrix_world = flag.matrix_world = FM
        # the camera follows the pack, then the finish
        fy = _keys(t, [(0, 0.9), (TW * 0.55, 0.0), (TW, -1.5), (TIP, -1.5), (TIP + 2.4, 0.6), (T, 0.9)])
        near = _keys(t, [(0, 0), (TW * 0.6, 0.35), (TW, 1), (TIP - 0.4, 1), (TIP + 1.6, 0), (T, 0)])
        _drift(place, t, T, (0, fy, 0), 14.4 - 2.9 * near, 50 - 4 * near, sway=0.10)
    _apply(handler)
    ev = [_ev(0.02, "wood", 1.0, f=420), _ev(0.1, "slide", 0.6, dur=0.8)]
    for i in range(NL):
        tr = tracks[i]
        when = lambda s: next(k for k, x in enumerate(tr) if x >= s) * DT
        for (a, c) in SLOW[i]:
            ev += [_ev(when(a + (c - a) * (q + 0.5) / 5), "tick", 0.42) for q in range(5)]
        for (a, c) in FAST[i]:
            ev += [_ev(when(a), "rise", 0.45, dur=0.45, f=330 + 60 * i)]
        ev.append(_ev(when(S - 0.002), "clink", 0.6, f=1500 + 150 * i))
    ev += [_ev(TW - 1.3, "rise", 0.4, dur=1.25, f=180), _ev(TW, "pop", 1.1, f=640)]
    ev += [_ev(TW + 0.35 + 0.11 * i, "chime", 0.75, f=f) for i, f in enumerate((784, 988, 1175, 1568))]
    k = 0
    while TW + 0.9 + 0.42 * (k + 1) < TIP - 0.2:
        k += 1
        ev.append(_ev(TW + 0.9 + 0.42 * k, "wood", 0.5, f=360))
    ev += [_ev(TIP, "slide", 0.7, dur=0.7), _ev(TIP + 0.5, "slide", 0.8, dur=2.2)]
    ev += [_ev(TIP + 0.35 + 0.10 * ((i * 2 + 1) % NL) + BACKT, "clink", 0.6, f=1300 + 160 * i) for i in range(NL)]
    ev += [_ev(T - 0.62, "wood", 0.8, f=300)]
    return ev + [{"kind": "pad", "gain": 0.45, "f": 220}]


BUILDERS = {"balloon_pop": build_balloon_pop, "tower_knock": build_tower_knock, "marble_race": build_marble_race}
