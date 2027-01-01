"""Small scene helpers shared by the stories. Models stand on the grid, never through it."""
import math

import bmesh
import bpy

LIFT = 0.02         # a hair above the floor grid, so that the two do not flicker
STEEL = (0.75, 0.77, 0.80, 1)
BODY = (0.42, 0.47, 0.54, 1)
DARK = (0.24, 0.29, 0.36, 1)


def obj_from(bm, name, color=BODY, location=(0, 0, 0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.color = color
    ob.location = location
    bpy.context.collection.objects.link(ob)
    return ob


def lathe(profile, segments):
    """Closed (r, z) profile turned around Z."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile]
             for a in (2 * math.pi * i / segments for i in range(segments))]
    n = len(profile)
    for i in range(segments):
        a, b = rings[i], rings[(i + 1) % segments]
        for j in range(n):
            bm.faces.new((a[j], b[j], b[(j + 1) % n], a[(j + 1) % n]))
    return bm


def prism(points, lo, hi, axis="Y", bm=None):
    """Outline pushed from `lo` to `hi`. axis Y: points are (x, z); axis Z: points are (x, y)."""
    bm = bm or bmesh.new()

    def co(p, h):
        return (p[0], h, p[1]) if axis == "Y" else (p[0], p[1], h)

    a = [bm.verts.new(co(p, lo)) for p in points]
    b = [bm.verts.new(co(p, hi)) for p in points]
    n = len(a)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(a)
    bm.faces.new(b)
    return bm


def box(x0, x1, y0, y1, z0, z1, bm=None):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, axis="Z", bm=bm)


def smooth(ob, angle=35):
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob],
                                   selected_editable_objects=[ob]):
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))


def activate(ob):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def edit(ob, mode="FACE", select=None):
    """Edit Mode on `ob`; `select(face)` picks the selected faces."""
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type=mode)
    bpy.ops.mesh.select_all(action="DESELECT")
    if select:
        bm = bmesh.from_edit_mesh(ob.data)
        for f in bm.faces:
            if select(f):
                f.select_set(True)
                bm.faces.active = f
        bmesh.update_edit_mesh(ob.data)


def hide_cursor():
    bpy.context.scene.cursor.location = (0, 0, -50)
