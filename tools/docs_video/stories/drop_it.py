import math

import bmesh
import bpy
from align_between_two import call, panel_on, select, widget
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix
from object_normalize import type_in

META = {"op": "iops.object_drop_it", "title": "Drop It!", "poster": 0.97}
ORANGE = (0.85, 0.52, 0.25, 1)
TOP = 0.1 + LIFT
TANK = (-0.55, 0.3, TOP + 0.78)         # center of the tank, its axis is X
RADIUS = 0.55
CRATE = (0.35, -1.0)


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    panel_on(rec)
    fixed = [obj_from(box(-1.7, 3.5, -1.5, 1.05, 0, 0.1), "Plate", DARK, (0, 0, LIFT)),
             obj_from(prism([(1.2, 0), (3.3, 0), (3.3, 0.95), (2.65, 0.95), (1.75, 0.35), (1.2, 0.35)], -0.45, 0.75),
                      "Ramp", BODY, (0, 0, TOP))]
    c = 0.06
    tank = obj_from(lathe([(0, -0.95), (RADIUS - c, -0.95), (RADIUS, -0.95 + c), (RADIUS, 0.95 - c), (RADIUS - c, 0.95),
                           (0, 0.95)], 72), "Tank", BODY)
    tank.matrix_world = Matrix.Translation(TANK) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    smooth(tank)
    bm = bmesh.new()
    for x in (-0.6, 0.6):
        box(x - 0.1, x + 0.1, -0.42, 0.42, -0.78, -0.3, bm)
    fixed += [tank, obj_from(bm, "Saddles", DARK, TANK)]
    for ob in fixed:
        ob.hide_select = True               # so that a box selection takes the parts only

    for i, (x, deg, far) in enumerate(((-0.55, -52, 1.3), (-0.55, 0, 1.15), (-0.55, 48, 1.35),
                                       (0.0, -52, 1.2), (0.0, 0, 1.35), (0.0, 48, 1.15),
                                       (0.55, -52, 1.35), (0.55, 0, 1.2), (0.55, 48, 1.25))):
        ob = obj_from(lathe([(0.07, -0.05), (0.11, -0.05), (0.11, 0.14), (0.17, 0.14), (0.17, 0.2), (0.07, 0.2)], 32),
                      f"Nozzle {i}", STEEL)
        ob.matrix_world = (Matrix.Translation(TANK) @ Matrix.Rotation(math.radians(-deg), 4, "X")
                           @ Matrix.Translation((x, 0, far)))
        smooth(ob)
    bm = box(-0.25, 0.25, -0.2, 0.2, -0.18, 0.1)
    box(-0.27, 0.27, -0.22, 0.22, 0.1, 0.18, bm)
    obj_from(bm, "Crate", ORANGE, (*CRATE, TOP + 0.75))
    for i, x in enumerate((1.47, 2.2, 2.97)):
        ob = obj_from(lathe([(0, 0), (0.19, 0), (0.19, 0.07), (0.09, 0.07), (0.09, 0.3), (0.13, 0.33), (0.13, 0.42),
                             (0.06, 0.5), (0, 0.5)], 32), f"Beacon {i}", ORANGE, (x, 0.1, TOP + 1.45))
        bpy.context.view_layer.update()
        smooth(ob)
        bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    for ob in bpy.data.objects:
        ob.select_set(ob.name.startswith("Beacon"))
    hide_cursor()
    rec.look((-0.15, -0.1, 0.85), 8.4, 12, 30)


def box_select(rec, points, margin=60):
    """Drag a selection box around world points."""
    px = [rec.point(p) for p in points]
    x0, x1 = min(p[0] for p in px) - margin, max(p[0] for p in px) + margin
    y0, y1 = min(p[1] for p in px) - margin, max(p[1] for p in px) + margin
    yield from rec.move((x0, y1), 0.6)
    yield from rec.wait(0.2)
    yield from rec.press("LMB drag")
    yield from rec.move((x1, y0), 0.8)
    yield from rec.wait(0.1)
    yield from rec.release()
    yield from rec.wait(0.4)


def play(rec):
    rec.mouse = list(rec.point((1.3, -2.2, 0)))
    rec.step("Parts in the air", "Three beacons above a stepped block. The selection drops in one go.")
    yield from rec.wait(1.0)
    rec.step("They follow the ground", "Each one lands below itself and stands square to the surface: upright on the steps, "
             "leaning on the slope.")
    call(rec, "object_drop_it", "iOps Pie › Drop It!")
    yield from rec.wait(1.5)
    rec.step("Align to Surface off", "Untick it in Adjust Last Operation, and the parts keep their own turn. "
             "Tick it again, and they lean.", ["Align to Surface"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.3)
    yield from rec.move(widget(rec, 46, 195), 0.4)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.1)
    yield from rec.click(after=0.7)

    rec.step("Each part has its own down", "Use Local Z casts along the part's own axis, not the world's. These nine "
             "nozzles all point at the tank, and one run sets them on the shell.", ["LMB drag"])
    yield from box_select(rec, [ob.matrix_world.translation for ob in bpy.data.objects if ob.name[:3] == "Noz"])
    call(rec, "object_drop_it", "iOps Pie › Drop It!")
    yield from rec.wait(1.3)

    rec.step("Respect Lowest Face", "The origin goes to the surface, and this crate has it in the middle. Tick the option: now "
             "the lowest face touches down.", ["Respect Lowest Face"])
    yield from select(rec, (*CRATE, TOP + 0.75), after=0.2)
    call(rec, "object_drop_it", "iOps Pie › Drop It!")
    yield from rec.wait(0.7)
    yield from rec.move(widget(rec, 46, 146), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.9)
    rec.step("Offset", "Shifts the result along the world axes, in scene units. X = 1 slides the crate one meter along the "
             "plate.", ["Offset"])
    yield from rec.move(widget(rec, 330, 333), 0.6)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)
    yield from type_in(rec, "1")
    yield from rec.key("RET", "Enter", after=1.0)
    panel_on(rec, False)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-30, 2.0)
    yield from rec.wait(0.8)
