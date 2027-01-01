import bmesh
import bpy
from kit import BODY, LIFT, activate, edit, hide_cursor, obj_from, prism

META = {"op": "iops.bevel_edge_data_fix", "title": "Bevel Edge Data Fix", "poster": 0.92}


def part(name, x):
    """A bracket: every hard edge is marked as a seam and as sharp, a Bevel modifier adds the holding loops."""
    bm = prism([(-0.6, 0), (0.6, 0), (0.6, 0.34), (-0.05, 0.34), (-0.2, 0.55), (-0.2, 1.15), (-0.6, 1.15)], -0.45, 0.45)
    ob = obj_from(bm, name, BODY, (x, 0, LIFT))
    edit(ob, "EDGE")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=1.0)
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        e.seam, e.smooth = True, False
    bmesh.update_edit_mesh(ob.data)
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in ob.data.polygons:
        p.use_smooth = True
    b = ob.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.profile = 0.075, 2, 1.0
    b.limit_method = "ANGLE"
    b.show_in_editmode = False
    return ob


def scene(rec):
    part("Plain", -0.95)
    activate(part("Fixed", 0.95))
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    bpy.context.preferences.themes[0].view_3d.edge_width = 3
    rec.look((0.2, 0, 0.45), 4.6, 24, 30)


def both(mode):
    fixed, plain = bpy.data.objects["Fixed"], bpy.data.objects["Plain"]
    if mode == "EDIT":
        activate(fixed)
        plain.select_set(True)
    bpy.ops.object.mode_set(mode=mode)
    if mode == "EDIT":
        bpy.ops.mesh.select_all(action="DESELECT")


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.8, 0)))
    fixed, plain = bpy.data.objects["Fixed"], bpy.data.objects["Plain"]
    both("EDIT")
    rec.step("Two brackets, marked edges", "Every hard edge is a seam and is marked sharp.")
    yield from rec.wait(1.6)
    both("OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    rec.step("A Bevel spoils the marks", "It adds the holding loops, but the hard edges go soft and the seams slip off the "
             "edge.")
    yield from rec.wait(1.8)
    activate(fixed)
    yield from rec.wait(0.3)
    rec.step("The fix", "On the right one the marks are back on the middle line of every bevel. It needs an even segment "
             "count and profile 1.")
    rec.run("iops.bevel_edge_data_fix", "iOps Pie › Bevel Edge Data Fix")
    yield from rec.wait(2.7)
    rec.step("Keep or collapse", "Enter keeps it live in the modifier stack. C applies everything and cleans up.",
             ["Enter", "C"])
    yield from rec.key("C", after=1.2)
    with bpy.context.temp_override(object=plain, active_object=plain, selected_objects=[plain]):
        bpy.ops.object.modifier_apply(modifier="Bevel")
    both("EDIT")
    rec.step("Compare the seams", "Left: the Bevel applied without the fix, with seams beside the edges and gaps at the "
             "corners. Right: closed seams on the edges.")
    yield from rec.wait(1.9)
    yield from rec.orbit(-22, 2.0)
    yield from rec.wait(0.9)
