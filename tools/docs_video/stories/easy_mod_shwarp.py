import math

import bmesh
import bpy
from align_between_two import call, panel_on, select, widget
from mesh_to_grid import type_in
from kit import BODY, DARK, LIFT, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix

META = {"op": "iops.modifier_easy_shwarp", "title": "Easy Mod: Shwarp", "poster": 0.95}
ORANGE = (0.85, 0.52, 0.25, 1)
BLUE = (0.26, 0.46, 0.60, 1)
R = 1.0                                 # the tank, its axis is X
AXIS = 1.15 + LIFT
NOZZLES = ((0.42, -0.15), (1.15, 0.35), (1.88, -0.15))


def tiles(nx, ny, size, gap, cuts=5):
    """A flat sheet of separate tiles, fine enough to bend."""
    bm = bmesh.new()
    for i in range(nx):
        for j in range(ny):
            x0, y0 = ((i - nx / 2) * size, (j - ny / 2) * size)
            d = (size - gap) / cuts
            v = [[bm.verts.new((x0 + gap / 2 + d * a, y0 + gap / 2 + d * b, 0)) for b in range(cuts + 1)]
                 for a in range(cuts + 1)]
            for a in range(cuts):
                for b in range(cuts):
                    bm.faces.new((v[a][b], v[a + 1][b], v[a + 1][b + 1], v[a][b + 1]))
    return bm


def nozzle(name, x, y):
    """A flanged pipe with a wide skirt; the rim of the skirt is the vertex group."""
    seg = 64
    prof = [(0.34, 0.0), (0.34, 0.03), (0.15, 0.10), (0.15, 0.42), (0.22, 0.42), (0.22, 0.5), (0.1, 0.5), (0.1, 0.06),
            (0.28, 0.0)]
    ob = obj_from(lathe(prof, seg), name, ORANGE, (x, y, AXIS + R + 0.1))
    vg = ob.vertex_groups.new(name="Rim")
    vg.add([v.index for v in ob.data.vertices if v.co.z < 0.001], 1.0, "REPLACE")
    bpy.context.view_layer.update()
    smooth(ob)
    return ob


def scene(rec):
    panel_on(rec)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=96, radius1=R, radius2=R, depth=4.6,
                          matrix=Matrix.Rotation(math.pi / 2, 4, "Y"))
    tank = obj_from(bm, "Tank", BODY, (0, 0, AXIS))
    smooth(tank)
    bm = bmesh.new()
    for x in (-1.7, 1.7):
        prism([(x - 0.15, 0), (x + 0.15, 0), (x + 0.15, 0.55), (x - 0.15, 0.55)], -0.75, 0.75, bm=bm)
    obj_from(bm, "Saddles", DARK, (0, 0, LIFT))
    obj_from(tiles(5, 4, 0.36, 0.05), "Sheet", BLUE, (-1.15, 0, AXIS + R + 0.35))
    for i, (x, y) in enumerate(NOZZLES):
        nozzle(f"Nozzle {i}", x, y)
    sheet = bpy.data.objects["Sheet"]
    bpy.ops.object.select_all(action="DESELECT")
    sheet.select_set(True)
    tank.select_set(True)
    bpy.context.view_layer.objects.active = tank
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    bpy.context.preferences.view.show_tooltips = False
    rec.look((-0.15, 0, 0.95), 7.6, 18, 30)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.55, 0)))
    rec.step("A flat sheet, a round tank", "Select the sheet, then the tank as the active one: that is the target.")
    yield from rec.wait(1.2)
    call(rec, "modifier_easy_shwarp", "iOps Pie › Easy SHWARP")
    yield from rec.wait(0.5)
    rec.step("Offset", "The tiles drop straight down and lie exactly in the surface. An offset of 2 cm brings them out.",
             ["Offset"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    yield from rec.move(widget(rec, 440, 90), 0.5)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)
    yield from type_in(rec, "0.02")
    yield from rec.key("RET", "Enter", after=0.9)

    rec.step("Three parts at once", "Every selected mesh gets the modifier. But these nozzles are flattened onto the tank.",
             ["LMB", "Shift + LMB"])
    bpy.ops.object.select_all(action="DESELECT")
    for i, (x, y) in enumerate(NOZZLES):
        yield from select(rec, (x, y - 0.14, AXIS + R + 0.35), extend=i > 0, after=0.05)
    yield from select(rec, (0.3, -0.9, AXIS), extend=True)
    call(rec, "modifier_easy_shwarp", "iOps Pie › Easy SHWARP")
    yield from rec.wait(1.0)
    rec.step("Use vertex groups", "Tick it, and only the first vertex group follows. Here that is the lower rim: the skirt "
             "takes the shape of the tank.", ["Use vertex groups"])
    yield from rec.move(widget(rec, 284, 189), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.2)

    rec.step("It stays live", "Move the middle nozzle into the row: its skirt follows the tank all the way.", ["G", "Y"])
    panel_on(rec, False)
    x, y = NOZZLES[1]
    yield from select(rec, (x, y - 0.14, AXIS + R + 0.35))
    yield from rec.key("G", after=0.1)
    yield from rec.key("Y", after=0.1)
    a, b = rec.point((x, y, AXIS + R)), rec.point((x, y - 0.5, AXIS + R))
    m = tuple(rec.mouse)
    yield from rec.move((m[0] + b[0] - a[0], m[1] + b[1] - a[1]), 1.2)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-25, 1.8)
    yield from rec.wait(0.8)
