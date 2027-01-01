import math

import bpy
from align_between_two import panel_on, widget
from kit import BODY, DARK, LIFT, STEEL, box, hide_cursor, lathe, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_kitbash_grid", "title": "KitBash Grid", "poster": 0.29}
ORANGE = (0.85, 0.52, 0.25, 1)
BLUE = (0.45, 0.58, 0.68, 1)


def parts():
    """Nine loose kit parts, all standing on z = 0."""
    yield "Bolt", lathe([(0, 0), (0.16, 0), (0.16, 0.1), (0.07, 0.1), (0.07, 0.34), (0, 0.34)], 6), STEEL
    yield "Cap", lathe([(0, 0), (0.2, 0), (0.2, 0.12), (0.14, 0.2), (0, 0.2)], 32), ORANGE
    yield "Ring", lathe([(0.15, 0), (0.28, 0), (0.28, 0.14), (0.15, 0.14)], 40), STEEL
    yield "Bracket", prism([(-0.3, 0), (0.3, 0), (0.3, 0.1), (-0.18, 0.1), (-0.18, 0.6), (-0.3, 0.6)], -0.16, 0.16), BODY
    bm = box(-0.36, 0.36, -0.24, 0.24, 0, 0.3)
    for i in range(5):
        box(-0.3 + i * 0.13, -0.22 + i * 0.13, -0.2, 0.2, 0.3, 0.42, bm)
    yield "Cooler", bm, BLUE
    yield "Column", lathe([(0, 0), (0.24, 0), (0.24, 0.08), (0.1, 0.12), (0.1, 1.0), (0.18, 1.05), (0.18, 1.15),
                           (0, 1.15)], 32), ORANGE
    bm = box(-0.5, 0.5, -0.3, 0.3, 0, 0.12)
    box(-0.4, 0.4, -0.22, 0.22, 0.12, 0.5, bm)
    box(-0.2, 0.2, -0.1, 0.1, 0.5, 0.62, bm)
    yield "Housing", bm, BODY
    yield "Tank", lathe([(0, 0), (0.3, 0), (0.36, 0.08), (0.36, 0.72), (0.3, 0.8), (0.1, 0.8), (0.1, 0.9), (0, 0.9)],
                        40), BLUE
    bm = box(-0.55, 0.55, -0.36, 0.36, 0, 0.7)
    for z in (0.15, 0.3, 0.45):
        box(-0.4, 0.4, -0.4, -0.36, z, z + 0.07, bm)
    yield "Cabinet", bm, DARK


SPOTS = [(1.9, 0.7), (0.75, 0.55), (1.2, -0.35), (2.2, -0.45), (0.3, 1.35), (1.5, 1.2), (0.1, 0.45), (2.7, 1.1),
         (-0.6, -0.5)]
FAR = 12.0                                                  # where the pump skids stand


def skid(i, x, y, length, tank):
    """Three objects in a collection of their own: base, motor, tank."""
    col = bpy.data.collections.new(f"Pump {i}")
    bpy.context.scene.collection.children.link(col)
    bm = box(-length / 2, length / 2, -0.34, 0.34, 0, 0.1)
    for sx in (-0.3, 0.3):
        box(sx - length / 4 - 0.05, sx - length / 4 + 0.05, -0.2, 0.2, 0.1, 0.2, bm)
    motor = lathe([(0, -0.36), (0.17, -0.36), (0.2, -0.32), (0.2, 0.3), (0.06, 0.3), (0.06, 0.42), (0, 0.42)], 32)
    motor.transform(Matrix.Translation((-length / 4, 0, 0.36)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    pot = lathe([(0, 0.1), (0.24, 0.1), (0.24, tank - 0.08), (0.16, tank), (0, tank)], 32)
    pot.transform(Matrix.Translation((length / 2 - 0.3, 0, 0)))
    for name, b, color in (("Base", bm, DARK), ("Motor", motor, BLUE), ("Pot", pot, ORANGE)):
        ob = obj_from(b, f"{name} {i}", color, (FAR + x, y, LIFT))
        smooth(ob)
        bpy.context.collection.objects.unlink(ob)
        col.objects.link(ob)


def scene(rec):
    panel_on(rec)
    for i, args in enumerate([(1.9, 0.9, 1.5, 0.95), (0.9, 1.6, 1.25, 0.6), (2.6, -0.3, 1.75, 1.2),
                              (-0.1, -0.5, 1.4, 0.75)]):
        skid(i, *args)
    bpy.ops.object.select_all(action="DESELECT")
    for (name, bm, color), (x, y) in zip(parts(), SPOTS):
        ob = obj_from(bm, name, color, (x, y, LIFT))
        smooth(ob)
    for ob in bpy.data.objects:
        ob.select_set(len(ob.users_collection) and not ob.users_collection[0].name.startswith("Pump"))
    bpy.context.view_layer.objects.active = bpy.data.objects["Cabinet"]
    hide_cursor()
    rec.look(VIEW, 7.4, -12, 42)


VIEW = (0.1, 0.55, 0.2)
VIEW2 = (FAR + 0.2, 0.6, 0.2)


def px(rec, x, down):
    """Pixels from the top left corner of the picture: the dialog always opens in the same place."""
    return (x, rec.region.height - down)


def pan(rec, to, mouse, seconds):
    """Move the view and the pointer together."""
    a, b = rec.rv3d.view_location.copy(), Vector(to)
    start = tuple(rec.mouse)
    n = round(seconds * 30)
    for i in range(1, n + 1):
        k = i / n
        k = k * k * (3 - 2 * k)
        rec.rv3d.view_location = a.lerp(b, k)
        rec.mouse = [start[j] + (mouse[j] - start[j]) * k for j in (0, 1)]
        rec.send("MOUSEMOVE", "NOTHING")
        yield


def pick(rec, button, item, after=0.6):
    """Open a drop-down and take an entry."""
    yield from rec.move(button, 0.6)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.35)
    yield from rec.move((button[0] + item[0], button[1] + item[1]), 0.45)
    yield from rec.wait(0.25)
    yield from rec.click(after=after)


def play(rec):
    rec.mouse = list(rec.point((0.8, -1.0, 0)))
    home = (250, 50)                                        # the dialog opens where the pointer is
    rec.step("Nine loose parts", "Select them, the active one last: the grid starts next to it.")
    yield from rec.wait(0.8)
    yield from rec.move(home, 0.6)
    rec.step("Columns are counted for you", "Three for nine parts. Align Z to Min, so tall and short parts share one "
             "floor.", ["Align Z"])
    rec.run("iops.object_kitbash_grid", "iOps Pie › Grid")
    yield from rec.wait(0.7)
    yield from pick(rec, px(rec, 530, 951), (0, 152), after=0.5)
    rec.step("A tidy grid", "Smallest first, with the same gap between all bounding boxes.")
    yield from rec.move(px(rec, 250, 1032), 0.5)
    yield from rec.wait(0.2)
    yield from rec.click(after=1.1)
    rec.step("Another order", "Adjust Last Operation keeps every option: sort by height, by name, or start with the "
             "biggest.", ["Sort By"])
    yield from rec.move(widget(rec, 90, 24), 0.7)
    yield from rec.click(after=0.5)
    yield from pick(rec, px(rec, 390, 882), (0, 346), after=1.1)

    rec.step("Whole machines", "Every pump is a collection of three objects. One selected part of each is enough.")
    panel_on(rec, False)
    bpy.ops.object.select_all(action="DESELECT")
    for i in range(4):
        pot = bpy.data.objects[f"Pot {i}"]
        pot.select_set(True)
        bpy.context.view_layer.objects.active = pot
    yield from pan(rec, VIEW2, home, 1.2)
    yield from rec.wait(0.7)
    rec.step("Operate on collections", "Now each pump moves as one block, and nothing is taken apart.", ["Collections"])
    rec.run("iops.object_kitbash_grid", "iOps Pie › Grid")
    yield from rec.wait(0.6)
    yield from rec.move(px(rec, 135, 339), 0.6)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.5)
    yield from pick(rec, px(rec, 530, 951), (0, 152), after=0.3)
    yield from rec.move(px(rec, 250, 1032), 0.5)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.8)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-28, 1.8)
    yield from rec.wait(0.8)
