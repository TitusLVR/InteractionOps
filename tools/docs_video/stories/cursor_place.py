import bpy
from kit import LIFT, activate, box, hide_cursor, obj_from, prism

META = {"op": "iops.cursor_place", "title": "Cursor Place", "poster": 0.55}
B = 0.2                                     # top of the base plate
POSTS, POST_TOP = (-1.45, -0.15), 1.05


def scene(rec):
    bm = box(-2.0, 1.9, -0.9, 0.9, 0.0, B)
    for x in POSTS:
        box(x - 0.2, x + 0.2, -0.6, 0.6, B, POST_TOP, bm)
    prism([(0.55, B), (1.55, B), (0.75, 1.1), (0.55, 1.1)], -0.6, 0.6, bm=bm)
    activate(obj_from(bm, "Mount", location=(0, 0, LIFT)))
    bpy.ops.object.select_all(action="DESELECT")
    rec.look((0.8, 0.1, 0.5), 7.3, 28, 36)
    hide_cursor()
    bpy.context.preferences.addons["InteractionOps"].preferences.cursor_place_axis_size = 80


def ramp(t, y):
    return (1.55 - 0.8 * t, y, LIFT + B + 0.9 * t)


def hold(rec, label="Shift + RMB"):
    """Press the real hotkey and keep the button down."""
    rec.chip(label, 45)
    rec.clicks.append([rec.frame, *rec.mouse])
    rec.mods["shift"] = True
    rec.send("RIGHTMOUSE", "PRESS")
    yield
    rec.mods["shift"] = False
    yield


def drop(rec, after=0.7):
    rec.chip("Release RMB", 30)
    rec.send("RIGHTMOUSE", "RELEASE")
    yield
    rec.mods["ctrl"] = False
    yield from rec.wait(after)


def ctrl(rec, on=True, label="Ctrl"):
    rec.mods["ctrl"] = on
    if on:
        rec.chip(label, 40)
    rec.send("LEFT_CTRL", "PRESS" if on else "RELEASE")
    yield


def play(rec):
    rec.mouse = list(rec.point((1.0, -1.5, 0)))
    rec.step("Hold the button and move", "The 3D cursor follows the surface and turns to it: one axis along the normal, "
             "one along the nearest edge.", ["Shift + RMB"])
    yield from rec.move(rec.mouse, 0.5)
    yield from rec.move(rec.point((0.8, -0.75, B + LIFT)), 0.6)
    yield from rec.wait(0.2)
    yield from hold(rec)
    yield from rec.wait(0.5)
    yield from rec.move(rec.point(ramp(0.45, -0.1)), 1.0)
    yield from rec.wait(0.5)
    rec.step("Slide along an edge", "Close to an edge it stays on the edge. Release the button to place it.",
             ["Release RMB"])
    yield from rec.move(rec.point(ramp(0.5, -0.58)), 0.8)
    yield from rec.wait(0.5)
    yield from drop(rec, 0.8)

    rec.step("Snap", "Hold Ctrl for the nearest corner, edge middle or face center.", ["Ctrl"])
    yield from rec.move(rec.point((POSTS[1], -0.25, POST_TOP + LIFT)), 0.8)
    yield from hold(rec)
    yield from ctrl(rec)
    yield from rec.wait(0.3)
    yield from rec.move(rec.point((POSTS[1], -0.08, POST_TOP + LIFT)), 0.6)
    yield from rec.wait(0.5)
    rec.step("The middle of two parts", "A marks the snapped points. The cursor goes to the center between them, "
             "even in the air.", ["Ctrl + A"])
    yield from rec.key("A", "Ctrl + A", after=0.4)
    yield from rec.move(rec.point((POSTS[0], -0.08, POST_TOP + LIFT)), 0.9)
    yield from rec.wait(0.3)
    yield from rec.key("A", "Ctrl + A", after=1.0)
    yield from drop(rec, 0.9)

    rec.step("A grid on any face", "G lays a grid on the face under the mouse. Alt + Wheel makes it finer.",
             ["Ctrl + G", "Alt + Wheel"])
    yield from rec.move(rec.point(ramp(0.3, 0.1)), 0.9)
    yield from hold(rec)
    yield from ctrl(rec)
    yield from rec.key("G", "Ctrl + G", after=0.7)
    yield from rec.wheel(1, up=False, alt=True, label="Alt + Wheel", after=0.5)
    yield from rec.move(rec.point(ramp(0.62, -0.3)), 0.8)
    yield from rec.wait(0.3)
    rec.step("Choose the axis", "X, Y or Z picks the cursor axis that follows the normal.", ["X", "Y", "Z"])
    yield from rec.key("X", after=0.8)
    yield from drop(rec, 0.3)
    rec.step("Ready for the next tool", "Radial Array, Cursor Bisect or Mirror start from a cursor that is already aligned.")
    yield from rec.orbit(30, 2.2, 0.8)
    yield from rec.wait(0.8)
