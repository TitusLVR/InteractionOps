import math

import bmesh
import bpy
from align_between_two import select
from kit import BODY, DARK, LIFT, STEEL, activate, box, hide_cursor, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.curve_subdivide", "title": "Curve Subdivide", "poster": 0.95}
Z = 0.6 + LIFT                          # height of the hose
HOSE = (0.26, 0.46, 0.60, 1)
POINTS = (-1.75, -1.15, 1.15, 1.75)


def rod(bm, r, a, b, axis="X", segments=48):
    """Cylinder between two points on a line along X or Y."""
    a, b = Vector(a), Vector(b)
    rot = Matrix.Rotation(math.pi / 2, 4, "Y" if axis == "X" else "X")
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r, radius2=r, depth=(b - a).length,
                          matrix=Matrix.Translation((a + b) / 2) @ rot)


def hose(name, xs, radius=0.085):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 24
    cu.bevel_depth = radius
    cu.bevel_resolution = 8
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(xs) - 1)
    for i, (p, x) in enumerate(zip(sp.bezier_points, xs)):
        p.handle_left_type = p.handle_right_type = "ALIGNED"
        left = (x - xs[i - 1]) / 3 if i else 0.25
        right = (xs[i + 1] - x) / 3 if i + 1 < len(xs) else 0.25
        p.co, p.handle_left, p.handle_right = (x, 0, 0), (x - left, 0, 0), (x + right, 0, 0)
    ob = bpy.data.objects.new(name, cu)
    ob.color = HOSE
    ob.location.z = Z
    bpy.context.collection.objects.link(ob)
    return ob


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    obj_from(box(-2.5, 2.5, -1.0, 1.0, 0, 0.1), "Plate", DARK, (0, 0, LIFT))
    bm = box(-2.4, -1.85, -0.45, 0.45, 0.1, 1.0)
    box(1.85, 2.4, -0.45, 0.45, 0.1, 1.0, bm)
    obj_from(bm, "Pumps", BODY, (0, 0, LIFT))
    bm = bmesh.new()
    for s in (-1, 1):
        rod(bm, 0.14, (s * 1.85 if s < 0 else 1.7, 0, 0.6), (-1.7 if s < 0 else 1.85, 0, 0.6))
    smooth(obj_from(bm, "Fittings", STEEL, (0, 0, LIFT)))
    bm = bmesh.new()
    rod(bm, 0.2, (0, -1.0, 0.6), (0, 1.0, 0.6), "Y")
    for y in (-0.75, 0.75):
        box(-0.12, 0.12, y - 0.08, y + 0.08, 0.1, 0.5, bm)
    smooth(obj_from(bm, "Cross pipe", STEEL, (0, 0, LIFT)))
    activate(hose("Hose", POINTS))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.curve.select_all(action="SELECT")
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((0.35, 0, 0.55), 6.7, 14, 24)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.6, 0)))
    rec.step("No point where you need it", "The hose runs straight through a pipe, and its span has no control point to "
             "lift.")
    yield from rec.wait(1.5)
    rec.step("Preview the cuts", "The wheel sets the number. Every selected segment gets that many points, which is too "
             "many here.", ["F2", "Wheel"])
    yield from rec.key("F2", after=0.7)
    yield from rec.wheel(2, label="Wheel", every=0.35, after=0.8)
    yield from rec.key("ESC", "Esc", after=0.5)
    rec.step("Cut one span only", "Select the two points on both sides of the pipe. Only the segment between them is cut.",
             ["LMB", "Shift + LMB"])
    yield from select(rec, (POINTS[1], 0, Z))
    yield from select(rec, (POINTS[2], 0, Z), extend=True)
    yield from rec.key("F2", after=0.5)
    rec.step("Scroll and click", "Three cuts: one point to lift, and one on each side to hold the hose in place.",
             ["Wheel", "LMB"])
    yield from rec.wheel(2, label="Wheel", every=0.4, after=0.6)
    yield from rec.move(rec.point((0.5, -0.9, 0.2)), 0.5)
    yield from rec.click(after=0.9)
    rec.step("Use the new point", "The shape did not change with the cut, so now you lift only the middle.", ["G", "Z"])
    yield from select(rec, (0, 0, Z))
    yield from rec.key("G", after=0.1)
    yield from rec.key("Z", after=0.1)
    x, y = rec.mouse
    top = rec.point((0, 0, Z + 0.46))
    yield from rec.move((x, y + top[1] - rec.point((0, 0, Z))[1]), 1.0)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.7)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-28, 2.0)
    yield from rec.wait(0.8)
