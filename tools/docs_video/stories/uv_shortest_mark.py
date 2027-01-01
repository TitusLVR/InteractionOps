import math

import bmesh
import bpy
from kit import BODY, LIFT, edit, hide_cursor, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.mesh_uv_shortest_mark", "title": "UV Shortest Mark", "poster": 0.7}
SEG = 48
R = 1.1
LOW, HIGH = 0.4, 1.75          # the straight wall
WALL = 12                       # rows of the wall


def profile():
    """(r, z) from the foot to the top, closed by caps."""
    pts = [(1.4, 0.0), (1.4, 0.16), (1.1, 0.16), (R, 0.28)]
    pts += [(R, LOW + (HIGH - LOW) * k / WALL) for k in range(WALL + 1)]
    pts += [(0.6 + 0.5 * math.cos(a), HIGH + 0.5 * math.sin(a)) for a in (math.pi / 2 * k / 5 for k in range(1, 6))]
    pts += [(0.6, HIGH + 0.62), (0.6, HIGH + 0.74)]
    return pts


def scene(rec):
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(a), r * math.sin(a), z))
              for a in (2 * math.pi * i / SEG for i in range(SEG))] for r, z in profile()]
    for a, b in zip(rings, rings[1:]):
        for i in range(SEG):
            bm.faces.new((a[i], a[(i + 1) % SEG], b[(i + 1) % SEG], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    ob = obj_from(bm, "Tank", BODY, (0, 0, LIFT))
    smooth(ob)
    edit(ob, "EDGE")
    hide_cursor()
    rec.look((0.72, 0, 1.15), 6.9, 28, 22)
    view = bpy.context.preferences.themes[0].view_3d
    view.edge_width = 2
    view.wire_edit = (0.20, 0.23, 0.28)


def wall(rec, deg, z, r=R):
    a = math.radians(deg)
    return rec.point((r * math.cos(a), r * math.sin(a), z + LIFT))


def play(rec):
    rec.mouse = list(wall(rec, -20, 0.1, 1.9))
    rec.step("Hard edges at once", "S marks every edge sharper than the angle as a seam.", ["S"])
    yield from rec.wait(0.5)
    rec.run("iops.mesh_uv_shortest_mark", "iOps Pie › UV Shortest Path Mark")
    yield from rec.wait(0.7)
    yield from rec.move(wall(rec, -30, 1.1), 0.7)
    yield from rec.key("S", after=1.0)

    rec.step("Click from point to point", "The path between the clicks is found on the mesh. Four corners cut out a hatch.",
             ["LMB"])
    a, b = -105, -60
    lo, hi = LOW + 3 * (HIGH - LOW) / WALL, LOW + 9 * (HIGH - LOW) / WALL
    yield from rec.move(wall(rec, a, lo), 0.7)
    yield from rec.click(after=0.2)
    for ang, z in ((a, hi), (b, hi), (b, lo), (a, lo)):
        yield from rec.move(wall(rec, ang, z), 0.6)
        yield from rec.wait(0.15)
        yield from rec.click(after=0.15)
    yield from rec.wait(0.4)

    rec.step("One click, a whole seam", "In Direction mode with the Edge Loop path, hover an edge: the seam runs both ways "
             "to the next marks.", ["Ctrl + Q", "A"])
    yield from rec.key("Q", "Ctrl + Q", ctrl=True, after=0.4)
    yield from rec.key("A", after=0.3)
    yield from rec.key("A", after=0.3)
    mid = LOW + 6.5 * (HIGH - LOW) / WALL
    yield from rec.move(wall(rec, -15, mid), 0.8)
    yield from rec.wait(0.7)
    yield from rec.click(after=0.7)
    rec.step("Marks are barriers", "Above the hatch the same seam stops at its edge.", ["LMB"])
    yield from rec.move(wall(rec, -82.5, LOW + 10.5 * (HIGH - LOW) / WALL), 0.8)
    yield from rec.wait(0.7)
    yield from rec.click(after=0.7)
    rec.step("Ready to unwrap", "Space finishes the tool.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.5)
    yield from rec.orbit(-45, 2)
    yield from rec.wait(0.7)
