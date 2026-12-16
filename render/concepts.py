"""Procedural loop mechanisms. Each builder bakes one exact period [0, T).

Every builder returns a list of sound events: dicts with
  t (seconds inside [0, T)), kind ("click"|"impact"|"roll"|"tick"), gain.
Audio is synthesised circularly from these events, so the audio loop matches
the picture loop sample-exactly.

Seam rule used everywhere: motion is a function of phase p = frame / N with
period 1, so frame N (never rendered) equals frame 0 and the player jumps from
frame N-1 back to frame 0 with the same step size as any other frame.
"""
import math
import bpy
import bmesh
from mathutils import Vector

import scene_common as sc


def _rgb(name, params, default):
    v = params.get("palette", {}).get(name)
    return tuple(v) if v else sc.BRAND[default]


# --------------------------------------------------------------------------
# A. Infinity Run: two glass marbles chase around a figure-8 ribbon track,
#    crossing over/under at the bridge at the same instant (near miss).
# --------------------------------------------------------------------------
def _lemniscate(theta, a, lift):
    s, c = math.sin(theta), math.cos(theta)
    d = 1 + s * s
    # long axis along Y (screen vertical)
    return Vector((a * s * c / d, a * c / d, lift * math.sin(theta) + 0.6))


def _frame_along(theta, a, lift, eps=1e-3):
    p0 = _lemniscate(theta - eps, a, lift)
    p1 = _lemniscate(theta + eps, a, lift)
    tan = (p1 - p0).normalized()
    up = Vector((0, 0, 1))
    side = tan.cross(up).normalized()
    nrm = side.cross(tan).normalized()
    return tan, side, nrm


def build_infinity_run(scene, params, N):
    a = params.get("size", 2.4)
    lift = params.get("lift", 0.28)
    width = 0.80
    lip = 0.13
    c1 = _rgb("track_a", params, "magenta")
    c2 = _rgb("track_b", params, "lime")

    sc.world(scene, _rgb("bg", params, "bg"), 0.6)
    sc.floor(_rgb("bg", params, "bg"), z=0.0, rough=0.75)

    # ribbon track: U-channel profile swept along the curve
    segs = 480
    prof = [(-width / 2, lip), (-width / 2, 0.0), (width / 2, 0.0), (width / 2, lip)]
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("col")
    rings = []
    for i in range(segs):
        th = 2 * math.pi * i / segs
        p = _lemniscate(th, a, lift)
        _, side, nrm = _frame_along(th, a, lift)
        ring = []
        for (u, v) in prof:
            ring.append(bm.verts.new(p + side * u + nrm * v))
        rings.append((ring, th))
    for i in range(segs):
        r0, th0 = rings[i]
        r1, th1 = rings[(i + 1) % segs]
        for k in range(len(prof) - 1):
            f = bm.faces.new((r0[k], r1[k], r1[k + 1], r0[k + 1]))
            for loop in f.loops:
                # smooth periodic blend magenta <-> lime along the loop
                th = th0 if loop.vert in r0 else th1
                w = 0.5 + 0.5 * math.cos(th)
                col = [c1[j] * w + c2[j] * (1 - w) for j in range(3)]
                loop[col_layer] = (*col, 1.0)
    me = bpy.data.meshes.new("Track")
    bm.to_mesh(me)
    bm.free()
    track = bpy.data.objects.new("Track", me)
    scene.collection.objects.link(track)
    for poly in me.polygons:
        poly.use_smooth = True
    m = bpy.data.materials.new("TrackMat")
    m.use_nodes = True
    nt = m.node_tree
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "col"
    p = nt.nodes["Principled BSDF"]
    nt.links.new(attr.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.22
    p.inputs["Metallic"].default_value = 0.35
    me.materials.append(m)
    mod = track.modifiers.new("solid", "SOLIDIFY")
    mod.thickness = 0.06

    # bridge pillars under the upper crossing
    pillar_mat = sc.mat_principled("Pillar", _rgb("accent", params, "cream"), rough=0.4)
    top = _lemniscate(math.pi / 2, a, lift)
    for dx in (-0.45, 0.45):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=top.z, location=(dx, 0, top.z / 2))
        bpy.context.object.data.materials.append(pillar_mat)

    # marbles
    R = 0.25
    marbles = []
    glass_cols = [_rgb("marble_a", params, "pink_glass"), _rgb("marble_b", params, "cream")]
    for k in range(2):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=R, segments=48, ring_count=24)
        o = bpy.context.object
        bpy.ops.object.shade_smooth()
        o.data.materials.append(sc.mat_principled(f"Glass{k}", glass_cols[k], rough=0.03,
                                                  transmission=1.0, ior=1.5))
        # small inner core gives the glass a readable centre (isotropic: no seam)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=R * 0.42, segments=24, ring_count=12)
        core = bpy.context.object
        core.data.materials.append(sc.mat_principled(f"Core{k}", (c2 if k == 0 else c1), rough=0.3,
                                                     emission=(c2 if k == 0 else c1),
                                                     emission_strength=0.6))
        core.parent = o
        marbles.append(o)

    # little cream "gate" flaps at both ends of the 8; marbles flick them
    flap_mat = sc.mat_principled("Flap", _rgb("accent", params, "cream"), rough=0.3, coat=0.5)
    flaps = []
    for th_gate in (0.0, math.pi):
        p0 = _lemniscate(th_gate, a, lift)
        tan, side, nrm = _frame_along(th_gate, a, lift)
        bpy.ops.mesh.primitive_cube_add(size=1)
        f = bpy.context.object
        f.scale = (0.05, width * 0.42, 0.11)
        f.data.materials.append(flap_mat)
        pivot = bpy.data.objects.new(f"FlapPivot{len(flaps)}", None)
        scene.collection.objects.link(pivot)
        pivot.location = p0 + nrm * 0.33
        pivot.rotation_euler = tan.to_track_quat("X", "Z").to_euler()
        f.parent = pivot
        f.location = (0, 0, -0.11)
        flaps.append((pivot, th_gate))

    events = []
    T = N / sc.FPS
    speed_wobble = params.get("wobble", 0.18)

    def theta(ph):
        return 2 * math.pi * ph + speed_wobble * math.sin(4 * math.pi * ph)

    for fr in range(N):
        th = theta(fr / N)
        for k, mo in enumerate(marbles):
            tk = th + k * math.pi
            pos = _lemniscate(tk, a, lift)
            _, _, nrm = _frame_along(tk, a, lift)
            sc.key_loc(mo, fr, pos + nrm * R)
    # sound events: solve theta(t) = target on a fine grid (gate passes + bridge near-miss)
    fine = 4000
    for target, kind, gain in ((0.0, "click", 0.9), (math.pi, "click", 0.9),
                               (math.pi / 2, "tick", 0.7), (3 * math.pi / 2, "tick", 0.7)):
        for i in range(fine):
            t0, t1 = theta(i / fine), theta((i + 1) / fine)
            if t0 <= target < t1 or (target == 0.0 and i == 0):
                events.append({"t": (i / fine) * T, "kind": kind, "gain": gain})
    # flap animation keyed separately so it can lag the marble a little
    for pivot, th_gate in flaps:
        base = pivot.rotation_euler.copy()
        for fr in range(N):
            ph = fr / N
            th = 2 * math.pi * ph + speed_wobble * math.sin(4 * math.pi * ph)
            ang = 0.0
            for k in range(2):
                d = ((th + k * math.pi - th_gate) % (2 * math.pi))  # distance travelled past the gate
                if d < 1.2:
                    ang += 0.9 * math.sin(min(d / 0.12, math.pi)) * math.exp(-d * 3.0) if d > 0 else 0
            pivot.rotation_euler = (base.x, base.y + ang, base.z)
            pivot.keyframe_insert("rotation_euler", frame=fr)
    events.append({"t": 0.0, "kind": "roll", "gain": 0.35, "len": T})

    for o in list(marbles) + [p for p, _ in flaps]:
        sc.set_linear(o)

    sc.three_point(key=1100, fill=300, rim=700, scale=1.0)
    sc.camera((0, -6.0, 7.6), (0, 0.0, 0.4), lens=params.get("lens", 37))
    return dedupe(events)


# --------------------------------------------------------------------------
# B. Gear Lock: a three-gear train ticks forward in eight eased steps; a pawl
#    drops into the big gear after each step with a click.
# --------------------------------------------------------------------------
def gear_mesh(name, teeth, module, depth, spokes, hub=0.18):
    r_pitch = module * teeth / 2
    r_out = r_pitch + module
    r_root = r_pitch - 1.25 * module
    bm = bmesh.new()
    pts = []
    for i in range(teeth):
        base = 2 * math.pi * i / teeth
        step = 2 * math.pi / teeth
        for frac, r in ((0.00, r_root), (0.18, r_root), (0.32, r_out), (0.58, r_out), (0.72, r_root)):
            ang = base + frac * step
            pts.append((r * math.cos(ang), r * math.sin(ang)))
    vb = [bm.verts.new((x, y, -depth / 2)) for x, y in pts]
    vt = [bm.verts.new((x, y, depth / 2)) for x, y in pts]
    bm.faces.new(vb[::-1])
    bm.faces.new(vt)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    bev = o.modifiers.new("bev", "BEVEL")
    bev.width = module * 0.12
    bev.segments = 2
    bev.limit_method = "ANGLE"
    # spoke windows: boolean-free, we place dark discs slightly proud of the face
    return o, r_pitch, r_out


def build_gear_lock(scene, params, N):
    sc.world(scene, _rgb("bg", params, "bg"), 0.5)
    sc.floor(_rgb("bg", params, "bg"), z=-0.35, rough=0.7)
    mod = 0.16
    spec = [  # teeth, spokes, colour
        (24, 6, _rgb("gear_a", params, "magenta")),
        (16, 4, _rgb("gear_b", params, "lime")),
        (12, 3, _rgb("gear_c", params, "cream")),
    ]
    steps = params.get("steps", 8)
    teeth_per_step = params.get("teeth_per_step", 3)   # 8*3 = 24 -> big gear exactly 1 rev
    gears = []
    x = -0.9
    y = 0.9
    angle_dir = 1
    centers = []
    prev = None
    layout = params.get("layout", [(0.0, 0.0), (-0.55, -1.0), (0.62, -1.62)])
    for idx, (teeth, spokes, col) in enumerate(spec):
        o, rp, ro = gear_mesh(f"Gear{idx}", teeth, mod, 0.28, spokes)
        o.data.materials.append(sc.mat_principled(f"GearMat{idx}", col, rough=0.28, metal=0.25, coat=0.6))
        gears.append((o, teeth, rp, spokes))
    # place gears so pitch circles touch, using direction vectors from layout
    pos = [Vector((0, 1.3, 0))]
    dirs = [Vector((-0.45, -1, 0)).normalized(), Vector((1, -0.55, 0)).normalized()]
    for i in range(1, 3):
        d = gears[i - 1][2] + gears[i][2]
        pos.append(pos[-1] + dirs[i - 1] * d)
    for (o, teeth, rp, spokes), p in zip(gears, pos):
        o.location = p
    # hubs + spoke dots (parented, rotate with the gear)
    hub_mat = sc.mat_principled("Hub", sc.BRAND["ink"], rough=0.5)
    pin_mat = sc.mat_principled("Pin", _rgb("accent", params, "cream"), rough=0.2, metal=0.8)
    for (o, teeth, rp, spokes) in gears:
        bpy.ops.mesh.primitive_cylinder_add(radius=rp * 0.18, depth=0.34, location=o.location)
        h = bpy.context.object
        h.data.materials.append(pin_mat)
        for s in range(spokes):
            ang = 2 * math.pi * s / spokes
            r = rp * 0.58
            bpy.ops.mesh.primitive_cylinder_add(radius=rp * 0.17, depth=0.30,
                                                location=(o.location.x + r * math.cos(ang),
                                                          o.location.y + r * math.sin(ang), 0.005))
            dot = bpy.context.object
            dot.data.materials.append(hub_mat)
            dot.parent = o
            dot.matrix_parent_inverse = o.matrix_world.inverted()

    # pawl on the big gear
    big = gears[0]
    bpy.ops.mesh.primitive_cube_add(size=1)
    pawl = bpy.context.object
    pawl.scale = (0.55, 0.09, 0.12)
    pawl.data.materials.append(pin_mat)
    pawl_pivot = bpy.data.objects.new("PawlPivot", None)
    scene.collection.objects.link(pawl_pivot)
    pp = big[0].location + Vector((big[2] + 0.85, 0.35, 0.22))
    pawl_pivot.location = pp
    pawl.parent = pawl_pivot
    pawl.location = (-0.32, -0.12, 0)
    pawl.rotation_euler = (0, 0, math.radians(-25))

    # phase offsets so teeth interleave
    step_ang_big = 2 * math.pi * teeth_per_step / big[1]
    dur = N / steps
    move_frac = params.get("move_frac", 0.55)
    events = []
    for fr in range(N):
        k = fr // dur
        u = (fr - k * dur) / (dur * move_frac)
        e = sc.ease_back(u, 1.6) if u < 1 else 1.0
        progress = (k + e) * teeth_per_step       # teeth advanced (same for every gear)
        sign = 1
        for i, (o, teeth, rp, spokes) in enumerate(gears):
            ang = sign * 2 * math.pi * progress / teeth
            phase = (math.pi / teeth) if i % 2 == 1 else 0.0
            o.rotation_euler = (0, 0, ang + phase)
            o.keyframe_insert("rotation_euler", frame=fr)
            sign = -sign
        # pawl lifts while moving and snaps down at the lock
        lift = math.sin(math.pi * min(u, 1.0)) * 0.45 if u < 1 else 0.0
        pawl_pivot.rotation_euler = (0, -lift * 0.0, lift)
        pawl_pivot.keyframe_insert("rotation_euler", frame=fr)
    for k in range(steps):
        t_lock = (k * dur + dur * move_frac * 0.72) / sc.FPS
        events.append({"t": t_lock, "kind": "click", "gain": 1.0})
        events.append({"t": (k * dur) / sc.FPS, "kind": "tick", "gain": 0.35})
    for o, *_ in gears:
        sc.set_linear(o)
    sc.set_linear(pawl_pivot)
    sc.three_point(key=1000, fill=260, rim=650)
    cam = sc.camera((0.5, -6.6, 9.8), (0.15, -0.45, 0), lens=params.get("lens", 33))
    # slow periodic camera sway (one cycle per loop) keeps every frame alive
    # during the rests between ticks, and is seamless at the loop point
    for fr in range(N):
        ph = 2 * math.pi * fr / N
        cam.location = (0.5 + 0.35 * math.sin(ph), -6.6 + 0.2 * math.cos(ph), 9.8)
        sc.point_at(cam, (0.15, -0.45, 0))
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)
    sc.set_linear(cam)
    return dedupe(events)

# --------------------------------------------------------------------------
# C. Endless Tower: bars drop one by one onto a criss-cross tower, each
#    spinning into place and locking; the camera rises exactly two layers per
#    loop, so the tower is endless.
# --------------------------------------------------------------------------
def build_endless_tower(scene, params, N):
    sc.world(scene, _rgb("bg", params, "bg"), 0.55)
    L, Wd, Hh = 2.2, 0.66, 0.36
    gap = 0.07
    per_layer = 3
    layers_per_loop = 2
    bars_per_loop = per_layer * layers_per_loop
    dt = N / bars_per_loop          # frames per bar
    palette = [_rgb("bar_a", params, "magenta"), _rgb("bar_b", params, "lime"), _rgb("bar_c", params, "cream")]
    pattern = params.get("pattern", [0, 1, 0, 1, 2, 1])
    mats = [sc.mat_principled(f"Bar{i}", c, rough=0.25, coat=0.7) for i, c in enumerate(palette)]
    T = N / sc.FPS

    def rest_pose(j):
        layer = math.floor(j / per_layer)
        slot = j - layer * per_layer
        z = layer * Hh + Hh / 2
        off = (slot - 1) * (Wd + gap)
        if layer % 2 == 0:
            return Vector((off, 0, z)), 0.0
        return Vector((0, off, z)), math.pi / 2

    rise_per_frame = layers_per_loop * Hh / N
    cam_z0 = params.get("cam_z0", 0.2)
    # pool: bars from far below up to the next falling one
    lo, hi = -30, bars_per_loop + 1
    bars = {}
    for j in range(lo, hi + 1):
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.scale = (Wd, L, Hh * 0.96)
        bev = o.modifiers.new("bev", "BEVEL")
        bev.width = 0.05
        bev.segments = 3
        o.data.materials.append(mats[pattern[j % bars_per_loop]])
        bars[j] = o
    drop_h = params.get("drop_h", 5.0)
    fall_frac, settle_frac = 0.55, 0.25
    events = []
    for fr in range(N):
        for j, o in bars.items():
            land = j * dt              # frame at which bar j locks (bars <= 0 already down)
            start = land - dt
            pos, yaw = rest_pose(j)
            if fr >= land:
                p, rot, sc_z = pos, yaw, 1.0
                age = (fr - land) / dt
                if age < settle_frac:            # tiny squash + rebound at the lock
                    s = age / settle_frac
                    sc_z = 1 - 0.10 * math.sin(math.pi * s) * (1 - s)
            elif fr >= start:
                u = (fr - start) / (dt * fall_frac + 1e-9)
                if u >= 1.0:
                    p, rot, sc_z = pos, yaw, 1.0
                else:
                    fall = 1 - u * u                 # gravity-like acceleration
                    p = pos + Vector((0, 0, drop_h * fall))
                    rot = yaw + (math.pi / 2) * fall * 0.999
                    sc_z = 1.0
            else:
                p, rot, sc_z = pos + Vector((0, 0, drop_h + 50)), yaw, 1.0   # parked off-screen
            o.location = p
            o.rotation_euler = (0, 0, rot)
            o.scale = (Wd, L, Hh * 0.96 * sc_z)
            o.keyframe_insert("location", frame=fr)
            o.keyframe_insert("rotation_euler", frame=fr)
            o.keyframe_insert("scale", frame=fr)
    for j in range(bars_per_loop):
        # bar j+1 lands at (j+1)*dt; impact exactly when the fall finishes
        t = ((j * dt) + dt * fall_frac) / sc.FPS
        events.append({"t": t % T, "kind": "impact", "gain": 0.9})
        events.append({"t": (t + 0.02) % T, "kind": "click", "gain": 0.55})
    for o in bars.values():
        sc.set_linear(o)
        ad = o.animation_data
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    # rising camera + lights (lights rise with the camera so shading is periodic)
    cam = sc.camera((5.2, -6.0, cam_z0 + 2.6), (0, 0, cam_z0 - 0.6), lens=params.get("lens", 42))
    rig = bpy.data.objects.new("Rig", None)
    scene.collection.objects.link(rig)
    cam.parent = rig
    sc.three_point(key=1100, fill=300, rim=700)
    for name in ("Key", "Fill", "Rim"):
        bpy.data.objects[name].parent = rig
    for fr in range(N):
        rig.location = (0, 0, rise_per_frame * fr)
        rig.keyframe_insert("location", frame=fr)
    sc.set_linear(rig)
    # dark ground far below is never visible; background is the world colour
    return dedupe(events)


def dedupe(events):
    out = []
    for e in sorted(events, key=lambda e: (e["t"], e["kind"])):
        if out and e["kind"] == out[-1]["kind"] and abs(e["t"] - out[-1]["t"]) < 0.05:
            continue
        out.append(e)
    return out


BUILDERS = {
    "infinity_run": build_infinity_run,
    "gear_lock": build_gear_lock,
    "endless_tower": build_endless_tower,
}


# --------------------------------------------------------------------------
# D. Flip Field: a grid of two-sided tiles; a diagonal wave sweeps across
#    twice per loop, so every tile turns 180 deg twice (= 360 deg, seamless).
# --------------------------------------------------------------------------
def build_flip_field(scene, params, N):
    sc.world(scene, _rgb("bg", params, "bg"), 0.5)
    sc.floor(_rgb("bg", params, "bg"), z=-0.25, rough=0.8)
    cols, rows = params.get("cols", 6), params.get("rows", 10)
    size, gap = 0.52, 0.06
    ca, cb = _rgb("tile_a", params, "magenta"), _rgb("tile_b", params, "lime")
    mat_a = sc.mat_principled("TileA", ca, rough=0.25, coat=0.6)
    mat_b = sc.mat_principled("TileB", cb, rough=0.25, coat=0.6)
    tiles = []
    for r in range(rows):
        for c in range(cols):
            x = (c - (cols - 1) / 2) * (size + gap)
            y = (r - (rows - 1) / 2) * (size + gap)
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0))
            o = bpy.context.object
            o.scale = (size, size, 0.08)
            o.data.materials.append(mat_a)
            o.data.materials.append(mat_b)
            for poly in o.data.polygons:           # bottom face shows the second colour
                poly.material_index = 1 if poly.normal.z < -0.5 else 0
            bev = o.modifiers.new("bev", "BEVEL")
            bev.width = 0.02
            bev.segments = 2
            tiles.append((o, c / max(cols - 1, 1), r / max(rows - 1, 1)))
    events = []
    flip_len = params.get("flip_len", 0.16)       # fraction of a half-loop each flip takes
    axis = params.get("axis", "x")
    for fr in range(N):
        ph = fr / N
        for o, u, v in tiles:
            delay = 0.5 * (0.55 * (1 - v) + 0.45 * u) * (1 - flip_len)   # wave arrival inside a half loop
            ang = 0.0
            for half in (0, 1):
                local = (ph - half * 0.5 - delay) / (0.5 * flip_len)
                ang += math.pi * sc.ease_back(local, 1.2) if local > 0 else 0.0
            lift = 0.18 * math.sin(min(max(((ph % 0.5) - delay) / (0.5 * flip_len), 0), 1) * math.pi)
            o.location.z = lift
            o.rotation_euler = (ang, 0, 0) if axis == "x" else (0, ang, 0)
            o.keyframe_insert("location", frame=fr)
            o.keyframe_insert("rotation_euler", frame=fr)
    T = N / sc.FPS
    for o, u, v in tiles[:: max(1, cols)]:      # one soft tick per row as the wave lands
        delay = 0.5 * (0.55 * (1 - v)) * (1 - flip_len)
        for half in (0, 1):
            events.append({"t": ((half * 0.5 + delay + 0.5 * flip_len * 0.8) * T) % T, "kind": "tick", "gain": 0.6})
    for o, *_ in tiles:
        sc.set_linear(o)
    sc.three_point(key=1000, fill=280, rim=650)
    sc.camera((0, -6.4, 10.0), (0, -0.2, 0), lens=params.get("lens", 30))
    return dedupe(events)


# --------------------------------------------------------------------------
# E. Cradle Click: a row of steel-and-glass balls on strings; the outer balls
#    alternate swings, each collision a crisp click (exact periodic pendulum).
# --------------------------------------------------------------------------
def build_cradle_click(scene, params, N):
    sc.world(scene, _rgb("bg", params, "bg"), 0.5)
    sc.floor(_rgb("bg", params, "bg"), z=0.0, rough=0.7)
    n = params.get("balls", 5)
    R = 0.28
    Lstr = 2.2
    top = 3.3
    frame_mat = sc.mat_principled("Frame", _rgb("frame", params, "magenta"), rough=0.3, metal=0.4, coat=0.5)
    ball_mats = [sc.mat_principled("BallA", _rgb("ball_a", params, "lime"), rough=0.12, metal=0.9),
                 sc.mat_principled("BallB", _rgb("ball_b", params, "cream"), rough=0.05, transmission=1.0, ior=1.5)]
    span = n * 2 * R
    for x in (-span / 2 - 0.5, span / 2 + 0.5):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=top, location=(x, 0, top / 2))
        bpy.context.object.data.materials.append(frame_mat)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=span + 1.0, location=(0, 0, top),
                                        rotation=(0, math.pi / 2, 0))
    bpy.context.object.data.materials.append(frame_mat)
    str_mat = sc.mat_principled("String", (0.9, 0.9, 0.9), rough=0.5)
    pivots = []
    for i in range(n):
        x = (i - (n - 1) / 2) * 2 * R
        piv = bpy.data.objects.new(f"Piv{i}", None)
        scene.collection.objects.link(piv)
        piv.location = (x, 0, top)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=R, segments=40, ring_count=20, location=(x, 0, top - Lstr))
        b = bpy.context.object
        bpy.ops.object.shade_smooth()
        b.data.materials.append(ball_mats[i % 2])
        b.parent = piv
        b.matrix_parent_inverse = piv.matrix_world.inverted()
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=Lstr - R, location=(x, 0, top - (Lstr - R) / 2))
        s = bpy.context.object
        s.data.materials.append(str_mat)
        s.parent = piv
        s.matrix_parent_inverse = piv.matrix_world.inverted()
        pivots.append(piv)
    amp = math.radians(params.get("amp_deg", 38))
    swings = params.get("swings", 2)          # full left+right cycles per loop
    events = []
    for fr in range(N):
        ph = (fr / N) * swings % 1.0
        # first half: left ball swings out and back; second half: right ball
        s = math.sin(2 * math.pi * ph)
        for i, p in enumerate(pivots):
            a = 0.0
            if i == 0 and s < 0:
                a = amp * s           # rotate about Y: negative swings left/out
            if i == n - 1 and s > 0:
                a = amp * s
            p.rotation_euler = (0, -a, 0)
            p.keyframe_insert("rotation_euler", frame=fr)
    T = N / sc.FPS
    for k in range(swings * 2):
        events.append({"t": (k * T / (swings * 2)) % T, "kind": "click", "gain": 1.0})
    for p in pivots:
        sc.set_linear(p)
    sc.three_point(key=1000, fill=280, rim=700)
    sc.camera((0.0, -10.5, 4.2), (0, 0, 1.8), lens=params.get("lens", 30))
    return dedupe(events)


BUILDERS.update({"flip_field": build_flip_field, "cradle_click": build_cradle_click})
