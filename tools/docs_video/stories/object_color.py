import math

import bmesh
import bpy
from align_between_two import select
from kit import DARK, LIFT, box, hide_cursor, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_color_apply", "title": "Object Color", "poster": 0.9}
GREY = (0.50, 0.53, 0.57, 1)
RED = (0.78, 0.20, 0.14, 1)
BLUE = (0.16, 0.42, 0.72, 1)
YELLOW = (0.86, 0.62, 0.12, 1)


def tube(points, r=0.085, segments=24, bend=0.2, flange=0.15):
    """A pipe along `points` with round corners and a flange at each end."""
    pts = [Vector(p) for p in points]
    path = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = (a - b).normalized(), (c - b).normalized()
        o = b + (u + v) * bend
        for i in range(9):
            t = math.pi / 2 * i / 8
            path.append(o - v * bend * math.cos(t) - u * bend * math.sin(t))
    path.append(pts[-1])
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        q = Vector((0, 0, 1)).rotation_difference(d)
        rings.append((p, q, d))
    frame = rings[0][1]
    rows = []
    last = rings[0][2]
    for p, _, d in rings:
        frame = last.rotation_difference(d) @ frame
        last = d
        rows.append([bm.verts.new(p + frame @ Vector((r * math.cos(t), r * math.sin(t), 0)))
                     for t in (2 * math.pi * j / segments for j in range(segments))])
    for a, b in zip(rows, rows[1:]):
        for j in range(segments):
            bm.faces.new((a[j], a[(j + 1) % segments], b[(j + 1) % segments], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    for p, d in ((path[0] + rings[0][2] * 0.03, rings[0][2]), (path[-1] - rings[-1][2] * 0.03, rings[-1][2])):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=flange, radius2=flange, depth=0.06,
                              matrix=Matrix.Translation(p) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4())
    return bm


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    bm = box(-2.0, 1.6, -0.9, 0.9, 0, 0.1)
    box(-2.0, 1.6, 0.72, 0.9, 0.1, 2.1, bm)
    wall = obj_from(bm, "Frame", DARK, (0, 0, LIFT))
    wall.hide_select = True
    z = 0.1
    for i, x in enumerate((-1.65, -1.2, -0.75, -0.3, 0.15, 0.6)):
        top = 1.85 - 0.22 * i
        pipe = obj_from(tube([(x, 0.0, z), (x, 0.0, top), (1.6, 0.0, top)]), f"Pipe {i + 1}",
                        {0: RED, 1: BLUE}.get(i, GREY), (0, 0.45 - 0.0 * i, LIFT))
        pipe.location.y = 0.5 - 0.17 * i
        bpy.context.view_layer.update()
        smooth(pipe)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    rec.space.show_region_ui = True
    rec.look((0.9, 0, 0.75), 7.6, -24, 20)


def at(x, top):
    """A place in the sidebar, from the top left corner of the area."""
    return (x, 1080 - top)


def press(rec, p, after=0.5, seconds=0.6, label="LMB"):
    yield from rec.move(p, seconds)
    yield from rec.wait(0.2)
    yield from rec.click(label, after=after)


def pipe(i, k=0.5):
    """A point on the front of pipe `i` (1..6)."""
    x = -1.65 + 0.45 * (i - 1)
    return (x, 0.5 - 0.17 * (i - 1) - 0.08, LIFT + 0.2 + k * (1.3 - 0.22 * (i - 1)))


PICKER, COPY, APPLY = at(1600, 222), at(1600, 270), at(1600, 333)


def recent(n):
    return at(1356 + 64 * (n - 1), 516)


def play(rec):
    rec.mouse = [800, 90]
    next(r for r in rec.area.regions if r.type == "UI").active_panel_category = "iOps"
    rec.step("Pipes need a color code", "The IOPS Object Color panel is in the sidebar, in the iOps tab.")
    yield from rec.wait(0.6)
    rec.mods["ctrl"] = True
    yield from press(rec, at(1420, 150), 0.1, label="Ctrl + LMB")
    rec.mods["ctrl"] = False
    yield from rec.wait(0.4)
    rec.step("Take a color", "Select the red pipe. Copy From Active loads its color into the picker.", ["Copy From Active"])
    yield from select(rec, pipe(1))
    yield from press(rec, COPY, 0.6)
    rec.step("Apply it to many", "Every selected object gets it, and the color goes to the Recent row.", ["Apply Color"])
    yield from select(rec, pipe(3), after=0.1)
    yield from select(rec, pipe(5), extend=True, after=0.1)
    yield from press(rec, APPLY, 0.9)
    rec.step("Or pick a new one", "Click the color field for the picker, then apply to the next two pipes.",
             ["Apply Color"])
    yield from press(rec, PICKER, 0.5)
    yield from press(rec, at(1592 - 122, 447 + 104), 0.5)
    yield from rec.move((1150, 130), 0.5)       # the first click outside only closes the picker
    yield from rec.click(after=0.2)
    yield from select(rec, pipe(4), after=0.1)
    yield from select(rec, pipe(6), extend=True, after=0.1)
    yield from press(rec, APPLY, 0.9)
    rec.step("Recent colors", "Changed your mind? A number applies its color at once, and the row keeps its order. It is saved "
             "with the file.", ["1", "2"])
    yield from select(rec, pipe(5), after=0.1)
    yield from press(rec, recent(1), 0.8)
    yield from press(rec, recent(2), 0.9, seconds=0.3)
    rec.space.show_region_ui = False
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-20, 1.5)
    yield from rec.wait(0.7)
