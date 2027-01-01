import math

import bmesh
import bpy
from align_between_two import select
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_drag_snap", "title": "Drag Snap", "poster": 0.9}
H = 1.1
AXIS = 0.6                              # height of the motor axis
GEAR = Vector((0.45, -1.75, 0))         # where the parts start, off their place
MOTOR = Vector((1.05, 0.85, 0))
PANEL = Vector((-1.35, -1.75, -H))
ORANGE = (0.85, 0.52, 0.25, 1)


def along_x(bm, r, a, b, segments=48):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r, radius2=r, depth=b - a,
                          matrix=Matrix.Translation(((a + b) / 2, 0, AXIS)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))


def scene(rec):
    bm = prism([(-2.3, 0), (-0.7, 0), (-0.7, H), (-1.9, H), (-2.3, 0.7)], -0.6, 0.6)
    obj_from(bm, "Pump", BODY, (0, 0, LIFT))
    bm = prism([(-0.7, 0), (0.3, 0), (0.3, H), (-0.7, H)], -0.6, 0.6)
    along_x(bm, 0.36, 0.29, 0.4)
    gear = obj_from(bm, "Gearbox", (0.50, 0.56, 0.64, 1), GEAR + Vector((0, 0, LIFT)))
    bm = bmesh.new()
    along_x(bm, 0.36, 0.4, 0.5)
    along_x(bm, 0.28, 0.5, 1.4)
    along_x(bm, 0.33, 1.4, 1.62)
    box(0.62, 0.82, -0.3, 0.3, 0, 0.4, bm)
    box(1.1, 1.3, -0.3, 0.3, 0, 0.4, bm)
    motor = obj_from(bm, "Motor", STEEL, MOTOR + Vector((0, 0, LIFT)))
    bm = box(-0.3, 0.3, 0, 0.3, 0, 0.1)
    prism([(-0.3, 0.1), (0.3, 0.1), (0.3, 0.45), (-0.3, 0.45)], 0.12, 0.3, bm=bm)
    panel = obj_from(bm, "Control box", ORANGE, PANEL + Vector((0.05, -0.6, H + LIFT)))
    for ob in (gear, motor, panel):
        smooth(ob)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((0.55, -0.1, 0.55), 8.6, 27, 30)


def held(rec, mod, target, seconds=0.8, after=0.4):
    """Move to a point and click it with a modifier held."""
    if mod:
        rec.mods[mod] = True
        rec.chip(mod.title(), round(seconds * 30))
    yield from rec.move(target, seconds)
    yield from rec.wait(0.35)
    yield from rec.click(f"{mod.title()} + LMB" if mod else "LMB", after=0.1)
    if mod:
        rec.mods[mod] = False
    yield from rec.wait(after)


def start(rec):
    yield from rec.key("S", "Ctrl + Alt + Shift + S", ctrl=True, alt=True, shift=True, after=0.3)


def play(rec):
    up = Vector((0, 0, LIFT))
    rec.mouse = list(rec.point((1.3, -2.2, 0)))
    rec.step("Vertex to vertex", "Click a corner of the selected part, then the corner where it has to go.",
             ["Ctrl + Alt + Shift + S", "LMB"])
    yield from rec.wait(0.6)
    yield from select(rec, GEAR + Vector((0, -0.6, 0.5)))
    yield from start(rec)
    yield from held(rec, None, rec.point(GEAR + up + Vector((-0.68, -0.58, H))))
    yield from held(rec, None, rec.point(up + Vector((-0.72, -0.58, H))), after=0.6)

    rec.step("Turn the view between clicks", "The face that has to touch looks away, so orbit first. Ctrl takes the "
             "center of a face.", ["MMB", "Ctrl + LMB"])
    yield from select(rec, MOTOR + Vector((0.9, 0, AXIS + 0.3)))
    yield from start(rec)
    rec.chip("MMB", 30)
    yield from rec.orbit(-80, 1.0)
    yield from held(rec, "ctrl", rec.point(MOTOR + up + Vector((0.4, 0, AXIS))), after=0.2)
    rec.step("Face to face", "Orbit back and click the pad: the motor sits on its axis.", ["Ctrl + LMB"])
    rec.chip("MMB", 30)
    yield from rec.orbit(80, 1.0)
    yield from held(rec, "ctrl", rec.point(up + Vector((0.4, 0, AXIS))), after=0.7)

    rec.step("Middle of an edge", "Alt takes the middle, so the box is centered without measuring. Shift takes any "
             "point of an edge.", ["Alt + LMB", "Shift + LMB"])
    yield from select(rec, PANEL + Vector((0.05, -0.5, H + 0.05)))
    yield from start(rec)
    yield from held(rec, "alt", rec.point(PANEL + up + Vector((0.15, -0.6, H))), after=0.2)
    yield from held(rec, "alt", rec.point(up + Vector((-1.2, -0.6, H))), after=0.7)
    rec.step("Done", "The parts only move, they never turn. The modifier is read at each click, so the two points can "
             "be of different kinds.")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-25, 2)
    yield from rec.wait(0.7)
