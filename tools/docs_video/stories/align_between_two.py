import math

import bmesh
import bpy
from kit import BODY, DARK, LIFT, STEEL, activate, box, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_align_between_two", "title": "Align Between Two", "poster": 0.85}
TOP = 0.15 + LIFT                       # top of the skid
SLOPE = math.radians(22)
ALONG = Vector((math.cos(SLOPE), 0, math.sin(SLOPE)))
ACROSS = Vector((-math.sin(SLOPE), 0, math.cos(SLOPE)))
Y = 0.55
LOW = Vector((-1.6, Y, TOP + 0.75))     # pipe ends
HIGH = LOW + ALONG * 3.2
TURN = Matrix.Rotation(math.radians(-90), 4, "Z") @ Matrix.Rotation(SLOPE, 4, "X")      # local Y along the pipe
CLAMP = Vector((-0.12, -0.2, TOP + 0.24))
POSTS = 2.4


# --- the Adjust Last Operation panel: real widgets, driven with the mouse ---------------------------
def panel_on(rec, show=True):
    with bpy.context.temp_override(window=rec.win, screen=rec.win.screen, area=rec.area, region=rec.region):
        rec.space.show_region_hud = show


def call(rec, op, label, **props):
    """Like rec.run, but the operator lands in the Adjust Last Operation panel."""
    rec.chip(label, 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        getattr(bpy.ops.iops, op)("INVOKE_DEFAULT", True, **props)


def widget(rec, x, down):
    """Pixels of a widget in the panel: `x` from its left edge, `down` from its top edge."""
    hud = next(r for r in rec.area.regions if r.type == "HUD")
    return (hud.x - rec.region.x + x, hud.y - rec.region.y + hud.height - down)


def select(rec, co, extend=False, after=0.3):
    """Click an object in the viewport."""
    yield from rec.move(rec.point(co), 0.6)
    yield from rec.wait(0.2)
    rec.mods["shift"] = extend
    yield from rec.click("Shift + LMB" if extend else "LMB", after=0.1)
    rec.mods["shift"] = False
    yield from rec.wait(after)


# --- scene ------------------------------------------------------------------------------------------
def along_y(profile, segments):
    bm = lathe(profile, segments)
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.radians(-90), 3, "X"))
    return bm


def solid(r, a, b, segments=40):
    """Cylinder along Y."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r, radius2=r, depth=b - a,
                          matrix=Matrix.Translation((0, (a + b) / 2, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    return bm


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    panel_on(rec)
    obj_from(box(-2.7, 2.7, -1.15, 1.15, 0, 0.15), "Skid", DARK, (0, 0, LIFT))
    bm = bmesh.new()
    for c, s in ((LOW, -1), (HIGH, 1)):
        a, b = c - ACROSS * 0.36, c + ACROSS * 0.36
        x = -2.5 if s < 0 else 2.5
        prism([(x, TOP), (a.x, TOP), (a.x, a.z), (b.x, b.z), (x, b.z)], Y - 0.42, Y + 0.42, bm=bm)
    obj_from(bm, "Blocks", BODY)
    pipe = obj_from(solid(0.13, 0, 3.2), "Pipe", (0.34, 0.40, 0.48, 1))
    pipe.matrix_world = Matrix.Translation(LOW) @ TURN
    smooth(pipe)
    for name, c in (("Flange A", LOW + ALONG * 0.05), ("Flange B", HIGH - ALONG * 0.05)):
        ob = obj_from(along_y([(0.13, -0.05), (0.27, -0.05), (0.27, 0.05), (0.13, 0.05)], 40), name, STEEL)
        ob.matrix_world = Matrix.Translation(c) @ TURN
        smooth(ob)
    bm = along_y([(0.132, -0.09), (0.21, -0.09), (0.21, 0.09), (0.132, 0.09)], 40)
    box(-0.09, -0.02, -0.09, 0.09, 0.16, 0.38, bm)
    box(0.02, 0.09, -0.09, 0.09, 0.16, 0.38, bm)
    clamp = obj_from(bm, "Clamp", (0.85, 0.52, 0.25, 1), CLAMP)
    smooth(clamp)
    posts = []
    for name, x in (("Post A", -POSTS), ("Post B", POSTS)):
        ob = obj_from(lathe([(0, 0), (0.15, 0), (0.15, 0.05), (0.07, 0.05), (0.07, 0.62), (0.1, 0.64), (0.1, 0.72),
                             (0, 0.72)], 32), name, STEEL, (x, -0.95, TOP))
        bpy.context.view_layer.update()
        smooth(ob)
        posts.append(ob)
    activate(posts[1])
    posts[0].select_set(True)
    hide_cursor()
    rec.look((-1.0, 0.0, 0.8), 8.6, -16, 27)


def play(rec):
    rec.mouse = list(rec.point((0.9, -2.2, 0)))
    rec.step("Two objects", "Select both ends of the row. Copies of the active one will fill the gap.")
    yield from rec.wait(1.3)
    call(rec, "object_align_between_two", "iOps Pie › Align Between Two")
    yield from rec.wait(0.8)
    rec.step("Set the count", "In Adjust Last Operation. The spacing stays even, the two ends stay where they are.",
             ["Ctrl + Wheel"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    yield from rec.move(widget(rec, 330, 243), 0.5)
    yield from rec.wheel(4, ctrl=True, every=0.28, after=0.7)

    rec.step("Three objects", "Two flanges, then the clamp as the active one: now only the clamp is copied.",
             ["LMB", "Shift + LMB"])
    yield from select(rec, LOW + ALONG * 0.05 + ACROSS * 0.2 + Vector((0, -0.12, 0)))
    yield from select(rec, HIGH - ALONG * 0.07 - ACROSS * 0.1 + Vector((0, -0.2, 0)), extend=True)
    yield from select(rec, CLAMP + Vector((0, -0.09, -0.17)), extend=True)
    rec.step("Copies between the flanges", "The clamps sit on the line, but keep the turn of the source.")
    call(rec, "object_align_between_two", "iOps Pie › Align Between Two")
    yield from rec.wait(1.3)
    rec.step("Align", "Turns every copy to the line. Track is the axis that follows it, Up is the one that points up.",
             ["Align"])
    yield from rec.move(widget(rec, 36, 198), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.2)
    rec.step("Done", "The copies go to their own collection, Objects Between. The source stays.")
    panel_on(rec, False)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-28, 2.4)
    yield from rec.wait(0.8)
