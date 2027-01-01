import bmesh
import bpy
from kit import BODY, LIFT, edit, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.mesh_vert_fuse", "title": "Vert Fuse", "poster": 0.5}
X0, X1 = -1.9, 1.5
RIBS = [(-0.95, 0.0), (-0.95, 0.72), (-0.45, 1.35), (0.5, 1.35), (0.95, 0.72), (0.95, 0.0)]      # (y, z) round the hull
WIDE, SHIFTED = (-0.75, 0.4), (-1.3, -0.2, 0.95)                # joints of the plates along x, two kinds of rows
ROWS = [WIDE, SHIFTED, WIDE, SHIFTED, WIDE]
# How far a plate corner has slipped up its own plate, per (row, joint)
SLIP = {(1, -1.3): 0.0, (1, -0.2): 0.09, (1, 0.95): 0.06, (2, -0.75): 0.07, (2, 0.4): 0.1}
DRAIN, DRAIN_H = 0.68, 0.11                                       # a drain notch in the slope, on purpose


def scene(rec):
    bm = bmesh.new()
    ends = {(x, k): bm.verts.new((x, *RIBS[k])) for x in (X0, X1) for k in range(len(RIBS))}
    for r, joints in enumerate(ROWS):
        lo, hi = Vector(RIBS[r]), Vector(RIBS[r + 1])
        up = (hi - lo).normalized()
        low, high = [ends[X0, r]], [ends[X0, r + 1]]
        for x in joints:
            p = lo + up * SLIP.get((r, x), 0.0)
            low.append(bm.verts.new((x, *p)))
            high.append(bm.verts.new((x, *hi)))
        low.append(ends[X1, r])
        high.append(ends[X1, r + 1])
        for i in range(len(low) - 1):
            face = [low[i], low[i + 1], high[i + 1], high[i]]
            if r == 1 and low[i].co.x < DRAIN < low[i + 1].co.x:
                face.insert(1, bm.verts.new((DRAIN, *(lo + up * DRAIN_H))))
            bm.faces.new(face)
    edit(obj_from(bm, "Hull", BODY, (0, 0, LIFT)), "VERT")
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        if abs(v.co.x + 1.3) < 1e-4 and abs(v.co.z - RIBS[1][1]) < 1e-4 and v.co.y < 0:
            v.select_set(True)
    bmesh.update_edit_mesh(bpy.context.edit_object.data)
    hide_cursor()
    rec.look((0.5, 0.0, 0.62), 6.9, 24, 26)


def play(rec):
    rec.mouse = list(rec.point((-0.3, -1.9, 0)))
    rec.step("Open seams between plates", "The corners of one row end in the middle of the next row's edges: "
             "T-junctions, some of them open.")
    yield from rec.move(rec.mouse, 1.7)
    rec.step("Find them all", "Start from one vertex. A adds every other one that lies on an edge.", ["A"])
    rec.run("iops.mesh_vert_fuse", "iOps Pie › Vert Fuse")
    yield from rec.wait(0.8)
    yield from rec.key("A", after=0.9)
    rec.step("Widen the tolerance", "Each notch doubles it. Then A picks up the corners that have slipped as well.",
             ["Ctrl + Wheel", "A"])
    yield from rec.wheel(7, ctrl=True, every=0.16, after=0.3)
    yield from rec.key("A", after=1.1)
    rec.step("Leave one out", "The notch is a drain and stays open: Ctrl + click takes its vertex off the list.",
             ["Ctrl + LMB"])
    d = Vector(RIBS[2]) - Vector(RIBS[1])
    notch = Vector(RIBS[1]) + d.normalized() * DRAIN_H
    yield from rec.move(rec.point((DRAIN, notch.x, notch.y + LIFT)), 0.9)
    yield from rec.wait(0.35)
    rec.mods["ctrl"] = True
    yield from rec.click("Ctrl + LMB", after=0.2)
    rec.mods["ctrl"] = False
    yield from rec.wait(0.7)
    rec.step("Where they meet", "At the vertex, halfway, or on the edge. Project keeps the seam straight.", ["Wheel"])
    yield from rec.wheel(3, label="Wheel", every=0.9, after=0.3)
    rec.step("Confirm", "Every edge is split where a corner meets it, and the two are welded. The seams are closed.",
             ["Space"])
    yield from rec.key("SPACE", "Space", after=1.2)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-48, 2.4)
    yield from rec.wait(0.8)
