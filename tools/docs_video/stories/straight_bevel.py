import bmesh
import bpy
from kit import BODY, LIFT, STEEL, edit, hide_cursor, obj_from

META = {"op": "iops.mesh_straight_bevel", "title": "Straight Bevel", "poster": 0.75}
W, D, H = 0.6, 0.35, 1.6                # duct: height of the section, half depth, height of the post
LEN = 1.5                                # length of the arm, from the outer corner
THEIRS, OURS = (-2.0, 0.0, LIFT), (0.0, 0.0, LIFT)


def duct():
    """A post and an arm with a mitred corner."""
    bm = bmesh.new()
    rings = []
    for outer, inner in (((0, 0), (W, 0)), ((0, H), (W, H - W)), ((LEN, H), (LEN, H - W))):
        rings.append([bm.verts.new((p[0], y, p[1])) for p, y in ((outer, -D), (outer, D), (inner, D), (inner, -D))])
    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return bm


def mitre(ob):
    """Edit Mode with the four edges of the mitre selected."""
    edit(ob, "EDGE")
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        if all(abs(v.co.z - (H - v.co.x)) < 1e-4 and v.co.x < W + 0.01 for v in e.verts):
            e.select_set(True)
    bmesh.update_edit_mesh(ob.data)


def scene(rec):
    obj_from(duct(), "iOps", BODY, OURS)
    mitre(obj_from(duct(), "Blender", STEEL, THEIRS))
    bpy.data.objects["Blender"].show_wire = True
    hide_cursor()
    rec.look((0.45, 0.0, 0.8), 7.3, 20, 16)


def play(rec):
    rec.mouse = list(rec.point((0.3, -1.9, 0)))
    rec.step("A duct with a mitred corner", "It should turn into a smooth bend. Two copies, so that you can compare.")
    yield from rec.move(rec.mouse, 1.7)
    rec.step("Blender's Bevel", "The cuts run along the mitre, with one small radius outside and inside. The bend gets too thick.",
             ["Ctrl + B"])
    rec.chip("Ctrl + B", 40)
    yield from rec.wait(0.4)
    bpy.ops.mesh.bevel(offset=0.35, segments=10, affect="EDGES")
    yield from rec.wait(2.1)
    bpy.ops.object.mode_set(mode="OBJECT")
    mitre(bpy.data.objects["iOps"])
    rec.step("Straight Bevel", "The same edges on the copy. Here the cuts are square to the duct.")
    yield from rec.wait(0.5)
    rec.run("iops.mesh_straight_bevel", "iOps Pie › Straight Bevel")
    yield from rec.wait(0.5)
    x, y = rec.mouse
    yield from rec.move((x + 215, y), 1.8)
    yield from rec.wait(0.7)
    rec.step("Round it", "B fills the corner with a round bend, and the wheel sets the segments.", ["B", "Wheel"])
    yield from rec.key("B", after=0.8)
    yield from rec.wheel(8, up=False, label="Wheel", every=0.14, after=0.7)
    rec.step("Confirm", "The duct keeps its width all the way round.", ["LMB"])
    yield from rec.click(after=1.2)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-40, 2.6)
    yield from rec.wait(0.8)
