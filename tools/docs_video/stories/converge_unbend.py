import math

import bmesh
import bpy
from kit import LIFT, STEEL, edit, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.mesh_converge", "title": "Converge: take a bevel off", "poster": 0.55}
T, R, SEG, W = 0.18, 0.52, 6, 0.75       # sheet thickness, radius of the bends at mid thickness, segments, half width
LINE = [Vector(p) for p in ((-1.9, 0.09), (-0.6, 0.09), (-0.6, 1.75), (1.35, 2.35))]


def sections():
    """(x, z) pairs along the bent sheet: a point on each side of it, and the bend (0, 1) it belongs to."""
    out = [(LINE[0], (LINE[1] - LINE[0]).normalized(), None)]
    for k in (1, 2):
        a, b = (LINE[k] - LINE[k - 1]).normalized(), (LINE[k + 1] - LINE[k]).normalized()
        turn = a.angle_signed(b) * -1                          # mathutils counts clockwise
        side = Vector((-a.y, a.x)) * math.copysign(1, turn)
        start = LINE[k] - a * R * math.tan(abs(turn) / 2)
        c = start + side * R
        for i in range(SEG + 1):
            t = turn * i / SEG
            rot = Vector((a.x * math.cos(t) - a.y * math.sin(t), a.x * math.sin(t) + a.y * math.cos(t)))
            n = Vector((-rot.y, rot.x)) * math.copysign(1, turn)
            out.append((c - n * R, rot, k - 1))
    out.append((LINE[3], (LINE[3] - LINE[2]).normalized(), None))
    return out


def scene(rec):
    bm = bmesh.new()
    rings = []
    for p, d, _bend in sections():
        n = Vector((-d.y, d.x)) * T / 2
        rings.append([bm.verts.new((q.x, y, q.y)) for q, y in ((p - n, -W), (p + n, -W), (p + n, W), (p - n, W))])
    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    edit(obj_from(bm, "Bracket", STEEL, (0, 0, LIFT)), "EDGE")
    hide_cursor()
    rec.look((0.45, 0.0, 1.05), 7.4, 26, 18)


def pick(test):
    """Select the edges along the sheet whose middle passes `test`."""
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    bpy.ops.mesh.select_all(action="DESELECT")
    for e in bm.edges:
        a, b = (v.co for v in e.verts)
        across = abs(a.y - b.y) > 1e-4 or abs((a - b).length - T) < 1e-3 or len(e.link_faces) < 2
        if not across and test((a + b) / 2):
            e.select_set(True)
    bmesh.update_edit_mesh(bpy.context.edit_object.data)


def play(rec):
    rec.mouse = list(rec.point((0.3, -1.9, 0)))
    rec.step("A bent sheet", "Both bends are already rounded, and the sharp corner is gone.")
    yield from rec.move(rec.mouse, 1.5)
    rec.step("Select the bend", "The short edges of the bend and one long edge on each side of it.")
    pick(lambda m: m.z < 1.3)
    yield from rec.wait(1.5)
    rec.step("Strategy: All", "The wheel goes through the ways to pair the edges. All sends each bend to one corner.",
             ["Wheel"])
    rec.run("iops.mesh_converge", "iOps Pie › Converge")
    yield from rec.wait(0.9)
    yield from rec.wheel(1, label="Wheel", after=1.7)
    rec.step("The corner is back", "It stands where the two straight sides meet, inside and outside of the sheet.",
             ["LMB"])
    yield from rec.click(after=1.7)
    rec.step("The same for the slanted bend", "Any angle and any number of segments will do.",
             ["Wheel", "LMB"])
    pick(lambda m: m.z > 0.5)
    yield from rec.wait(1.0)
    rec.run("iops.mesh_converge", "iOps Pie › Converge")
    yield from rec.wait(0.7)
    yield from rec.wheel(1, label="Wheel", after=1.1)
    yield from rec.click(after=1.1)
    rec.step("Ready for a new bevel", "Clean sharp corners, as before the first bevel.")
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-50, 2.6)
    yield from rec.wait(0.8)
