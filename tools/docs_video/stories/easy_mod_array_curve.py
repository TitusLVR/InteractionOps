import bpy
from align_between_two import panel_on, select
from kit import LIFT, STEEL, box, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.modifier_easy_array_curve", "title": "Easy Mod: Array Curve", "poster": 0.55}
WOOD = (0.55, 0.38, 0.24, 1)
STEP = 0.36                             # one section of track: a sleeper and two bits of rail
START, MID, END = (-2.0, -0.9), (0.0, 0.1), (1.3, 1.1)
NEW_END = (2.3, -0.5)


def paint(ob, *colors):
    """Viewport materials: the parts of an array keep their colors, an object color would cover it all."""
    for c in colors:
        name = "{:.2f} {:.2f} {:.2f}".format(*c)
        ma = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        ma.diffuse_color = c
        ma.metallic, ma.roughness = 0.0, 0.5
        ob.data.materials.append(ma)


def scene(rec):
    bm = box(0.08, 0.28, -0.42, 0.42, 0, 0.07)
    for y in (-0.27, 0.27):
        for w, lo, hi in ((0.06, 0.07, 0.09), (0.018, 0.09, 0.15), (0.035, 0.15, 0.185)):
            # rails are cut in four along X, so that they can bend; the ends stay open and get welded
            xs = [STEP * i / 4 for i in range(5)]
            rows = [[bm.verts.new((x, y + sy, z)) for sy, z in ((-w, lo), (w, lo), (w, hi), (-w, hi))] for x in xs]
            for a, b in zip(rows, rows[1:]):
                for i in range(4):
                    bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    track = obj_from(bm, "Track", STEEL, (-1.4, 0.75, LIFT))
    paint(track, STEEL, WOOD)
    for f in track.data.polygons[:6]:
        f.material_index = 1
    rec.space.shading.color_type = "MATERIAL"

    cu = bpy.data.curves.new("Path", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "NONE"
    cu.resolution_u = 32
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(2)
    for p, co, h in zip(sp.bezier_points, (START, MID, END), ((0.9, -0.15), (0.6, 0.45), (0.9, 0.0))):
        p.handle_left_type = p.handle_right_type = "ALIGNED"
        co, h = Vector((*co, 0)), Vector((*h, 0))
        p.co, p.handle_left, p.handle_right = co, co - h, co + h
    path = bpy.data.objects.new("Path", cu)
    path.location.z = LIFT
    bpy.context.collection.objects.link(path)
    bpy.ops.object.select_all(action="DESELECT")
    path.select_set(True)
    track.select_set(True)
    bpy.context.view_layer.objects.active = track
    hide_cursor()
    rec.look((0.2, 0.05, 0.1), 7.0, -10, 38)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.6, 0)))
    rec.step("One section and a path", "Select the mesh and the curve, in any order.")
    yield from rec.wait(1.5)
    rec.step("One click", "The section moves to the start of the curve. Array and Curve modifiers are added and "
             "connected, and the joints are merged.")
    rec.run("iops.modifier_easy_array_curve", "iOps Pie › Easy Array Curve")
    yield from rec.wait(1.9)
    rec.step("Find the path again", "The curve is buried in the track. Select only the track and run it again: now it "
             "picks the curve.", ["LMB"])
    yield from select(rec, (START[0] + 0.5, START[1] - 0.3, 0.05), after=0.3)
    rec.run("iops.modifier_easy_array_curve", "iOps Pie › Easy Array Curve")
    yield from rec.wait(1.3)
    rec.step("Reshape it", "Move a point: sections are added or taken away, so that the track always fits the path.",
             ["Tab", "G"])
    yield from rec.key("TAB", "Tab", after=0.4)
    yield from rec.move(rec.point((*END, LIFT)), 0.7)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.3)
    yield from rec.key("G", after=0.2)
    yield from rec.key("Z", "Shift + Z", shift=True, after=0.2)
    yield from rec.move(rec.point((*NEW_END, LIFT)), 1.4)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.5)
    yield from rec.key("TAB", "Tab", after=0.3)
    bpy.ops.object.select_all(action="DESELECT")
    hide_cursor()
    yield from rec.orbit(-26, 2.2)
    yield from rec.wait(0.8)
