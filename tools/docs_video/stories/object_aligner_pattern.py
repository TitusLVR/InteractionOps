import math

import bmesh
import bpy
from kit import BODY, LIFT, STEEL, box, hide_cursor, obj_from, prism, smooth
from mathutils import Matrix, Vector

META = {"op": "iops.object_aligner", "title": "Object Aligner: repeated details", "poster": 0.93}
ORANGE = (0.85, 0.52, 0.25, 1)
PAD = [(0, 0), (0.66, 0), (0.66, 0.24), (0.24, 0.24), (0.24, 0.48), (0, 0.48)]      # an L, so it has a mirror twin
PAD = [(x - 0.3, y - 0.2) for x, y in PAD]
SLOPE = math.atan2(0.75, 0.6)
DECK_Z = 0.85


def deck(x, y, deg, mirror=False, z=DECK_Z):
    return (Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, "Z")
            @ Matrix.Diagonal((1, -1 if mirror else 1, 1, 1)))


def front(x, deg, mirror=False):
    """On the slanted front of the hull."""
    return (Matrix.Translation((x, -0.9, 0.475)) @ Matrix.Rotation(SLOPE, 4, "X") @ deck(0, 0, deg, mirror, 0))


HULL = [deck(-1.95, 0.1, 0), deck(-0.95, 0.15, 90), deck(0.0, 0.1, 180, True), front(-1.75, 0, True), front(-0.35, 180)]
BLOCK = [deck(1.25, 0.15, -35, z=0.55), deck(1.27, -0.75, 200, True, z=0.55)]


def add_pad(bm, m):
    p = bmesh.new()
    prism(PAD, -0.01, 0.06, axis="Z", bm=p)
    bmesh.ops.recalc_face_normals(p, faces=p.faces)
    # no bottom: a closed slab turned upside down is its own mirror twin
    bmesh.ops.delete(p, geom=[f for f in p.faces if f.normal.z < -0.9], context="FACES")
    bmesh.ops.transform(p, matrix=m, verts=p.verts)
    if m.determinant() < 0:
        bmesh.ops.reverse_faces(p, faces=p.faces)
    me = bpy.data.meshes.new("tmp")
    p.to_mesh(me)
    p.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


def scene(rec):
    bm = bmesh.new()
    a = [bm.verts.new((-2.45, y, z)) for y, z in ((-1.2, 0), (0.6, 0), (0.6, DECK_Z), (-0.6, DECK_Z), (-1.2, 0.1))]
    b = [bm.verts.new((0.6, v.co.y, v.co.z)) for v in a]
    for j in range(5):
        bm.faces.new((a[j], a[(j + 1) % 5], b[(j + 1) % 5], b[j]))
    bm.faces.new(a)
    bm.faces.new(b)
    for m in HULL:
        add_pad(bm, m)
    obj_from(bm, "Hull", BODY, (0, 0, LIFT))
    bm = box(0.75, 1.75, -1.2, 0.6, 0, 0.55)
    for m in BLOCK:
        add_pad(bm, m)
    obj_from(bm, "Block", (0.50, 0.56, 0.64, 1), (0, 0, LIFT))

    inner = [(0.03, 0.03), (0.63, 0.03), (0.63, 0.21), (0.21, 0.21), (0.21, 0.45), (0.03, 0.45)]
    bm = prism([(x - 0.3, y - 0.2) for x, y in inner], 0.06, 0.12, axis="Z")
    plate = obj_from(bm, "Clip", ORANGE)
    bm = bmesh.new()
    for x, y, n, r, h in ((0.52, 0.12, 6, 0.065, 0.07), (0.12, 0.36, 6, 0.065, 0.07), (0.12, 0.12, 32, 0.075, 0.2)):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r, depth=h,
                              matrix=Matrix.Translation((x - 0.3, y - 0.2, 0.12 + h / 2)))
    bolts = obj_from(bm, "Bolts", STEEL)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (plate, bolts):
        ob.matrix_world = Matrix.Translation((0, 0, LIFT)) @ HULL[0]
        smooth(ob)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = plate
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((0.72, -0.2, 0.35), 8.3, 10, 42)


def play(rec):
    up = Vector((0, 0, LIFT))
    rec.mouse = list(rec.point((1.0, -2.1, 0)))
    rec.step("One of seven pads is equipped", "The clip with its bolts is selected. The pads are turned, mirrored and "
             "spread over two objects.")
    yield from rec.wait(1.6)
    rec.step("Reference and target", "First the object that carries the finished pad, then the other one.", ["LMB"])
    rec.run("iops.object_aligner", "iOps Pie › Object Aligner")
    yield from rec.wait(0.4)
    yield from rec.move(rec.point(up + Vector((-1.4, 0.35, DECK_Z))), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.5)
    yield from rec.move(rec.point(up + Vector((1.0, -0.35, 0.55))), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.6)
    rec.step("Mark the pattern", "E switches to faces. Shift + LMB marks the whole pad under the clip, the clip itself is "
             "ignored.", ["E", "Shift + LMB"])
    yield from rec.key("E", after=0.6)
    yield from rec.move(rec.point(up + HULL[0] @ Vector((0.1, -0.15, 0.06))), 0.9)
    yield from rec.wait(0.3)
    rec.mods["shift"] = True
    yield from rec.click("Shift + LMB", after=0.1)
    rec.mods["shift"] = False
    yield from rec.wait(0.8)
    rec.step("Find the same pads", "E again searches both objects. Mirrored pads show in another color and get a mirrored clip.", ["E"])
    yield from rec.key("E", after=1.8)
    rec.step("Skip one", "Click a match to leave it out, click it again to bring it back.", ["LMB"])
    yield from rec.move(rec.point(up + BLOCK[0] @ Vector((-0.2, 0.0, 0.06))), 0.9)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.9)
    rec.step("Confirm", "The five pads that are left get their clips, on the slope too.", ["Enter"])
    yield from rec.key("RET", "Enter", after=0.8)
    for ob in bpy.data.objects:
        print("POS", ob.name, [round(v, 2) for v in ob.location], [round(v, 2) for v in ob.scale])
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(-28, 2.2)
    yield from rec.wait(0.8)
