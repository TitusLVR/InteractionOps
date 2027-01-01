import math
import random

import bpy
from align_between_two import select
from kit import BODY, DARK, LIFT, STEEL, activate, box, hide_cursor, obj_from
from mathutils import Matrix, Vector

META = {"op": "iops.object_to_grid_from_active", "title": "Grid from Active", "poster": 0.95}
SIZE = Vector((1.3, 0.6, 0.62))
TURN = Matrix.Rotation(math.radians(24), 4, "Z")
HOME = Vector((-1.3, -0.75, LIFT))                          # the active one
COLORS = [BODY, (0.85, 0.52, 0.25, 1), (0.45, 0.58, 0.68, 1), STEEL]
CELLS = [(1, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0), (0, 2, 0), (1, 2, 0), (2, 2, 0), (0, 1, 1), (1, 1, 1), (0, 2, 1),
         (1, 2, 1)]
LATE = Vector((1.35, -1.45, LIFT))


def container(name, color):
    """A 1.3 x 0.6 x 0.62 container, origin in the middle of its base."""
    x, y, z = SIZE.x / 2, SIZE.y / 2, SIZE.z
    p = 0.05
    bm = box(-x + 0.02, x - 0.02, -y + 0.025, y - 0.025, 0.02, z - 0.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a, b = sorted((sx * x, sx * (x - p))), sorted((sy * y, sy * (y - p)))
            box(*a, *b, 0, z, bm)
    for sy in (-1, 1):
        a = sorted((sy * y, sy * (y - 0.03)))
        for lo, hi in ((0, p), (z - p, z)):
            box(-x, x, *a, lo, hi, bm)
        for i in range(9):
            c = (i - 4) * 0.128
            box(c - 0.03, c + 0.03, *sorted((sy * (y - 0.01), sy * (y - 0.04))), 0.07, z - 0.07, bm)
    return obj_from(bm, name, color)


def cell(i, j, k):
    return HOME + TURN @ Vector((i * SIZE.x, j * SIZE.y, k * SIZE.z))


def scene(rec):
    rnd = random.Random(5)
    first = container("Active", DARK)
    first.matrix_world = Matrix.Translation(HOME) @ TURN
    obs = []
    for n, (i, j, k) in enumerate(CELLS):
        ob = container(f"Container {n}", COLORS[n % 4])
        loose = Vector((i * SIZE.x * 1.13, j * SIZE.y * 1.17, k * SIZE.z * 1.2 + (0.04 if k else 0)))
        loose += Vector((rnd.uniform(-0.07, 0.07), rnd.uniform(-0.04, 0.04), 0))
        ob.matrix_world = (Matrix.Translation(HOME + TURN @ loose) @ TURN
                           @ Matrix.Rotation(math.radians(rnd.uniform(-9, 9)), 4, "Z")
                           @ Matrix.Rotation(math.radians(rnd.uniform(-5, 5) if k else 0), 4, "X"))
        obs.append(ob)
    late = container("Late", COLORS[1])
    late.matrix_world = Matrix.Translation(LATE) @ Matrix.Rotation(math.radians(-32), 4, "Z")
    activate(first)
    for ob in obs:
        ob.select_set(True)
    hide_cursor()
    rec.look((0.35, 0.05, 0.4), 8.4, -20, 32)


def play(rec):
    rec.mouse = list(rec.point((0.2, -2.1, 0)))
    rec.step("Nothing quite fits", "Gaps, small turns, two layers. The dark container is the active one: it sets the "
             "grid.")
    yield from rec.wait(1.7)
    rec.step("One click", "A cell is as big as the active object. Every origin goes to the nearest cell, in height too, "
             "and the turn is taken over.")
    rec.run("iops.object_to_grid_from_active", "iOps Pie › To Grid From Active")
    yield from rec.wait(1.9)
    rec.step("The grid follows the active", "It starts at the active object and runs along its axes, so it may stand at "
             "any angle. Put a late one roughly in the gap.", ["G", "Shift + Z"])
    top = Vector((0, 0, SIZE.z))
    yield from select(rec, LATE + top, after=0.2)
    yield from rec.key("G", after=0.2)
    yield from rec.key("Z", "Shift + Z", shift=True, after=0.2)
    goal = cell(2, 0, 0) + Vector((0.14, -0.1, 0))
    yield from rec.move(rec.point(goal + top), 1.0)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.3)
    rec.step("Run it again", "Shift-click the dark one last, so that it is active again. The late one snaps in and turns with the grid.", ["Shift + LMB"])
    yield from select(rec, HOME + top * 0.5 + TURN @ Vector((0.1, -SIZE.y / 2, 0)), extend=True)
    rec.run("iops.object_to_grid_from_active", "iOps Pie › To Grid From Active")
    yield from rec.wait(1.3)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(38, 2.2)
    yield from rec.wait(0.8)
