import math

import bmesh
import bpy
from align_between_two import panel_on, select, widget
from kit import LIFT, activate, box, edit, hide_cursor, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.mesh_assign_vertex_color", "title": "Assign Vertex Color", "poster": 0.9}
WHITE = (1, 1, 1, 1)
Y = 0.75
BOLTS = ((-0.56, -0.6), (0.56, -0.6), (0.56, 0.6), (-0.56, 0.6))


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    # one mesh: a housing with big faces, a turret and two feet
    bm = prism([(-1.1, 0.18), (1.1, 0.18), (1.1, 0.75), (0.7, 1.15), (-0.7, 1.15), (-1.1, 0.75)], -Y, Y)
    top = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.34, radius2=0.34, depth=0.24,
                                matrix=Matrix.Translation((0, 0, 1.22)))["verts"]
    lid = max({f for v in top for f in v.link_faces}, key=lambda f: f.calc_center_median().z)
    bmesh.ops.inset_region(bm, faces=[lid], thickness=0.07)
    for v in lid.verts:
        v.co.z += 0.07
    for x in (-0.8, 0.8):
        box(x - 0.3, x + 0.3, -0.95, 0.95, 0, 0.18, bm)
    ob = obj_from(bm, "Housing", WHITE, (0, 0, LIFT))
    smooth(ob)
    for i, (x, y) in enumerate(BOLTS):
        b = bmesh.new()
        bmesh.ops.create_cone(b, cap_ends=True, segments=6, radius1=0.085, radius2=0.085, depth=0.1)
        obj_from(b, f"Bolt {i + 1}", WHITE, (x, y, 1.2 + LIFT))
    hide_cursor()
    rec.space.shading.color_type = "VERTEX"
    edit(ob, "FACE")
    theme = bpy.context.preferences.themes[0].view_3d
    theme.face_select = theme.face_mode_select = theme.editmesh_active = (0.0, 1.0, 0.72, 0.08)
    rec.space.overlay.show_edge_sharp = False
    panel_on(rec)
    rec.look((-0.08, 0, 0.3), 6.9, -26, 33)


def at(x, top):
    """A place in the widget or in the panel, from the top left corner of the area."""
    return (x, 1080 - top)


RED, GREEN, BLUE, BLACK = at(1485, 252), at(1590, 252), at(1692, 252), at(1500, 318)


def press(rec, p, after=0.5, seconds=0.6):
    yield from rec.move(p, seconds)
    yield from rec.wait(0.2)
    yield from rec.click(after=after)


def widget_on(rec):
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.iops.widget_toggle("INVOKE_DEFAULT", name="vertex_color")


def play(rec):
    rec.mouse = [1430, 949]
    rec.step("Color a face", "One click in the Vertex Color widget fills the selection.", ["LMB"])
    yield from rec.move((1430, 950), 0.1)
    widget_on(rec)
    yield from rec.wait(0.4)
    yield from select(rec, (0.2, -Y, 0.6), after=0.2)
    yield from press(rec, RED, 1.1)
    rec.step("No more bleeding", "A new attribute keeps one color per point, so it runs into the faces beside. Set Domain to "
             "Corner for a hard border.", ["Domain"])
    yield from press(rec, widget(rec, 90, 24), 0.4)
    yield from press(rec, at(420, 759), 0.3)
    yield from press(rec, at(300, 860), 1.3, seconds=0.4)
    panel_on(rec, False)
    rec.step("The next parts", "The attribute has corners now, so every color stays inside its selection.", ["L"])
    a = math.radians(-116)
    yield from select(rec, (0.34 * math.cos(a), 0.34 * math.sin(a), 1.26 + LIFT), after=0.1)
    yield from rec.key("L", after=0.3)
    yield from press(rec, GREEN, 0.5)
    yield from select(rec, (-0.8, -0.95, 0.11), after=0.1)
    yield from rec.key("L", after=0.1)
    yield from rec.move(rec.point((0.8, -0.95, 0.11)), 0.5)
    yield from rec.key("L", after=0.2)
    yield from press(rec, BLUE, 0.7)
    rec.step("Whole objects", "In Object Mode the same click fills every selected object. The bolts get their own attribute.",
             ["Tab", "LMB"])
    yield from rec.key("TAB", "Tab", after=0.2)
    for i, (x, y) in enumerate(BOLTS):
        yield from rec.move(rec.point((x, y, 1.24 + LIFT)), 0.35)
        yield from rec.wait(0.1)
        rec.mods["shift"] = i > 0
        yield from rec.click("Shift + LMB" if i else "LMB", after=0.05)
        rec.mods["shift"] = False
    yield from press(rec, BLACK, 0.8)
    widget_on(rec)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-22, 1.8)
    yield from rec.wait(0.7)
