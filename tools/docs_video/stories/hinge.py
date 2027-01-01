import bpy
from kit import LIFT, box, edit, hide_cursor, obj_from, prism
from mathutils import Vector

META = {"op": "iops.mesh_hinge", "title": "Hinge", "poster": 0.72}
H = 0.6             # duct height
R = 0.3             # inner radius of the bends
X = -1.1            # where the duct ends
UP = 0.5            # straight piece after the first bend


def handle(rec, center, direction, length=55):
    """Head of a drag arrow: `length` px from `center`, along `direction`."""
    c = Vector(rec.point(center))
    d = Vector(rec.point(Vector(center) + Vector(direction) * 0.1)) - c
    return tuple(c + d.normalized() * length)


def scene(rec):
    bm = box(-2.0, X, -0.4, 0.4, 0.0, H)
    prism([(0.9, 0.0), (2.1, 0.0), (0.9, 1.2)], -0.4, 0.4, bm=bm)
    edit(obj_from(bm, "Duct", location=(0, 0, LIFT)), "FACE", lambda f: f.normal.x > 0.95 and abs(f.normal.z) < 0.1)
    hide_cursor()
    rec.look((0.55, 0.2, 0.95), 8.0, 28, 24)


def drag(rec, src, dst, seconds=0.9):
    yield from rec.move(src, 0.6)
    yield from rec.wait(0.15)
    yield from rec.press("LMB drag")
    yield from rec.move(dst, seconds)
    yield from rec.wait(0.15)
    rec.send("LEFTMOUSE", "RELEASE")
    rec.lmb = False
    yield


def shift(rec, start, a, b):
    """`start` moved by the screen distance between two world points."""
    a, b = rec.point(a), rec.point(b)
    return (start[0] + b[0] - a[0], start[1] + b[1] - a[1])


def play(rec):
    rec.mouse = list(rec.point((0.2, -1.8, 0)))
    rec.step("Select the end of a duct", "The selected face swings around an edge and leaves a bend behind.")
    yield from rec.move(rec.mouse, 0.9)
    rec.step("Pick the hinge", "The edge under the mouse is the axis. Click to lock it.", ["LMB"])
    rec.run("iops.mesh_hinge", "iOps Pie › Hinge")
    yield from rec.wait(0.3)
    edge = (X, 0, H + LIFT)
    yield from rec.move(rec.point((X, 0.12, H + LIFT)), 0.8)
    yield from rec.click(after=0.4)
    rec.step("Angle and segments", "Type the angle, or turn it with Alt + Wheel. Ctrl + Wheel sets the segments.",
             ["0 - 9", "Ctrl + Wheel"])
    yield from rec.type("90", after=0.2)
    yield from rec.wheel(4, ctrl=True, every=0.16, after=0.4)
    rec.step("Move the axis", "Drag an arrow to take the axis off the edge: the bend gets an inner radius.", ["LMB drag"])
    grab = handle(rec, edge, (0, 0, -1))
    yield from drag(rec, grab, shift(rec, grab, edge, (X, 0, H + R + LIFT)))
    yield from rec.wait(0.3)
    yield from rec.key("SPACE", "Space", after=0.6)

    z = H + R + LIFT
    rec.step("Extrude in between", "E pulls a straight piece without leaving the tool.", ["E", "LMB drag"])
    yield from rec.key("E", after=0.4)
    c = (X + R + H / 2, 0, z)
    grab = handle(rec, c, (0, 0, 1), 40)
    yield from drag(rec, grab, shift(rec, grab, c, (c[0], 0, z + UP)), 0.8)
    yield from rec.key("RET", "Enter", after=0.4)

    z += UP
    edge = (X + R + H, 0, z)
    rec.step("Bend until flush", "A takes the angle from any face you point at, here the slanted one.", ["A"])
    yield from rec.move(rec.point((edge[0], -0.3, z)), 0.6)
    yield from rec.click(after=0.3)
    yield from rec.key("A", after=0.2)
    yield from rec.move(rec.point((1.5, 0, 0.6 + LIFT)), 0.9)
    yield from rec.wait(0.8)
    yield from rec.key("SPACE", "Space", after=0.7)
    rec.step("Finish", "Esc ends the tool and keeps the bends.", ["Esc"])
    yield from rec.key("ESC", "Esc", after=0.4)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-55, 2.4)
    yield from rec.wait(0.7)
