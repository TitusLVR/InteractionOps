import math

import bmesh
import bpy
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_aligner", "title": "Object Aligner: whole objects", "poster": 0.93}
ORANGE = (0.85, 0.52, 0.25, 1)
# place of every console: x, y, turn, scale
REF = (-1.85, -0.85, 0, (1, 1, 1))
TARGETS = [(-1.15, 1.25, 48, (1, 1, 1)), (0.75, 1.3, -32, (0.7, 0.7, 0.7)), (0.25, -0.95, 14, (1.5, 0.85, 1))]
SIDE = [(-0.4, 0), (0.4, 0), (0.4, 1.0), (0.1, 1.0), (-0.4, 0.6)]      # profile, the front looks to -Y
DESK = Matrix.Translation((0, -0.15, 0.8)) @ Matrix.Rotation(math.atan2(0.4, 0.5), 4, "X")      # the slanted desk


def place(x, y, deg, scale):
    return Matrix.LocRotScale(Vector((x, y, LIFT)), Matrix.Rotation(math.radians(deg), 3, "Z"), Vector(scale))


def scene(rec):
    for i, spec in enumerate([REF] + TARGETS):
        bm = prism(SIDE, -0.5, 0.5)
        bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
        ob = obj_from(bm, "Console" if i == 0 else f"Console {i}", BODY)
        ob.matrix_world = place(*spec)
    bm = box(-0.4, 0.12, -0.24, 0.24, 0, 0.05)
    box(-0.35, 0.07, -0.19, 0.19, 0.05, 0.07, bm)
    bmesh.ops.transform(bm, verts=bm.verts, matrix=DESK)
    screen = obj_from(bm, "Screen", DARK)
    bm = bmesh.new()
    for y in (-0.12, 0.12):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.09, radius2=0.08, depth=0.1,
                              matrix=Matrix.Translation((0.3, y, 0.05)))
    bmesh.ops.transform(bm, verts=bm.verts, matrix=DESK)
    dials = obj_from(bm, "Dials", ORANGE)
    bm = bmesh.new()
    for x in (-0.3, 0.24):
        box(x, x + 0.06, -0.5, -0.4, 0.33, 0.39, bm)
    box(-0.34, 0.34, -0.55, -0.49, 0.32, 0.4, bm)
    handle = obj_from(bm, "Handle", STEEL)
    rig = [screen, dials, handle]
    for ob in rig:
        ob.matrix_world = place(*REF)
        smooth(ob)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in rig:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = screen
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((0.25, -0.15, 0.4), 8.4, 14, 36)


def top(spec):
    return place(*spec) @ Vector((0.3, 0.27, 1.0))


def play(rec):
    rec.mouse = list(rec.point((1.1, -2.1, 0)))
    rec.step("One console is finished", "Select the parts that belong to it: the screen, the dials and the handle.")
    yield from rec.wait(1.5)
    rec.step("Pick the reference", "The object that already has the parts in the right place.", ["LMB"])
    rec.run("iops.object_aligner", "iOps Pie › Object Aligner")
    yield from rec.wait(0.5)
    yield from rec.move(rec.point(top(REF)), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.7)
    rec.step("Pick the targets", "Ghosts show the result. A turned, a smaller and a wider console all work.", ["LMB"])
    for t in TARGETS:
        yield from rec.move(rec.point(top(t)), 0.7)
        yield from rec.wait(0.3)
        yield from rec.click(after=0.5)
    yield from rec.wait(0.3)
    rec.step("Scale mode", "Keep leaves the parts at their size. Stretch follows the proportions of each target.",
             ["S"])
    yield from rec.key("S", after=1.3)
    yield from rec.key("S", after=1.3)
    rec.step("Instances", "D switches from full copies to instances that share the mesh.", ["D"])
    yield from rec.key("D", after=1.1)
    rec.step("Confirm", "Nothing is created before this. The new parts go to one collection per target.", ["Enter"])
    yield from rec.key("RET", "Enter", after=0.9)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-30, 2.2)
    yield from rec.wait(0.8)
