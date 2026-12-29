"""Longer "one clip, one question" stages (12.8-16 s): set-up, escalation, pay-off, reset.

Beats are written in real seconds, not as fractions of the loop, so a longer clip
gains events instead of slowing down. Every function of time is periodic in T, and the
loop is cut in the middle of an action so the first frame is already moving."""
import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

import scene_common as sc
from zoom_loops import PRIMARY, _plastic, _bright_world, _apply
from zoom_loops2 import _bevel_apply
from zoom_loops3 import _join, _rod, _box
from zoom_loops4 import _smooth, _mesh_obj
from loop_formats import _put

G = 9.8


def _keys(t, pts):
    """Smooth interpolation through (time, value) points; holds at both ends."""
    if t <= pts[0][0]:
        return pts[0][1]
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if t <= b:
            f = _smooth((t - a) / (b - a))
            return va + (vb - va) * f
    return pts[-1][1]


def _backdrop(scene, top, bottom):
    """Camera rays see a colour gradient; the light on the scene stays neutral white."""
    nt = scene.world.node_tree
    out = nt.nodes["World Output"]
    white = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*bottom, 1)
    ramp.color_ramp.elements[1].color = (*top, 1)
    ramp.color_ramp.elements[0].position = 0.35
    col = nt.nodes.new("ShaderNodeBackground")
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc.outputs["Window"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], col.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(white.outputs[0], mix.inputs[1])
    nt.links.new(col.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


def _cam(scene, lens, fstop):
    cam = sc.camera((0, -5, 2), (0, 0, 0), lens=lens)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    cam.data.clip_end = 400

    def place(C, F):
        C, F = Vector(C), Vector(F)
        cam.matrix_world = Matrix.Translation(C) @ (F - C).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        cam.data.dof.focus_distance = (F - C).length
    return place


def _ev(t, kind, gain=1.0, **kw):
    return {"t": round(t, 4), "kind": kind, "gain": gain, **kw}


# --------------------------------------------------------------------------
# S1. Which cup? The ball is covered, the cups are shuffled slowly, then fast, then a
#     fake-out; the wrong cup opens first, then the right one. 16 s.
# --------------------------------------------------------------------------
def build_cup_guess(scene, params, N):
    T = N / sc.FPS
    scene.cycles.denoising_prefilter = "FAST"          # a third less render time per frame
    _bright_world(scene, sun_rot=(math.radians(38), 0, math.radians(28)), sun=3.2)
    _backdrop(scene, (0.01, 0.05, 0.45), (0.02, 0.28, 0.95))
    table = _rod((0, 0, -0.3), (0, 0, 0), 2.35, 128)
    _bevel_apply(table, 0.08, 4)
    _put(table, _plastic("Table", (0.98, 0.90, 0.72), 0.4), 30)
    ring = _rod((0, 0, -0.55), (0, 0, -0.3), 2.0, 96)
    _put(ring, _plastic("TableFoot", PRIMARY["orange"], 0.3), 30)
    red, white = _plastic("Cup", PRIMARY["red"], 0.18), _plastic("Band", (0.95, 0.95, 0.95), 0.25)

    def cup():
        prof = [(0.44, 0.0), (0.46, 0.04), (0.44, 0.09), (0.31, 0.84), (0.27, 0.90), (0.0, 0.91)]
        inner = [(0.27, 0.80), (0.40, 0.02)]
        n = 64
        v, f = [], []
        rows = [(0.0, 0.80)] + inner + prof
        for (r, z) in rows:
            for q in range(n):
                a = 2 * math.pi * q / n
                v.append((r * math.cos(a), r * math.sin(a), z))
        for i in range(len(rows) - 1):
            for q in range(n):
                f.append((i * n + q, i * n + (q + 1) % n, (i + 1) * n + (q + 1) % n, (i + 1) * n + q))
        body = _put(_mesh_obj("Cup", v, f), red, 35)
        bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=0.418, radius2=0.391, depth=0.16, location=(0, 0, 0.36),
                                        end_fill_type="NOTHING")
        band = _put(bpy.context.object, white, 60)
        return body, band
    cups = [cup() for _ in range(3)]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.21)
    ball = _put(bpy.context.object, _plastic("Ball", (0.25, 0.80, 0.02), 0.12), 180)
    X = [-1.0, 0.0, 1.0]
    # (start, duration, slot a, slot b); the last swap brings the ball back to the middle
    SW = [(1.00, 1.05, 1, 2), (2.25, 1.00, 0, 1), (3.45, 0.95, 0, 2)]
    t0 = 4.75
    for (dur, a, b) in [(0.62, 0, 1), (0.58, 1, 2), (0.54, 0, 2), (0.50, 0, 1), (0.46, 0, 2), (0.42, 1, 2)]:
        SW.append((t0, dur, a, b))
        t0 += dur + 0.13
    FAKE = (t0 + 0.35, 0.85, 1, 2)
    SW.append((FAKE[0] + 1.05, 1.0, 1, 2))
    t_settle = SW[-1][0] + SW[-1][1]
    WRONG = t_settle + 0.35                         # slot 0 lifts: empty
    RIGHT = WRONG + 1.75                            # the middle cup lifts: the ball
    FALL0, FALL1 = T - 0.28, T + 0.72               # it comes back down across the loop point

    def orbit(a, b, f, dep=0.78):
        mid, r = (X[a] + X[b]) / 2, abs(X[a] - X[b]) / 2
        ang = math.pi * f
        pa = Vector((mid - r * math.cos(ang), -dep * r * math.sin(ang), 0))
        pb = Vector((mid + r * math.cos(ang), dep * r * math.sin(ang), 0))
        return pa, pb

    def layout(t):
        """Positions of the three cups and which cup holds the ball."""
        at = [0, 1, 2]                              # at[slot] = cup
        pos = {}
        for (s, d, a, b) in SW:
            if t >= s + d:
                at[a], at[b] = at[b], at[a]
            elif t >= s:
                pa, pb = orbit(a, b, _smooth((t - s) / d))
                pos[at[a]], pos[at[b]] = pa, pb
        s, d, a, b = FAKE
        if s <= t < s + d:
            pa, pb = orbit(a, b, 0.30 * math.sin(math.pi * _smooth((t - s) / d)))
            pos[at[a]], pos[at[b]] = pa, pb
        for sl in range(3):
            pos.setdefault(at[sl], Vector((X[sl], 0, 0)))
        return pos, at

    def lift_of(slot, t):
        if slot == 0:
            return _keys(t, [(WRONG, 0), (WRONG + 0.4, 0.62), (WRONG + 0.95, 0.66), (WRONG + 1.3, 0)])
        if slot == 1:
            if t < FALL1 - T:
                t += T
            return _keys(t, [(RIGHT, 0), (RIGHT + 0.45, 0.98), (FALL0, 1.02), (FALL1, 0)])
        return 0.0
    place = _cam(scene, 50, 1.6)

    def handler(scn, *_):
        t = (scn.frame_current % N) / sc.FPS
        pos, at = layout(t)
        prev, _ = layout(max(0.0, t - 1 / 30))
        moving = any(s <= t < s + d for (s, d, *_x) in SW + [FAKE])
        for sl in range(3):
            c = at[sl]
            v = (pos[c] - prev.get(c, pos[c])) * 30
            z = lift_of(sl, t) if not moving else 0.0
            tilt = Matrix.Rotation(max(-0.16, min(0.16, v.x * 0.035)), 4, "Y") @ \
                Matrix.Rotation(-max(-0.16, min(0.16, v.y * 0.035)), 4, "X")
            if z > 0:
                tilt = Matrix.Rotation(-0.42 * min(1, z), 4, "X")
            if sl == 1 and RIGHT - 0.55 < t < RIGHT:            # the right cup trembles before it opens
                k = (t - RIGHT + 0.55) / 0.55
                tilt = Matrix.Rotation(0.07 * k * math.sin(55 * t), 4, "Y")
            for o in cups[c]:
                o.matrix_world = Matrix.Translation(pos[c] + Vector((0, 0.18 * z, z + 0.004))) @ tilt
        # the ball follows the cup that started in the middle
        slot = 1
        b = Vector((0, 0, 0))
        for (s, d, p, q) in SW:
            if t >= s + d:
                slot = q if slot == p else p if slot == q else slot
        b = Vector((X[slot], 0, 0))
        for (s, d, p, q) in SW:
            if s <= t < s + d and slot in (p, q):
                pa, pb = orbit(p, q, _smooth((t - s) / d))
                b = pa if slot == p else pb
        s, d, p, q = FAKE
        if s <= t < s + d and slot in (p, q):
            pa, pb = orbit(p, q, 0.30 * math.sin(math.pi * _smooth((t - s) / d)))
            b = pa if slot == p else pb
        hop = 0.0
        if t > RIGHT + 0.25:
            u = t - RIGHT - 0.25
            if u < 1.2:
                hop = 0.26 * abs(math.sin(math.pi * u / 0.4)) * (1 - u / 1.2)
        ball.matrix_world = Matrix.Translation(b + Vector((0, 0, 0.21 + hop)))
        w = 2 * math.pi * t / T
        near = _keys(t, [(0, 0), (4.5, 0.25), (t_settle, 1), (RIGHT + 0.3, 1), (T, 0)])
        D = 12.6 - 0.9 * near
        # an elliptical drift: the camera never comes to a stop, so no frame is a still
        az, el = 0.11 * math.sin(w), math.radians(40 - 5 * near) + 0.04 * math.cos(w)
        F = Vector((0, 0, 0.38 + 0.06 * math.sin(w)))
        place(F + D * Vector((math.sin(az), -math.cos(az) * math.cos(el), math.sin(el))), F)
    _apply(handler)
    ev = [_ev(FALL1 - T - 0.02, "wood", 1.0, f=260)]
    for i, (s, d, *_x) in enumerate(SW):
        ev += [_ev(s, "slide", 0.55 + 0.03 * i, dur=d), _ev(s + d - 0.05, "wood", 0.45 + 0.04 * i, f=330 + 22 * i)]
    ev += [_ev(FAKE[0], "slide", 0.6, dur=FAKE[1]), _ev(WRONG, "pop", 0.8, f=360), _ev(WRONG + 1.28, "wood", 0.8, f=240)]
    ev += [_ev(RIGHT - 0.55 + 0.11 * i, "tick", 0.35 + 0.08 * i) for i in range(5)]
    ev += [_ev(RIGHT + 0.05, "pop", 1.1, f=620)]
    ev += [_ev(RIGHT + 0.25 + 0.11 * i, "chime", 0.7, f=f) for i, f in enumerate((784, 988, 1175, 1568))]
    return ev + [{"kind": "pad", "gain": 0.5, "f": 196}]


# --------------------------------------------------------------------------
# S2. Will it break? The glass survives a small drop, cracks on a higher one, then
#     shatters; the shards click back one by one from the base up. 12.8 s.
# --------------------------------------------------------------------------
def build_glass_dare(scene, params, N):
    T = N / sc.FPS
    scene.cycles.denoising_prefilter = "FAST"          # a third less render time per frame
    _bright_world(scene, sun_rot=(math.radians(48), 0, math.radians(32)), sun=3.4)
    _backdrop(scene, (0.55, 0.06, 0.22), (0.98, 0.38, 0.22))
    slab = _rod((0, 0, -0.25), (0, 0, 0), 1.75, 128)
    _bevel_apply(slab, 0.05, 4)
    _put(slab, _plastic("Slab", (0.90, 0.86, 0.80), 0.3), 30)
    foot = _rod((0, 0, -0.55), (0, 0, -0.25), 1.45, 96)
    _put(foot, _plastic("Foot", PRIMARY["yellow"], 0.3), 30)

    scene.cycles.transparent_max_bounces = 32       # stacked shards turn black at the default 8
    m = bpy.data.materials.new("DareGlass")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (0.62, 0.90, 0.98, 1)
    gl = nt.nodes.new("ShaderNodeBsdfPrincipled")
    gl.inputs["Base Color"].default_value = (0.25, 0.72, 0.92, 1)
    gl.inputs["Roughness"].default_value = 0.06
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = 0.45
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.16, 0.95
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    edge = _plastic("DareRim", (0.02, 0.30, 0.85), 0.12)

    rng = random.Random(int(params.get("seed", 5)))
    RB, RT, TH, GH = 0.36, 0.50, 0.05, 1.05         # a tumbler that widens upwards
    NA, NH = 9, 4
    rad = lambda z: RB + (RT - RB) * z / GH
    pieces = []                                     # (object, centre, ring)

    def panel(a0, a1, z0a, z1a, z0b, z1b):
        v, f, segs = [], [], 5
        for q in range(segs + 1):
            u = q / segs
            a = a0 + (a1 - a0) * u
            z0, z1 = z0a + (z0b - z0a) * u, z1a + (z1b - z1a) * u
            for (r, z) in ((rad(z0), z0), (rad(z1), z1), (rad(z1) - TH, z1), (rad(z0) - TH, z0)):
                v.append((r * math.cos(a), r * math.sin(a), z))
        for q in range(segs):
            b, c = 4 * q, 4 * q + 4
            for e in range(4):
                f.append((b + e, c + e, c + (e + 1) % 4, b + (e + 1) % 4))
        f += [(0, 1, 2, 3), (4 * segs + 3, 4 * segs + 2, 4 * segs + 1, 4 * segs)]
        return _mesh_obj("Shard", v, f)
    # shared jagged heights at every cut, so neighbouring shards meet exactly
    H = [[0.07 if k == 0 else GH if k == NH else 0.07 + (GH - 0.07) * k / NH + rng.uniform(-0.085, 0.085)
          for k in range(NH + 1)] for _ in range(NA)]
    cuts = [2 * math.pi * (q + rng.uniform(-0.2, 0.2)) / NA for q in range(NA)]
    for ia in range(NA):
        ib = (ia + 1) % NA
        a0, a1 = cuts[ia], cuts[ib] + (2 * math.pi if ib == 0 else 0)
        for k in range(NH):
            o = panel(a0, a1, H[ia][k], H[ia][k + 1], H[ib][k], H[ib][k + 1])
            am, zm = (a0 + a1) / 2, (H[ia][k] + H[ia][k + 1] + H[ib][k] + H[ib][k + 1]) / 4
            c = Vector((rad(zm) * math.cos(am), rad(zm) * math.sin(am), zm))
            pieces.append((_put(o, edge if k == NH - 1 else m, 25), c, k + 1))
    for q in range(5):
        a0, a1 = 2 * math.pi * q / 5, 2 * math.pi * (q + 1) / 5
        v, f = [(0, 0, 0), (0, 0, 0.07)], []
        for s in range(7):
            a = a0 + (a1 - a0) * s / 6
            v += [(RB * math.cos(a), RB * math.sin(a), 0), (RB * math.cos(a), RB * math.sin(a), 0.07)]
        for s in range(6):
            b = 2 + 2 * s
            f += [(0, b + 2, b), (1, b + 1, b + 3), (b, b + 2, b + 3, b + 1)]
        f += [(0, 2, 3, 1), (0, 1, 15, 14)]        # close the cut sides of the wedge
        am = (a0 + a1) / 2
        pieces.append((_put(_mesh_obj("Base", v, f), edge, 25), Vector((0.2 * math.cos(am), 0.2 * math.sin(am), 0.035)), 0))

    v, f, mi = [], [], []
    SEG = 5
    for ia in range(NA):
        ib = (ia + 1) % NA
        a0, a1 = cuts[ia], cuts[ib] + (2 * math.pi if ib == 0 else 0)
        for k in range(NH):
            for q in range(SEG):
                b = len(v)
                for u in (q / SEG, (q + 1) / SEG):
                    a = a0 + (a1 - a0) * u
                    z0 = H[ia][k] + (H[ib][k] - H[ia][k]) * u
                    z1 = H[ia][k + 1] + (H[ib][k + 1] - H[ia][k + 1]) * u
                    for (r, z) in ((rad(z0), z0), (rad(z1), z1), (rad(z1) - TH, z1), (rad(z0) - TH, z0)):
                        v.append((r * math.cos(a), r * math.sin(a), z))
                fs = [(b, b + 4, b + 5, b + 1), (b + 2, b + 6, b + 7, b + 3)]
                if k == NH - 1:
                    fs.append((b + 1, b + 5, b + 6, b + 2))
                f += fs
                mi += [1 if k == NH - 1 else 0] * len(fs)
    me = _mesh_obj("WholeGlass", v, f).data
    bm = bmesh.new()
    bm.from_mesh(me)
    for face, i in zip(bm.faces, mi):
        face.material_index = i
        face.smooth = True
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    me.materials.append(edge)
    solid = [bpy.data.objects["WholeGlass"], _put(_rod((0, 0, 0), (0, 0, 0.07), RB, 96), edge, 30)]
    AWAY = Matrix.Translation((0, 0, -200))

    # drop 1 crosses the loop point: it leaves the top just before the last frame
    Z1, Z2, Z3 = 0.50, 1.00, 1.70
    ft = lambda z: math.sqrt(2 * z / G)
    L1 = -0.10
    H1 = L1 + ft(Z1)
    BNC = [(H1, 0.17), (H1 + 2 * ft(0.17), 0.045)]
    REST1 = BNC[1][0] + 2 * ft(0.045)
    L2 = 2.15
    H2 = L2 + ft(Z2)
    B2 = (H2, 0.22)
    REST2 = H2 + 2 * ft(0.22)
    L3 = 5.25
    H3 = L3 + ft(Z3)
    RE0, RE1 = H3 + 0.95, T - 1.75                  # reassembly window
    order = sorted(range(len(pieces)), key=lambda i: (pieces[i][2], math.atan2(pieces[i][1].y, pieces[i][1].x)))
    FLY = 0.62
    lock = {i: RE0 + FLY + (RE1 - RE0 - FLY) * (r / (len(order) - 1)) ** 0.85 for r, i in enumerate(order)}
    dyn = []
    for i, (ob, c, k) in enumerate(pieces):
        d = Vector((c.x, c.y, 0)).normalized()
        v = d * rng.uniform(0.7, 1.75) + Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3),
                                                 rng.uniform(0.7, 2.5) * (c.z / GH + 0.3)))
        axis = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
        w = rng.uniform(3, 9)
        tl = (v.z + math.sqrt(v.z ** 2 + 2 * G * max(0.0, c.z - 0.03))) / G
        dyn.append((ob, c, v, axis, w, tl))

    def scattered(i, t):
        ob, c, v, axis, w, tl = dyn[i]
        if t < tl:
            return c + v * t + Vector((0, 0, -0.5 * G * t * t)), w * t
        e = (1 - math.exp(-5 * (t - tl))) / 5
        p = c + v * tl
        q = Vector((p.x + v.x * e, p.y + v.y * e, 0))
        if q.length > 1.5:
            q = q.normalized() * (1.5 + 0.12 * math.tanh(q.length - 1.5))
        return Vector((q.x, q.y, 0.03)), w * (tl + 0.6 * e)

    def whole(t):
        """Height, tilt amplitude, tilt direction and crack width of the unbroken glass."""
        if t > T + L1:
            t -= T
        z = tilt = phi = 0.0
        crack = 1.0 if H2 <= t < H3 else 0.0
        if t < H1:
            z = Z1 - 0.5 * G * (t - L1) ** 2
        elif t < REST1:
            for (h, top) in BNC:
                u = t - h
                if 0 <= u < 2 * ft(top):
                    z = math.sqrt(2 * G * top) * u - 0.5 * G * u * u
        elif t < L2:
            z = _keys(t, [(REST1 + 0.12, 0), (L2 - 0.18, Z2 * 1.0), (L2, Z2)])
        elif t < H2:
            z = Z2 - 0.5 * G * (t - L2) ** 2
        elif t < REST2:
            u = t - H2
            z = math.sqrt(2 * G * B2[1]) * u - 0.5 * G * u * u
        elif t < L3:
            z = _keys(t, [(4.15, 0), (L3 - 0.42, Z3), (L3, Z3)])
        elif t < H3:
            z = Z3 - 0.5 * G * (t - L3) ** 2
        elif t > RE1:
            z = _keys(t, [(RE1 + 0.45, 0), (T + L1, Z1)])
        if H1 <= t < H1 + 1.0:
            tilt, phi = 0.10 * math.exp(-3 * (t - H1)), 14 * (t - H1)
        if H2 <= t < 4.15:                          # cracked: it teeters round its base
            tilt, phi = 0.30 * math.exp(-1.7 * (t - H2)) * min(1, (t - H2) / 0.12), 2 + 9 * (t - H2)
        if t > RE1:                                 # whole again: a proud little wobble
            tilt, phi = 0.13 * min(1, (t - RE1) / 0.08) * math.exp(-2.6 * (t - RE1)), 11 * (t - RE1)
        if L3 - 0.5 < t < L3:                       # a nervous tremble at the top
            tilt, phi = 0.05 * (t - L3 + 0.5) / 0.5, 60 * t
        return max(0.0, z), tilt, phi, crack
    place = _cam(scene, 50, 2.2)

    def handler(scn, *_):
        t = (scn.frame_current % N) / sc.FPS
        for o in solid:
            o.matrix_world = AWAY
        if H3 <= t < RE1 + 0.001:
            s = t - H3
            for i, (ob, c, v, axis, w, tl) in enumerate(dyn):
                pos, ang = scattered(i, s)
                a = lock[i] - FLY
                if t > a:
                    f = _smooth((t - a) / FLY)
                    pos = pos.lerp(c, f) + Vector((0, 0, 0.75 * math.sin(math.pi * f) * (1 - 0.5 * f)))
                    ang = ang * (1 - f)
                elif t > RE0 - 0.5:                 # waiting shards tremble, so nothing ever freezes
                    pos = pos + Vector((0, 0, 0.012 * (1 + math.sin(30 * t + i))))
                ob.matrix_world = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, axis) @ Matrix.Translation(-c)
        else:
            z, tilt, phi, crack = whole(t)
            piv = Vector((RB * math.cos(phi), RB * math.sin(phi), 0))
            ax = Vector((-math.sin(phi), math.cos(phi), 0))
            M = Matrix.Translation(Vector((0, 0, z)) + piv) @ Matrix.Rotation(tilt, 4, ax) @ Matrix.Translation(-piv)
            if not crack:
                for o in solid:
                    o.matrix_world = M
                for (ob, *_r) in dyn:
                    ob.matrix_world = AWAY
            for (ob, c, *_r) in (dyn if crack else ()):
                gap = Vector((c.x, c.y, (c.z - 0.5) * 0.8)) * (0.055 * crack)
                ob.matrix_world = M @ Matrix.Translation(gap)
        w = 2 * math.pi * t / T
        up = _keys(t, [(0, 0.22), (1.2, 0.2), (L2, 0.45), (H2 + 0.3, 0.2), (4.2, 0.2), (L3, 1.05), (H3 + 0.15, 0.1),
                       (RE1, 0.2), (T, 0.22)])
        wide = _keys(t, [(0, 0), (1.2, 0), (L2, 0.5), (3.6, 0.1), (L3, 1.0), (H3 + 0.5, 0.75), (RE1, 0), (T, 0)])
        D = 6.7 + 1.7 * wide
        az = 0.20 * math.sin(w)
        F = Vector((0, 0, 0.42 + 0.7 * up))
        shake = 0.05 * math.exp(-6 * (t - H3)) * math.sin(70 * t) if t >= H3 else 0.0
        place(F + Vector((D * math.sin(az), -D * math.cos(az), 2.0 + 0.3 * wide + 0.25 * math.cos(w) + shake)), F + Vector((0, 0, shake)))
    _apply(handler)
    ev = [_ev(H1, "clink", 0.9, f=1900), _ev(BNC[1][0], "clink", 0.5, f=2100), _ev(REST1, "clink", 0.3, f=2200),
          _ev(REST1 + 0.12, "rise", 0.35, dur=L2 - REST1 - 0.2, f=220),
          _ev(H2, "clink", 1.0, f=1500), _ev(H2 + 0.01, "crack", 0.9), _ev(REST2, "clink", 0.6, f=1650)]
    ev += [_ev(REST2 + 0.18 * i, "tick", 0.5 * 0.8 ** i) for i in range(1, 7)]
    ev += [_ev(4.15, "rise", 0.6, dur=L3 - 4.25, f=260), _ev(H3, "shatter", 1.2), _ev(H3, "impact", 0.8)]
    scale = [523, 587, 659, 784, 880, 1047, 1175, 1319, 1568]
    for r, i in enumerate(order):
        ev.append(_ev(lock[i], "clink", 0.28 + 0.25 * r / len(order), f=scale[min(8, r * 9 // len(order))] * 2))
    ev += [_ev(RE1 + 0.03 + 0.07 * i, "chime", 0.6, f=f) for i, f in enumerate((1047, 1319, 1568))]
    ev.append(_ev(RE1 + 0.4, "rise", 0.3, dur=0.9, f=200))
    return ev + [{"kind": "pad", "gain": 0.45, "f": 174.6}]


# --------------------------------------------------------------------------
# S3. Can the tiny one topple the giant? Ten dominoes, each 1.3x the last; a wide gap
#     near the end, a giant that rocks before it falls, and a shock that stands them all
#     up again. 16 s.
# --------------------------------------------------------------------------
def build_domino_giant(scene, params, N):
    T = N / sc.FPS
    scene.cycles.denoising_prefilter = "FAST"          # a third less render time per frame
    _bright_world(scene, sun_rot=(math.radians(46), 0, math.radians(-38)), sun=3.4)
    _backdrop(scene, (0.02, 0.36, 0.34), (0.20, 0.72, 0.58))
    fl = _box((0, 6, -0.1), (120, 120, 0.2), 0)
    _put(fl, sc.mat_principled("DomFloor", (0.05, 0.50, 0.42), rough=0.85))
    n, q, h0 = 10, 1.3, 0.24
    h = [h0 * q ** i for i in range(n)]
    w = [0.17 * a for a in h]
    gap = [0.50 * a for a in h]
    GAPI = 7
    gap[GAPI] = 0.90 * h[GAPI]                      # the wide gap
    xs = [0.0]                                      # leading bottom edge of every domino
    for i in range(1, n):
        xs.append(xs[-1] + gap[i - 1] + w[i])
    cols = [(0.86, 0.06, 0.05), (0.98, 0.25, 0.02), (0.98, 0.48, 0.02), (0.98, 0.72, 0.03), (0.60, 0.85, 0.05),
            (0.10, 0.60, 0.85), (0.04, 0.28, 0.92), (0.30, 0.08, 0.85), (0.62, 0.05, 0.70), (0.92, 0.04, 0.32)]
    wm = _plastic("Pips", (0.95, 0.95, 0.95), 0.25)
    dom = []
    for i in range(n):
        b = _box((-w[i] / 2, 0, h[i] / 2), (w[i], 0.56 * h[i], h[i]), 0.05 * h[i])
        parts = [_put(b, _plastic(f"Dom{i}", cols[i], 0.2), 30)]
        marks = [_box((-w[i] / 2, 0, h[i] / 2), (w[i] * 1.03, 0.42 * h[i], 0.022 * h[i]), 0)]
        for (y, z) in ([(0, 0.25)] if i % 3 == 0 else [(-0.13, 0.17), (0.13, 0.33)] if i % 3 == 1 else
                       [(-0.14, 0.15), (0, 0.25), (0.14, 0.35)]):
            for zz in (z, 0.5 + z):
                marks.append(_rod((-w[i] * 1.02, y * h[i], zz * h[i]), (w[i] * 0.02, y * h[i], zz * h[i]), 0.047 * h[i], 24))
        parts.append(_put(_join(marks), wm, 30))
        dom.append(parts)

    def cap(i, phi):
        """Largest angle of domino i that does not cut into domino i+1 turned by phi."""
        B = (xs[i + 1] - w[i + 1] * math.cos(phi), w[i + 1] * math.sin(phi))
        lo, hi = 0.0, math.pi / 2
        for _ in range(24):
            th = (lo + hi) / 2
            px, pz = xs[i] + h[i] * math.sin(th), h[i] * math.cos(th)
            if (px - B[0]) * math.cos(phi) - (pz - B[1]) * math.sin(phi) <= 0:
                lo = th
            else:
                hi = th
        return lo
    touch = [cap(i, 0.0) for i in range(n - 1)] + [math.pi / 2]
    TAP = 0.32
    start, tau, t = [], [], TAP
    ROCK = {8: 1.45, 9: 1.8}                        # seconds of rocking before the last two go
    for i in range(n):
        t += ROCK.get(i, 0.0)
        start.append(t)
        tau.append(0.98 * math.sqrt(h[i]) * (0.72 if i < n - 1 else 0.98) * (1.25 if i == GAPI else 1.0))
        t += tau[-1]
    BOOM = t
    UP0, STEP, UPD = BOOM + 0.75, 0.13, 0.55
    print("domino beats", [round(x, 2) for x in start], "boom", round(BOOM, 2), "up", round(UP0 + STEP * 9 + UPD, 2), flush=True)

    def free(i, t):
        r = ROCK.get(i, 0.0)
        if t < start[i]:
            u = t - (start[i] - r)
            if r and u > 0:                         # pushed low down: rocks, more each time
                return 0.10 * (u / r) ** 0.8 * abs(math.sin(math.pi * 3 * u / r)) * (1.3 if i == 9 else 1.2)
            return 0.0
        th = touch[i] * ((t - start[i]) / tau[i]) ** 2.3
        if i == n - 1 and t > BOOM:
            u = t - BOOM
            return math.pi / 2 - 0.05 * abs(math.sin(9 * u)) * math.exp(-5 * u)
        return min(th, math.pi / 2)

    def angles(t):
        th = [0.0] * n
        for i in range(n - 1, -1, -1):
            a = free(i, t)
            s = UP0 + STEP * (n - 1 - i)
            if t > s:
                a *= 1 - sc.ease_back((t - s) / UPD, 1.1)
            th[i] = min(a, cap(i, max(0.0, th[i + 1]))) if i < n - 1 else a
        return th
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.075)
    ball = _put(bpy.context.object, _plastic("DomBall", (0.97, 0.97, 0.97), 0.1), 180)
    BR = 0.075
    XH = xs[0] - w[0] - BR                          # ball centre when it touches the tiny domino
    place = _cam(scene, 36, 2.8)
    yaw = math.radians(74)                          # the row runs away from the camera, to the right
    R = Matrix.Rotation(yaw, 4, "Z")

    def handler(scn, *_):
        t = (scn.frame_current % N) / sc.FPS
        th = angles(t)
        for i in range(n):
            s = UP0 + STEP * (n - 1 - i)
            u = (t - s) / UPD
            hop = 0.22 * h[i] * math.sin(math.pi * u) if 0 < u < 1 else 0.0
            if 0 < t - BOOM < 0.3 and i < n - 1:
                hop += 0.06 * h[i] * math.sin(math.pi * (t - BOOM) / 0.3)
            M = R @ Matrix.Translation((xs[i], 0, hop)) @ Matrix.Rotation(th[i], 4, "Y")
            for o in dom[i]:
                o.matrix_world = M
        tb = t - T if t > T - 1.3 else t
        if tb < TAP:
            x = XH - 0.95 * (TAP - tb)
        else:
            x = XH - _keys(tb, [(TAP, 0), (TAP + 1.4, 0.36), (BOOM, 0.42), (T - 1.75, 0.55), (T - 1.3, 0.95 * (TAP + 1.3))])
        z = BR + (0.16 * math.sin(math.pi * (t - BOOM) / 0.4) if 0 < t - BOOM < 0.4 else 0)
        ball.matrix_world = R @ Matrix.Translation((x, 0, z)) @ Matrix.Rotation((x - XH) / BR, 4, "Y")
        # the camera starts low beside the tiny one and climbs back to take in the giant
        k = _keys(t, [(0.0, 0.0), (0.9, 0.02), (start[6], 0.62), (start[8], 0.92), (BOOM, 1.0), (UP0 + 0.3, 1.0), (T - 0.15, 0.0)])
        Fx = 0.25 + (xs[8] - 0.1) * k
        # push in on the giant while it rocks, then pull back for the fall
        push = _keys(t, [(start[8] - 0.6, 0), (start[9] - 0.5, 1), (start[9] + 0.55, 1), (BOOM + 0.1, 0)])
        F = R @ Vector((Fx + 0.7 * push, 0, 0.42 + 0.55 * k + 0.35 * push))
        D = 2.7 + 9.3 * k - 3.4 * push
        el = math.radians(7 + 17 * k + 1.0 * math.sin(2 * math.pi * t / T))
        az = math.radians(-8 + 10 * k)
        sh = 0.09 * math.exp(-5 * (t - BOOM)) * math.sin(60 * t) if t > BOOM else 0.0
        C = F + D * Vector((math.sin(az), -math.cos(az) * math.cos(el), math.sin(el))) + Vector((0, 0, sh))
        place(C, F + Vector((0, 0, sh)))
    _apply(handler)
    notes = [1568, 1319, 1175, 1047, 880, 784, 659, 587, 440, 294]
    ev = [_ev(TAP, "wood", 0.6, f=1800)]
    for i in range(n - 1):
        ev.append(_ev(start[i] + tau[i], "wood", 0.5 + 0.06 * i, f=notes[i + 1]))
        ev.append(_ev(start[i] + tau[i], "chime", 0.18 + 0.02 * i, f=notes[i + 1]))
    for i, r in ROCK.items():
        ev += [_ev(start[i] - r + r * (j + 1) / 3, "wood", 0.35 + 0.12 * j, f=200 if i == 8 else 140) for j in range(3)]
    ev += [_ev(start[9] - 0.2, "rise", 0.5, dur=tau[9] + 0.15, f=130), _ev(BOOM, "impact", 1.7), _ev(BOOM, "wood", 1.3, f=120)]
    ev += [_ev(UP0 + STEP * (n - 1 - i) + 0.42, "wood", 0.5, f=notes[i]) for i in range(n)]
    return ev + [{"kind": "pad", "gain": 0.45, "f": 146.8}]


BUILDERS = {"cup_guess": build_cup_guess, "glass_dare": build_glass_dare, "domino_giant": build_domino_giant}
