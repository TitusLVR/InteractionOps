import bmesh
import bpy
from align_between_two import call, panel_on, widget
from kit import LIFT, edit, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.mesh_edge_slide", "title": "Edge Slide: a hip roof", "poster": 0.85}
PLAN = [(-1.6, 0.0), (-0.1, 0.0), (-0.1, -1.2), (1.0, -1.2), (1.0, 0.0), (1.6, 0.0), (1.6, 1.1), (-1.6, 1.1)]
H = 0.75
FACES = (524, 489)                      # the Select: Faces button in the Adjust Last Operation panel


def scene(rec):
    bm = bmesh.new()
    low, top = ([bm.verts.new((x, y, z)) for x, y in PLAN] for z in (0.0, H))
    for i in range(len(PLAN)):
        j = (i + 1) % len(PLAN)
        bm.faces.new((low[i], low[j], top[j], top[i]))
    bm.faces.new(low)
    bm.faces.new(top)
    edit(obj_from(bm, "House", location=(0, 0, LIFT)), "EDGE")
    me = bpy.context.edit_object.data
    bm = bmesh.from_edit_mesh(me)
    for e in bm.edges:
        if all(v.co.z > H - 1e-4 for v in e.verts):
            e.select_set(True)
    bmesh.update_edit_mesh(me)
    bpy.ops.ed.undo_push(message="Select outline")              # the panel redoes the operator from here
    bpy.context.preferences.view.show_tooltips = False          # one would cover the button that is clicked
    hide_cursor()
    rec.look((0.65, 0.0, 0.5), 6.4, 28, 40)


def pan(rec, x, seconds):
    """Glide the view sideways by `x` of its own axis, to make room for the panel."""
    start, side = rec.rv3d.view_location.copy(), rec.rv3d.view_rotation @ Vector((x, 0, 0))
    n = round(seconds * 30)
    for i in range(1, n + 1):
        k = i / n
        rec.rv3d.view_location = start + side * (k * k * (3 - 2 * k))
        yield


def play(rec):
    rec.mouse = list(rec.point((-1.6, -1.5, 0)))
    rec.step("Walls without a roof", "The top is one flat face. Its outline is selected.")
    yield from rec.move(rec.mouse, 1.2)
    rec.step("Destructive mode", "D lets the new loop merge and collapse where it has no more room.", ["D"])
    call(rec, "mesh_edge_slide", "iOps Pie › Edge Slide")
    yield from rec.wait(0.6)
    yield from rec.key("D", after=0.6)
    rec.step("Drag to the limit", "The outline shrinks from all sides, until only the middle lines are left.")
    x, y = rec.mouse
    yield from rec.move((x + 185, y), 3.2)
    yield from rec.wait(0.8)
    rec.step("Confirm", "These are the ridges of a roof, with hips and valleys already connected.", ["LMB"])
    yield from rec.click(after=1.0)
    rec.step("Keep only the ridges", "In Adjust Last Operation, turn off Faces in the Select row. Edges stays on.",
             ["LMB"])
    yield from pan(rec, -0.95, 0.7)
    panel_on(rec)
    yield from rec.wait(0.3)
    yield from rec.move(widget(rec, 90, 24), 0.6)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.5)
    yield from rec.move(widget(rec, *FACES), 0.6)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.9)
    panel_on(rec, False)
    yield from pan(rec, 0.95, 0.6)
    rec.step("Pull them up", "G, Z: every slope stays one flat face with the same pitch.", ["G", "Z"])
    yield from rec.key("G", after=0.25)
    yield from rec.key("Z", after=0.25)
    x, y = rec.mouse
    yield from rec.move((x, y + 85), 1.2)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.5)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-60, 2.6)
    yield from rec.wait(0.8)
