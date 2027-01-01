import math
import random

import bmesh
import bpy
from align_between_two import call, panel_on, widget
from kit import LIFT, edit, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.mesh_to_tris_to_quads", "title": "Tris to Quads", "poster": 0.95}
NX, NY = 18, 9
W, D, T = 3.6, 1.8, 0.12


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    return mat


def height(x):
    return 0.85 * math.cos(x / W * math.pi) ** 1 + 0.12


def scene(rec):
    """A mudguard: an arched sheet, triangulated every which way, with warning stripes along the diagonals."""
    bpy.context.preferences.view.show_tooltips = False
    panel_on(rec)
    rnd = random.Random(3)
    bm = bmesh.new()
    cell = W / NX
    top = [[bm.verts.new((-W / 2 + cell * i, -D / 2 + D / NY * j, height(-W / 2 + cell * i))) for j in range(NY + 1)]
           for i in range(NX + 1)]
    low = [[bm.verts.new(v.co - Vector((0, 0, T))) for v in row] for row in top]
    for i in range(NX):
        for j in range(NY):
            a, b, c, d = top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]
            k = (i - j) % 6
            if k == 0 or k == 3:            # the edge of a stripe runs along this diagonal
                f, g = bm.faces.new((a, b, c)), bm.faces.new((a, c, d))
                f.material_index, g.material_index = (1, 0) if k == 0 else (0, 1)
            else:
                m = 1 if k in (1, 2) else 0
                tris = ((a, b, c), (a, c, d)) if rnd.random() < 0.5 else ((a, b, d), (b, c, d))
                for t in tris:
                    bm.faces.new(t).material_index = m
            bm.faces.new((low[i][j], low[i][j + 1], low[i + 1][j + 1], low[i + 1][j]))
    for i in range(NX):
        for j in (0, NY):
            bm.faces.new((top[i][j], top[i + 1][j], low[i + 1][j], low[i][j]))
    for j in range(NY):
        for i in (0, NX):
            bm.faces.new((top[i][j], top[i][j + 1], low[i][j + 1], low[i][j]))
    ob = obj_from(bm, "Guard", location=(0, 0, LIFT))
    ob.data.materials.append(material("Gray", (0.42, 0.47, 0.54, 1)))
    ob.data.materials.append(material("Stripe", (0.85, 0.45, 0.12, 1)))
    rec.space.shading.color_type = "MATERIAL"
    edit(ob, "FACE")
    bpy.ops.mesh.select_all(action="SELECT")
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.space.overlay.show_faces = False        # the colors stay readable under the selection
    rec.look((-0.45, 0, 0.4), 6.2, 18, 38)


def play(rec):
    rec.mouse = list(rec.point((1.0, -1.25, 0)))
    rec.step("A mess of triangles", "An imported mudguard, all faces selected. The stripes are a second material.")
    yield from rec.wait(1.5)
    rec.step("One click", "Everything is split and joined again into clean quads. But pairs joined across a stripe turned "
             "its edge into steps.")
    call(rec, "mesh_to_tris_to_quads", "iOps Pie › Tris to Quads")
    yield from rec.wait(1.8)
    rec.step("Compare Materials", "No pair is joined across a material border now. Only the edge of a stripe keeps its "
             "triangles.", ["Compare Materials"])
    yield from rec.move(widget(rec, 90, 24), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.6)
    yield from rec.move(widget(rec, 46, 732), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.4)
    rec.step("Clean quads, straight stripes", "The same works for seams, sharp edges, UVs and color attributes.")
    panel_on(rec, False)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.move(rec.point((1.0, -1.25, 0)), 0.5)
    yield from rec.orbit(-35, 2.2)
    yield from rec.wait(0.9)
