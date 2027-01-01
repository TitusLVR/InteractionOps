import math

import bmesh
import bpy
from align_between_two import call, panel_on, widget
from kit import BODY, DARK, LIFT, STEEL, box, edit, hide_cursor, lathe, obj_from, smooth
from mathutils import Matrix

META = {"op": "iops.mesh_quick_snap", "title": "Quick Snap", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
SEG = 24
R = 0.34                            # the tube
TANK_Z, TANK_R = 0.80, 0.62
LOW, HIGH, FLANGE = 1.54, 1.94, 2.10        # both ends of the tube, the flange above it


def scene(rec):
    panel_on(rec)
    bm = box(-1.25, 1.25, -0.9, 1.25, 0, 0.1)
    for x in (-0.7, 0.7):
        box(x - 0.12, x + 0.12, -0.42, 0.42, 0.1, 0.42, bm)
    box(-0.45, 0.45, 0.85, 1.15, 0.1, 2.6, bm)            # a column that carries the head
    box(-0.45, 0.45, -0.45, 0.85, 2.28, 2.6, bm)
    obj_from(bm, "Frame", DARK, (0, 0, LIFT))
    n = 7                                               # the tank, rows of quads along X
    prof = [(0, -1.05), (TANK_R - 0.1, -1.05)] + [(TANK_R, -0.95 + 1.9 * i / n) for i in range(n + 1)] \
        + [(TANK_R - 0.1, 1.05), (0, 1.05)]
    bm = lathe(prof, 40)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bm.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
    tank = obj_from(bm, "Tank", BODY, (0, 0, TANK_Z + LIFT))
    flange = obj_from(lathe([(R, 0), (0.5, 0), (0.5, 0.1), (0.4, 0.1), (0.4, 0.2), (R, 0.2)], SEG), "Flange", STEEL,
                      (0, 0, FLANGE + LIFT))
    bm = bmesh.new()                                    # an open tube with two rough ends
    zs = [LOW, LOW + 0.14, HIGH - 0.14, HIGH]
    rings = []
    for k, z in enumerate(zs):
        ring = []
        for i in range(SEG):
            a = 2 * math.pi * i / SEG
            wob = 0.045 * math.sin(3 * a + 1) + 0.03 * math.sin(7 * a) if k == 3 else 0
            r = R + (0.02 * math.sin(5 * a) if k == 3 else 0)
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z + wob)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(SEG):
            bm.faces.new((a[i], a[(i + 1) % SEG], b[(i + 1) % SEG], b[i]))
    tube = obj_from(bm, "Tube", ORANGE, (0, 0, LIFT))
    bpy.context.view_layer.update()
    for ob in (tank, flange, tube):
        smooth(ob, 50)
    edit(tube, "VERT")
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    rec.look((-0.35, 0, 1.12), 6.2, 28, 17)


def ring(z):
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    for v in bm.verts:
        v.select_set(abs(v.co.z - z) < 0.09)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(bpy.context.edit_object.data)
    bpy.ops.ed.undo_push(message="Select")


def play(rec):
    rec.mouse = list(rec.point((1.1, -1.4, 1.2)))
    rec.step("A tube that fits nowhere", "The upper rim is ragged, the lower one ends above the tank.")
    yield from rec.wait(1.5)
    rec.step("Snap to the nearest points", "The selected rim jumps onto the flange: both have the same number of points, so "
             "it fits exactly.", ["Quick Snap"])
    yield from rec.move(rec.point((R, -0.05, HIGH)), 0.6)
    ring(HIGH)
    yield from rec.wait(0.7)
    call(rec, "mesh_quick_snap", "iOps Pie › Quick Snap")
    yield from rec.wait(1.2)
    rec.step("No matching points", "On the tank there are only a few points, so the rim bunches up on them.")
    yield from rec.move(rec.point((R, -0.05, LOW)), 0.6)
    ring(LOW)
    yield from rec.wait(0.6)
    call(rec, "mesh_quick_snap", "iOps Pie › Quick Snap")
    yield from rec.wait(1.2)
    rec.step("Surface snap", "Takes the closest place on the surface instead. The rim follows the curve of the tank.",
             ["Surface snap"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.5)
    yield from rec.move(widget(rec, 290, 92), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.1)
    rec.step("No gaps left", "The tube closes the line between the two parts.")
    panel_on(rec, False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-40, 2.2)
    yield from rec.wait(0.8)
