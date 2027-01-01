import math

import bmesh
import bpy
from align_between_two import call, panel_on, widget
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix

META = {"op": "iops.object_replace", "title": "Object Replace", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
TOP = 0.16 + LIFT
RIM = 1.45
SIZES = [(0.34, 0.5, 0.75), (0.5, 0.34, 0.5), (0.4, 0.4, 1.0), (0.55, 0.45, 0.6), (0.34, 0.34, 0.8), (0.45, 0.55, 0.5),
         (0.4, 0.5, 0.9), (0.5, 0.4, 0.65)]                 # of the greybox dummies


def scene(rec):
    panel_on(rec)
    c = 0.05
    pad = obj_from(lathe([(0, 0), (1.95, 0), (1.95, 0.16 - c), (1.95 - c, 0.16), (0, 0.16)], 8), "Pad", DARK, (0, 0, LIFT))
    pad.rotation_euler.z = math.radians(22.5)
    smooth(obj_from(lathe([(0.55, 0), (0.75, 0), (0.75, 0.02), (0.55, 0.02)], 64), "Mark", STEEL, (0, 0, TOP)))
    for i, size in enumerate(SIZES):
        a = 2 * math.pi * i / len(SIZES)
        ob = obj_from(box(-0.5, 0.5, -0.5, 0.5, 0, 1), f"Dummy {i}", BODY, (RIM * math.cos(a), RIM * math.sin(a), TOP))
        ob.rotation_euler.z = a - math.pi / 2               # local -Y looks at the center
        ob.scale = size
        ob.select_set(True)

    # the lamp: three parts under one Empty
    root = bpy.data.objects.new("Lamp", None)
    root.empty_display_size = 0.25
    root.location = (2.55, -1.35, LIFT)
    root.rotation_euler.z = math.radians(-30)
    bpy.context.collection.objects.link(root)
    foot = obj_from(lathe([(0, 0), (0.28, 0), (0.28, 0.07), (0.17, 0.12), (0, 0.12)], 32), "Foot", STEEL)
    bm = box(-0.055, 0.055, -0.055, 0.055, 0.12, 1.15)
    box(-0.055, 0.055, -0.4, 0.055, 1.05, 1.15, bm)
    mast = obj_from(bm, "Mast", DARK)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.26, radius2=0.12, depth=0.24,
                          matrix=Matrix.Translation((0, -0.42, 1.08)) @ Matrix.Rotation(math.radians(-35), 4, "X"))
    shade = obj_from(bm, "Shade", ORANGE)
    for ob in (foot, mast, shade):
        ob.parent = root
    bpy.context.view_layer.update()
    smooth(foot)
    smooth(shade)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in bpy.data.objects:
        ob.select_set(ob.name.startswith("Dummy") or ob == foot)
    bpy.context.view_layer.objects.active = foot
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    rec.space.overlay.show_relationship_lines = False
    rec.look((-0.3, -0.05, 0.45), 8.6, -14, 33)


def play(rec):
    rec.mouse = list(rec.point((1.2, -2.5, 0)))
    rec.step("Greybox dummies", "Eight boxes, each with its own turn and size. The lamp is the source: click it last, "
             "so that it is active.")
    yield from rec.wait(1.6)
    rec.step("Swap them", "Every box becomes a copy of the active object. But that is the foot only: the lamp has three "
             "parts under one Empty.")
    call(rec, "object_replace", "iOps Pie › Object Replace")
    yield from rec.wait(1.3)
    rec.step("Use Groups", "Now the whole lamp goes to every place, Empty and all its parts. It still takes the size "
             "of each box.", ["Use Groups"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    yield from rec.move((57, rec.region.height - 660), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.4)
    rec.step("Keep Scale", "Takes the size from the source: no more stretched lamps. The turn still comes from the "
             "boxes.", ["Keep Scale"])
    yield from rec.move((57, rec.region.height - 1017), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.2)
    rec.step("Done", "All lamps look at the middle, as the boxes did. Mode Add would have kept the boxes too.")
    panel_on(rec, False)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-35, 2.4)
    yield from rec.wait(0.8)
