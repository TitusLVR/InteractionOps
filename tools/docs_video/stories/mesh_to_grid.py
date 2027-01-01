import math
import random

import bmesh
import bpy
from align_between_two import panel_on, widget
from kit import BODY, LIFT, edit, hide_cursor, obj_from, prism
from mathutils import Vector, noise

META = {"op": "iops.mesh_to_grid", "title": "Mesh to Grid", "poster": 0.95}
ROCK = (0.55, 0.50, 0.44, 1)


def type_in(rec, text):
    """Type into an active number field (the field needs characters, not only keys)."""
    names = ("ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE")
    for ch in text:
        rec.chip(ch)
        xy = {"x": int(rec.region.x + rec.mouse[0]), "y": int(rec.region.y + rec.mouse[1])}
        key = "PERIOD" if ch == "." else names[int(ch)]
        rec.win.event_simulate(type=key, value="PRESS", unicode=ch, **xy)
        yield
        rec.win.event_simulate(type=key, value="RELEASE", **xy)
        yield from rec.wait(0.18)


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    panel_on(rec)
    # all sizes are whole steps of 0.25
    bm = prism([(-1.5, 0), (-1.5, 0.5), (-1.25, 0.75), (-1.25, 1.75), (-1.5, 2.0), (1.5, 2.0), (1.25, 1.75),
                (1.25, 0.75), (1.5, 0.5), (1.5, 0), (0.75, 0), (0.75, 1.0), (0.5, 1.25), (-0.5, 1.25), (-0.75, 1.0),
                (-0.75, 0)], -0.5, 0.5)
    rnd = random.Random(7)
    for v in bm.verts:
        v.co.x += rnd.uniform(-0.075, 0.075)
        v.co.y += rnd.uniform(-0.075, 0.075)
        v.co.z += rnd.uniform(0.0, 0.09) if v.co.z < 0.1 else rnd.uniform(-0.075, 0.075)
    gate = obj_from(bm, "Gate", BODY, (-1.0, 0, LIFT))
    gate.rotation_euler.z = math.radians(20)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=0.85)
    for v in bm.verts:
        v.co *= 1 + 0.25 * noise.noise(v.co * 1.3 + Vector((3, 1, 7)))
        v.co.z = max(v.co.z * 0.9 + 0.5, 0.0)
    obj_from(bm, "Rock", ROCK, (1.75, 0.2, LIFT))
    edit(gate, "VERT")
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((0.35, 0, 0.75), 7.8, 8, 27)


def play(rec):
    rec.mouse = list(rec.point((0.6, -1.9, 0)))
    rec.step("Nothing is quite straight", "This gate was built in steps of 25 cm, but its points have drifted.")
    yield from rec.wait(1.5)
    rec.step("Up Arrow", "Rounds every vertex to 1 cm, selected or not. That tidies the numbers, but the drift is bigger.",
             ["Up Arrow"])
    yield from rec.key("UP_ARROW", "Up Arrow", after=1.1)
    rec.step("Set the step", "Base is the grid step. Type 0.25 and every edge is straight again.", ["Base"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    yield from rec.move(widget(rec, 440, 90), 0.5)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)
    yield from type_in(rec, "0.25")
    yield from rec.key("RET", "Enter", after=1.1)
    rec.step("The object's own axes", "The gate stands turned in the scene. The grid turns with it, so its corners stay "
             "square.")
    yield from rec.orbit(30, 1.5)
    yield from rec.wait(0.3)
    yield from rec.orbit(-30, 1.2)

    rec.step("Turn a rock into blocks", "The same key on a dense mesh, and it remembers 0.25. Points that meet are not "
             "merged.", ["Up Arrow"])
    bpy.ops.object.mode_set(mode="OBJECT")
    edit(bpy.data.objects["Rock"], "FACE")
    bpy.ops.ed.undo_push(message="Rock")
    yield from rec.move(rec.point((1.4, -1.6, 0)), 0.8)
    yield from rec.wait(0.2)
    yield from rec.key("UP_ARROW", "Up Arrow", after=1.1)
    panel_on(rec, False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-25, 1.8)
    yield from rec.wait(0.8)
