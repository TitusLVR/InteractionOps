import math

import bmesh
import bpy
from kit import BODY, DARK, LIFT, activate, box, hide_cursor, obj_from, smooth
from mathutils import Matrix

META = {"op": "iops.curve_spline_type", "title": "Spline Type", "poster": 0.95}
SEAL = (0.26, 0.46, 0.60, 1)
TOP = 0.35 + LIFT
Z = TOP + 0.05
AT = [(-0.95, -0.95), (0.95, -0.95), (-0.95, 0.95), (0.95, 0.95)]
N = 12


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    obj_from(box(-2.05, 2.05, -2.05, 2.05, 0, 0.15), "Plate", DARK, (0, 0, LIFT))
    bm = bmesh.new()
    for x, y in AT:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=0.87, radius2=0.87, depth=0.2,
                              matrix=Matrix.Translation((x, y, 0.25)))
    smooth(obj_from(bm, "Pads", BODY, (0, 0, LIFT)))
    cu = bpy.data.curves.new("Seals", "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 24
    cu.bevel_depth = 0.05
    cu.bevel_resolution = 6
    for cx, cy in AT:
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(N - 1)
        sp.use_cyclic_u = True
        for i, p in enumerate(sp.bezier_points):
            a = 2 * math.pi * i / N
            r, h = (0.76, 0.16) if i % 2 == 0 else (0.46, 0.09)
            c = (cx + r * math.cos(a), cy + r * math.sin(a))
            t = (-math.sin(a) * h, math.cos(a) * h)
            p.handle_left_type = p.handle_right_type = "ALIGNED"
            p.co = (*c, 0)
            p.handle_left = (c[0] - t[0], c[1] - t[1], 0)
            p.handle_right = (c[0] + t[0], c[1] + t[1], 0)
    ob = bpy.data.objects.new("Seals", cu)
    ob.color = SEAL
    ob.location.z = Z
    bpy.context.collection.objects.link(ob)
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.curve.select_all(action="DESELECT")
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((0.75, 0.05, 0.1), 7.7, 0, 52)


def seal(rec, i, seconds=0.7):
    """Click a point of a seal and take all of it with L."""
    yield from rec.move(rec.point((AT[i][0] + 0.76, AT[i][1], Z)), seconds)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)
    yield from rec.key("L", after=0.3)


def play(rec):
    rec.mouse = list(rec.point((0.5, -2.6, 0)))
    rec.step("Four equal seals", "One curve object with four Bezier splines. Three of them get another type.")
    yield from rec.wait(1.0)
    rec.step("F1: Poly", "Select a spline and press F1: straight lines from point to point. The others stay as they are.",
             ["F3", "F1"])
    yield from seal(rec, 0)
    yield from rec.key("F3", after=0.9)
    yield from rec.key("F1", after=1.1)
    rec.step("Use handles", "With A on, every handle becomes a point too. The same F1 now keeps the width of each lobe.",
             ["A", "F1"])
    yield from seal(rec, 1)
    yield from rec.key("F3", after=0.6)
    yield from rec.key("A", after=0.9)
    yield from rec.key("F1", after=1.1)
    rec.step("F3: NURBS", "Run it twice: first Poly, then NURBS. The points now only pull on the line, so the star turns "
             "soft.", ["F1", "F3"])
    yield from seal(rec, 2)
    yield from rec.key("F3", after=0.5)
    yield from rec.key("F1", after=0.7)
    yield from rec.key("F3", after=0.7)
    yield from rec.key("F3", after=1.1)
    rec.step("Same points, four shapes", "Poly and Poly with handles in front, NURBS and the untouched Bezier behind.")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-18, 1.8, zoom=1.22)
    yield from rec.wait(0.9)
