import bmesh
import bpy
from kit import LIFT, STEEL, edit, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.mesh_converge", "title": "Converge: mitred corners", "poster": 0.62}
W, S = 0.15, 0.3                        # half depth and height of the square tubes
TOP, LEFT = 1.7, -1.6                   # outer lines of the beam and of the post
# Each tube: (outer start, outer end, inner start, inner end) in x, z
POST = ((LEFT, 0.0), (LEFT, 0.95), (LEFT + S, 0.0), (LEFT + S, 0.95))
BEAM = ((-0.9, TOP), (0.2, TOP), (-0.9, TOP - S), (0.2, TOP - S))
OUT, DIR, N = Vector((0.75, TOP)), Vector((0.6, -0.8)), Vector((0.8, 0.6))     # the brace starts on the line of the beam
BRACE = tuple(tuple(p) for p in (OUT + DIR * 0.5, OUT + DIR * (TOP / 0.8), OUT - N * S + DIR * 0.5,
                                 OUT - N * S + DIR * ((TOP - S * 0.6) / 0.8)))


def tube(bm, outer0, outer1, inner0, inner1):
    """Four walls and no caps."""
    a = [bm.verts.new((p[0], y, p[1])) for p, y in ((outer0, -W), (outer0, W), (inner0, W), (inner0, -W))]
    b = [bm.verts.new((p[0], y, p[1])) for p, y in ((outer1, -W), (outer1, W), (inner1, W), (inner1, -W))]
    for i in range(4):
        bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))


def scene(rec):
    bm = bmesh.new()
    for t in (POST, BEAM, BRACE):
        tube(bm, *t)
    edit(obj_from(bm, "Frame", STEEL, (0, 0, LIFT)), "EDGE")
    hide_cursor()
    rec.look((0.8, 0.0, 0.8), 7.8, 24, 17)


def rails(test):
    """Select the long edges whose middle passes `test`."""
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    bpy.ops.mesh.select_all(action="DESELECT")
    for e in bm.edges:
        a, b = (v.co for v in e.verts)
        if abs(a.y - b.y) < 1e-4 and (a - b).length > S + 0.05 and test((a + b) / 2):
            e.select_set(True)
    bmesh.update_edit_mesh(bpy.context.edit_object.data)


def shift_click(rec, target):
    yield from rec.move(target, 0.8)
    yield from rec.wait(0.25)
    rec.mods["shift"] = True
    yield from rec.click("Shift + LMB", after=0.2)
    rec.mods["shift"] = False
    yield from rec.wait(0.4)


def play(rec):
    rec.mouse = list(rec.point((-0.2, -1.6, 0)))
    rec.step("Three tubes, two gaps", "The ends are open and do not meet. Only the long edges are needed.")
    yield from rec.move(rec.mouse, 0.8)
    left = lambda m: m.x < 0.2
    rails(lambda m: left(m) and (m.y > 0 or m.z < TOP - 0.1 and m.x > LEFT + 0.1))
    yield from rec.wait(0.7)
    rec.step("See where the edges would meet", "Each dot is a corner: two edges, carried on until they cross.")
    rec.run("iops.mesh_converge", "iOps Pie › Converge")
    yield from rec.wait(1.3)
    rec.step("Add what is missing", "Shift + click takes in the forgotten edges and the last corner appears.",
             ["Shift + LMB"])
    yield from shift_click(rec, rec.point((LEFT, -W, 0.5 + LIFT)))
    yield from shift_click(rec, rec.point((-0.35, -W, TOP + LIFT)))
    yield from rec.wait(0.3)
    rec.step("Weld", "The ends move there and become one: a mitred corner, no gap, no overlap.", ["LMB"])
    yield from rec.move(rec.point((-0.6, -1.4, 0.3)), 0.6)
    yield from rec.click(after=1.1)

    rec.step("Any angle", "The brace does not stand at 90 degrees. The mitre comes out right by itself.", ["LMB"])
    rails(lambda m: m.x > -1.0)
    yield from rec.wait(0.5)
    yield from rec.move(rec.point((0.3, -1.2, 0.2)), 0.6)
    rec.run("iops.mesh_converge", "iOps Pie › Converge")
    yield from rec.wait(1.3)
    yield from rec.click(after=0.8)
    rec.step("One frame", "Three loose tubes are now one mesh with shared corners.")
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-50, 2.6)
    yield from rec.wait(0.8)
