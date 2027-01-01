import math

import bmesh
import bpy
from easy_mod_array_curve import paint
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.modifier_easy_array_caps", "title": "Easy Mod: Array Caps", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
STEP = 0.24                             # length of one hose segment
KIT = Vector((-0.55, -1.35, 0.27 + LIFT))
A, B = Vector((-1.5, 0.3, 0.95)), Vector((1.75, 0.3, 1.35))       # the sockets


def along_x(profile, x, segments=36):
    """Closed (r, x) profile turned around the X axis."""
    bm = lathe([(r, t + x) for r, t in profile], segments)
    bm.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
    return bm


def part(name, profile, x, color):
    """One piece of the hose, its origin in the middle of it."""
    ob = obj_from(along_x(profile, 0), name, color, KIT + Vector((x, 0, 0)))
    paint(ob, STEEL, ORANGE)                                # the caps are matched by slot
    for f in ob.data.polygons:
        f.material_index = 0 if color == STEEL else 1
    smooth(ob, 50)
    return ob


def scene(rec):
    bm = box(-2.3, -1.5, -0.1, 0.7, 0, 1.35)
    box(1.75, 2.5, -0.1, 0.7, 0, 1.75, bm)
    paint(obj_from(bm, "Cabinets", BODY, (0, 0, LIFT)), BODY)
    for name, c, s in (("Socket A", A, 1), ("Socket B", B, -1)):
        ob = obj_from(along_x([(0.1, -0.02), (0.3, -0.02), (0.3, 0.05), (0.1, 0.05)], 0), name, DARK, c)
        paint(ob, DARK)
        ob.rotation_euler.z = 0 if s > 0 else math.pi
        smooth(ob)
    h = STEP / 2
    n = 4
    ring = []
    for i in range(2 * n + 1):
        ring.append((0.2 if i % 2 else 0.155, -h + STEP * i / (2 * n)))
    hose = part("Hose", ring + [(0.13, h), (0.13, 0), (0.13, -h)], 0, STEEL)
    cap = 0.2
    plug = [(0.17, -cap), (0.27, -cap), (0.27, -0.02), (0.2, 0.06), (0.2, cap), (0.13, cap), (0.13, 0), (0.13, -cap)]
    start = part("Plug", plug, -h - cap, ORANGE)
    end = part("Nut", [(r, -x) for r, x in reversed(plug)], h + cap, ORANGE)

    cu = bpy.data.curves.new("Path", "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 24
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(1)
    for p, co, left, right in ((sp.bezier_points[0], A, -0.8, 1.5), (sp.bezier_points[1], B, -1.5, 0.8)):
        p.handle_left_type = p.handle_right_type = "ALIGNED"
        p.co = co
        p.handle_left, p.handle_right = co + Vector((left, 0, 0)), co + Vector((right, 0, 0))
    sp.bezier_points.add(1)
    a, m, b = sp.bezier_points
    b.handle_left_type = b.handle_right_type = m.handle_left_type = m.handle_right_type = "ALIGNED"
    b.co, b.handle_left, b.handle_right = B, B - Vector((0.9, 0, 0)), B + Vector((0.5, 0, 0))
    a.handle_right = A + Vector((0.9, 0, 0))
    mid = Vector((0.1, -0.1, 0.55))
    m.co, m.handle_left, m.handle_right = mid, mid - Vector((0.6, 0, 0.0)), mid + Vector((0.6, 0, 0.0))
    path = bpy.data.objects.new("Path", cu)
    bpy.context.collection.objects.link(path)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (start, end, path, hose):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = hose
    hide_cursor()
    rec.space.shading.color_type = "MATERIAL"
    rec.look((0.75, -0.2, 0.75), 7.6, -14, 24)


def play(rec):
    rec.mouse = list(rec.point((0.8, -2.0, 0)))
    rec.step("Plug, segment, plug", "Select both ends and a curve if you have one. The middle piece is the active "
             "object.")
    yield from rec.wait(1.5)
    rec.step("Place the cap origins", "X puts them one segment away on both sides, so that the ends will fit. Y and Z "
             "do it along the other axes.", ["X"])
    rec.run("iops.modifier_easy_array_caps", "iOps Pie › Easy Array Caps")
    yield from rec.wait(1.0)
    yield from rec.key("X", after=1.0)
    rec.step("Add the array", "A adds the modifier with both caps filled in. F would swap the two ends.", ["A"])
    yield from rec.key("A", after=1.1)
    rec.step("Set the count", "The end cap moves along. The cap objects stay where they are, as the source.",
             ["Numpad +", "Numpad -"])
    for _ in range(4):
        yield from rec.key("NUMPAD_PLUS", "Numpad +", after=0.22)
    yield from rec.wait(0.7)
    rec.step("Bend it along the curve", "C adds a Curve modifier and fits the array to the length of the curve. No more "
             "counting.", ["C"])
    yield from rec.key("C", after=1.7)
    rec.step("Apply", "Both ends sit in their sockets. Change the curve, and the hose follows.", ["Enter"])
    yield from rec.key("RET", "Enter", after=0.6)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    yield from rec.orbit(38, 2.4)
    yield from rec.wait(0.8)
