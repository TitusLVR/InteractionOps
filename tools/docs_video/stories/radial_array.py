import math

import bmesh
import bpy
from kit import LIFT, STEEL, activate, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix

META = {"op": "iops.object_radial_array", "title": "Radial Array"}
R1, R2 = 1.6, 1.98           # bolt circle of the source, radius shown by the ring drag
REST = (1.2, -2.6, 0)
TOP = 0.3 + LIFT            # the flange stands on the grid
VIEW = (0.42, 0.22, TOP)        # the flange sits left of the HUD


def scene(rec):
    c = 0.04
    flange = obj_from(lathe([(0.62, -0.3), (2.15 - c, -0.3), (2.15, -0.3 + c), (2.15, -c), (2.15 - c, 0.0),
                             (0.92, 0.0), (0.86, 0.06), (0.86, 0.75 - c), (0.86 - c, 0.75),
                             (0.62 + c, 0.75), (0.62, 0.75 - c)], 96), "Flange", (0.34, 0.40, 0.48, 1), (0, 0, TOP))
    smooth(flange)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.25, radius2=0.25, depth=0.05,
                          matrix=Matrix.Translation((0, 0, 0.025)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.19, radius2=0.19, depth=0.16,
                          matrix=Matrix.Translation((0, 0, 0.13)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.09, radius2=0.075, depth=0.1,
                          matrix=Matrix.Translation((0, 0, 0.26)))
    bolt = obj_from(bm, "Bolt", STEEL)
    smooth(bolt)
    bolt.location = (0, -R1, TOP)
    activate(bolt)
    bpy.context.scene.cursor.location = (0, 0, TOP)
    rec.look(VIEW, 7.6, 28, 42)


def on_circle(rec, r, deg):
    a = math.radians(deg)
    return rec.point((r * math.cos(a), r * math.sin(a), TOP))


def play(rec):
    rec.mouse = list(rec.point(REST))
    rec.step("One bolt, 3D cursor in the center",
             "The selected object is the source. The 3D cursor sets the center and the axis.")
    yield from rec.wait(1.3)
    rec.step("Run Radial Array", "Six copies appear as a live preview. Nothing is created yet.", ["iOps Pie"])
    rec.run("iops.object_radial_array", "iOps Pie › Radial Array")
    yield from rec.wait(1.6)

    rec.step("Set the count", "Every wheel notch adds or removes one copy.", ["Ctrl + Wheel"])
    yield from rec.wheel(6, ctrl=True, after=0.7)

    rec.step("Drag the ring", "Grab the ring between two copies and pull to change the radius. The original stays put.",
             ["LMB drag"])
    deg = -45
    yield from rec.move(on_circle(rec, R1, deg), 0.8)
    yield from rec.press("LMB drag")
    rec.chips[-1][2] = rec.frame + 46
    yield from rec.move(lambda k: on_circle(rec, R1 + (1.25 - R1) * k, deg), 0.6)
    yield from rec.move(lambda k: on_circle(rec, 1.25 + (R2 - 1.25) * k, deg), 0.9)
    yield from rec.release()
    yield from rec.wait(0.5)
    rec.step("Undo inside the tool", "Takes back the last change without leaving the operator.", ["Ctrl + Z"])
    yield from rec.key("Z", "Ctrl + Z", ctrl=True, after=0.9)

    rec.step("Full circle or arc", "W cycles 360 / 180 / 90 / 45 degrees and the arc to the 3D cursor.", ["W"])
    yield from rec.move(rec.point(REST), 0.5)
    yield from rec.key("W", after=0.9)
    yield from rec.key("W", after=0.9)
    yield from rec.key("Z", "Ctrl + Z", ctrl=True, after=0.4)
    yield from rec.key("Z", "Ctrl + Z", ctrl=True, after=0.7)

    rec.step("Skip the slots you do not need", "Click a copy to lock its slot out. Click again to bring it back.",
             ["LMB"])
    for deg in (0, 30):
        yield from rec.move(on_circle(rec, R1, deg), 0.6)
        yield from rec.wait(0.2)
        yield from rec.click(after=0.45)

    rec.step("Apply", "The copies are created under one Empty. Move it and the whole array follows.", ["Enter"])
    yield from rec.move(rec.point(REST), 0.6)
    yield from rec.key("RET", "Enter", after=0.7)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    yield from rec.orbit(75, 2.6)
    yield from rec.wait(1.0)
