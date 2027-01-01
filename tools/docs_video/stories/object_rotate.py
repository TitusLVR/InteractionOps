import math

import bmesh
import bpy
from align_between_two import call, panel_on, select, solid, widget
from kit import BODY, DARK, LIFT, STEEL, activate, box, hide_cursor, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_rotate_z", "title": "Object Rotate", "poster": 0.85}
TOP = 0.12 + LIFT
Z = TOP + 0.3           # height of the pipe line
CELLS = [((-1.5, -0.5), 90), ((-1.5, 0.5), 270), ((-0.5, 0.5), 180), ((-0.5, -0.5), 0)]
LAST = Vector((0.5, -0.5, Z))
HUB = (-2.25, -0.5)
LEVER_TIP = (HUB[0] + 0.4, HUB[1] - 0.4, TOP + 0.83)
PIPE = (0.45, 0.58, 0.68, 1)


def elbow(name, n=16, m=28, r=0.15):
    """Quarter bend from the +X side to the +Y side of a 1 x 1 cell, origin in the cell center."""
    bm = bmesh.new()
    rings = []
    for i in range(n + 1):
        a = math.radians(180 + 90 * i / n)
        out = Vector((math.cos(a), math.sin(a), 0))
        c = Vector((0.5, 0.5, 0)) + out * 0.5
        rings.append([bm.verts.new(c + out * (r * math.cos(t)) + Vector((0, 0, r * math.sin(t))))
                      for t in (2 * math.pi * j / m for j in range(m))])
    for a, b in zip(rings, rings[1:]):
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    for rot, at in ((-90, (0.46, 0, 0)), (0, (0, 0.46, 0))):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=m, radius1=0.21, radius2=0.21, depth=0.08,
                              matrix=Matrix.Translation(at) @ Matrix.Rotation(math.radians(rot), 4, "Z")
                              @ Matrix.Rotation(math.pi / 2, 4, "X"))
    ob = obj_from(bm, name, PIPE)
    smooth(ob)
    return ob


def scene(rec):
    panel_on(rec)
    bm = box(-2.6, 1.3, -1.3, 1.3, 0, 0.12)
    obj_from(bm, "Plate", DARK, (0, 0, LIFT))
    obj_from(box(-2.5, -2.0, -0.9, -0.1, 0, 0.7), "Inlet", BODY, (0, 0, TOP))
    obs = []
    for i, ((x, y), deg) in enumerate(CELLS):
        ob = elbow(f"Bend {i}")
        ob.location = (x, y, Z)
        ob.rotation_euler.z = math.radians(deg - 90)
        obs.append(ob)
    last = elbow("Riser")
    last.location = LAST
    last.rotation_euler = [math.radians(v) for v in (8, -11, 166)]
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.13, radius2=0.13, depth=0.16,
                          matrix=Matrix.Translation((0, 0, 0.08)))
    box(0.05, 0.75, -0.06, 0.06, 0.06, 0.13, bm)
    lever = obj_from(bm, "Lever", (0.85, 0.52, 0.25, 1), (*HUB, TOP + 0.7))
    lever.rotation_euler.z = math.radians(-40)
    bpy.context.view_layer.update()
    smooth(lever)
    activate(obs[0])
    for ob in obs:
        ob.select_set(True)
    hide_cursor()
    rec.look((-1.3, -0.05, 0.35), 6.6, -16, 42)


def type_in(rec, text):
    """Type into an active number field (the field needs characters, not only keys)."""
    names = {"4": "FOUR", "5": "FIVE"}
    for ch in text:
        rec.chip(ch)
        xy = {"x": int(rec.region.x + rec.mouse[0]), "y": int(rec.region.y + rec.mouse[1])}
        rec.win.event_simulate(type=names[ch], value="PRESS", unicode=ch, **xy)
        yield
        rec.win.event_simulate(type=names[ch], value="RELEASE", **xy)
        yield from rec.wait(0.25)


def play(rec):
    rec.mouse = list(rec.point((0.6, -1.9, 0)))
    rec.step("Four bends, all turned wrong", "Select them together. No pivot and no gizmo to set up.")
    yield from rec.wait(1.5)
    rec.step("Arrow keys turn in place", "Right turns around Z. Every object turns around its own origin.",
             ["Right", "Shift + Right"])
    yield from rec.key("RIGHT_ARROW", "Right", after=1.5)

    rec.step("Left turns around X", "Down turns around Y. This piece was turned by hand, so a 90 degree step "
             "leaves it crooked.", ["Left", "Down"])
    yield from select(rec, LAST + Vector((-0.1, -0.1, 0.1)))
    yield from rec.key("LEFT_ARROW", "Left", after=1.3)
    rec.step("Snap cleans it up", "It rounds the old rotation to whole steps first. One tick and the riser stands "
             "straight.", ["Snap"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    yield from rec.move(widget(rec, 36, 245), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.1)

    rec.step("Another step", "90 degrees is too much for the valve. Type 45, and the next press uses it too.",
             ["Right", "Angle"])
    yield from select(rec, LEVER_TIP)
    yield from rec.key("RIGHT_ARROW", "Right", after=0.8)
    yield from rec.move(widget(rec, 330, 140), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)
    yield from type_in(rec, "45")
    yield from rec.key("RET", "Enter", after=1.0)
    rec.step("Done", "Each press is one undo step.")
    panel_on(rec, False)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-35, 2.4)
    yield from rec.wait(0.8)
