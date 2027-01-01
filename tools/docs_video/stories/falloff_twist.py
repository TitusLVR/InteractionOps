import math

import bmesh
import bpy
from kit import DARK, LIFT, STEEL, edit, hide_cursor, lathe, obj_from, smooth

META = {"op": "iops.mesh_falloff_rotate", "title": "Falloff: twist and taper", "poster": 0.8}
FOOT, TIP, ROWS = 0.4, 2.7, 20
CHORD, THICK = 0.62, 0.13


def scene(rec):
    c = 0.04
    hub = obj_from(lathe([(0.0, 0.0), (1.0 - c, 0.0), (1.0, c), (1.0, FOOT - 0.12), (0.88, FOOT), (0.0, FOOT)], 64),
                   "Hub", DARK, (0, 0, LIFT))
    smooth(hub)
    bm = bmesh.new()
    n = 20
    rings = []
    for k in range(ROWS + 1):
        z = FOOT + (TIP - FOOT) * k / ROWS
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            x = CHORD * math.cos(a)
            y = THICK * math.sin(a) * (1 - 0.35 * math.cos(a))
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    blade = obj_from(bm, "Blade", STEEL, (0, 0, LIFT))
    smooth(blade)
    edit(blade, "EDGE")
    hide_cursor()
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.wm.tool_set_by_id(name="iops.falloff_tool", space_type="VIEW_3D")
    rec.look((0.35, 0, 1.4), 7.6, 28, 16)


def play(rec):
    rec.mouse = list(rec.point((1.5, -0.6, 0.8)))
    rec.step("A field over the blade", "Shift + F fits a linear field. The colors show the weight: from nothing to full.",
             ["Shift + F"])
    yield from rec.wait(0.6)
    yield from rec.key("F", "Shift + F", shift=True, after=1.0)
    rec.step("Keep the root still", "Drag the Start handle up. Everything below it stays in place.", ["LMB drag"])
    yield from rec.move(rec.point((0, 0, FOOT + LIFT)), 0.8)
    yield from rec.wait(0.2)
    yield from rec.press("LMB drag")
    yield from rec.move(rec.point((0, 0, FOOT + 0.45)), 0.8)
    yield from rec.release()
    yield from rec.wait(0.5)
    rec.step("Twist", "Rotate around Z: the tip turns the most, the root not at all.", ["R", "Z"])
    yield from rec.move(rec.point((1.1, 0, 1.9)), 0.6)
    yield from rec.key("R", after=0.2)
    yield from rec.key("Z", after=0.3)
    yield from rec.type("65", after=0.7)
    rec.step("Change the curve on the way", "The brackets switch the falloff curve while the rotation is still live.", ["]"])
    yield from rec.key("RIGHT_BRACKET", "]", after=0.7)
    yield from rec.key("RIGHT_BRACKET", "]", after=0.7)
    yield from rec.click(after=0.4)
    rec.step("Taper", "The same field, now with Scale and without Z: the tip gets narrow.", ["S", "Shift + Z"])
    yield from rec.key("S", after=0.2)
    yield from rec.key("Z", "Shift + Z", shift=True, after=0.3)
    yield from rec.type(".45", after=0.6)
    yield from rec.click(after=0.4)
    rec.step("Lean", "Move along X bends the blade to the side.", ["G", "X"])
    yield from rec.key("G", after=0.2)
    yield from rec.key("X", after=0.3)
    yield from rec.type(".5", after=0.6)
    yield from rec.click(after=0.4)
    rec.step("One field, three moves", "A twisted, tapered fan blade with the root where it was.")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-35, 2.0)
    yield from rec.wait(0.7)
