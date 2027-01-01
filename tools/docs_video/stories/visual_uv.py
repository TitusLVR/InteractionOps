import math

import bmesh
import bpy
import numpy as np
from kit import LIFT, edit, hide_cursor, obj_from, prism
from mathutils import Matrix, Vector

META = {"op": "iops.mesh_visual_uv", "title": "Visual UV", "poster": 0.85}
W = 1.35                        # half width of the console
# side outline (y, z): foot of the front, its top, top of the slope, back
FRONT, SLOPE, TOP = ((-1.0, 0.0), (-1.0, 0.7)), ((-1.0, 0.7), (-0.15, 1.45)), ((-0.15, 1.45), (0.9, 1.45))
SCALE = 0.42                    # UV units per meter
# island: (size of the pattern, turn in degrees, offset)
LAYOUT = {"front": (0.45, 25, (0.2, 0.3)), "slope": (1.9, 90, (0.5, 0.5)), "top": (1.9, -20, (0.3, 0.7))}


def checker(size=1024, cells=8):
    """Squares with an arrow each, and two orange stripes: turn, size and seams are easy to read."""
    y, x = np.mgrid[0:size, 0:size] * cells / size
    i, j = x.astype(int), y.astype(int)
    u, v = x - i - 0.5, y - j - 0.5
    light = (i + j) % 2 == 1
    px = np.where(light[..., None], (0.56, 0.60, 0.66), (0.30, 0.34, 0.41))
    px[i % 4 == 1] = np.where(light[i % 4 == 1][:, None], (0.90, 0.50, 0.12), (0.72, 0.36, 0.06))
    arrow = ((np.abs(u) < 0.25 - v) & (v > -0.02)) | ((np.abs(u) < 0.07) & (v > -0.25) & (v < 0.1))
    px[arrow] *= 0.62
    img = bpy.data.images.new("Checker", size, size)
    img.pixels.foreach_set(np.dstack((px, np.ones((size, size)))).astype(np.float32).ravel())
    img.update()
    return img


def scene(rec):
    bm = bmesh.new()
    pts = [FRONT[0], FRONT[1], SLOPE[1], TOP[1], (0.9, 0.0)]
    a, b = ([bm.verts.new((x, y, z)) for y, z in pts] for x in (-W, W))
    for i in range(5):
        bm.faces.new((a[i], a[(i + 1) % 5], b[(i + 1) % 5], b[i]))
    bm.faces.new(a)
    bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        name = "front" if n.y < -0.9 else "top" if n.z > 0.9 else "slope" if n.z > 0.3 else None
        up = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((0, 1, 0))
        u = up.cross(n).normalized()
        v = n.cross(u)
        k, turn, off = LAYOUT.get(name, (1.0, 0, (0.5, 0.5)))
        c = f.calc_center_median()
        m = Matrix.Rotation(math.radians(turn), 2)
        for lp in f.loops:
            d = lp.vert.co - c
            lp[uv].uv = m @ Vector((d.dot(u), d.dot(v))) * SCALE / k + Vector(off)
    ob = obj_from(bm, "Console", (1, 1, 1, 1), (0, 0, LIFT))
    img = checker()
    mat = bpy.data.materials.new("Checker")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node
    ob.data.materials.append(mat)
    rec.space.shading.color_type = "TEXTURE"
    edit(ob, "FACE", lambda f: 0.3 < f.normal.z < 0.9 and f.normal.y < 0)
    hide_cursor()
    rec.look((0.6, 0, 0.65), 7.4, 24, 30)


def on(seg, x, t):
    (y0, z0), (y1, z1) = seg
    return (x, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t + LIFT)


def stitch(rec, island, edge):
    """Click the island, then its edge: E puts it onto the neighbor across that edge."""
    yield from rec.move(rec.point(island), 0.6)
    yield from rec.wait(0.15)
    yield from rec.click(after=0.35)
    yield from rec.key("E", after=0.3)
    yield from rec.move(rec.point(edge), 0.6)
    yield from rec.wait(0.25)
    yield from rec.click(after=0.1)
    x, y = rec.mouse
    yield from rec.move((x - 25, y + 6), 0.4)
    yield from rec.wait(0.6)
    yield from rec.click(after=0.2)
    yield from rec.rmb(after=0.3)


def play(rec):
    rec.mouse = list(rec.point((1.6, -1.6, 0)))
    rec.step("UVs on the model", "Three islands with different sizes and directions. Edit them here, without the UV editor.")
    yield from rec.wait(1.0)
    rec.run("iops.mesh_visual_uv", "Ctrl + Alt + U")
    yield from rec.wait(0.7)
    rec.step("Rotate", "R turns the texture around the island center. Ctrl snaps the angle.", ["R", "Ctrl"])
    yield from rec.move(rec.point(on(SLOPE, 0.8, 0.5)), 0.7)
    yield from rec.key("R", after=0.3)
    c = Vector(rec.point(on(SLOPE, 0, 0.5)))
    d = Vector(rec.mouse) - c
    yield from rec.move(lambda k: tuple(c + Matrix.Rotation(math.radians(55 * k), 2) @ d), 1.0)
    rec.mods["ctrl"] = True
    rec.chip("Ctrl", 35)
    yield from rec.move(lambda k: tuple(c + Matrix.Rotation(math.radians(55 + 20 * k), 2) @ d), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.4)
    rec.mods["ctrl"] = False
    rec.step("Stitch the front", "Click an island, press E and pick an edge. The island takes the size and the "
             "direction of its neighbor.", ["E", "LMB"])
    yield from stitch(rec, on(FRONT, 0.5, 0.45), on(FRONT, -1.0, 1.0))
    rec.step("Stitch the top", "The same over the next edge.", ["E", "LMB"])
    yield from stitch(rec, on(TOP, 0.5, 0.6), on(TOP, -1.0, 0.0))
    rec.step("One pattern over three faces", "Size, direction and squares run on across both edges.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.3)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(25, 1.8)
    yield from rec.wait(0.8)
