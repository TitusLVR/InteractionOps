import math

import bpy
from kit import BODY, LIFT, STEEL, activate, box, hide_cursor, obj_from
from mathutils import Matrix, Vector

META = {"op": "iops.object_modal_three_point_rotation", "title": "Three Point Rotation: by points", "poster": 0.7}
LOW, HIGH = Vector((-0.9, 0, 0.6 + LIFT)), Vector((1.1, 0, 1.4 + LIFT))      # inner top edges of the two posts
LENGTH = (HIGH - LOW).length
W = 0.35
REST = Matrix.Translation((-1.5, -1.3, LIFT + 0.1)) @ Matrix.Rotation(math.radians(-32), 4, "Z")


def scene(rec):
    bm = box(-1.9, -0.9, -0.55, 0.55, 0.0, 0.6)
    box(1.1, 2.1, -0.55, 0.55, 0.0, 1.4, bm)
    obj_from(bm, "Posts", BODY, (0, 0, LIFT))
    plank = obj_from(box(0, LENGTH, -W, W, -0.1, 0.0), "Plank", STEEL)
    plank.matrix_world = REST
    activate(plank)
    hide_cursor()
    rec.look((1.05, -0.55, 0.5), 10.2, -14, 38)


def play(rec):
    rec.mouse = list(rec.point((1.2, -2.2, 0)))
    rec.step("A plank and two posts", "The plank has to lie from one post to the other, at different heights.")
    yield from rec.move(rec.mouse, 1.1)
    rec.step("First pair", "The middle of the plank's edge goes to the middle of the post's edge.", ["LMB"])
    rec.run("iops.object_modal_three_point_rotation", "iOps Panel › 3 Point Rotation")
    yield from rec.wait(0.3)
    yield from rec.move(rec.point(REST @ Vector((0.02, 0, 0))), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.3)
    yield from rec.move(rec.point(LOW + Vector((-0.02, 0, 0))), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.5)
    rec.step("Align by points", "R switches from faces to points.", ["R"])
    yield from rec.key("R", after=0.7)
    ghost = Matrix.Translation(LOW) @ REST.to_3x3().to_4x4()
    rec.step("Second pair", "The far end of the plank goes to the other post. The plank turns around the first point.",
             ["LMB"])
    yield from rec.move(rec.point(ghost @ Vector((LENGTH - 0.02, 0, 0))), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.3)
    yield from rec.move(rec.point(HIGH + Vector((0.02, 0, 0))), 0.9)
    yield from rec.wait(0.4)
    yield from rec.click(after=0.6)
    rec.step("Third pair", "A corner of the plank and a corner of the post take out the last tilt.", ["LMB"])
    x = (HIGH - LOW).normalized()
    turned = (REST.to_3x3() @ Vector((1, 0, 0))).rotation_difference(x).to_matrix() @ REST.to_3x3()
    yield from rec.move(rec.point(LOW + turned @ Vector((LENGTH - 0.02, -W + 0.02, 0))), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.3)
    yield from rec.move(rec.point(HIGH + Vector((0.02, -0.53, 0))), 0.7)
    yield from rec.wait(0.5)
    yield from rec.click(after=0.6)
    rec.step("Done", "One undo step.")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(45, 2.6)
    yield from rec.wait(0.8)
