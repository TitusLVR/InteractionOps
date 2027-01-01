import bpy
from kit import BODY, LIFT, STEEL, activate, box, hide_cursor, obj_from, prism

META = {"op": "iops.object_modal_three_point_rotation", "title": "Three Point Rotation: onto a slope", "poster": 0.55}
RAMP = [(-0.5, 0.0), (2.2, 0.0), (2.2, 1.5), (1.2, 1.5)]
PART = (-1.5, -1.1, LIFT + 0.35)


def slope(t, y):
    return (-0.5 + 1.7 * t, y, LIFT + 1.5 * t)


def scene(rec):
    obj_from(prism(RAMP, -1.0, 1.0), "Ramp", BODY, (0, 0, LIFT))
    bm = box(-0.55, 0.55, -0.35, 0.35, 0.0, 0.14)
    box(-0.45, -0.1, -0.2, 0.2, 0.14, 0.7, bm)
    part = obj_from(bm, "Bracket", STEEL, PART)
    part.rotation_euler = (-1.5708, 0, -0.55)
    activate(part)
    hide_cursor()
    rec.look((1.25, -0.6, 0.55), 10.2, -32, 30)


def play(rec):
    rec.mouse = list(rec.point((0.4, -2.2, 0)))
    rec.step("A part and a slope", "The bottom of the bracket has to sit on the slanted face.")
    yield from rec.move(rec.mouse, 1.1)
    rec.step("Pick a point on the part", "Here the center of its bottom face. Corners and edge midpoints snap too.",
             ["LMB"])
    rec.run("iops.object_modal_three_point_rotation", "iOps Panel › 3 Point Rotation")
    yield from rec.wait(0.4)
    yield from rec.move(rec.point(PART), 1.0)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.4)
    rec.step("Pick where it goes", "The ghost shows the move. Nothing in the scene changes yet.", ["LMB"])
    yield from rec.move(rec.point(slope(0.5, 0)), 1.1)
    yield from rec.wait(0.4)
    yield from rec.click(after=0.7)
    rec.step("The faces meet", "The part turns onto the slope, its edge parallel to the edge of the slope.")
    yield from rec.move(rec.point(slope(0.25, 0.0)), 0.7)
    yield from rec.wait(0.9)
    rec.step("Roll to another edge", "Alt + Wheel goes through the edges of the slope.", ["Alt + Wheel"])
    yield from rec.wheel(3, alt=True, label="Alt + Wheel", every=0.7, after=0.5)
    rec.step("Flip it", "F turns the part over: faces meet, or face the same way.", ["F"])
    yield from rec.key("F", after=1.0)
    yield from rec.key("F", after=0.7)
    rec.step("Apply", "A click finishes. The whole move is one undo step.", ["LMB"])
    yield from rec.click(after=0.6)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(60, 2.8)
    yield from rec.wait(0.8)
