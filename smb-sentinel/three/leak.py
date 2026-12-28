"""The leaking bucket as a real 3D scene: modelled, simulated and path-traced.

    python leak.py out.png [--size 540x960] [--samples 64] [--frame 150]
"""
import argparse, math, os, sys
import numpy as np
import bpy
from mathutils import Vector
from scipy.spatial import cKDTree

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--size", default="540x960"); ap.add_argument("--samples", type=int, default=64); ap.add_argument("--frame", type=int, default=100)
o = ap.parse_args(); W, H = map(int, o.size.split("x"))
R0, R1, HT, r = .82, 1.12, 2.35, .075                         # bucket radii and height, ball radius
SPOUT = np.array([0, 0, 3.42])
HOLES = [(math.radians(a), z) for a, z in ((-142, 1.12), (-40, .82), (-98, .42))]
HR = .17
rad = lambda z: R0 + (R1 - R0) * z / HT


def simulate(frames):
    g = np.random.default_rng(3); pts = []
    for z in np.arange(.1, 1.75, 2.05 * r):
        for x in np.arange(-1.1, 1.1, 2.05 * r):
            for y in np.arange(-1.1, 1.1, 2.05 * r):
                if math.hypot(x, y) < rad(z) - r * 1.1: pts.append((x + g.normal(0, .004), y + g.normal(0, .004), z))
    P = np.array(pts); V = np.zeros_like(P); inside = np.ones(len(P), bool); sub = 5; dt = 1 / (60 * sub)
    hd = [(np.array([math.cos(a), math.sin(a)]), a, z) for a, z in HOLES]
    for f in range(-60, frames):
        if f > 0:
            if f % 2 == 0:                                        # three abreast fills the mouth without overlap
                n = 3; q = g.uniform(0, 6.28) + np.arange(3) * 2.094
                P = np.vstack([P, SPOUT + np.c_[.088 * np.cos(q), .088 * np.sin(q), g.uniform(-.02, .02, n)]]); V = np.vstack([V, np.c_[g.normal(0, .05, (n, 2)), g.uniform(-4.7, -4.5, n)]]); inside = np.r_[inside, np.ones(n, bool)]
        for _ in range(sub):
            V[:, 2] -= 9.8 * dt
            if f >= -12:                                          # weight above pushes whatever sits near a hole out through it
                for u, a, z in hd:
                    to = np.array([*(u * (rad(z) + .1)), z]) - P; L = np.linalg.norm(to, axis=1); near = inside & (L < .42); V[near] += to[near] / L[near, None] * 34 * dt
            pre = np.linalg.norm(V, axis=1); old = P.copy(); P = P + V * dt
            for _ in range(4):
                ij = cKDTree(P).query_pairs(2 * r, output_type="ndarray")
                if len(ij):
                    d = P[ij[:, 0]] - P[ij[:, 1]]; L = np.linalg.norm(d, axis=1) + 1e-9; c = (d / L[:, None]) * ((2 * r - L) * .42)[:, None]
                    cnt = np.bincount(ij.ravel(), minlength=len(P)); k = 1 / np.maximum(1, cnt * .45)
                    np.add.at(P, ij[:, 0], c * k[ij[:, 0], None]); np.add.at(P, ij[:, 1], -c * k[ij[:, 1], None])
                q = np.hypot(P[:, 0], P[:, 1]) + 1e-9; R = rad(P[:, 2]); ground = np.where(inside, .06 + r, r); P[:, 2] = np.maximum(P[:, 2], ground)
                gate = np.zeros(len(P), bool)
                if f >= -12:
                    for u, a, z in hd:
                        side = np.abs(P[:, 0] * -u[1] + P[:, 1] * u[0]); front = P[:, 0] * u[0] + P[:, 1] * u[1] > 0
                        gate |= front & (np.hypot(side, P[:, 2] - z) < HR - r * .55)
                hit = inside & ~gate & (q > R - r) & (P[:, 2] < HT); P[hit, :2] *= ((R - r) / q)[hit, None]
                hit = ~inside & (q < R + r + .03) & (P[:, 2] < HT); P[hit, :2] *= ((R + r + .03) / q)[hit, None]
            V = (P - old) / dt; sp = np.linalg.norm(V, axis=1); V *= np.minimum(1, (pre * 1.0 + .02) / np.maximum(sp, 1e-6))[:, None]; V[:, 2] = np.minimum(V[:, 2], np.where(inside, .35, 1.2))   # contacts never add energy; V[inside & (P[:, 2] < 1.7)] *= .985
            q = np.hypot(P[:, 0], P[:, 1]); out = inside & (q > rad(P[:, 2]) + .01) & (P[:, 2] < HT)
            if out.any():
                n = P[out, :2] / q[out, None]; V[out, :2] = n * g.uniform(1.5, 2.3, out.sum())[:, None]; V[out, 2] = g.uniform(-.1, .5, out.sum()); inside[out] = False
            fl = ~inside & (P[:, 2] <= r + .004); V[fl, 2] = np.abs(V[fl, 2]) * .0 + g.uniform(0, .5, fl.sum()) * (sp[fl] > 3); V[fl, :2] *= .992
    return P


def mat(name, color, rough=.4, metal=0., coat=0., **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    lin = [((c / 255) / 12.92 if c / 255 <= .04045 else ((c / 255 + .055) / 1.055) ** 2.4) for c in color]
    b.inputs["Base Color"].default_value = (*lin, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    for k, x in kw.items(): b.inputs[k.replace("_", " ")].default_value = x
    return m


def obj(name, me, m, parent=None):
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); me.materials.clear(); me.materials.append(m); return ob


def lathe(name, prof, m, n=128, loc=(0, 0, 0), rot=(0, 0, 0), closed=False):
    k = len(prof); vs = [(a * math.cos(2 * math.pi * i / n), a * math.sin(2 * math.pi * i / n), z) for i in range(n) for a, z in prof]
    fs = [(i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(n) for j in range(k if closed else k - 1)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.validate(); me.update(); me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(38))
    ob = obj(name, me, m); ob.location = loc; ob.rotation_euler = rot; return ob


def tube(name, pts, rad_, m, kind="BEZIER", caps=True):
    c = bpy.data.curves.new(name, "CURVE"); c.dimensions = "3D"; c.bevel_depth = rad_; c.bevel_resolution = 12; c.resolution_u = 32; c.use_fill_caps = caps
    s = c.splines.new("BEZIER"); s.bezier_points.add(len(pts) - 1)
    for b, (co, hl, hr) in zip(s.bezier_points, pts): b.co, b.handle_left, b.handle_right = co, hl, hr
    ob = bpy.data.objects.new(name, c); bpy.context.collection.objects.link(ob); c.materials.append(m); return ob


bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
navy = mat("enamel", (16, 32, 58), .32, 0, .6, Coat_Roughness=.12); inner = navy
chrome = mat("steel", (205, 208, 212), .16, 1.0); brass = mat("brass", (222, 160, 78), .24, 1.0)
amber = mat("amber", (245, 150, 32), .18, 0, 1.0, Coat_Roughness=.05, Subsurface_Weight=.25, Subsurface_Scale=.06)
cream = mat("paper", (240, 235, 222), .75)

# seamless studio floor
prof = [(-9, 0)] + [(6, 0)] + [(6 + 3 * math.sin(a), 3 - 3 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 24)[1:]] + [(9, 14)]
vs = [(x, y, z) for y, z in prof for x in (-16, 16)]; me = bpy.data.meshes.new("floor"); me.from_pydata(vs, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]); me.shade_smooth(); obj("floor", me, cream)

# bucket: one closed wall with a rolled rim, then real holes cut through it
t = .035; pr = [(0.001, .02), (R0 - .03, .02), (R0, .0), (R0 + .012, .03)] + [(rad(z) + t / 2, z) for z in (.10, .11, .9, HT - .06)]
roll = [(R1 + .035 + .045 * math.cos(a), HT + .045 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi, 14)]
pr += roll + [(rad(z) - t / 2, z) for z in (HT - .04, .9, .10)] + [(R0 - .06, .06), (0.001, .06)]
bucket = lathe("bucket", pr, navy, 192)
for a, z in HOLES:
    me = bpy.data.meshes.new("cut"); n = 48; vs = [(HR * math.cos(2 * math.pi * i / n), HR * math.sin(2 * math.pi * i / n), s) for s in (-.3, .3) for i in range(n)]
    me.from_pydata(vs, [], [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]); c = obj("cut", me, navy)
    d = Vector((math.cos(a), math.sin(a), 0)); c.location = d * rad(z) + Vector((0, 0, z)); c.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); c.hide_render = True
    b = bucket.modifiers.new("hole", "BOOLEAN"); b.object = c; b.operation = "DIFFERENCE"; b.solver = "EXACT"
    ring = lathe("grommet", [(HR + .028 * math.cos(q) + .006, .028 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 17)[:-1]], chrome, 64, d * (rad(z) + .02) + Vector((0, 0, z)), c.rotation_euler, True)
bv = bucket.modifiers.new("soft", "BEVEL"); bv.width = .006; bv.segments = 2; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(50)
# bail handle resting back, with ears
for s in (-1, 1): lathe("ear", [(0.001, .07), (.05, .07), (.085, .05), (.095, 0)], chrome, 48, (s * (rad(HT - .28) + .01), 0, HT - .28), (0, s * math.pi / 2, 0))
arc = [(1.17 * math.cos(a), .92 * math.sin(a), HT - .28 - .62 * math.sin(a)) for a in np.linspace(0, math.pi, 9)]
c = bpy.data.curves.new("bail", "CURVE"); c.dimensions = "3D"; c.bevel_depth = .022; c.bevel_resolution = 8; s = c.splines.new("NURBS"); s.points.add(8); s.use_endpoint_u = True; s.order_u = 4
for q, a in zip(s.points, arc): q.co = (*a, 1)
ob = bpy.data.objects.new("bail", c); bpy.context.collection.objects.link(ob); c.materials.append(chrome)

# tap: horizontal body, valve, cross handle, swept spout with an aerator
y0 = 4.12
tube("spout", [((-4.5, 0, y0), (-5, 0, y0), (-3, 0, y0)), ((-.62, 0, y0), (-1, 0, y0), (-.18, 0, y0)), ((0, 0, y0 - .55), (0, 0, y0 - .12), (0, 0, y0 - .7))], .19, chrome)
lathe("aerator", [(.16, -.20), (.215, -.20), (.235, -.18), (.235, .0), (.215, .02), (.19, .03)], chrome, 96, (0, 0, y0 - .52)); lathe("mouth", [(0.001, 0), (.165, 0)], mat("dark", (20, 22, 26), .6), 48, (0, 0, y0 - .70))
vx = -1.25
lathe("valve", [(.0, -.34), (.2, -.33), (.27, -.27), (.29, -.1), (.29, .12), (.25, .22), (.2, .27), (.2, .33), (.235, .35), (.235, .43), (.2, .45), (.1, .47), (.075, .5), (.075, .66)], chrome, 96, (vx, 0, y0))
for s in (-1, 1): lathe("collar", [(.19, -.05), (.235, -.04), (.245, 0), (.235, .04), (.19, .05)], chrome, 96, (vx + s * .36, 0, y0), (0, math.pi / 2, 0))
hz = y0 + .70
lathe("hub", [(.0, -.07), (.1, -.07), (.13, -.04), (.13, .05), (.1, .085), (0.001, .1)], brass, 64, (vx, 0, hz))
for k in range(4):
    a = math.radians(24 + 90 * k); d = Vector((math.cos(a), math.sin(a), 0))
    lathe("spoke", [(.05, 0), (.045, .2), (.052, .3), (.085, .36), (.1, .42), (.085, .48), (.04, .515), (0.001, .52)], brass, 48, (vx, 0, hz), d.to_track_quat("Z", "Y").to_euler())

# balls
P = simulate(o.frame); print("balls", len(P), "on floor", int((P[:, 2] < .1).sum()), "strays", int(((P[:, 2] > HT + .3) & (np.hypot(P[:, 0], P[:, 1]) > .35)).sum()))
bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=r, location=(0, 0, -50)); b0 = bpy.context.object; b0.data.shade_smooth(); b0.data.materials.append(amber)
for q in P[np.abs(P[:, 0]) < 7]:
    ob = bpy.data.objects.new("ball", b0.data); ob.location = q; bpy.context.collection.objects.link(ob)


def area(loc, target, size, power, color=(1, 1, 1), sy=None):
    l = bpy.data.lights.new("a", "AREA"); l.energy = power; l.size = size; l.color = color
    if sy: l.shape = "RECTANGLE"; l.size_y = sy
    ob = bpy.data.objects.new("a", l); ob.location = loc; ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); bpy.context.collection.objects.link(ob)


area((-5, -4.5, 7), (0, 0, 1.5), 3.5, 620, (1, .96, .9)); area((5.5, -2, 4), (0, 0, 2), 1.2, 210, (.86, .93, 1), 5); area((0, 3.5, 8), (0, 0, 2), 5, 260)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.93, .92, .9, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .62
cam = bpy.data.cameras.new("c"); cam.lens = 70; cam.sensor_fit = "VERTICAL"; cam.sensor_height = 36; co = bpy.data.objects.new("c", cam); bpy.context.collection.objects.link(co); sc.camera = co
co.location = (0.35, -15.2, 5.0); co.rotation_euler = (Vector((0, 0, 2.95)) - co.location).to_track_quat("-Z", "Y").to_euler()
cam.dof.use_dof = True; cam.dof.focus_distance = 14.4; cam.dof.aperture_fstop = 1.4
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = o.samples; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6
sc.render.resolution_x, sc.render.resolution_y = W, H; sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.exposure = .22; sc.render.filepath = os.path.abspath(o.out); sc.render.image_settings.file_format = "PNG"
import time; T = time.time(); bpy.ops.render.render(write_still=True); print("render %.0fs" % (time.time() - T))
