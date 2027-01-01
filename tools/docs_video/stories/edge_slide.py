import math

import bmesh
import bpy
from kit import LIFT, edit, hide_cursor, obj_from

META = {"op": "iops.mesh_edge_slide", "title": "Edge Slide", "poster": 0.5}
XS = [-1.5, -0.5, 0.5, 1.5]
R, SEG, H, RIB = 0.5, 6, 1.0, 0.18
ROUND = [(-0.5 - R * math.sin(a), H - R + R * math.cos(a)) for a in (math.pi / 2 * i / SEG for i in range(SEG + 1))]
# The section, (y, z): back top edge, a rib across the top, a round front edge, the foot
PROFILE = [(1.1, H), (0.45, H), (0.45, H + RIB), (0.0, H + RIB), (0.0, H), *ROUND, (-1.0, 0.0)]


def scene(rec):
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for y, z in PROFILE] + [bm.verts.new((x, PROFILE[0][0], 0.0))] for x in XS]
    for a, b in zip(rows, rows[1:]):
        for j, k in ((j, (j + 1) % len(a)) for j in range(len(a)) if j != len(a) - 2):     # open at the bottom
            bm.faces.new((a[j], a[k], b[k], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    edit(obj_from(bm, "Cover", location=(0, 0, LIFT)), "EDGE")
    me = bpy.context.edit_object.data
    bm = bmesh.from_edit_mesh(me)
    for e in bm.edges:
        if all(abs(v.co.y - PROFILE[0][0]) < 1e-4 and abs(v.co.z - H) < 1e-4 for v in e.verts):
            e.select_set(True)
    bmesh.update_edit_mesh(me)
    hide_cursor()
    rec.look((0.6, 0.0, 0.5), 6.4, -26, 42)


def at(rec, x, y, z):
    return rec.point((x, y, z + LIFT))


def play(rec):
    rec.mouse = list(at(rec, -1.5, -1.6, 0))
    rec.step("Start from one edge", "The cover needs a new edge that keeps the same distance from its back edge.")
    yield from rec.move(rec.mouse, 1.2)
    rec.step("Drag over steps and curves", "The cut follows the surface: across existing edges, up and down the rib, "
             "round the front.")
    rec.run("iops.mesh_edge_slide", "iOps Pie › Edge Slide")
    yield from rec.wait(0.4)
    x, y = rec.mouse
    yield from rec.move((x + 1050, y), 3.6)
    yield from rec.wait(0.6)
    rec.step("Snap to a vertex", "With Ctrl the width goes up to the vertex under the mouse.", ["Ctrl"])
    yield from rec.move(at(rec, 0.3, -0.25, H), 0.8)
    rec.mods["ctrl"] = True
    rec.chip("Ctrl", 60)
    yield from rec.move(at(rec, XS[2], *PROFILE[8]), 1.0)
    yield from rec.wait(0.9)
    rec.mods["ctrl"] = False
    rec.step("Or type it", "The width is the length along the surface, as if the cover were unrolled.", ["0 - 9"])
    yield from rec.type("3", after=1.6)
    rec.step("Confirm", "The cut is real edges, joined to the start edge and selected.", ["LMB"])
    yield from rec.click(after=1.3)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(40, 2.4)
    yield from rec.wait(0.8)
