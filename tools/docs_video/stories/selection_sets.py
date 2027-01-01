import math

import bmesh
import bpy
from kit import BODY, LIFT, edit, hide_cursor, lathe, obj_from
from mathutils import Matrix, Vector

META = {"op": "iops.ss_new", "title": "Selection Sets", "poster": 0.9}
N = 8
OUT = 6                                 # the bolt that leaves the set
TOP = 0.3 + LIFT                        # top of the flange
# the panel, from the top left corner of the area
ADD, ROW1, ROW2 = (1815, 461), (1372, 471), (1372, 515)
RECALL, REPLACE, SUBTRACT = (1452, 722), (1707, 722), (1600, 824)


def bolt_at(i, z=0.0):
    a = 2 * math.pi * (i + 0.5) / N
    return Vector((1.3 * math.cos(a), 1.3 * math.sin(a), TOP + z))


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    bm = lathe([(0.55, 0), (1.6, 0), (1.6, 0.3), (1.02, 0.3), (1.02, 0.95), (0.9, 1.07), (0.55, 1.07)], 48)
    body = len(bm.faces)
    for i in range(N):                      # the lower half sits in the flange
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.15, radius2=0.15, depth=0.4,
                              matrix=Matrix.Translation(bolt_at(i, -0.04 - LIFT)))
    ob = obj_from(bm, "Cover", BODY, (0, 0, LIFT))
    edit(ob, "EDGE")
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        if all(abs(v.co.z - 0.95) < 1e-4 for v in e.verts):
            e.select = True
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.iops.ss_new(set_name="Rim")
    edit_faces(lambda f: f.index >= body)
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.space.show_region_ui = True
    rec.look((0.62, 0, 0.35), 7.2, 15, 42)


def edit_faces(test):
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    for f in bm.faces:
        if test(f):
            f.select_set(True)
    bmesh.update_edit_mesh(bpy.context.edit_object.data)


def at(rec, p):
    return (p[0] - rec.region.x, rec.area.height - p[1])


def press(rec, p, after=0.5, label="LMB", seconds=0.6):
    yield from rec.move(at(rec, p), seconds)
    yield from rec.wait(0.2)
    yield from rec.click(label, after=after)


def letters(rec, text):
    for ch in text:
        rec.chip(ch)
        xy = {"x": int(rec.region.x + rec.mouse[0]), "y": int(rec.region.y + rec.mouse[1])}
        rec.win.event_simulate(type=ch.upper(), value="PRESS", unicode=ch, **xy)
        yield
        rec.win.event_simulate(type=ch.upper(), value="RELEASE", **xy)
        yield from rec.wait(0.1)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.8, 0)))
    next(r for r in rec.area.regions if r.type == "UI").active_panel_category = "iOps"
    rec.step("Eight bolts, picked once", "Picking them again would take many clicks. The plus in the panel saves the "
             "selection as a set.", ["LMB"])
    yield from rec.wait(0.7)
    yield from press(rec, ADD, 0.7, seconds=0.8)
    rec.step("Give it a name", "Edit the name right in the list. The number shows how many faces it holds.", ["Enter"])
    rec.mods["ctrl"] = True
    yield from press(rec, ROW2, 0.3, label="Ctrl + LMB")
    rec.mods["ctrl"] = False
    yield from letters(rec, "Bolts")
    yield from rec.key("RET", "Enter", after=0.6)
    rec.step("A set knows its mode", "The rim was saved as edges. Select Set brings it back in Edge mode, the bolts "
             "in Face mode.", ["LMB"])
    yield from press(rec, ROW2, 0.3)        # the list is sorted by name: Bolts, Rim
    yield from press(rec, RECALL, 0.7)
    yield from press(rec, ROW1, 0.3)
    yield from press(rec, RECALL, 0.6)
    rec.step("Take one bolt out", "Shift + L drops the bolt under the cursor. Replace writes the new selection into the "
             "set: 56 faces.", ["Shift", "L", "LMB"])
    yield from rec.move(rec.point(bolt_at(OUT, 0.16)), 0.8)
    yield from rec.wait(0.2)
    yield from rec.key("L", "Shift + L", after=0.5, shift=True)
    yield from press(rec, REPLACE, 0.7)
    rec.step("All but the bolts", "Sets combine with any selection. Here A selects everything and Subtract takes the "
             "set away.", ["A", "LMB"])
    yield from rec.move(rec.point((0.9, -1.8, 0)), 0.6)
    yield from rec.key("A", after=0.4)
    yield from press(rec, SUBTRACT, 0.9)
    rec.step("The other seven", "Select Set picks them all at once, and they come up together.", ["LMB", "G", "Z"])
    yield from press(rec, RECALL, 0.6)
    yield from rec.move(rec.point((0.3, -1.5, 0.3)), 0.6)
    yield from rec.key("G", after=0.1)
    yield from rec.key("Z", after=0.1)
    x, y = rec.mouse
    yield from rec.move((x, y + 17), 0.6)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.6)
    yield from rec.orbit(-20, 1.0)
    yield from rec.wait(0.8)
