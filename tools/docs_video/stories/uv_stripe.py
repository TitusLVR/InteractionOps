import math

import bmesh
import bpy
from kit import LIFT, edit, hide_cursor, obj_from
from mathutils import Vector
from uv_pipe import texture

META = {"op": "iops.mesh_uv_stripe", "title": "UV Stripe", "poster": 0.95}
HALF = 0.34


def path():
    """An S bend over a hump: (center, side) pairs."""
    at, ang, out = Vector((-1.9, -0.75, 0)), 0.0, []
    out.append((at.copy(), ang))
    for length, turn, n in ((0.6, 0, 2), (1.5, 1.35, 10), (0.25, 0, 1), (1.5, -1.35, 10), (0.6, 0, 2)):
        for _ in range(n):
            ang += turn / n / 2
            at = at + Vector((math.cos(ang), math.sin(ang), 0)) * (length / n)
            ang += turn / n / 2
            out.append((at.copy(), ang))
    n = len(out) - 1
    return [(c + Vector((0, 0, 0.15 + 0.5 * math.sin(math.pi * i / n) ** 2)),
             Vector((-math.sin(a), math.cos(a), 0)) * HALF) for i, (c, a) in enumerate(out)]


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    bm = bmesh.new()
    rows = []
    for c, s in path():
        l, r = c + s, c - s
        rows.append([bm.verts.new(p) for p in (l, r, (r.x, r.y, 0), (l.x, l.y, 0))])
    for a, b in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j])).material_index = min(j, 1)
    for row in (rows[0], rows[-1]):
        bm.faces.new(row).material_index = 1
    bm.normal_update()
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            c = lp.vert.co
            lp[uv].uv = (c.x * 0.3 + 0.5166, c.y * 0.3 + 0.5)
    ob = obj_from(bm, "Ramp", (1, 1, 1, 1), (0, 0, LIFT))
    texture(ob, 38)                         # with the offset above: an orange column lands on the middle of the strip
    side = bpy.data.materials.new("Side")
    side.diffuse_color = (0.3, 0.33, 0.38, 1)
    ob.data.materials.append(side)
    rec.space.shading.color_type = "TEXTURE"
    rec.space.overlay.show_faces = False
    edit(ob, "FACE", lambda f: f.material_index == 0)
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((1.3, 0.3, 0.1), 7.2, 8, 48)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.6, 0)))
    rec.step("A road with a bend", "The top faces are selected. Their UVs come from a top view, so the stripes run "
             "across the road at any angle.")
    yield from rec.wait(1.5)
    rec.step("Straight, but torn", "Every piece is laid out straight now. A bend cannot unroll without stretch, so the "
             "road is torn at the bright lines.")
    rec.run("iops.mesh_uv_stripe", "Edit Pie › UV Stripe")
    yield from rec.wait(1.9)
    rec.step("A: along the road", "A turns the strips, and the pattern follows the road.", ["A"])
    yield from rec.key("A", after=1.2)
    rec.step("Allow more stretch", "Alt + Wheel raises the Stretch Limit. The tears are gone and the road is one "
             "strip.", ["Alt", "Wheel"])
    yield from rec.wheel(5, label="Alt + Wheel", every=0.3, after=1.3, alt=True)
    rec.step("Cut it yourself", "Point at a cross edge and click to tear the strip there. Click again to mend it.",
             ["LMB"])
    c = path()[13][0]
    yield from rec.move(rec.point(c + Vector((0, 0, LIFT))), 0.8)
    yield from rec.wait(0.4)
    yield from rec.click(after=1.1)
    yield from rec.click(after=0.9)
    rec.step("One line to the end", "Space keeps the result. The center line runs through both bends.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.4)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(25, 1.8)
    yield from rec.wait(0.8)
