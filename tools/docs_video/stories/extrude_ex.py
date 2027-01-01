import bmesh
import bpy
from kit import LIFT, box, edit, hide_cursor, obj_from

META = {"op": "iops.mesh_extrude_ex", "title": "Extrude (Keep Edge Data)", "poster": 0.9}
BASE, TOP = 0.3, 1.0
LEFT, RIGHT, END = -1.15, 0.45, 1.5       # the two pads, the end of the base
HALF = 0.47


def scene(rec):
    bm = box(-1.95, END, -0.8, 0.8, 0.0, BASE)
    for x in (LEFT, RIGHT):
        box(x - HALF, x + HALF, -HALF, HALF, BASE, TOP, bm)
    weight = bm.edges.layers.float.new("bevel_weight_edge")
    for e in bm.edges:
        a, b = (v.co for v in e.verts)
        if abs(a.z - b.z) > 0.01:
            e[weight] = 1.0
    ob = obj_from(bm, "Bracket", location=(0, 0, LIFT))
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.limit_method = "WEIGHT"
    mod.width = 0.17
    mod.segments = 5
    mod.show_in_editmode = True
    edit(ob, "FACE", top(LEFT, TOP))
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False     # one would cover the model beside F9
    rec.look((1.4, 0.1, 0.8), 7.6, 28, 32)


def top(x, z):
    return lambda f: f.normal.z > 0.9 and abs(f.calc_center_median().z - z) < 0.01 \
        and abs(f.calc_center_median().x - x) < 0.1


def side(x):
    return lambda f: f.normal.x > 0.9 and abs(f.calc_center_median().x - x) < 0.01


def pick(test):
    bpy.ops.mesh.select_all(action="DESELECT")
    me = bpy.context.edit_object.data
    bm = bmesh.from_edit_mesh(me)
    for f in bm.faces:
        if test(f):
            f.select_set(True)
            bm.faces.active = f
    bmesh.update_edit_mesh(me)
    bpy.ops.ed.undo_push(message="Select")      # the redo in F9 starts from here


def native(rec):
    rec.chip("E", 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.view3d.edit_mesh_extrude_move_normal("INVOKE_DEFAULT")


def play(rec):
    rec.mouse = list(rec.point((LEFT + 1.1, -1.3, 0)))
    rec.step("Corners rounded by edge data", "The vertical edges carry a bevel weight, and a Bevel modifier rounds them.")
    yield from rec.wait(1.3)
    rec.step("Blender's own extrude", "The new side edges get no bevel weight, so the rounding stops at the old top.", ["E"])
    yield from rec.move(rec.point((LEFT, 0, TOP + LIFT)), 0.6)
    yield from rec.wait(0.2)
    native(rec)
    yield from rec.wait(0.3)
    yield from rec.move(rec.point((LEFT, 0, TOP + 0.6 + LIFT)), 0.9)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.9)

    pick(top(RIGHT, TOP))
    rec.step("Extrude (Keep Edge Data)", "The new edges take the bevel weight over, and the corners stay round to the top.",
             ["Alt + E"])
    yield from rec.move(rec.point((RIGHT, 0, TOP + LIFT)), 0.7)
    yield from rec.wait(0.2)
    rec.run("iops.mesh_extrude_ex", "Alt + E › Extrude (Keep Edge Data)")
    yield from rec.wait(0.4)
    yield from rec.move(rec.point((RIGHT, 0, TOP + 0.6 + LIFT)), 0.9)
    yield from rec.wait(0.2)
    yield from rec.click(after=1.0)

    pick(side(END))
    rec.step("Make the base longer", "The marked corners now lie inside the plate, and their marks run along it.", ["Alt + E"])
    yield from rec.move(rec.point((END, 0, BASE / 2 + LIFT)), 0.7)
    rec.run("iops.mesh_extrude_ex", "Alt + E › Extrude (Keep Edge Data)")
    yield from rec.wait(0.4)
    yield from rec.move(rec.point((END + 0.9, 0, BASE / 2 + LIFT)), 0.9)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.9)
    rec.step("Move the corners to the end", "In F9 turn From Selection off and Clear Selected on. Only the new end is round.",
             ["F9"])
    yield from rec.move((1300, 600), 0.6)
    yield from rec.key("F9", after=0.7)
    yield from rec.move((1515, 480), 0.5)
    yield from rec.click(after=0.5)
    yield from rec.move((1515, 432), 0.3)
    yield from rec.click(after=0.9)
    yield from rec.move((800, 960), 0.5)
    rec.send("ESC", "PRESS")               # closes the popup
    yield
    rec.send("ESC", "RELEASE")
    yield from rec.wait(0.2)
    rec.step("Corners stay corners", "The pad on the right grew with its corners. On the left: what Blender's own extrude leaves.")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(35, 2.0)
    yield from rec.wait(0.6)
