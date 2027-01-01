import bpy
from kit import LIFT, box, edit, hide_cursor, obj_from

META = {"op": "iops.mesh_cursor_bisect", "title": "Cursor Bisect: cut only a part", "poster": 0.6}
T = 0.5 + LIFT


def scene(rec):
    bm = box(-1.9, 1.9, -1.2, 1.2, 0.0, 0.5)
    for x in (-1.25, 0.0, 1.25):
        box(x - 0.4, x + 0.4, -0.4, 0.8, 0.52, 1.5, bm)
    edit(obj_from(bm, "Body", location=(0, 0, LIFT)), "FACE")
    rec.look((0.5, 0.2, 0.6), 9.2, 28, 34)


def play(rec):
    rec.mouse = list(rec.point((1.6, -2.4, 0)))
    yield from rec.wait(0.4)
    rec.step("Without limits", "One mesh, four separate pieces. A plain cut goes through every piece in its way. Ctrl + Z takes it back.",
             ["LMB", "Ctrl + Z"])
    rec.run("iops.mesh_cursor_bisect", "iOps Pie › Cursor Bisect")
    yield from rec.wait(0.3)
    yield from rec.move(rec.point((0.02, -0.4, 1.45)), 1.0)
    yield from rec.move(rec.point((-0.36, -0.4, 1.1)), 0.7)
    yield from rec.click(after=0.9)
    yield from rec.key("Z", "Ctrl + Z", ctrl=True, after=0.6)
    yield from rec.move(rec.point((-0.35, -0.4, 1.0)), 0.3)

    rec.step("Only the piece under the mouse", "L turns the delimiter on. It stops at islands, seams, sharp edges, "
             "UV islands, materials or angles.", ["L", "LMB"])
    yield from rec.key("L", after=0.8)
    yield from rec.click(after=0.5)
    yield from rec.move(rec.point((1.25, -0.4, 1.45)), 0.9)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.6)
    yield from rec.key("L", after=0.4)

    rec.step("Only the selected faces", "Right-click selects a face without leaving the tool. Nothing else is cut.",
             ["RMB"])
    yield from rec.move(rec.point((-1.25, -0.4, 1.0)), 0.9)
    yield from rec.rmb(after=0.5)
    yield from rec.wheel(3, ctrl=True, after=0.3)
    yield from rec.move(rec.point((-1.25, -0.4, 1.42)), 0.5)
    yield from rec.key("F", after=0.7)
    yield from rec.click(after=0.6)
    yield from rec.key("F", after=0.3)
    yield from rec.key("Z", after=0.4)

    rec.step("Mark the new edges", "M marks every new edge: seam, sharp, crease or bevel weight (N).", ["M", "LMB"])
    yield from rec.move(rec.point((0.9, -1.2, 0.42)), 0.8)
    yield from rec.key("M", after=0.6)
    yield from rec.click(after=0.8)
    rec.step("Finish", "Space keeps the cuts.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.4)
    hide_cursor()
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-35, 2.0)
    yield from rec.wait(0.7)
