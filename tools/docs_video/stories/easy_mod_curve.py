import bmesh
import bpy
from align_between_two import call, panel_on, select, widget
from kit import BODY, DARK, LIFT, box, hide_cursor, obj_from
from kitbash_grid import pick
from mathutils import Vector

META = {"op": "iops.modifier_easy_curve", "title": "Easy Mod: Curve", "poster": 0.95}
ORANGE = (0.85, 0.52, 0.25, 1)
H, W = 0.95, 0.2                        # the duct as it was modeled: upright, half width
IN = Vector((-0.75, 0.35, 0.95 + LIFT))
OUT_A = Vector((1.1, 0.35, 1.45 + LIFT))
OUT_B = Vector((1.1, -0.95, 0.62 + LIFT))
MID_B = (IN + OUT_B) / 2


def path(name, points, radii):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 32
    cu.twist_mode = "Z_UP"
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for p, (co, h), r in zip(sp.bezier_points, points, radii):
        p.handle_left_type = p.handle_right_type = "ALIGNED"
        p.co, p.handle_left, p.handle_right, p.radius = co, co - Vector(h), co + Vector(h), r
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    return ob


def scene(rec):
    panel_on(rec)
    bpy.context.preferences.view.show_tooltips = False
    bm = box(-1.75, IN.x, -0.2, 0.9, 0, 1.4)
    box(IN.x, IN.x + 0.05, IN.y - 0.26, IN.y + 0.26, IN.z - LIFT - 0.26, IN.z - LIFT + 0.26, bm)
    obj_from(bm, "Fan", BODY, (0, 0, LIFT))
    for name, c, top in (("Hood A", OUT_A, 1.95), ("Hood B", OUT_B, 1.1)):
        z = c.z - LIFT
        bm = box(c.x + 0.05, c.x + 0.75, c.y - 0.5, c.y + 0.5, 0, top)
        box(c.x, c.x + 0.05, c.y - 0.42, c.y + 0.42, z - 0.42, z + 0.42, bm)
        obj_from(bm, name, DARK, (0, 0, LIFT))

    # a square duct with a rib every few loops
    n = 44
    bm = bmesh.new()
    rings = []
    for i in range(n + 1):
        w = W + (0.025 if i % 4 == 0 or i % 4 == 1 and i < n else 0)
        rings.append([bm.verts.new((x * w, y * w, H * i / n)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    duct = obj_from(bm, "Duct", ORANGE, (-0.35, -1.35, LIFT))
    first = path("Path A", ((IN, (0.55, 0, 0)), (OUT_A, (0.55, 0, 0))), (1, 1.7))
    path("Path B", ((IN, (0.7, 0, 0)), (OUT_B, (0.7, 0, 0))), (1, 1.7))
    bpy.ops.object.select_all(action="DESELECT")
    first.select_set(True)
    duct.select_set(True)
    bpy.context.view_layer.objects.active = duct
    hide_cursor()
    rec.look((-0.5, -0.2, 0.75), 7.4, -18, 24)


def play(rec):
    rec.mouse = list(rec.point((0.9, -2.0, 0)))
    rec.step("A duct and a path", "The duct was modeled upright. Select it together with the curve.")
    yield from rec.wait(1.4)
    rec.step("One click", "The duct moves to the start of the curve and gets a Curve modifier. The mesh runs along X by "
             "default, which is wrong for this one.")
    call(rec, "modifier_easy_curve", "iOps Pie › Easy Curve")
    yield from rec.wait(1.4)
    rec.step("Deformation Axis", "Set it to Z, the length of this duct. Now it bends along the path and fills all of it.",
             ["Deformation Axis"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    yield from pick(rec, (450, rec.region.height - 930), (0, 201), after=1.2)
    rec.step("Curve radius", "The curve is thicker at its far end, so the duct widens to fit the hood. Use Curve Radius "
             "turns that off and on.", ["Use Curve Radius"])
    radius = (294, rec.region.height - 784)
    yield from rec.move(radius, 0.6)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.9)
    yield from rec.click(after=0.9)

    rec.step("Another path", "Select the duct and a second curve, and run it again. The same modifier now uses the new "
             "path.", ["LMB", "Shift + LMB"])
    panel_on(rec, False)
    yield from select(rec, (0.17, 0.35, 1.25 + LIFT))
    yield from select(rec, MID_B, extend=True)
    call(rec, "modifier_easy_curve", "iOps Pie › Easy Curve", curve_modifier_axis="POS_Z")     # a menu remembers it
    yield from rec.wait(1.2)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    yield from rec.orbit(24, 2.2)
    yield from rec.wait(0.8)
