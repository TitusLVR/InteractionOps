import math

import bmesh
import bpy
from kit import BODY, DARK, LIFT, STEEL, activate, box, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_drag_snap_cursor", "title": "Drag Snap Cursor", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
W, H, T = 1.5, 1.9, 0.09                # the door
JAMB = Vector((-0.75, -0.3, 0.1 + LIFT))        # corner of the frame where the door hangs
OFF = Vector((-1.35, -1.15, 0))         # where the door stands at the start


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    obj_from(box(-2.8, 1.6, -2.1, 1.2, 0, 0.1), "Floor", DARK, (0, 0, LIFT))
    bm = box(-1.0, -0.75, -0.3, 0.9, 0.1, 2.2)
    box(0.75, 1.0, -0.3, 0.9, 0.1, 2.2, bm)
    box(-0.75, 0.75, -0.3, 0.9, 2.0, 2.2, bm)
    box(-0.75, 0.75, 0.8, 0.9, 0.1, 2.0, bm)
    obj_from(bm, "Cabinet", BODY, (0, 0, LIFT))
    bm = bmesh.new()
    for z in (0.7, 1.3):
        box(-0.75, 0.75, -0.2, 0.8, z, z + 0.05, bm)
    obj_from(bm, "Shelves", STEEL, (0, 0, LIFT))
    at = JAMB + OFF
    door = obj_from(box(0, W, -T, 0, 0, H), "Door", ORANGE, at)
    bm = bmesh.new()
    for z in (0.75, 1.15):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.03, radius2=0.03, depth=0.14,
                              matrix=Matrix.Translation((W - 0.16, -T - 0.07, z)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.035, radius2=0.035, depth=0.56,
                          matrix=Matrix.Translation((W - 0.16, -T - 0.14, 0.95)))
    handle = obj_from(bm, "Handle", STEEL, at)
    smooth(handle)
    activate(door)
    handle.select_set(True)
    bpy.context.scene.cursor.location = (1.2, -1.7, 0.1 + LIFT)
    rec.space.overlay.show_object_origins = False
    bpy.context.scene.tool_settings.transform_pivot_point = "CURSOR"
    rec.look((0.05, -0.5, 0.85), 7.4, 20, 24)


def hold_q(rec, target, seconds=0.9, after=0.5):
    """Hold Q, drag to a point, let go."""
    rec.chip("Q", round(seconds * 30) + 20)
    rec.send("Q", "PRESS")
    yield
    yield
    yield from rec.move(target, seconds)
    yield from rec.wait(0.4)
    rec.send("Q", "RELEASE")
    yield from rec.wait(after)


def play(rec):
    corner = Vector((0.03, -T, 0.03))
    rec.mouse = list(rec.point((1.2, -1.7, 0.1)))
    rec.step("The cursor is the handle", "The door and its grip are selected. The 3D cursor marks where to grab and where "
             "to go.")
    yield from rec.wait(0.9)
    rec.run("iops.object_drag_snap_cursor", "Search › Drag Snap Cursor")
    yield from rec.wait(0.7)
    rec.step("Hold Q: the first point", "Drag the cursor to the hinge corner of the door. It jumps to the nearest vertex; "
             "let go to place it.", ["Q"])
    yield from hold_q(rec, rec.point(JAMB + OFF + corner), 1.0, after=0.6)
    rec.step("Hold Q: the second point", "Between the points you can orbit the view. Then drag on to the corner of the opening.",
             ["Q"])
    yield from hold_q(rec, rec.point(JAMB + Vector((-0.03, 0, 0.03))), 1.0, after=0.6)
    rec.step("Q once more", "The whole selection moves by that distance. Corner meets corner, and nothing turns.", ["Q"])
    yield from rec.key("Q", after=1.2)
    rec.step("The cursor stays on the hinge", "With the pivot set to 3D Cursor the door opens around that corner at once.",
             ["R", "Z"])
    c = Vector(rec.point(JAMB))
    yield from rec.move((c.x + 330, c.y + 40), 0.7)
    yield from rec.key("R", after=0.1)
    yield from rec.key("Z", after=0.1)
    d = Vector(rec.mouse) - c
    yield from rec.move(lambda k: tuple(c + Matrix.Rotation(math.radians(-105 * k), 2) @ d), 1.5)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.5)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-22, 1.8)
    yield from rec.wait(0.8)
