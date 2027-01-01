import bpy
from align_between_two import call, panel_on, widget
from kit import BODY, DARK, STEEL, box, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.object_normalize", "title": "Object Normalize", "poster": 0.9}
ORANGE = (0.85, 0.52, 0.25, 1)
BLUE = (0.42, 0.56, 0.68, 1)
# x, y, z, turn in degrees, length, width, height of the units, a little off everywhere
UNITS = [(-1.0652, -0.9413, 0.0213, 0.4871, 1.8712, 0.9071, 0.9462, BODY),
         (1.0581, -1.0694, 0.0313, -0.4617, 1.8841, 0.8982, 0.9288, ORANGE),
         (-0.9441, 0.0618, 0.0213, -0.4463, 1.8933, 0.8862, 0.9167, BLUE),
         (1.0617, 0.0671, 0.0213, 0.4352, 1.8661, 0.9079, 0.9427, BODY),
         (-1.0529, 1.0613, 0.0213, 0.3914, 1.9072, 0.9133, 0.9291, STEEL),
         (0.9463, 1.0596, 0.0213, -0.4727, 1.8818, 0.8894, 0.9112, BLUE),
         (-0.9387, 0.0655, 1.0413, 0.4816, 1.8777, 0.8918, 0.9479, ORANGE),
         (-1.0646, 1.0537, 1.0513, -0.4658, 1.8866, 0.9027, 0.9266, BODY),
         (1.0642, 1.0478, 1.0313, 0.4649, 1.8694, 0.9061, 0.9183, STEEL)]


def unit():
    """A storage unit of 2 x 1 x 1 with ribs and a door."""
    bm = box(-0.97, 0.97, -0.46, 0.46, 0.03, 0.97)
    for x in (-1.0, 0.92):
        for y in (-0.5, 0.42):
            box(x, x + 0.08, y, y + 0.08, 0, 1, bm)
    for z in (0, 0.92):
        for y in (-0.5, 0.42):
            box(-0.92, 0.92, y, y + 0.08, z, z + 0.08, bm)
        for x in (-1.0, 0.92):
            box(x, x + 0.08, -0.42, 0.42, z, z + 0.08, bm)
    for i in range(9):
        x = -0.8 + 0.2 * i
        for y in (-0.485, 0.45):
            box(x - 0.045, x + 0.045, y, y + 0.035, 0.1, 0.9, bm)
    return bm


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    for i, (x, y, z, turn, sx, sy, sz, color) in enumerate(UNITS):
        ob = obj_from(unit(), f"Unit {i + 1}", color, (x, y, z))
        ob.rotation_euler.z = turn * 0.0174533
        ob.scale = (sx / 2, sy, sz)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["Unit 2"]
    hide_cursor()
    rec.space.show_region_ui = True
    rec.look((0.87, 0, -0.3), 10.4, -28, 30)


def type_in(rec, text):
    """Type into an active number field (the field needs characters, not only keys)."""
    names = {"0": "ZERO", "1": "ONE"}
    xy = {"x": int(rec.region.x + rec.mouse[0]), "y": int(rec.region.y + rec.mouse[1])}
    for ch in text:
        rec.chip(ch)
        rec.win.event_simulate(type=names[ch], value="PRESS", unicode=ch, **xy)
        yield
        rec.win.event_simulate(type=names[ch], value="RELEASE", **xy)
        yield from rec.wait(0.2)


def play(rec):
    rec.mouse = list(rec.point((0.9, -2.3, 0)))
    ui = next(r for r in rec.area.regions if r.type == "UI")
    ui.active_panel_category = "Item"
    rec.step("Almost in place", "Nine storage units, placed by eye. Look at the numbers of the active one.")
    yield from rec.wait(1.9)
    rec.step("Up Arrow rounds them", "Location, rotation and dimensions of every selected object, to two digits.",
             ["Up Arrow"])
    yield from rec.key("UP_ARROW", "Up Arrow", after=1.7)
    rec.space.show_region_ui = False
    panel_on(rec)
    yield from rec.wait(0.5)
    rec.step("Precision 0", "Whole meters and whole degrees: the gaps close, and the units stand in line.", ["Precision"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.5)
    yield from rec.move(widget(rec, 330, 90), 0.5)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)
    yield from type_in(rec, "0")
    yield from rec.key("RET", "Enter", after=1.5)
    rec.step("Dimensions off", "Keeps the scale of the objects. Places are round, but the gaps from the wrong sizes stay.",
             ["Dimensions"])
    yield from rec.move(widget(rec, 283, 242), 0.6)
    yield from rec.wait(0.3)
    yield from rec.click(after=1.3)
    yield from rec.click(after=0.9)
    rec.step("Done", "A clean block on the grid.")
    panel_on(rec, False)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-30, 2.0)
    yield from rec.wait(0.8)
