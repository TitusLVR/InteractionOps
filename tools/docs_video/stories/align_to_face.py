import math

import bmesh
import bpy
from kit import BODY, DARK, LIFT, STEEL, activate, box, hide_cursor, obj_from, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.mesh_align_object_to_face", "title": "Align Object to Face", "poster": 0.95}
H = 0.75                                # from the origin (the bore) to the base
Z = H + LIFT                            # so a block stands on the floor, or hangs on the wall behind it
WALL = H
ORANGE = (0.85, 0.52, 0.25, 1)
X = -1.45                               # the loose block
START = (X, -1.0, Z)                    # two nudges of 0.5 in front of its place
ROW = (0.05, 1.2)                       # the two that hang already


def block(name, color):
    """Bearing block: bore along Y, base at z = -H."""
    bm = bmesh.new()
    r, out, foot = 0.2, 0.4, -H + 0.16
    corner = math.atan2(foot, out)
    angles = sorted([2 * math.pi * i / 32 - math.pi for i in range(32)] + [corner, -math.pi - corner])
    inner, outer = [], []
    for a in angles:
        c, s = math.cos(a), math.sin(a)
        k = out if s >= 0 else min(out / max(abs(c), 1e-6), foot / s)
        inner.append((r * c, r * s))
        outer.append((k * c, k * s))
    rings = [[bm.verts.new((x, y, z)) for x, z in pts] for pts, y in
             ((inner, -0.2), (outer, -0.2), (outer, 0.2), (inner, 0.2))]
    n = len(angles)
    for a, b in zip(rings, rings[1:] + rings[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    box(-0.65, 0.65, -0.28, 0.28, -H, -H + 0.16, bm)
    for x in (-0.53, 0.53):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.085, radius2=0.085, depth=0.08,
                              matrix=Matrix.Translation((x, 0, -H + 0.2)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.07, radius2=0.05, depth=0.12,
                          matrix=Matrix.Translation((0, 0, out + 0.05)))
    return bm, name, color


def scene(rec):
    obj_from(box(-2.35, 1.95, WALL, WALL + 0.15, 0, 1.75), "Wall", DARK, (0, 0, LIFT))
    hang = Matrix(((0, 1, 0), (0, 0, -1), (-1, 0, 0))).to_4x4()      # base to +Y, bore along X
    for i, x in enumerate(ROW):
        ob = obj_from(*block(f"Block {i}", BODY))
        ob.matrix_world = Matrix.Translation((x, 0, Z)) @ hang
        smooth(ob)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=0.17, radius2=0.17, depth=2.3,
                          matrix=Matrix.Translation((0.72, 0, Z)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    smooth(obj_from(bm, "Shaft", STEEL))

    # the loose one: its tilt is in the mesh, the object's own rotation is zero
    bm, name, color = block("Loose block", ORANGE)
    n = Vector((0.25, -0.8, 0.5)).normalized()
    tilt = Vector((0, 0, -1)).rotation_difference(n).to_matrix() @ Matrix.Rotation(math.radians(35), 3, "Z")
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=tilt)
    ob = obj_from(bm, name, color, START)
    smooth(ob)
    rec.base = Vector(START) + n * H
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    hide_cursor()
    rec.look((0.12, 0.0, 0.72), 6.2, 16, 20)


def play(rec):
    rec.mouse = list(rec.point((-0.1, -1.6, 0)))
    rec.step("An import at a random angle", "Its rotation reads zero, so there is nothing to clear. Pick the face that "
             "should be square: the base.", ["LMB"])
    yield from rec.wait(0.7)
    yield from rec.move(rec.point(rec.base), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.6)
    rec.step("Run it", "The whole object turns until the face looks along world Z. Its position stays.", ["F5"])
    yield from rec.key("F5", after=0.3)
    yield from rec.move(rec.point((-0.1, -1.5, 0)), 0.7)
    yield from rec.wait(0.4)
    rec.step("Press again to flip", "The same axis key turns the face the other way: the block stands on its base.",
             ["Z"])
    yield from rec.key("Z", after=1.2)
    rec.step("Turn it edge by edge", "Every notch takes the next edge of the face as the direction. It is highlighted.",
             ["Wheel"])
    yield from rec.wheel(1, label="Wheel", after=1.3)
    rec.step("Another axis", "Y turns the base to the wall. One more edge, and the bore points along the shaft.", ["Y", "Wheel"])
    yield from rec.key("Y", after=1.2)
    yield from rec.wheel(1, label="Wheel", after=1.0)
    rec.step("Push it to the wall", "Shift + Y picks the axis to move along, each notch with Shift is 0.5. Two of them, and "
             "the base touches the wall.", ["Shift + Y", "Shift + Wheel"])
    yield from rec.key("Y", "Shift + Y", shift=True, after=0.4)
    yield from rec.wheel(2, label="Shift + Wheel", every=0.5, shift=True, after=0.8)
    rec.step("Confirm", "Left click keeps the new place, right click would have brought the old one back. Then Esc leaves "
             "Edit Mode.", ["LMB", "Esc"])
    yield from rec.click(after=0.5)
    yield from rec.key("ESC", "Esc", after=0.3)
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(22, 2.0)
    yield from rec.wait(0.8)
