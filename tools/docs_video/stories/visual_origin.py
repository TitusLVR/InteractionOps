import math

import bmesh
import bpy
from kit import BODY, LIFT, activate, box, hide_cursor, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_visual_origin", "title": "Visual Origin", "poster": 0.5}
ORANGE = (0.85, 0.52, 0.25, 1)
TOP = 0.95                              # height of the body
OPEN = 38                               # how far the lid stands open at the start
PLACE = Matrix.Translation((-0.35, 0.25, LIFT)) @ Matrix.Rotation(math.radians(24), 4, "Z")
HINGE = PLACE @ Matrix.Translation((0, 0.65, TOP))      # X is the hinge axis, the lid reaches to -Y
LID = HINGE @ Matrix.Rotation(math.radians(-OPEN), 4, "X")


def baked(bm, name, color, matrix):
    """An object whose transform was applied: the vertices hold the place, the origin is at the world center."""
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    ob = obj_from(bm, name, color)
    smooth(ob)
    return ob


def scene(rec):
    # a tub with walls
    bm = bmesh.new()
    box(-1.0, 1.0, -0.65, 0.65, 0, 0.08, bm)
    for x in (-1.0, 0.92):
        box(x, x + 0.08, -0.65, 0.65, 0.08, TOP, bm)
    for y in (-0.65, 0.57):
        box(-0.92, 0.92, y, y + 0.08, 0.08, TOP, bm)
    box(-0.12, 0.12, -0.71, -0.65, 0.67, 0.85, bm)
    baked(bm, "Body", BODY, PLACE)
    # the lid, its hinge edge is the local X axis
    bm = prism([(0, 0), (0, 0.16), (-0.08, 0.24), (-1.22, 0.24), (-1.3, 0.16), (-1.3, 0)], -1.0, 1.0)
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
    lid = baked(bm, "Lid", (0.50, 0.56, 0.64, 1), LID)
    bm = bmesh.new()
    for x in (-0.38, 0.3):
        box(x, x + 0.08, -0.95, -0.87, 0.24, 0.38, bm)
    box(-0.38, 0.38, -0.96, -0.86, 0.38, 0.47, bm)
    handle = baked(bm, "Handle", ORANGE, LID)
    bm = bmesh.new()                    # a latch that closes around the lug of the body
    for x in (-0.2, 0.14):
        box(x, x + 0.06, -1.36, -1.3, -0.3, 0.1, bm)
    box(-0.2, 0.2, -1.36, -1.3, -0.36, -0.3, bm)
    box(-0.2, 0.2, -1.36, -1.3, 0.1, 0.15, bm)
    latch = baked(bm, "Latch", ORANGE, LID)
    activate(latch)
    handle.select_set(True)
    lid.select_set(True)
    lid.show_axis = True
    hide_cursor()
    rec.look((0.3, 0.1, 0.98), 6.7, -14, 22)


def turn(rec, a, b, seconds):
    """Open or close the lid around its own X axis, its parts go with it."""
    lid, *parts = (bpy.data.objects[n] for n in ("Lid", "Handle", "Latch"))
    n = round(seconds * 30)
    base = lid.matrix_world.copy()
    rest = [ob.matrix_world.copy() for ob in parts]
    for i in range(1, n + 1):
        k = i / n
        k = k * k * (3 - 2 * k)
        rot = base @ Matrix.Rotation(math.radians((b - a) * k), 4, "X") @ base.inverted()
        lid.matrix_world = rot @ base
        for ob, m in zip(parts, rest):
            ob.matrix_world = rot @ m
        yield


def play(rec):
    rec.mouse = list(rec.point((0.7, -1.8, 0)))
    rec.step("The origin is far away", "The transforms of the lid and its parts were applied. All origins are at the "
             "world center, so the lid cannot swing.")
    yield from rec.wait(1.9)
    rec.step("A cage of points", "It appears around the active object, here the latch. The point nearest to the mouse "
             "lights up.", ["iOps Pie"])
    rec.run("iops.object_visual_origin", "iOps Pie › Visual Origin")
    yield from rec.wait(1.3)
    rec.step("Another object", "Shift + LMB moves the cage to the lid, F1 would take the whole selection. It is loose: "
             "the rotation of the lid was applied.", ["Shift + LMB", "F1"])
    yield from rec.move(rec.point(LID @ Vector((-0.6, -0.6, 0.24))), 0.8)
    yield from rec.wait(0.3)
    rec.mods["shift"] = True
    yield from rec.click("Shift + LMB", after=0.1)
    rec.mods["shift"] = False
    yield from rec.wait(1.0)
    rec.step("Fit the cage to the shape", "F4 finds the tilt from the geometry.", ["F4"])
    yield from rec.key("F4", after=1.2)
    rec.step("Click the hinge", "The origin of all three goes to this point, and the axes of the lid turn to the "
             "cage. Nothing moves.", ["LMB"])
    yield from rec.move(rec.point(LID @ Vector((0, 0, 0))), 0.9)
    yield from rec.wait(0.5)
    yield from rec.click(after=1.3)
    rec.step("Ready to swing", "The lid turns around its own X axis and closes exactly.")
    yield from turn(rec, 0, OPEN, 0.9)
    yield from rec.wait(0.6)
    yield from turn(rec, 0, -75, 1.4)
    yield from rec.wait(0.3)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-22, 1.8)
    yield from rec.wait(0.8)
