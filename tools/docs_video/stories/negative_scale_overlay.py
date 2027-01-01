import math

import bmesh
import bpy
from kit import BODY, DARK, LIFT, STEEL, activate, hide_cursor, box, lathe, obj_from, prism

META = {"op": "iops.object_negative_scale_overlay", "title": "Negative Scale Overlay", "poster": 0.3}
ORANGE = (0.85, 0.52, 0.25, 1)
Z = 0.84                            # the middle of the hull
ROWS = (-0.62, 0.62)                # the arms along Y
ROTOR = (1.55, ROWS[0], Z + 0.07)


def scene(rec):
    obj_from(prism([(-0.45, -0.85), (-0.25, -1.2), (0.25, -1.2), (0.45, -0.85), (0.45, 0.9), (0.28, 1.1), (-0.28, 1.1),
                    (-0.45, 0.9)], Z - 0.14, Z + 0.16, axis="Z"), "Hull", BODY, (0, 0, LIFT))
    obj_from(prism([(-0.27, -0.7), (0.27, -0.7), (0.27, 0.1), (0.14, 0.3), (-0.14, 0.3), (-0.27, 0.1)], 0, 0.12,
                   axis="Z"), "Cover", DARK, (0, 0, Z + 0.16 + LIFT))
    for side in (1, -1):
        for y in ROWS:                  # an arm, made for the right side and mirrored by its scale for the left
            bm = prism([(0.0, -0.15), (0.8, -0.07), (1.15, -0.07), (1.15, 0.07), (0.8, 0.07), (0.0, 0.09)], -0.07, 0.07,
                       axis="Z")
            box(0.12, 0.3, -0.2, -0.1, -0.05, 0.11, bm)
            arm = obj_from(bm, f"Arm {side} {y}", STEEL, (0.45 * side, y, Z + LIFT))
            arm.scale.x = side
            bm = lathe([(0, 0), (0.16, 0), (0.16, 0.16), (0.07, 0.2), (0.07, 0.28), (0, 0.28)], 24)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
            prism([(-0.5, -0.02), (-0.1, -0.06), (0.1, -0.05), (0.5, -0.08), (0.5, 0.02), (0.1, 0.06), (-0.1, 0.05),
                   (-0.5, 0.08)], 0.2, 0.225, axis="Z", bm=bm)
            rotor = obj_from(bm, f"Rotor {side} {y}", ORANGE, (1.1, 0, 0.07))
            rotor.rotation_euler.z = math.radians(35)
            rotor.parent = arm
    # a landing gear as a collection, used once for each side
    coll = bpy.data.collections.new("Gear")
    bm = box(0.62, 0.72, -0.95, 0.95, -0.72, -0.62)
    for y in (-0.3, 0.3):
        prism([(0.0, 0.0), (0.12, 0.0), (0.72, -0.62), (0.62, -0.62)], y - 0.05, y + 0.05, bm=bm)
    gear = obj_from(bm, "Gear", DARK)
    bpy.context.collection.objects.unlink(gear)
    coll.objects.link(gear)
    for side in (1, -1):
        e = bpy.data.objects.new(f"Gear {side}", None)
        e.instance_type, e.instance_collection = "COLLECTION", coll
        e.empty_display_size = 0.01
        e.location = (0.28 * side, 0, Z - 0.12 + LIFT)
        e.scale.x = side
        bpy.context.collection.objects.link(e)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.preferences.view.show_tooltips = False
    hide_cursor()
    rec.look((0, 0, 0.55), 5.5, -28, 22)


def play(rec):
    rec.mouse = list(rec.point((1.3, -1.5, 0)))
    rec.step("One side is mirrored", "By a negative scale. It looks fine here and makes trouble later, in an export or a "
             "bake.")
    yield from rec.wait(1.7)
    rec.step("Red means negative", "Arms, rotors that only inherit it from their arm, and the landing gear, a collection "
             "instance.")
    rec.run("iops.object_negative_scale_overlay", "iOps Pie › Negative Scale Overlay")
    yield from rec.wait(2.3)
    rec.step("It is live", "Mirror a rotor so that it spins the other way, and it turns red at once.", ["Ctrl + M", "X"])
    yield from rec.move(rec.point((ROTOR[0], ROTOR[1], ROTOR[2] + 0.1)), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.4)
    yield from rec.key("M", "Ctrl + M", ctrl=True, after=0.3)
    yield from rec.key("X", "X", after=0.5)
    yield from rec.key("RET", "Enter", after=0.7)
    rec.step("Apply the scale", "The mirrored shape goes into the mesh, the scale is positive and the tint is gone.",
             ["Ctrl + A"])
    parts = [ob for ob in bpy.data.objects if ob.type == "MESH" and ob.name != "Gear"]
    for ob in parts:
        ob.select_set(True)
    yield from rec.wait(0.5)
    rec.chip("Ctrl + A › Scale", 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    yield from rec.wait(1.0)
    rec.step("Turn the instance", "The scale of a collection instance cannot be applied. Clear it, then turn the gear half "
             "around.", ["Alt + S", "R", "Z"])
    gear = bpy.data.objects["Gear -1"]
    activate(gear)
    yield from rec.wait(0.5)
    yield from rec.key("S", "Alt + S", alt=True, after=0.6)
    rec.chip("R Z 180", 36)
    for i in range(1, 22):
        k = i / 21
        gear.rotation_euler.z = math.pi * k * k * (3 - 2 * k)
        yield
    yield from rec.wait(0.5)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(40, 2.2)
    yield from rec.wait(0.7)
