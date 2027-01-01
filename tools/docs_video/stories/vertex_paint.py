import math

import bmesh
import bpy
from kit import LIFT, activate, hide_cursor, obj_from, smooth

META = {"op": "iops.mesh_vertex_paint", "title": "Vertex Paint", "poster": 0.8}
SIDES, WALL = 10, 1.5          # the skirt with big flat faces
SEG, DOME = 90, 1.05
H = 0.6


def scene(rec):
    bm = bmesh.new()

    def ring(r, z, n, turn=0.0):
        return [bm.verts.new((r * math.cos(a), r * math.sin(a), z))
                for a in (2 * math.pi * (i + turn) / n for i in range(n))]

    def bridge(a, b):
        n = len(a)
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))

    rows = [ring(WALL - 0.06, 0.0, SIDES), ring(WALL, 0.06, SIDES), ring(WALL, H, SIDES), ring(WALL - 0.08, H + 0.08, SIDES)]
    for a, b in zip(rows, rows[1:]):
        bridge(a, b)
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    prof = [(DOME, H + 0.06), (DOME, H + 0.14), (DOME, H + 0.22)]
    prof += [(DOME * math.cos(a), H + 0.22 + 1.0 * math.sin(a)) for a in (math.pi / 2 * k / 26 for k in range(1, 24))]
    dome = [ring(r, z, SEG) for r, z in prof]
    for a, b in zip(dome, dome[1:]):
        bridge(a, b)
    bm.faces.new(dome[-1])
    ob = obj_from(bm, "Housing", (1, 1, 1, 1), (0, 0, LIFT))
    smooth(ob)
    attr = ob.data.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
    for d in attr.data:
        d.color = (0.16, 0.19, 0.24, 1)
    ob.data.color_attributes.active_color = attr
    activate(ob)
    hide_cursor()
    rec.space.shading.color_type = "VERTEX"
    rec.look((0.8, 0.1, 0.9), 6.9, 28, 24)


def skirt(rec, i, z=0.33):
    a = 2 * math.pi * (i + 0.5) / SIDES
    r = WALL * math.cos(math.pi / SIDES)
    return rec.point((r * math.cos(a), r * math.sin(a), z))


def dome(rec, deg, k):
    a, b = math.radians(deg), math.pi / 2 * k
    return rec.point((DOME * math.cos(b) * math.cos(a), DOME * math.cos(b) * math.sin(a), H + 0.24 + 1.0 * math.sin(b)))


def stroke(rec, path, seconds, label="LMB drag", approach=0.5, **mods):
    yield from rec.move(path(0), approach)
    yield from rec.wait(0.1)
    rec.mods.update(mods)
    yield from rec.press(label)
    rec.chips[-1][2] = rec.frame + round(seconds * 30)
    yield from rec.move(path, seconds)
    yield from rec.release()
    for m in mods:
        rec.mods[m] = False
    yield from rec.wait(0.3)


def play(rec):
    rec.mouse = list(skirt(rec, 6, -0.3))
    rec.step("Fill single faces", "In face mode a click colors the face under the mouse, with a hard border.",
             ["3", "Shift + R"])
    yield from rec.wait(0.4)
    rec.run("iops.mesh_vertex_paint", "iOps Pie › Paint")
    yield from rec.wait(0.4)
    yield from rec.key("THREE", "3", after=0.2)
    yield from rec.key("R", "Shift + R", shift=True, after=0.2)
    yield from rec.wheel(10, shift=True, label="Shift + Wheel", every=0.04, after=0.1)
    for i in (6, 7, 8):
        yield from rec.move(skirt(rec, i), 0.45)
        yield from rec.click(after=0.15)
    yield from rec.wait(0.2)
    rec.step("A hard brush", "Alt + Wheel changes the falloff. Constant paints a band without a soft edge.",
             ["R", "Alt + Wheel"])
    yield from rec.key("R", after=0.2)
    yield from rec.move(dome(rec, -135, 0.4), 0.6)
    yield from rec.key("TAB", "Tab", after=0.3)
    yield from rec.wheel(1, up=False, alt=True, label="Alt + Wheel", after=0.4)
    yield from stroke(rec, lambda k: dome(rec, -135 + 155 * k, 0.4), 1.3)
    rec.step("Erase to the old color", "With Ctrl the brush brings back the colors from before the tool.", ["Ctrl + LMB"])
    yield from rec.move(dome(rec, -95, 0.05), 0.5)
    yield from rec.wheel(7, up=False, ctrl=True, label="Ctrl + Wheel", every=0.05, after=0.1)
    for a in (-95, -62, -29):
        yield from stroke(rec, lambda k, a=a: dome(rec, a, 0.05 + 0.7 * k), 0.5, "Ctrl + LMB", 0.4, ctrl=True)
    rec.step("Blur", "T turns the brush into a blur. The hard borders become soft where it passes.", ["T"])
    yield from rec.key("T", after=0.2)
    yield from rec.wheel(6, ctrl=True, label="Ctrl + Wheel", every=0.07, after=0.1)
    yield from stroke(rec, lambda k: dome(rec, 20 - 155 * k, 0.33), 1.2)
    rec.step("No mode switch", "All of this happened in Object Mode, and it is one undo step.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.2)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-30, 1.6)
    yield from rec.wait(0.7)
