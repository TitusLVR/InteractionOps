import bmesh
import bpy
from kit import LIFT, edit, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.mesh_shear", "title": "Shear", "poster": 0.8}
PLAN = [(-1.35, -1.05), (0.45, -1.05), (1.35, -0.15), (1.35, 1.05), (-1.35, 1.05)]      # the front right corner is cut
TOP = [(-1.05, -0.75), (0.326, -0.75), (1.05, -0.026), (1.05, 0.75), (-1.05, 0.75)]     # the same, 0.3 smaller
WAIST, H = 0.3, 1.2


def scene(rec):
    bm = bmesh.new()
    rings = [[bm.verts.new((*p, z)) for p in plan] for plan, z in ((PLAN, 0.0), (PLAN, WAIST), (TOP, H))]
    for a, b in zip(rings, rings[1:]):
        for i in range(5):
            bm.faces.new((a[i], a[(i + 1) % 5], b[(i + 1) % 5], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    edit(obj_from(bm, "Stand", location=(0, 0, LIFT)), "FACE", lambda f: f.normal.z > 0.9)
    hide_cursor()
    rec.look((0.7, 0.0, 0.8), 7.4, 22, 27)


def handle(rec, direction):
    """Screen position of the handle on the `direction` side of the top face, before any tilt."""
    d = Vector(direction).normalized()
    side = Vector((-d.y, d.x))
    pts = [Vector(p) for p in TOP]
    along, across = [p.dot(d) for p in pts], [p.dot(side) for p in pts]
    p = d * max(along) + side * (min(across) + max(across)) / 2
    return rec.point((p.x, p.y, H + LIFT))


def play(rec):
    rec.mouse = list(rec.point((-0.4, -2.3, 0)))
    rec.step("A stand with tapered sides", "The top has to slope, and the sides have to stay flat.")
    yield from rec.move(rec.mouse, 1.2)
    rec.step("Type the angle", "Each corner slides along its own edge, so no side bends. 20 is the real tilt.",
             ["0 - 9"])
    rec.run("iops.mesh_shear", "iOps Pie › Shear")
    yield from rec.wait(0.5)
    yield from rec.type("20", after=0.9)
    rec.step("Choose the side that stays", "Click a dot: that side keeps its height, and the top rises from it.",
             ["LMB"])
    yield from rec.move(handle(rec, (0, -1)), 1.0)
    yield from rec.wait(0.35)
    yield from rec.click(after=1.0)
    rec.step("Follow any wall", "A takes the direction from the face under the mouse, here the cut corner.", ["A"])
    yield from rec.move(rec.point((0.8, -0.55, 0.65)), 0.9)
    yield from rec.wait(0.3)
    yield from rec.key("A", after=0.8)
    rec.step("Tilt in steps", "Alt + Wheel turns by 5 degrees. A click on the near dot makes the top face that "
             "corner.", ["Alt + Wheel", "LMB"])
    yield from rec.wheel(4, alt=True, label="Alt + Wheel", every=0.28, after=0.5)
    yield from rec.move(handle(rec, (1, -1)), 0.9)
    yield from rec.wait(0.35)
    yield from rec.click(after=0.8)
    rec.step("Confirm", "The top now faces the cut corner, and every side is still one flat face.", ["Enter"])
    yield from rec.key("RET", "Enter", after=0.6)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(30, 2.2)
    yield from rec.wait(0.8)
