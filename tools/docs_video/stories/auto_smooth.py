import math

import bmesh
import bpy
from align_between_two import select
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, prism
from mathutils import Matrix, Vector

META = {"op": "iops.object_auto_smooth", "title": "Auto Smooth", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
BLUE = (0.42, 0.56, 0.68, 1)
TOP = 0.1 + LIFT
KNOB = (1.55, -0.1)
PUMP = (-2.3, 0.0)


def tidy(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    return bm


def elbow(r=0.2, big=0.55, n=14, m=32):
    """A bend from the floor to the +X side with a flange at each end."""
    bm = bmesh.new()
    rings = []
    for i in range(-1, n + 2):
        a = math.pi * (1 - min(max(i, 0), n) / n / 2)
        out = Vector((math.cos(a), 0, math.sin(a)))
        c = Vector((big, 0, 0.3)) + out * big
        if i < 0:
            c.z = 0
        if i > n:
            c.x += 0.25
        rings.append([bm.verts.new(c + out * (r * math.cos(t)) + Vector((0, r * math.sin(t), 0)))
                      for t in (2 * math.pi * j / m for j in range(m))])
    for a, b in zip(rings, rings[1:]):
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    for m4 in (Matrix.Translation((0, 0, 0.05)),
               Matrix.Translation((big + 0.2, 0, 0.3 + big)) @ Matrix.Rotation(math.pi / 2, 4, "Y")):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=m, radius1=0.32, radius2=0.32, depth=0.1, matrix=m4)
    return bm


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    plate = obj_from(box(-3.0, 2.15, -0.8, 0.8, 0, 0.1), "Plate", DARK, (0, 0, LIFT))
    plate.hide_select = True
    # an imported pump: its custom normals come from a round shape and do not fit
    pump = obj_from(tidy(lathe([(0, 0), (0.5, 0), (0.5, 0.1), (0.36, 0.16), (0.36, 0.75), (0.45, 0.82), (0.45, 1.0),
                                (0.3, 1.16), (0.16, 1.2), (0.16, 1.34), (0, 1.34)], 32)), "Pump", ORANGE, (*PUMP, TOP))
    pump.data.shade_smooth()
    pump.data.normals_split_custom_set_from_vertices(
        [(v.co - Vector((0, 0, 0.6))).normalized()[:] for v in pump.data.vertices])
    obj_from(elbow(), "Elbow", STEEL, (-1.45, 0, TOP))
    bm = prism([(-0.62, 0), (0.62, 0), (0.62, 0.62), (0.42, 0.82), (-0.42, 0.82), (-0.62, 0.62)], -0.5, 0.5)
    for x in (-0.24, 0.24):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.17, radius2=0.17, depth=0.3,
                              matrix=Matrix.Translation((x, 0, 0.9)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=0.24, radius2=0.24, depth=0.16,
                          matrix=Matrix.Translation((0, -0.55, 0.38)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    obj_from(bm, "Valve block", BLUE, (0.28, 0, TOP))
    # a light knob with only ten sides: 36 degrees from face to face
    prof = [(0, 0), (0.16, 0), (0.16, 0.42)]
    prof += [(0.42 * math.sin(a), 0.72 - 0.42 * math.cos(a)) for a in (math.radians(d) for d in range(35, 180, 29))]
    obj_from(tidy(lathe([*prof, (0, 1.14)], 10)), "Knob", BODY, (*KNOB, TOP))
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = bpy.data.objects["Elbow"]
    hide_cursor()
    rec.look((-0.45, 0, 1.25), 7.6, -14, 24)


def tps(rec, x, label):
    """Open the IOPS TPS panel at the top and click the button at `x`. Blender opens it with the button that was
    used last under the pointer."""
    yield from rec.move((720, 1010), 0.7)
    rec.chip("Shift + Mouse 4", 40)
    rec.mods["shift"] = True
    rec.send("BUTTON4MOUSE", "PRESS")
    yield
    rec.send("BUTTON4MOUSE", "RELEASE")
    rec.mods["shift"] = False
    yield from rec.wait(0.6)
    yield from rec.move((x, 1010), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(label, after=0.5)
    yield from rec.key("ESC", "Esc", after=0.2)


def play(rec):
    rec.mouse = list(rec.point((0.6, -1.7, 0)))
    rec.step("Four rough parts", "Select them all. The IOPS TPS panel has buttons for the usual angles.",
             ["A", "Shift + Mouse 4"])
    yield from rec.wait(0.9)
    yield from rec.key("A", after=0.4)
    yield from tps(rec, 1445, "30")
    rec.step("30 degrees for all", "Round faces are smooth, edges sharper than 30 degrees stay crisp.", ["30"])
    yield from rec.wait(1.4)
    rec.step("60 for the knob", "It has ten sides, 36 degrees apart, and is still faceted. The new angle replaces the old "
             "one, nothing piles up.", ["60"])
    yield from select(rec, (KNOB[0], KNOB[1] - 0.3, TOP + 0.75), after=0.3)
    yield from tps(rec, 1060, "60")
    yield from rec.wait(1.0)
    rec.step("The pump still looks wrong", "It was imported with bad custom normals, and no angle repairs them. Clear Custom "
             "Normals takes them off.", ["Clear Custom Normals"])
    yield from select(rec, (PUMP[0], PUMP[1] - 0.36, TOP + 0.5), after=0.3)
    yield from tps(rec, 930, "Clear Custom Normals")
    yield from rec.wait(1.2)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-25, 2.0)
    yield from rec.wait(0.8)
