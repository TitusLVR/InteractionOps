import math

import bmesh
import bpy
from align_between_two import along_y, select
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.view3d_maya_isolate", "title": "Maya Isolate", "poster": 0.53}
ORANGE = (0.85, 0.52, 0.25, 1)
AXIS = Vector((0, 0, 1.3 + LIFT))       # the axis of the fan runs along Y through this point
BLADES, PER = 7, 3
LABEL = "F3 › IOPS Maya Isolate"


def wheel(bm):
    """Hub with twisted blades, one connected piece."""
    n = BLADES * PER
    rows = [[bm.verts.new((r * math.sin(a), y, r * math.cos(a))) for a in (2 * math.pi * i / n for i in range(n))]
            for r, y in ((0.14, -0.24), (0.24, -0.17), (0.24, 0.17))]
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    sides = []
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
            if a is rows[1] and i % PER == 0:
                sides.append((f, 2 * math.pi * (i + 0.5) / n))
    for f, a in sides:
        out = Vector((math.sin(a), 0, math.cos(a)))
        side = out.cross(Vector((0, 1, 0)))
        for k, (r, wide, deg) in enumerate(((0.34, 0.14, 52), (0.6, 0.21, 62), (0.88, 0.25, 70))):
            f = bmesh.ops.extrude_discrete_faces(bm, faces=[f])["faces"][0]
            c = math.radians(deg)
            along = Vector((0, 1, 0)) * math.cos(c) + side * math.sin(c)
            thick = Vector((0, 1, 0)) * -math.sin(c) + side * math.cos(c)
            mid = f.calc_center_median()
            for v in f.verts:
                d = v.co - mid
                v.co = (out * r + along * math.copysign(wide, d.y)
                        + thick * math.copysign(0.02, d.dot(side)))


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    obj_from(box(-1.35, 1.35, -0.85, 2.3, 0, 0.12), "Skid", DARK, (0, 0, LIFT))
    bm = along_y([(0.98, -0.3), (1.1, -0.3), (1.1, 0.3), (0.98, 0.3)], 56)
    wheel(bm)
    for r in (0.3, 0.52, 0.74, 0.96):
        ring = along_y([(r, -0.37), (r + 0.022, -0.37), (r + 0.022, -0.345), (r, -0.345)], 48)
        me = bpy.data.meshes.new("tmp")
        ring.to_mesh(me)
        bm.from_mesh(me)
        ring.free()
    for i in range(6):
        a = math.radians(60 * i + 30)
        old = set(bm.verts)
        box(0.3, 1.05, -0.345, -0.3, -0.018, 0.018, bm)
        bmesh.ops.rotate(bm, verts=[v for v in bm.verts if v not in old], matrix=Matrix.Rotation(a, 3, "Y"))
    for s in (-1, 1):
        prism([(s * 0.95, -1.18), (s * 0.45, -1.18), (s * 0.5, -0.93), (s * 0.85, -0.66)], -0.25, 0.25, bm=bm)
    fan = obj_from(bm, "Fan", BODY, AXIS)
    smooth(fan)
    prof = [(0, 0.42), (0.1, 0.42), (0.1, 0.7), (0.42, 0.7), (0.42, 0.86)]
    for i in range(6):                  # cooling ribs
        y = 0.86 + 0.14 * i
        prof += [(0.56, y), (0.56, y + 0.06), (0.47, y + 0.06), (0.47, y + 0.14)]
    prof += [(0.5, 1.7), (0.5, 1.95), (0.42, 2.05), (0, 2.05)]
    bm = along_y(prof, 48)
    box(-0.3, -0.18, 0.8, 1.9, -1.18, -0.4, bm)
    box(0.18, 0.3, 0.8, 1.9, -1.18, -0.4, bm)
    box(-0.2, 0.2, 1.0, 1.5, 0.45, 0.72, bm)
    smooth(obj_from(bm, "Motor", ORANGE, AXIS))
    for z in (0.5, 0.95):               # a rail in front of the fan
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.045, radius2=0.045, depth=2.5,
                              matrix=Matrix.Rotation(math.pi / 2, 4, "Y"))
        smooth(obj_from(bm, f"Rail {z}", STEEL, (0, -0.7, z + LIFT)))
    bm = box(-1.24, -1.16, -0.74, -0.66, 0.12, 1.0)
    box(1.16, 1.24, -0.74, -0.66, 0.12, 1.0, bm)
    obj_from(bm, "Posts", STEEL, (0, 0, LIFT))
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    rec.look((0.2, 0.3, 0.98), 6.8, -40, 16)


def isolate(rec):
    rec.chip(LABEL, 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.iops.view3d_maya_isolate("INVOKE_DEFAULT", True)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.9, 0)))
    rec.step("Something is in the way", "The motor sits behind the fan. Select it and isolate it.", ["LMB"])
    yield from rec.wait(0.7)
    yield from select(rec, AXIS + Vector((-0.38, 1.85, 0.3)), after=0.4)
    isolate(rec)
    rec.step("Only the motor", "Everything else is gone, and the view stays where it was. Run it again to go back.",
             ["Maya Isolate"])
    yield from rec.wait(1.5)
    isolate(rec)
    yield from rec.wait(0.9)
    rec.step("A piece of one mesh", "Guard, ring and wheel are one object. In Edit Mode, point at the wheel between the "
             "bars and press L.", ["Tab", "L"])
    a = math.radians(360 / BLADES * 1 + 8)
    yield from select(rec, AXIS + Vector((0.55, -0.3, 0.88)), after=0.2)
    yield from rec.key("TAB", "Tab", after=0.3)
    yield from rec.key("THREE", "3", after=0.2)
    yield from rec.move(rec.point(AXIS + Vector((0.63 * math.sin(a), -0.05, 0.63 * math.cos(a)))), 0.7)
    yield from rec.wait(0.2)
    yield from rec.key("L", after=0.8)
    isolate(rec)
    rec.step("The rest of the mesh hides too", "The guard, the ring and all other objects are out of the way.",
             ["Maya Isolate"])
    yield from rec.wait(1.4)
    rec.step("Work on it freely", "For example, pull the nose of the hub out. No guard to click through.", ["E"])
    nose = AXIS + Vector((0, -0.24, 0))
    yield from select(rec, nose, after=0.3)
    yield from rec.key("E", after=0.1)
    x, y = rec.point(nose)
    x1, y1 = rec.point(nose + Vector((0, -0.3, 0)))
    yield from rec.move((x1, y1), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.6)
    rec.step("Bring everything back", "Run it again: the hidden faces return, and so do the other objects. The longer "
             "hub stays.", ["Maya Isolate"])
    isolate(rec)
    yield from rec.wait(1.4)
    yield from rec.key("TAB", "Tab", after=0.1)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(28, 1.8)
    yield from rec.wait(0.8)
