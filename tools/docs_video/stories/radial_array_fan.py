import bpy
from kit import DARK, LIFT, STEEL, activate, hide_cursor, lathe, obj_from, prism, smooth

META = {"op": "iops.object_radial_array", "title": "Radial Array: a fan", "poster": 0.55}
Z = 0.55
REST = (1.2, -2.6, 0)


def scene(rec):
    hub = obj_from(lathe([(0.2, -0.5), (0.62, -0.5), (0.66, -0.46), (0.66, 0.2), (0.5, 0.34), (0.2, 0.38)], 64),
                   "Hub", DARK, (0, 0, Z + LIFT))
    smooth(hub)
    outline = [(-0.16, 0.0), (0.16, 0.0), (0.34, -0.75), (0.36, -1.35), (0.22, -1.55), (-0.2, -1.5), (-0.3, -0.8)]
    blade = obj_from(prism(outline, -0.03, 0.03, axis="Z"), "Blade", STEEL, (0, -0.56, Z + LIFT))
    activate(blade)
    bpy.context.scene.cursor.location = (0, 0, Z + LIFT)
    rec.look((0.5, 0.3, 0.35), 8.6, 24, 38)


def play(rec):
    rec.mouse = list(rec.point(REST))
    rec.step("One blade on a hub", "The blade's origin is at its root, so it can turn around its own length.")
    yield from rec.wait(1.3)
    rec.step("Run Radial Array", "The ring goes through the origin of the blade.", ["iOps Pie"])
    rec.run("iops.object_radial_array", "iOps Pie › Radial Array")
    yield from rec.wait(1.4)
    rec.step("Set the count", "Nine blades.", ["Ctrl + Wheel"])
    yield from rec.wheel(3, ctrl=True, every=0.3, after=0.6)
    rec.step("Pick a rotation step", "Keys 1 to 5 set the step: 1, 5, 15, 45 or 90 degrees.", ["3"])
    yield from rec.key("THREE", "3", after=0.8)
    rec.step("Pitch every blade", "The arrows turn each copy around its own axis. Shift turns it back.",
             ["←", "→", "↑"])
    for _ in range(3):
        yield from rec.key("RIGHT_ARROW", "→", after=0.45)
    yield from rec.key("RIGHT_ARROW", "Shift + →", after=0.9, shift=True)
    rec.step("Turn the original too", "D cycles the clone type: Duplicate, Linked, Replace. With Replace the original "
             "takes the first slot, pitched like the rest.", ["D"])
    yield from rec.key("D", after=0.5)
    yield from rec.key("D", after=1.1)
    rec.step("Apply", "The copies are linked: edit one blade and all of them change.", ["Enter"])
    yield from rec.key("RET", "Enter", after=0.7)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    yield from rec.orbit(80, 3.0)
    yield from rec.wait(0.8)
