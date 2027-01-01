import math

import bpy
from kit import BODY, LIFT, edit, hide_cursor, lathe, obj_from

META = {"op": "iops.z_select_bounded_loop", "title": "Z Ops: loops and rings", "poster": 0.55}
SEG = 40
R = 1.2                                     # the straight wall
ROWS = [0.34, 0.52, 0.70, 0.88, 1.06, 1.24, 1.42]


def scene(rec):
    wall = [(R, z) for z in ROWS]
    bm = lathe([(0.72, 0.0), (1.5, 0.0), (1.5, 0.16), (1.28, 0.16), (1.28, 0.24), *wall, (1.08, 1.58), (0.9, 1.58),
                (0.9, 1.74), (0.72, 1.74)], SEG)
    edit(obj_from(bm, "Housing", BODY, (0, 0, LIFT)), "EDGE")
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    view = bpy.context.preferences.themes[0].view_3d
    view.edge_width = 3
    view.wire_edit = (0.20, 0.23, 0.28)
    rec.look((0.0, 0, 0.47), 5.6, 0, 24)


def at(seg, row):
    """A point on the wall: `seg` in segments from the front, `row` in rows from the foot."""
    a = math.radians(-90) + 2 * math.pi * seg / SEG
    i = min(int(row), len(ROWS) - 2)
    z = ROWS[i] + (ROWS[i + 1] - ROWS[i]) * (row - i)
    k = math.cos(math.pi / SEG) if seg % 1 else 1.0         # the middle of a flat side
    return (R * k * math.cos(a), R * k * math.sin(a), z + LIFT)


def pick(rec, seg, row, extend=False, seconds=0.6, after=0.3):
    yield from rec.move(rec.point(at(seg, row)), seconds)
    yield from rec.wait(0.2)
    rec.mods["shift"] = extend
    yield from rec.click("Shift + LMB" if extend else "LMB", after=0.1)
    rec.mods["shift"] = False
    yield from rec.wait(after)


def play(rec):
    rec.mouse = list(rec.point((1.0, -1.9, 0)))
    rec.step("One edge to start", "Grow Loop adds one edge at each end, along the loop.", ["Grow Loop"])
    yield from pick(rec, -0.5, 4, seconds=0.9, after=0.4)
    for _ in range(5):
        rec.run("iops.z_grow_loop", "Search › Grow Loop")
        yield from rec.wait(0.42)
    yield from rec.wait(0.3)
    rec.step("One step back", "Shrink Loop takes the last edge off at both ends.", ["Shrink Loop"])
    rec.run("iops.z_shrink_loop", "Search › Shrink Loop")
    yield from rec.wait(0.9)

    rec.step("Mark the two ends", "Select Bounded Loop fills the gap between them, the short way around.",
             ["LMB", "Shift + LMB", "Select Bounded Loop"])
    yield from pick(rec, -5.5, 3)
    yield from pick(rec, 4.5, 3, extend=True, after=0.2)
    rec.run("iops.z_select_bounded_loop", "Search › Select Bounded Loop")
    yield from rec.wait(1.1)

    rec.step("The same across the faces", "On a ring of side edges, Select Bounded Ring fills the row between two of them.",
             ["Select Bounded Ring"])
    yield from pick(rec, -5, 1.5)
    yield from pick(rec, 5, 1.5, extend=True, after=0.2)
    rec.run("iops.z_select_bounded_ring", "Search › Select Bounded Ring")
    yield from rec.wait(1.1)
    rec.step("Cut only this row", "Connect splits the selected edges in the middle and joins the points. The rest of the "
             "wall stays as it is.", ["Connect"])
    rec.run("iops.z_connect", "Search › Connect")
    yield from rec.wait(1.3)
    yield from rec.orbit(-25, 1.8)
    yield from rec.wait(0.7)
