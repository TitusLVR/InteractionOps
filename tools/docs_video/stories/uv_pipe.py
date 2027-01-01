import math

import bmesh
import bpy
from kit import LIFT, edit, hide_cursor, obj_from
from mathutils import Vector
from visual_uv import checker

META = {"op": "iops.mesh_uv_pipe", "title": "UV Pipe", "poster": 0.95}
Z = 0.45 + LIFT


def sweep(path, profile, seg=16):
    """Rings of `seg` vertices along a flat path; `profile`: (index on the path, radius) pairs."""
    bm = bmesh.new()
    rings = []
    for k, (i, r) in enumerate(profile):
        c, t = path[i]
        side = Vector((-t.y, t.x, 0))
        rings.append([bm.verts.new(c + side * (r * math.cos(a)) + Vector((0, 0, r * math.sin(a))))
                      for a in (2 * math.pi * (j + 0.5) / seg for j in range(seg))])
    for a, b in zip(rings, rings[1:]):
        for j in range(seg):
            bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
    return bm, rings


def texture(ob, cells=14):
    mat = bpy.data.materials.new("Checker")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = checker(2048, cells)
    mat.node_tree.nodes.active = node
    ob.data.materials.append(mat)


def scene(rec):
    bpy.context.preferences.view.show_tooltips = False
    bpy.context.preferences.themes[0].view_3d.wire_edit = (0.16, 0.18, 0.21)      # the checker stays readable
    # an S bend: straight, arc, straight, arc, straight
    path, at, ang = [], Vector((-1.9, -0.8, 0)), 0.0

    def go(length, turn, n):
        nonlocal at, ang
        for _ in range(n):
            ang += turn / n / 2
            t = Vector((math.cos(ang), math.sin(ang), 0))
            at = at + t * (length / n)
            ang += turn / n / 2
            path.append((at.copy(), Vector((math.cos(ang), math.sin(ang), 0))))
    path.append((at.copy(), Vector((1, 0, 0))))
    go(0.12, 0, 1)
    go(0.9, 0, 3)
    go(1.1, math.pi / 2, 8)
    go(0.35, 0, 1)
    go(1.1, -math.pi / 2, 8)
    go(0.9, 0, 3)
    go(0.12, 0, 1)
    n = len(path) - 1
    r, f = 0.26, 0.42
    prof = [(0, 0.16), (0, r), (0, f), (1, f), (1, r)] + [(i, r) for i in range(2, n - 1)] + [(n - 1, r), (n - 1, f), (n, f), (n, r), (n, 0.16)]
    bm, rings = sweep(path, prof)
    rec.loops = {i: (rings[k][3].co + rings[k][4].co) / 2 + Vector((0, 0, Z)) for k, (i, _r) in enumerate(prof)
                 if 2 <= i < n - 1}
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    uv = bm.loops.layers.uv.new("UVMap")
    for fa in bm.faces:
        for lp in fa.loops:
            lp[uv].uv = (lp.vert.co.x * 0.25 + 0.5, lp.vert.co.y * 0.25 + 0.5)
    ob = obj_from(bm, "Pipe", (1, 1, 1, 1), (0, 0, Z))
    texture(ob)
    rec.space.shading.color_type = "TEXTURE"
    edit(ob, "FACE")
    hide_cursor()
    rec.space.overlay.show_object_origins = False
    rec.look((0.68, -0.48, 0.1), 6.0, 15, 40)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.8, 0)))
    rec.step("Projected from above", "This pipe got its UVs from the top view. The squares smear down the sides and "
             "turn askew in the bends.")
    yield from rec.wait(1.5)
    rec.step("One run", "The wall, the flanges and the end rings become straight islands of one density. "
             "The orange line is the wall's seam.")
    rec.run("iops.mesh_uv_pipe", "iOps Pie › UV Pipe")
    yield from rec.wait(1.7)
    rec.step("T: hide the seam", "T moves the lengthwise seam. Here it goes to the bottom of the pipe.", ["T"])
    yield from rec.wait(0.3)
    yield from rec.key("T", after=1.3)
    rec.step("Click a ring seam", "Point at a loop around the pipe and click. Each straight part becomes an island "
             "of its own.", ["LMB"])
    for i in (4, 21):
        yield from rec.move(rec.point(rec.loops[i]), 0.8)
        yield from rec.wait(0.45)
        yield from rec.click(after=0.7)
    rec.step("W: turn the pattern", "The stripes go around the pipe instead of along it.", ["W"])
    yield from rec.wait(0.2)
    yield from rec.key("W", after=1.4)
    rec.step("Even on every side", "Finish with Space. The borders of the islands are marked as seams too.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.5)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(35, 2.0, 1.05)
    yield from rec.wait(0.8)
