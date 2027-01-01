import math

import bpy
from align_between_two import select
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_match_transform_active", "title": "Match Dimensions", "poster": 0.5}
ORANGE = (0.85, 0.52, 0.25, 1)
BLUE = (0.45, 0.58, 0.68, 1)
TOP = 0.1 + LIFT
BAY = 1.0
SLOPE = math.radians(13)


def crate():
    bm = box(-0.5, 0.5, -0.4, 0.4, 0, 0.75)
    box(-0.55, 0.55, -0.45, 0.45, 0.6, 0.85, bm)
    return bm


def drum():
    return lathe([(0, 0), (0.5, 0), (0.5, 0.3), (0.54, 0.33), (0.5, 0.36), (0.5, 0.64), (0.54, 0.67), (0.5, 0.7),
                  (0.5, 1.0), (0, 1.0)], 40)


def generator():
    bm = box(-0.6, 0.6, -0.35, 0.35, 0, 0.12)
    box(-0.5, 0.5, -0.3, 0.3, 0.12, 0.6, bm)
    for i in range(5):
        box(-0.45 + i * 0.2, -0.35 + i * 0.2, -0.26, 0.26, 0.6, 0.7, bm)
    return bm


def canister():
    bm = box(-0.5, 0.5, -0.4, 0.4, 0, 0.9)
    box(-0.2, 0.2, -0.08, 0.08, 0.9, 1.0, bm)
    for y in (-0.44, 0.4):
        for x in (-0.4, 0.05):
            box(x, x + 0.35, y, y + 0.04, 0.1, 0.8, bm)
    return bm


def scene(rec):
    bm = box(-2.1, 2.1, -0.65, 0.65, 0, 0.1)
    for i in range(5):
        x = (i - 2) * BAY
        box(x - 0.04, x + 0.04, -0.6, 0.6, 0.1, 0.3, bm)
    obj_from(bm, "Rack", DARK, (0, 0, LIFT))
    at = Vector((1.6, -1.6, LIFT))
    obj_from(prism([(-0.95, 0), (0.95, 0), (-0.95, math.tan(SLOPE) * 1.9)], -0.6, 0.6), "Ramp", DARK, at)
    items = [("Block", box(-0.42, 0.42, -0.5, 0.5, 0, 0.8), ORANGE, 1.0), ("Crate", crate(), BLUE, 0.62),
             ("Drum", drum(), STEEL, 1.15), ("Generator", generator(), BODY, 0.95)]
    for i, (name, bm, color, k) in enumerate(items):
        ob = obj_from(bm, name, color, ((i - 1.5) * BAY, 0, TOP))
        ob.scale = (k, k, k)
        smooth(ob)
    for name in ("Rack", "Ramp"):
        bpy.data.objects[name].hide_select = True
    tilted = obj_from(canister(), "Canister", STEEL)
    tilted.matrix_world = (Matrix.Translation(at + Vector((-0.1, 0, math.tan(SLOPE) * 1.05)))
                           @ Matrix.Rotation(SLOPE, 4, "Y") @ Matrix.Scale(0.55, 4))
    bpy.context.view_layer.update()
    smooth(tilted)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    rec.look((0.55, -0.5, 0.4), 8.0, -26, 30)


def type_in(rec, text):
    """Type a number into a running transform (it needs characters, not only keys)."""
    names = {"1": "ONE", ".": "PERIOD", "5": "FIVE"}
    xy = {"x": int(rec.region.x + rec.mouse[0]), "y": int(rec.region.y + rec.mouse[1])}
    for ch in text:
        rec.chip(ch)
        rec.win.event_simulate(type=names[ch], value="PRESS", unicode=ch, **xy)
        yield
        rec.win.event_simulate(type=names[ch], value="RELEASE", **xy)
        yield from rec.wait(0.2)


def play(rec):
    rec.mouse = list(rec.point((-0.6, -2.0, 0)))
    block = (-1.5 * BAY, -0.5, TOP + 0.4)
    rec.step("One of them has the right size", "The orange block fits its bay, the other parts do not. Make the block "
             "active, then select everything.", ["LMB", "A"])
    yield from rec.wait(0.9)
    yield from select(rec, block)
    yield from rec.key("A", after=0.6)
    rec.step("Match dimensions", "Every part now has the width, depth and height of the active one. Place and turn stay "
             "as they were.", ["F5"])
    yield from rec.key("F5", after=1.5)
    rec.step("Tilted parts too", "The one on the ramp is measured along its own axes, so it keeps its slope.")
    yield from rec.move(rec.point((1.5, -1.75, 0.8)), 0.8)
    yield from rec.wait(1.0)
    rec.step("The block is your gauge", "Make it taller, here with S, Z and 1.5, and press F5 again. The rest follows.",
             ["S", "Z", "F5"])
    yield from select(rec, block)
    yield from rec.key("S", after=0.2)
    yield from rec.key("Z", after=0.2)
    yield from type_in(rec, "1.5")
    yield from rec.key("RET", "Enter", after=0.4)
    yield from rec.key("A", after=0.4)
    yield from rec.key("F5", after=1.1)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-26, 2.2)
    yield from rec.wait(0.8)
