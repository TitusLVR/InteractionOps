import math

import bpy
from align_between_two import along_y
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_active_object_scroll_up", "title": "Active Object Scroll", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
SHOULDER = Vector((-0.9, 0, 1.05))
ELBOW = Vector((0.35, 0, 2.0))
WRIST = Vector((1.5, 0, 1.35))


def link(name, a, b, y0, y1, color, r=0.17):
    """A flat arm from `a` to `b`, origin in `a`."""
    d = b - a
    ang = math.atan2(d.z, d.x)
    pts = []
    for c, start in ((b, ang - math.pi / 2), (a, ang + math.pi / 2)):
        for i in range(17):
            t = start + math.pi * i / 16
            pts.append((c.x - a.x + r * math.cos(t), c.z - a.z + r * math.sin(t)))
    return obj_from(prism(pts, y0, y1), name, color, a)


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    obj_from(box(-1.75, 1.95, -0.75, 0.75, 0, 0.1), "Plate", DARK, (0, 0, LIFT))
    bm = lathe([(0, 0.1), (0.5, 0.1), (0.5, 0.22), (0.36, 0.3), (0.36, 0.62), (0, 0.62)], 40)
    for y in (-0.3, 0.2):
        prism([(-0.3, 0.6), (0.3, 0.6), (0.17, 1.1), (0.1, 1.2), (-0.1, 1.2), (-0.17, 1.1)], y, y + 0.1, bm=bm)
    smooth(obj_from(bm, "Base", BODY, (SHOULDER.x, 0, LIFT)))
    obs = [link("Upper arm", SHOULDER, ELBOW, -0.17, 0.17, BODY),
           link("Forearm", ELBOW, WRIST, -0.13, 0.13, ORANGE, 0.14)]
    bpy.context.view_layer.update()
    for name, c, r, w in (("Elbow pin", ELBOW, 0.09, 0.25), ("Wrist pin", WRIST, 0.07, 0.22)):
        obs.append(obj_from(along_y([(0, -w), (r, -w), (r, w), (0, w)], 32), name, STEEL, c))
    bm = box(-0.1, 0.1, -0.1, 0.1, -0.36, -0.12)
    box(-0.26, 0.26, -0.16, 0.16, -0.46, -0.34, bm)
    for x in (-0.24, 0.16):
        box(x, x + 0.08, -0.14, 0.14, -0.78, -0.46, bm)
    obs.append(obj_from(bm, "Gripper", STEEL, WRIST))
    bpy.context.view_layer.update()
    for ob in obs:
        smooth(ob)
    smooth(obj_from(along_y([(0, -0.34), (0.1, -0.34), (0.1, 0.34), (0, 0.34)], 32), "Shoulder pin", STEEL, SHOULDER))
    bpy.ops.object.select_all(action="DESELECT")
    for name in ("Forearm", "Elbow pin", "Wrist pin", "Gripper"):
        bpy.data.objects[name].select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["Gripper"]
    hide_cursor()
    bpy.context.scene.tool_settings.transform_pivot_point = "ACTIVE_ELEMENT"
    rec.space.overlay.show_text = True
    rec.space.show_gizmo_object_rotate = True
    rec.look((0.55, 0, 1.15), 7.0, -22, 14)


def scroll(rec, up=True):
    rec.mods["oskey"] = True
    yield from rec.wheel(1, up=up, ctrl=True, alt=True, label="Ctrl + Alt + Win + Wheel", every=0.5, after=0.3)
    rec.mods["oskey"] = False


def turn(rec, pivot, degrees, seconds):
    """Turn the pointer around a world point."""
    cx, cy = rec.point(pivot)
    x, y = rec.mouse
    r, a = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx)
    yield from rec.move(lambda k: (cx + r * math.cos(a + math.radians(degrees) * k),
                                   cy + r * math.sin(a + math.radians(degrees) * k)), seconds)


def play(rec):
    start = rec.point((2.1, 0, 0.75))
    rec.mouse = list(start)
    rec.step("The wrong one is active", "Four parts are selected, the pivot is Active Element. Turned around the gripper, the "
             "arm leaves its joint.", ["R", "Y"])
    yield from rec.wait(1.2)
    yield from rec.key("R", after=0.1)
    yield from rec.key("Y", after=0.1)
    yield from turn(rec, WRIST, 35, 0.9)
    yield from rec.wait(0.5)
    yield from rec.rmb(after=0.4)
    rec.step("Scroll through the selection", "The wheel hands the active role to the next part, and the selection stays as "
             "it is. The name is at the top left.", ["Ctrl + Alt + Win + Wheel"])
    for _ in range(3):
        yield from scroll(rec)
    rec.step("The other way", "One step back, to the pin in the elbow. Small and buried parts need no click.",
             ["Ctrl + Alt + Win + Wheel"])
    yield from scroll(rec, up=False)
    yield from rec.wait(0.6)
    rec.step("Now it turns in the joint", "The same rotation, this time around the elbow pin.", ["R", "Y"])
    yield from rec.key("R", after=0.1)
    yield from rec.key("Y", after=0.1)
    yield from turn(rec, ELBOW, 48, 1.3)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.8)
    rec.space.show_gizmo_object_rotate = False
    rec.space.overlay.show_text = False
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-22, 1.8)
    yield from rec.wait(0.8)
