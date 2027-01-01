import bmesh
import bpy
from kit import LIFT, edit, hide_cursor, obj_from

META = {"op": "iops.mesh_quick_connect", "title": "Quick Connect", "poster": 0.75}
X, A = 1.5, 0.55                                                # half width of the body, of its middle panel
# Side outline, (y, z): back foot, back top, top edge, foot of the slope, front foot
SIDE = [(1.0, 0.0), (1.0, 1.55), (0.25, 1.55), (-0.9, 0.95), (-0.9, 0.0)]
H, SLOPE_Y, LOW = 1.55, -0.9, 0.95


def body():
    """A console. Back and front are split into three panels; top, slope and bottom are one face each."""
    bm = bmesh.new()
    left, right = ([bm.verts.new((x, y, z)) for y, z in SIDE] for x in (-X, X))
    m0, m1 = ([bm.verts.new((x, y, z)) for y, z in SIDE] for x in (-A, A))
    for m in (m0, m1):                                          # no vertices on the edge between top and slope
        bm.verts.remove(m.pop(2))
    bm.faces.new(left)
    bm.faces.new(right)
    rows = [(r[0], r[1], r[3], r[4]) for r in (left, right)]
    rows = [rows[0], m0, m1, rows[1]]                           # back foot, back top, foot of the slope, front foot
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1]))
        bm.faces.new((a[2], b[2], b[3], a[3]))
    bm.faces.new((left[2], right[2], *(r[1] for r in reversed(rows))))
    bm.faces.new((left[2], right[2], *(r[2] for r in reversed(rows))))
    bm.faces.new([r[0] for r in rows] + [r[3] for r in reversed(rows)])
    return bm


def scene(rec):
    edit(obj_from(body(), "Console", location=(0, 0, LIFT)), "VERT")
    hide_cursor()
    rec.look((0.6, 0.1, 0.68), 7.6, -30, 27)


def at(rec, x, y, z):
    return rec.point((x, y, z + LIFT))


def hold_a(rec, target, seconds=0.7, wait=0.45):
    """Hold A, take the split point to `target`, let go: split there and connect."""
    rec.chip("Hold A", round((seconds + wait) * 30) + 2)
    rec.send("A", "PRESS")
    yield
    yield from rec.move(target, seconds)
    yield from rec.wait(wait)
    rec.send("A", "RELEASE")
    yield from rec.wait(0.35)


def drag(rec, a, b, seconds=0.9):
    yield from rec.move(a, 0.6)
    yield from rec.wait(0.25)
    yield from rec.press("LMB drag")
    yield from rec.move(b, seconds)
    yield from rec.wait(0.35)
    yield from rec.release()


def play(rec):
    rec.mouse = list(rec.point((-0.6, -2.0, 0)))
    rec.step("Three panels, front and back", "Top and slope in between are still one face each. The lines have to go on.")
    yield from rec.move(rec.mouse, 1.3)
    rec.step("Drag from vertex to vertex", "One drag cuts through every face in between: here the top and the slope.",
             ["LMB drag"])
    rec.run("iops.mesh_quick_connect", "iOps Pie › Quick Connect")
    yield from rec.wait(0.3)
    yield from drag(rec, at(rec, -A, 1.0 - 0.03, H), at(rec, -A, SLOPE_Y + 0.03, LOW + 0.015), 1.0)
    yield from rec.wait(0.6)
    yield from drag(rec, at(rec, A, 1.0 - 0.03, H), at(rec, A, SLOPE_Y + 0.03, LOW + 0.015), 0.9)
    yield from rec.wait(0.6)

    rec.step("No vertex there? Hold A", "Hold A in the middle of a drag. Let go, and the edge gets a vertex at that "
             "point.", ["LMB drag", "A"])
    yield from rec.move(at(rec, -X, SLOPE_Y + 0.05, LOW), 0.8)
    yield from rec.wait(0.25)
    yield from rec.press("LMB drag")
    yield from rec.move(at(rec, -X, 0.3, LOW), 0.5)
    yield from hold_a(rec, at(rec, -X, 0.97, LOW), 0.6, 0.5)
    yield from rec.move(at(rec, -X, 0.94, LOW), 0.2)
    yield from rec.release()
    yield from rec.wait(0.5)

    rec.step("Centre line from midpoints", "S snaps to midpoints. Then A alone goes from edge to edge, no drag needed.",
             ["S", "A"])
    yield from rec.key("S", after=0.3)
    yield from rec.move(at(rec, -0.05, 0.94, H), 0.8)
    yield from hold_a(rec, at(rec, -0.03, 0.94, H), 0.1, 0.15)
    yield from hold_a(rec, at(rec, -0.03, 0.32, H), 0.45, 0.2)
    yield from hold_a(rec, at(rec, -0.03, SLOPE_Y + 0.08, LOW + 0.04), 0.5, 0.2)
    yield from hold_a(rec, at(rec, -0.03, SLOPE_Y, 0.08), 0.45, 0.2)
    rec.step("Finish", "Space keeps the cuts. The panels now run all the way round.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.4)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(38, 2.0)
    yield from rec.wait(0.8)
