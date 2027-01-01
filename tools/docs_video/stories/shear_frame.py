import math

import bmesh
import bpy
from kit import STEEL, LIFT, edit, hide_cursor, obj_from, prism
from mathutils import Vector

META = {"op": "iops.mesh_shear", "title": "Shear: mitred frames", "poster": 0.7}
S, W = 0.5, 0.25                       # section of the beam
START, END, SKEW = -2.3, -0.95, 0.16      # the beam along x; its right end is cut at an angle


def scene(rec):
    bm = prism([(START, 0.0), (END - SKEW, 0.0), (END + SKEW, S), (START, S)], -W, W)
    edit(obj_from(bm, "Rail", STEEL, (0, 0, LIFT)), "FACE", lambda f: f.normal.x > 0.5)
    hide_cursor()
    rec.look((0.15, 0.0, 1.0), 6.6, 26, 20)


def mesh():
    return bmesh.from_edit_mesh(bpy.context.edit_object.data)


def cap():
    """Centre of the selected face, in world space."""
    f = next(f for f in mesh().faces if f.select)
    return f.calc_center_median() + Vector((0, 0, LIFT))


def extrude(rec, direction, length):
    """E, then drag the head of the arrow until the piece is about `length` long."""
    tail, d = cap(), Vector(direction).normalized()
    yield from rec.key("E", after=0.35)
    bm = mesh()
    bm.verts.ensure_lookup_table()
    head = sum((bm.verts[-i].co for i in range(1, 5)), Vector()) / 4 + Vector((0, 0, LIFT))
    a, b = Vector(rec.point(tail)), Vector(rec.point(head))
    unit = Vector(rec.point(tail + d)) - a
    if (b - a).length < 40:
        b = a + unit.normalized() * 40
    yield from rec.move(tuple(b), 0.7)
    yield from rec.wait(0.25)
    yield from rec.press("LMB drag")
    yield from rec.move(tuple(Vector(rec.point(tail + d * length))), 1.0)
    yield from rec.wait(0.2)
    yield from rec.release()
    yield from rec.wait(0.2)


def side(rec, direction):
    """The handle on the `direction` side of the square end."""
    return rec.point(cap0[0] + Vector(direction) * S / 2)


cap0 = [None]


def play(rec):
    rec.mouse = list(rec.point((-0.9, -1.7, 0)))
    rec.step("A rail with a crooked end", "One face is all it takes to build a frame from it.")
    yield from rec.move(rec.mouse, 1.1)
    rec.step("Square it", "R sets the end square to the edges that lead to it.", ["R"])
    rec.run("iops.mesh_shear", "iOps Pie › Shear")
    yield from rec.wait(0.5)
    yield from rec.key("R", after=0.8)
    rec.step("Cut a mitre", "One click on the upper dot: 45 degrees, and the upper side keeps its length.", ["LMB"])
    cap0[0] = cap()
    yield from rec.move(side(rec, (0, 0, 1)), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.7)
    rec.step("Extrude round the corner", "E starts the next piece with the mirrored mitre. Drag the arrow.",
             ["E", "LMB drag"])
    yield from extrude(rec, (0, 0, 1), 1.0)
    yield from rec.key("RET", "Enter", after=0.7)
    rec.step("The next corner, another angle", "Pick the side and type the angle: 30 turns the rail by 60 degrees.",
             ["LMB", "0 - 9"])
    f = next(f for f in mesh().faces if f.select)
    cap0[0] = Vector((cap().x, 0, min(v.co.z for v in f.verts) + LIFT))       # the next mitre is already on it
    yield from rec.move(side(rec, (1, 0, 0)), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.4)
    yield from rec.type("30", after=0.5)
    yield from extrude(rec, (math.sin(math.radians(60)), 0, 0.5), 1.5)
    yield from rec.key("RET", "Enter", after=0.5)
    rec.step("A square end", "R again, and Enter finishes the rail.", ["R", "Enter"])
    yield from rec.key("R", after=0.6)
    yield from rec.key("RET", "Enter", after=0.5)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-50, 2.4)
    yield from rec.wait(0.8)
