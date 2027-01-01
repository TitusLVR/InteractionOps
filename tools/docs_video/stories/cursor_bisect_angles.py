import bpy
from kit import LIFT, edit, hide_cursor, obj_from, prism

META = {"op": "iops.mesh_cursor_bisect", "title": "Cursor Bisect: cuts at an angle", "poster": 0.66}
PROFILE = [(-1.7, 0.0), (1.7, 0.0), (1.7, 0.6), (0.4, 1.9), (-1.7, 1.9)]
Y0, Y1 = -0.9, 0.9


def slope(t, y):
    """A point on the slanted face, t from its foot to its top."""
    return (1.7 - 1.3 * t, y, LIFT + 0.6 + 1.3 * t)


def scene(rec):
    bpy.context.preferences.addons["InteractionOps"].preferences.cursor_bisect_rotation_step = 15.0
    edit(obj_from(prism(PROFILE, Y0, Y1), "Block", location=(0, 0, LIFT)), "EDGE")
    rec.look((0.45, 0.25, 0.85), 8.8, 38, 28)


def play(rec):
    rec.mouse = list(rec.point((1.6, -2.3, 0)))
    yield from rec.wait(0.4)
    rec.step("Slanted faces work as they are", "The cut stands square to the face under the mouse, not to the world.",
             ["LMB"])
    rec.run("iops.mesh_cursor_bisect", "iOps Pie › Cursor Bisect")
    yield from rec.wait(0.4)
    yield from rec.move(rec.point(slope(0.35, -0.75)), 0.9)
    yield from rec.move(rec.point(slope(0.75, -0.75)), 0.8)
    yield from rec.move(rec.point(slope(0.5, -0.78)), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.7)

    rec.step("Lock the direction", "A keeps the cut direction while the mouse moves over other faces.", ["A"])
    yield from rec.move(rec.point((-0.5, Y0, 1.75)), 0.9)
    yield from rec.key("A", after=0.7)
    rec.step("Turn the cut", "Alt + Wheel turns it in steps. The step is a preference, here 15 degrees.",
             ["Alt + Wheel"])
    yield from rec.wheel(2, alt=True, label="Alt + Wheel", every=0.45, after=0.5)
    yield from rec.move(rec.point((-1.1, Y0, 1.2)), 0.8)
    yield from rec.move(rec.point((-0.2, Y0, 0.9)), 0.9)
    yield from rec.wait(0.3)

    rec.step("Snap to the whole body", "Shift + S takes the snap points from a box around the mesh, turned with the "
             "cut.", ["Shift + S", "Ctrl + Wheel"])
    yield from rec.key("S", "Shift + S", shift=True, after=0.9)
    yield from rec.wheel(6, ctrl=True, after=0.3)
    yield from rec.move(rec.point((-0.9, Y0, 1.1)), 1.0)
    yield from rec.wait(0.3)
    rec.step("Slice it into equal parts", "With Fill Cut one click slices the body from end to end.", ["F", "LMB"])
    yield from rec.key("F", after=1.0)
    yield from rec.click(after=0.9)
    rec.step("Finish", "Space keeps the cuts.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.5)
    hide_cursor()
    yield from rec.orbit(-45, 2.4)
    yield from rec.wait(0.8)
