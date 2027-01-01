import bpy
from align_between_two import call, select
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, smooth

META = {"op": "iops.object_change_scale", "title": "Change Scale", "poster": 0.42}
ORANGE = (0.85, 0.52, 0.25, 1)
TOP = 0.1 + LIFT
# the same unit block, stretched to three sizes
CASES = [("Cabinet", BODY, (-1.4, 0.05), (0.9, 0.8, 2.0)), ("Console", STEEL, (0.25, 0.05), (1.9, 0.8, 0.62)),
         ("Locker", (0.42, 0.56, 0.68, 1), (0.25, 0.15), (1.9, 0.6, 0.5))]
UP = 0.62 + 0.4                         # the locker hangs above the console
BEACON = (1.7, -0.05)


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    bm = box(-2.1, 2.1, -0.75, 0.75, 0, 0.1)
    obj_from(bm, "Plate", DARK, (0, 0, LIFT))
    for name, color, (x, y), size in CASES:
        ob = obj_from(box(-0.5, 0.5, -0.5, 0.5, 0, 1), name, color, (x, y, TOP + (UP if name == "Locker" else 0)))
        ob.scale = size
        m = ob.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments = 0.14, 5
        bpy.context.view_layer.update()
        smooth(ob)
    bm = box(-0.6, -0.48, 0.1, 0.3, 0.5, UP + 0.1)
    box(0.98, 1.1, 0.1, 0.3, 0.5, UP + 0.1, bm)
    obj_from(bm, "Legs", DARK, (0, 0, TOP))
    bm = box(-1.66, -1.14, -0.365, -0.34, 0.35, 1.7)            # doors and handles
    for x in (-0.22, 0.25, 0.72):
        box(x - 0.2, x + 0.2, -0.365, -0.34, 0.16, 0.46, bm)
    for x in (-0.1, 0.6):
        box(x - 0.31, x + 0.31, -0.165, -0.14, UP + 0.13, UP + 0.37, bm)
    obj_from(bm, "Doors", DARK, (0, 0, TOP))
    bm = box(-1.24, -1.2, -0.41, -0.365, 0.85, 1.2)
    for x in (-0.22, 0.25, 0.72):
        box(x - 0.09, x + 0.09, -0.4, -0.365, 0.37, 0.4, bm)
    for x in (-0.1, 0.6):
        box(x - 0.1, x + 0.1, -0.2, -0.165, UP + 0.18, UP + 0.21, bm)
    obj_from(bm, "Handles", STEEL, (0, 0, TOP))
    ob = obj_from(lathe([(0, 0), (0.22, 0), (0.22, 0.08), (0.1, 0.12), (0.1, 0.62), (0.17, 0.66), (0.17, 0.9),
                         (0.1, 1.0), (0, 1.0)], 40), "Beacon", ORANGE, (*BEACON, TOP))
    smooth(ob)
    bpy.ops.object.select_all(action="DESELECT")
    for name, *_ in CASES:
        bpy.data.objects[name].select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["Cabinet"]
    hide_cursor()
    rec.space.show_region_ui = True
    rec.look((0.95, 0, 0.33), 7.9, -24, 22)


def type_in(rec, text, every=0.12):
    """Type into an active number field (the field needs characters, not only keys)."""
    names = {"0": "ZERO", "1": "ONE"}
    xy = {"x": int(rec.region.x + rec.mouse[0]), "y": int(rec.region.y + rec.mouse[1])}
    for ch in text:
        rec.win.event_simulate(type=names[ch], value="PRESS", unicode=ch, **xy)
        yield
        rec.win.event_simulate(type=names[ch], value="RELEASE", **xy)
        yield from rec.wait(every)


def three(rec, value):
    """The dialog at the pointer: X, Tab, Y, Tab, Z, then OK."""
    x, y = rec.mouse
    yield from rec.move((x - 10, y + 66), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.3)
    for i in range(3):
        rec.chip(value, 20)
        yield from type_in(rec, value)
        if i < 2:
            yield from rec.key("TAB", "Tab", after=0.2)
    yield from rec.key("RET", "Enter", after=0.3)
    yield from rec.move((x - 10, y), 0.3)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.2)


def play(rec):
    rec.mouse = [820, 90]
    next(r for r in rec.area.regions if r.type == "UI").active_panel_category = "Item"
    rec.step("One block, stretched three times", "The rounded edges are stretched with it: no two of them are alike.")
    yield from rec.wait(1.7)
    rec.step("Change Scale", "The dialog starts with the scale of the active object. Type 1, 1, 1.", ["Change Scale"])
    yield from rec.move((700, 184), 0.5)
    call(rec, "object_change_scale", "iOps Pie › Change Scale")
    yield from rec.wait(1.0)
    yield from three(rec, "1")
    rec.step("Same size, even edges", "The stretch went into the mesh. Dimensions did not change, and the Bevel modifier is "
             "the same on all sides.")
    yield from rec.wait(2.2)
    rec.step("Any number works", "An exporter wants a scale of 100? The beacon gets it and keeps its size.",
             ["100", "Tab"])
    yield from select(rec, (BEACON[0], BEACON[1], TOP + 0.8), after=0.5)
    yield from rec.move((700, 184), 0.7)
    call(rec, "object_change_scale", "iOps Pie › Change Scale")
    yield from rec.wait(0.5)
    yield from three(rec, "100")
    yield from rec.wait(1.7)
    rec.space.show_region_ui = False
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-22, 1.6)
    yield from rec.wait(0.7)
