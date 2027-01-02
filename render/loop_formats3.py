"""Non-zoom loop formats, set 4: motion periodic in the loop phase p in [0, 1),
fixed camera with a gentle periodic sway."""
import math
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world
from zoom_loops2 import _finish, _bevel_apply
from zoom_loops3 import _join, _rod, _box
from zoom_loops4 import _smooth
from loop_formats import _cols, _put, _fixed_cam, _apply_f, _floor, _beats, _hide


def _inst(scene, me, name="I"):
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


# --------------------------------------------------------------------------
# H1. Ring Stack: rings drop one by one onto a peg, biggest first; then the peg
#     springs and they fly back up out of view, ready to drop again.
# --------------------------------------------------------------------------
def build_ring_stack(scene, params, N):
    cols = _cols(params, ["red", "yellow", "blue"])
    extra = [PRIMARY[c] for c in ("lime", "magenta", "orange")]
    rc = cols + extra
    _bright_world(scene, sun_rot=(math.radians(46), 0, math.radians(-30)))
    _floor(color=(0.94, 0.92, 0.9))
    NR = int(params.get("rings", 5))
    base = _put(_rod((0, 0, 0), (0, 0, 0.22), 0.8, 64), _plastic("RSBase", PRIMARY["white"], 0.3))
    peg = _put(_join([_rod((0, 0, 0.2), (0, 0, 1.55), 0.08, 24),
                      _uvs(0.13, (0, 0, 1.6))]), _plastic("Peg", rc[NR % len(rc)], 0.25))
    dots = _put(_join([_rod((0.68 * math.cos(2 * math.pi * k / 8), 0.68 * math.sin(2 * math.pi * k / 8), 0.2),
                             (0.68 * math.cos(2 * math.pi * k / 8), 0.68 * math.sin(2 * math.pi * k / 8), 0.235), 0.06, 20)
                        for k in range(8)]), _plastic("RSDots", rc[(NR + 1) % len(rc)], 0.25))
    rings = []
    th = 0.11
    for i in range(NR):
        R = 0.62 - 0.08 * i
        bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=th * (1 - 0.06 * i) / 1.0 * 0.95,
                                         major_segments=64, minor_segments=16)
        o = bpy.context.object
        o.scale = (1, 1, 0.9)
        rings.append(_put(o, _plastic(f"Ring{i}", rc[i % len(rc)], 0.2)))
    rest = []
    z = 0.22
    for i in range(NR):
        h = 2 * th * (1 - 0.06 * i) * 0.95 * 0.9
        rest.append(z + h / 2)
        z += h
    T = N / sc.FPS
    g = 9.8
    ZT = 5.0
    D0, DD = 0.04, 0.095
    t_drop = [D0 + DD * i for i in range(NR)]
    LAUNCH = 0.74

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        spring = 0.0
        if LAUNCH - 0.04 < p < LAUNCH + 0.06:
            spring = math.sin(math.pi * (p - LAUNCH + 0.04) / 0.1)
        peg.matrix_world = Matrix.Translation((0, 0, -0.08 * spring))
        dots.matrix_world = Matrix.Rotation(2 * math.pi * p, 4, "Z")        # turntable: never still
        for i, o in enumerate(rings):
            ts = (p - t_drop[i]) * T
            if ts < 0:
                _hide(o)
                continue
            tf = math.sqrt(2 * (ZT - rest[i]) / g)
            if p < LAUNCH:
                if ts < tf:
                    zz = ZT - 0.5 * g * ts * ts
                    tilt = 0.0
                else:
                    b = ts - tf
                    zz = rest[i] + 0.12 * abs(math.sin(math.pi * b / 0.16)) * math.exp(-b * 9)
                    tilt = math.radians(6) * math.sin(2 * math.pi * b * 3) * math.exp(-b * 5)
                o.matrix_world = Matrix.Translation((0, 0, zz)) @ Matrix.Rotation(tilt, 4, "X")
            else:
                tl = (p - LAUNCH - 0.012 * (NR - 1 - i)) * T
                if tl < 0:
                    o.matrix_world = Matrix.Translation((0, 0, rest[i]))
                    continue
                v = 9.0 + 0.5 * i
                zz = rest[i] + v * tl - 0.5 * g * tl * tl
                if zz > ZT + 0.5 or tl > v / g:
                    _hide(o)
                    continue
                o.matrix_world = Matrix.Translation((0, 0, zz)) @ Matrix.Rotation(3 * tl * (1 + i), 4, "X")
    _apply_f(handler, N)
    _fixed_cam(scene, (1.1, -5.0, 2.0), (0, 0, 1.2), lens=32, fstop=0.35, sway_deg=10, bob=0.18)
    beats = [(t_drop[i] + math.sqrt(2 * (ZT - rest[i]) / g) / T, "impact", 0.6) for i in range(NR)]
    beats += [(LAUNCH, "click", 0.8)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.07}]


def _uvs(r, loc):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r, location=loc)
    return bpy.context.object


# --------------------------------------------------------------------------
# H2. Orrery: brass planets circle a glowing sun on arms, each a whole number of
#     orbits per loop; a moon circles the third planet.
# --------------------------------------------------------------------------
def build_orrery(scene, params, N):
    cols = _cols(params, ["blue", "orange", "lime"])
    _bright_world(scene, sun_rot=(math.radians(50), 0, math.radians(28)), sun=3.0)
    _floor(color=(0.2, 0.2, 0.26))
    brass = sc.mat_principled("OBrass", (0.95, 0.72, 0.3), rough=0.22, metal=1.0)
    _put(_join([_rod((0, 0, 0), (0, 0, 0.12), 0.9, 64), _rod((0, 0, 0.12), (0, 0, 1.3), 0.05, 16)]), brass)
    sunm = sc.mat_principled("OSun", (1.0, 0.7, 0.2), rough=0.4, emission=(1.0, 0.6, 0.15), emission_strength=5)
    _put(_uvs(0.28, (0, 0, 1.5)), sunm)
    orbits = [int(x) for x in params.get("orbits", [4, 3, 2, 1])]
    radii = [0.42, 0.66, 0.9, 1.15]
    sizes = [0.06, 0.09, 0.11, 0.13]
    pcol = [cols[0], cols[1], cols[2], PRIMARY["magenta"]]
    planets = []
    for i, (R, r) in enumerate(zip(radii, sizes)):
        zh = 1.32 - 0.05 * i
        arm = _join([_rod((0, 0, zh), (R, 0, zh), 0.012, 8), _rod((R, 0, zh), (R, 0, 1.5), 0.01, 8)])
        a = _put(arm, brass)
        pl = _put(_uvs(r, (R, 0, 1.5)), _plastic(f"Planet{i}", pcol[i], 0.2))
        band = None
        if i == 3:
            bpy.ops.mesh.primitive_torus_add(major_radius=r * 1.7, minor_radius=0.012, location=(R, 0, 1.5),
                                             rotation=(math.radians(20), 0, 0))
            band = _put(bpy.context.object, brass)
        planets.append((a, pl, band, R, orbits[i % len(orbits)]))
    moon = _put(_uvs(0.045, (0, 0, 0)), _plastic("Moon", (0.9, 0.9, 0.9), 0.4))
    MO = int(params.get("moon_orbits", 8))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        for i, (a, pl, band, R, n) in enumerate(planets):
            ang = 2 * math.pi * n * p + i * 1.3
            M = Matrix.Rotation(ang, 4, "Z")
            a.matrix_world = M
            pl.matrix_world = M
            if band:
                band.matrix_world = M
            if i == 2:
                c = M @ Vector((R, 0, 1.5))
                ma = 2 * math.pi * MO * p
                moon.matrix_world = Matrix.Translation(c + Vector((0.26 * math.cos(ma), 0.26 * math.sin(ma), 0.04)))
    _apply_f(handler, N)
    _fixed_cam(scene, (1.0, -4.9, 3.1), (0, 0, 1.15), lens=30, fstop=0.35, sway_deg=5)
    T = N / sc.FPS
    return _beats(T, [(q / 8, "tick", 0.3) for q in range(8)]) + [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# H3. Jelly Hop: a row of jelly cubes hop in a wave, squashing as they land.
# --------------------------------------------------------------------------
def build_jelly_hop(scene, params, N):
    cols = _cols(params, ["magenta", "lime", "orange"])
    rc = cols + [PRIMARY["blue"], PRIMARY["yellow"]]
    _bright_world(scene, sun_rot=(math.radians(48), 0, math.radians(-28)))
    _floor(color=(0.95, 0.93, 0.9))
    NC = int(params.get("cubes", 5))
    HOPS = int(params.get("hops", 3))
    S = 0.34
    _put(_box((0, 0, 0.04), (NC * 0.48 + 0.4, 0.9, 0.08), 0.03), _plastic("JHPad", PRIMARY["white"], 0.3))
    cubes = []
    for i in range(NC):
        m = sc.mat_principled(f"Jelly{i}", rc[i % len(rc)], rough=0.12, coat=1.0)
        o = _box((0, 0, S / 2), (S, S, S), 0.09)
        cubes.append((_put(o, m), (i - (NC - 1) / 2) * 0.48))

    def shape(f):
        # returns height, squash (z scale) for hop phase f in [0, 1)
        if f < 0.18:                      # crouch
            w = f / 0.18
            return 0.0, 1 - 0.28 * math.sin(math.pi * w * 0.5)
        if f < 0.78:                      # flight
            w = (f - 0.18) / 0.6
            sq = 0.72 + 0.28 * min(1.0, w * 4) + 0.12 * math.sin(math.pi * w)
            return 1.05 * 4 * w * (1 - w), sq
        w = (f - 0.78) / 0.22             # land and wobble back
        return 0.0, 1 - 0.3 * math.sin(math.pi * w) * (1 - w) - 0.0 + 0.0

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        for i, (o, x) in enumerate(cubes):
            f = (HOPS * p - i * 0.12) % 1.0
            h, sq = shape(f)
            sx = 1 / math.sqrt(max(0.3, sq))
            spin = 0.0
            if 0.18 <= f < 0.78 and i % 2 == 1:
                spin = math.pi / 2 * _smooth((f - 0.18) / 0.6)
            o.matrix_world = Matrix.Translation((x, 0, 0.08 + h)) @ Matrix.Rotation(spin, 4, "Z") @ \
                Matrix.Diagonal((sx, sx, sq, 1))
    _apply_f(handler, N)
    _fixed_cam(scene, (1.0, -5.4, 2.2), (0, 0, 0.85), lens=27, fstop=0.35, sway_deg=4)
    T = N / sc.FPS
    beats = [(((k + 0.78) / HOPS + i * 0.12 / HOPS) % 1.0, "tick", 0.4) for k in range(HOPS) for i in range(NC)]
    return _beats(T, beats) + [{"kind": "roll", "gain": 0.06}]


# --------------------------------------------------------------------------
# H4. Cube Twist: a 3x3 puzzle cube does six face turns, then undoes them, while
#     it turns slowly on a stand.
# --------------------------------------------------------------------------
def build_cube_twist(scene, params, N):
    _bright_world(scene, sun_rot=(math.radians(46), 0, math.radians(30)))
    _floor(color=(0.93, 0.92, 0.9))
    cols = _cols(params, ["magenta", "lime", "blue"])
    pale = [tuple(0.45 * v + 0.5 for v in c) for c in cols]
    face_cols = {"+x": cols[0], "-x": pale[0], "+y": cols[1], "-y": pale[1], "+z": cols[2], "-z": pale[2]}
    sticker_mats = {k: _plastic(f"St{k}", c, 0.25) for k, c in face_cols.items()}
    core_m = _plastic("Core", (0.05, 0.05, 0.06), 0.4)
    _put(_rod((0, 0, 0), (0, 0, 0.5), 0.35, 48), _plastic("CTStand", PRIMARY["white"], 0.3))
    C = 0.32
    cubies = []
    for ix in (-1, 0, 1):
        for iy in (-1, 0, 1):
            for iz in (-1, 0, 1):
                if ix == iy == iz == 0:
                    continue
                parts = [_put(_box((ix * C, iy * C, iz * C), (C - 0.01, C - 0.01, C - 0.01), 0.03), core_m)]
                for ax, v in (("x", ix), ("y", iy), ("z", iz)):
                    if v == 0:
                        continue
                    key = ("+" if v > 0 else "-") + ax
                    off = Vector((ix * C, iy * C, iz * C))
                    n = Vector((1 if ax == "x" else 0, 1 if ax == "y" else 0, 1 if ax == "z" else 0)) * v
                    size = [C - 0.06] * 3
                    size["xyz".index(ax)] = 0.012
                    parts.append(_put(_box(off + n * (C / 2 - 0.0), tuple(size), 0.02), sticker_mats[key]))
                cubies.append((parts, Vector((ix, iy, iz))))
    seq = params.get("moves", ["x+", "z+", "y-", "x-", "z-", "y+"])
    moves = []
    for mv in seq:
        moves.append((mv[0], 1, 1 if mv[1] == "+" else -1))
    moves = moves + [(a, l, -d) for (a, l, d) in reversed(moves)]
    NM = len(moves)
    axis_v = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}
    # precompute each cubie's matrix at the start of every move
    mats = [[Matrix.Identity(4)] for _ in cubies]
    for (a, layer, d) in moves:
        R = Matrix.Rotation(d * math.pi / 2, 4, axis_v[a])
        for ci, (parts, pos) in enumerate(cubies):
            M = mats[ci][-1]
            cur = M @ pos
            on = round(cur["xyz".index(a)]) == layer
            mats[ci].append(R @ M if on else M.copy())
    HZ = 0.5 + 1.5 * C + 0.02

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        x = NM * p
        k = int(x) % NM
        u = x - math.floor(x)
        f = 0.0 if u < 0.25 else sc.ease_back((u - 0.25) / 0.75, 1.2)
        a, layer, d = moves[k]
        R = Matrix.Rotation(d * math.pi / 2 * f, 4, axis_v[a])
        W = Matrix.Translation((0, 0, HZ + 0.03 * math.sin(2 * math.pi * 2 * p))) @ \
            Matrix.Rotation(2 * math.pi * p, 4, "Z") @ Matrix.Rotation(math.radians(8), 4, "X")
        Ms = Matrix.Scale(C, 4)
        for ci, (parts, pos) in enumerate(cubies):
            M = mats[ci][k]
            on = round((M @ pos)["xyz".index(a)]) == layer
            Mc = (R @ M) if on else M
            # meshes are built in place (scaled positions), so conjugate by the scale
            Mw = W @ Ms @ Mc @ Ms.inverted()
            for o in parts:
                o.matrix_world = Mw
    _apply_f(handler, N)
    _fixed_cam(scene, (1.6, -3.9, 2.6), (0, 0, 0.95), lens=34, fstop=0.35, sway_deg=3)
    T = N / sc.FPS
    return _beats(T, [((q + 0.9) / NM, "click", 0.6) for q in range(NM)]) + [{"kind": "roll", "gain": 0.06}]


# --------------------------------------------------------------------------
# H5. Scissor Lift: a scissor lift raises a stack of parcels, a beacon spins on
#     top, then it folds back down.
# --------------------------------------------------------------------------
def build_scissor_lift(scene, params, N):
    cols = _cols(params, ["yellow", "blue", "red"])
    _bright_world(scene, sun_rot=(math.radians(44), 0, math.radians(-30)))
    _floor(color=(0.92, 0.91, 0.9))
    NS = int(params.get("stages", 4))
    L = 1.5
    Wd = 0.34
    _put(_box((0, 0, 0.1), (1.9, 1.0, 0.2), 0.04), _plastic("SLBase", (0.25, 0.27, 0.32), 0.35))
    bar_me = [_finish(_box((0, 0, 0), (L, 0.05, 0.07), 0.015), _plastic(f"Bar{j}", cols[j % 2], 0.3)) for j in range(2)]
    bars = []
    for k in range(NS):
        for side in (-1, 1):
            for j in range(2):
                bars.append((_inst(scene, bar_me[j]), k, side, j))
    plat = _put(_box((0, 0, 0.05), (1.8, 0.95, 0.1), 0.03), _plastic("Plat", (0.25, 0.27, 0.32), 0.35))
    parcels = _put(_join([_box((-0.35, 0, 0.3), (0.5, 0.5, 0.4), 0.03), _box((0.3, 0.05, 0.25), (0.4, 0.42, 0.3), 0.03),
                          _box((-0.05, -0.02, 0.66), (0.36, 0.36, 0.3), 0.03)]), _plastic("Parcel", (0.78, 0.58, 0.38), 0.5))
    beacon = _put(_join([_rod((0.6, 0.3, 0.1), (0.6, 0.3, 0.3), 0.06, 16), _box((0.6, 0.3, 0.32), (0.16, 0.04, 0.06), 0.01)]),
                  sc.mat_principled("Beacon", (1.0, 0.5, 0.1), rough=0.3, emission=(1.0, 0.45, 0.05), emission_strength=4))
    Z0 = 0.2

    def height(p):
        u = p % 1.0
        if u < 0.1:
            return 0.0
        if u < 0.45:
            return _smooth((u - 0.1) / 0.35)
        if u < 0.6:
            return 1.0
        if u < 0.92:
            return 1 - _smooth((u - 0.6) / 0.32)
        return 0.0

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        e = height(p)
        hs = 0.1 + (0.62 - 0.1) * e                 # height per stage
        th = math.asin(hs / L)
        for (o, k, side, j) in bars:
            zc = Z0 + hs * (k + 0.5)
            ang = th if j == 0 else -th
            o.matrix_world = Matrix.Translation((0, side * Wd, zc)) @ Matrix.Rotation(-ang, 4, "Y")
        top = Z0 + hs * NS
        M = Matrix.Translation((0, 0, top))
        plat.matrix_world = M
        parcels.matrix_world = M @ Matrix.Translation((0, 0, 0.1))
        beacon.matrix_world = M @ Matrix.Translation((0.6, 0.3, 0)) @ Matrix.Rotation(2 * math.pi * 6 * p, 4, "Z") @ \
            Matrix.Translation((-0.6, -0.3, 0.1))
    _apply_f(handler, N)
    _fixed_cam(scene, (2.2, -5.2, 2.4), (0, 0, 1.45), lens=30, fstop=0.35, sway_deg=4)
    T = N / sc.FPS
    return _beats(T, [(0.1, "click", 0.6), (0.45, "impact", 0.6), (0.6, "click", 0.5), (0.92, "impact", 0.7)]) + \
        [{"kind": "roll", "gain": 0.08}]


# --------------------------------------------------------------------------
# H6. Spinning Plates: striped plates spin and wobble on poles of different
#     heights, never falling.
# --------------------------------------------------------------------------
def build_spinning_plates(scene, params, N):
    cols = _cols(params, ["red", "blue", "yellow"])
    _bright_world(scene, sun_rot=(math.radians(48), 0, math.radians(26)))
    _floor(color=(0.93, 0.92, 0.9))
    NP = int(params.get("plates", 5))
    SPIN = int(params.get("spin", 10))
    pole_m = sc.mat_principled("Pole", (0.85, 0.86, 0.9), rough=0.15, metal=1.0)
    _put(_box((0, 0, 0.06), (NP * 0.46 + 0.4, 0.9, 0.12), 0.04), _plastic("SPBase", (0.25, 0.27, 0.32), 0.35))
    plates = []
    for i in range(NP):
        x = (i - (NP - 1) / 2) * 0.46
        h = 1.2 + 0.45 * math.sin(i * 1.7 + 0.5) + 0.2 * (i % 2)
        _put(_rod((x, 0, 0.12), (x, 0, h), 0.015, 8), pole_m)
        dish = _rod((0, 0, 0), (0, 0, 0.035), 0.2, 48)
        rim = _rod((0, 0, 0.025), (0, 0, 0.055), 0.22, 48)
        base = _put(_join([dish, rim]), _plastic(f"Plate{i}", cols[i % len(cols)], 0.25))
        st = []
        for q in range(4):
            a = math.pi * q / 2
            o = _box((0.11 * math.cos(a), 0.11 * math.sin(a), 0.06), (0.15, 0.05, 0.012), 0.005)
            o.rotation_euler = (0, 0, a)
            st.append(o)
        stripes = _put(_join(st), _plastic(f"Stripe{i}", (0.95, 0.94, 0.9), 0.25))
        plates.append((base, stripes, x, h, i))

    def handler(scn, *_):
        p = (scn.frame_current % N) / N
        for (b, s, x, h, i) in plates:
            spin = 2 * math.pi * (SPIN + i) * p * (1 if i % 2 == 0 else -1)
            prec = 2 * math.pi * (2 + (i % 3)) * p + i
            tilt = math.radians(7 + 4 * math.sin(2 * math.pi * 2 * p + i))
            axis = Vector((math.cos(prec), math.sin(prec), 0))
            M = Matrix.Translation((x, 0, h)) @ Matrix.Rotation(tilt, 4, axis) @ Matrix.Rotation(spin, 4, "Z")
            b.matrix_world = M
            s.matrix_world = M
    _apply_f(handler, N)
    _fixed_cam(scene, (1.0, -4.6, 3.8), (0, 0, 1.2), lens=28, fstop=0.35, sway_deg=4)
    T = N / sc.FPS
    return _beats(T, [(q / 8 + 0.03, "tick", 0.25) for q in range(8)]) + [{"kind": "roll", "gain": 0.09}]
