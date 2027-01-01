import math

import bmesh
import bpy
from align_between_two import call, panel_on, widget
from kit import BODY, DARK, LIFT, activate, box, edit, hide_cursor, obj_from

META = {"op": "iops.mesh_snapshot", "title": "Mesh Snapshot", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
BLUE = (0.45, 0.62, 0.78, 1)
# x, half width, lower and upper height of each station of the hull
STATIONS = [(-1.75, 0.16, 0.10, 0.10), (-1.45, 0.42, 0.24, 0.24), (-0.9, 0.62, 0.32, 0.42), (-0.35, 0.68, 0.34, 0.60),
            (0.25, 0.66, 0.34, 0.58), (0.85, 0.56, 0.30, 0.42), (1.4, 0.40, 0.24, 0.30), (1.75, 0.26, 0.18, 0.20)]
AXIS = 0.62
RIBS = [-90, -55, -18, 18, 52, 90]


def scene(rec):
    panel_on(rec)
    bm = bmesh.new()
    rows = []
    for x, w, lo, up in STATIONS:
        rows.append([bm.verts.new((x, -w * math.cos(math.radians(a)) if abs(a) < 90 else 0.0,
                                   AXIS + (up if a > 0 else lo) * math.sin(math.radians(a)))) for a in RIBS])
    for a, b in zip(rows, rows[1:]):
        for k in range(len(RIBS) - 1):
            bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    hull = obj_from(bm, "Hull", BODY, (0, 0, LIFT))
    for p in hull.data.polygons:
        p.use_smooth = True
    m = hull.modifiers.new("Mirror", "MIRROR")
    m.use_axis = (False, True, False)
    m.use_clip = True
    m.show_on_cage = True
    s = hull.modifiers.new("Subdivision", "SUBSURF")
    s.levels = 3
    s.show_on_cage = True
    bm = box(-0.95, -0.75, -0.5, 0.5, 0, 0.42)
    box(0.7, 0.9, -0.45, 0.45, 0, 0.42, bm)
    obj_from(bm, "Stand", DARK, (0, 0, LIFT))
    edit(hull, "FACE")
    canopy()
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    rec.look((0.0, 0, 1.0), 5.6, 24, 22)


def canopy():
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    for f in bm.faces:
        c = f.calc_center_median()
        if -0.95 < c.x < 0.9 and c.z > AXIS + 0.25:
            f.select_set(True)
    bmesh.update_edit_mesh(bpy.context.edit_object.data)
    bpy.ops.ed.undo_push(message="Select")


def lift(ob, dz, seconds):
    start = ob.location.z
    n = round(seconds * 30)
    for i in range(1, n + 1):
        k = i / n
        ob.location.z = start + dz * k * k * (3 - 2 * k)
        yield


def newest(color):
    ob = bpy.data.collections["iops_mesh_snapshot"].objects[-1]
    ob.color = color
    activate(ob)
    return ob


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.9, 0)))
    rec.step("A piece of the hull", "Half a mesh with Mirror and Subdivision. The selected faces become a part of their own.")
    yield from rec.wait(1.8)
    rec.step("Take the snapshot", "The copy goes to its own collection. The hull stays as it is, and you stay in Edit Mode.",
             ["Mesh Snapshot"])
    call(rec, "mesh_snapshot", "iOps Pie › Mesh Snapshot")
    yield from rec.wait(1.3)
    rec.step("The modifiers come along", "Both are live on the copy. Subdivision rounds its open edge, so it does not fit the "
             "hull exactly.")
    bpy.ops.object.mode_set(mode="OBJECT")
    first = newest(BLUE)
    yield from lift(first, 1.05, 1.1)
    bpy.ops.ed.undo_push(message="Move")
    yield from rec.wait(1.1)
    hull = bpy.data.objects["Hull"]
    activate(hull)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.ed.undo_push(message="Edit Mode")     # the redo in the panel starts from here
    yield from rec.wait(0.4)
    rec.step("Evaluated", "Takes the faces as the viewport shows them, with the modifiers baked in.", ["Evaluated"])
    call(rec, "mesh_snapshot", "iOps Pie › Mesh Snapshot")
    yield from rec.wait(0.5)
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.5)
    yield from rec.move(widget(rec, 46, 95), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.9)
    rec.step("An exact cut", "The edge runs along the hull, ready for a hatch or a panel.")
    panel_on(rec, False)
    bpy.ops.object.mode_set(mode="OBJECT")
    second = newest(ORANGE)
    yield from lift(second, 0.5, 1.0)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-35, 2.2)
    yield from rec.wait(0.8)
