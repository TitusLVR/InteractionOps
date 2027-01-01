import math

import bmesh
import bpy
from align_between_two import call, select
from kit import BODY, DARK, LIFT, STEEL, activate, box, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_select_boolean_operands", "title": "Select Boolean Operands, Targets, Mirror Objects",
        "poster": 0.53}
ORANGE = (0.85, 0.52, 0.25, 1)
RED = (0.85, 0.30, 0.28, 1)
BLUE = (0.42, 0.56, 0.68, 1)
GAP = 0.24                      # between the housing and the mirrored bracket
Z = 0.14 + LIFT                 # top of the plate


def cylinder(r, depth, axis="Z", segments=40):
    bm = bmesh.new()
    m = {"Z": Matrix(), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r, radius2=r, depth=depth, matrix=m)
    return bm


def cut(ob, cutter=None, collection=None):
    m = ob.modifiers.new("Boolean", "BOOLEAN")
    m.solver = "EXACT"
    if collection:
        m.operand_type, m.collection = "COLLECTION", collection
    else:
        m.object = cutter
    return m


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    obj_from(box(-2.2, 2.0, -1.0, 1.0, 0, 0.14), "Plate", DARK, (0, 0, LIFT))
    # the housing and its cover, both cut by the same bore
    body = obj_from(prism([(-1.05, 0), (1.05, 0), (1.05, 0.55), (0.75, 1.0), (-0.75, 1.0), (-1.05, 0.55)], -0.6, 0.6),
                    "Housing", BODY, (0, 0, Z))
    cover = obj_from(box(-0.5, 0.5, -0.5, 0.5, 1.0, 1.14), "Cover", STEEL, (0, 0, Z))
    bore = obj_from(cylinder(0.3, 1.2), "Bore", RED, (-0.12, 0, Z + 0.95))
    slot = obj_from(box(-0.55, 0.55, -0.16, 0.16, -0.11, 0.11), "Slot", RED, (0, -0.6, Z + 0.3))
    cut(body, bore)
    cut(cover, bore)
    cut(body, slot)
    holes = bpy.data.collections.new("Bolt holes")
    bpy.context.scene.collection.children.link(holes)
    for x in (-0.36, 0.36):
        for y in (-0.36, 0.36):
            h = obj_from(cylinder(0.06, 0.5, segments=20), f"Hole {x} {y}", RED, (x, y, Z + 1.1))
            bpy.context.collection.objects.unlink(h)
            holes.objects.link(h)
    cut(cover, collection=holes)
    # a bracket that is mirrored around an empty, which sits a little too far to the left
    empty = bpy.data.objects.new("Mirror Center", None)
    empty.empty_display_type, empty.empty_display_size = "ARROWS", 0.7
    empty.location = (-GAP / 2, -0.62, Z + 0.02)
    empty.show_in_front = True
    bpy.context.collection.objects.link(empty)
    bm = prism([(1.05, 0), (1.75, 0), (1.75, 0.12), (1.2, 0.12), (1.2, 0.45), (1.05, 0.45)], -0.4, 0.4)
    arm = obj_from(bm, "Bracket", ORANGE, (0, 0, Z))
    m = arm.modifiers.new("Mirror", "MIRROR")
    m.mirror_object = empty
    bpy.context.view_layer.update()
    for ob in (body, cover):
        smooth(ob)
    for ob in (bore, slot, *holes.objects):
        ob.display_type = "WIRE"
        ob.hide_set(True)
    empty.hide_set(True)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    rec.look((0.25, 0, 0.6), 6.4, -24, 32)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.9, 0)))
    rec.step("Where are the cutters", "The bore and the slot are live Booleans, and the cutters are hidden. Select the "
             "housing.", ["LMB"])
    yield from rec.wait(0.8)
    yield from select(rec, (0.75, -0.6, Z + 0.55), after=0.4)
    rec.step("Select Boolean Operands", "Every cutter of the housing is shown and selected, hidden ones too.",
             ["Select Boolean Operands"])
    call(rec, "object_select_boolean_operands", "iOps Pie › Select Boolean Operands")
    yield from rec.wait(1.6)
    rec.step("Move a cutter", "The bore goes through the housing and the cover, so both change.", ["LMB", "G", "X"])
    top = Vector((-0.12, 0, Z + 1.55))
    yield from select(rec, top + Vector((-0.28, -0.1, 0)), after=0.3)
    yield from rec.key("G", after=0.1)
    yield from rec.key("X", after=0.1)
    yield from rec.move(rec.point(top + Vector((0.0, -0.1, 0))), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.7)
    rec.step("Select Boolean Targets", "The way back: every object that this cutter cuts, here the housing and the cover.",
             ["Select Boolean Targets"])
    call(rec, "object_select_boolean_targets", "iOps Pie › Select Boolean Targets")
    yield from rec.wait(1.4)
    rec.step("And once more", "The operands of both parts. The cover takes its bolt holes from a collection, they come too. "
             "H hides them again.", ["Select Boolean Operands", "H"])
    call(rec, "object_select_boolean_operands", "iOps Pie › Select Boolean Operands")
    yield from rec.wait(1.5)
    yield from rec.key("H", after=0.5)
    rec.step("Select Mirror Objects", "The left bracket is a mirrored copy and stands off. This finds the hidden empty it is "
             "mirrored around.", ["Select Mirror Objects"])
    yield from select(rec, (-1.6 - GAP, -0.2, Z + 0.12), after=0.4)
    call(rec, "object_select_mirror_objects", "iOps Pie › Select Mirror Objects")
    yield from rec.wait(1.3)
    rec.step("Nudge the empty", "Move it, and the bracket closes up to the housing.", ["G", "X"])
    empty = Vector((-GAP / 2, -0.62, Z + 0.3))
    yield from rec.move(rec.point(empty), 0.6)
    yield from rec.key("G", after=0.1)
    yield from rec.key("X", after=0.1)
    yield from rec.move(rec.point(empty + Vector((GAP / 2, 0, 0))), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.7)
    bpy.data.objects["Mirror Center"].hide_set(True)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-16, 1.6)
    yield from rec.wait(0.7)
