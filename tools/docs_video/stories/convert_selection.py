import math

import bmesh
import bpy
from kit import BODY, LIFT, edit, hide_cursor, lathe, obj_from

META = {"op": "iops.mesh_to_faces", "title": "Convert Selection", "poster": 0.5}
SEG = 32
R = 0.95
ROWS = [0.35, 0.6, 0.85, 1.1, 1.35, 1.6]
LOOP = 2


def scene(rec):
    bm = lathe([(0, 0), (1.2, 0), (1.2, 0.14), (R, 0.2), *((R, z) for z in ROWS), (0.72, 1.85), (0.42, 1.92),
                (0.42, 2.12), (0.52, 2.12), (0.52, 2.22), (0, 2.22)], SEG)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    edit(obj_from(bm, "Canister", BODY, (0, 0, LIFT)), "EDGE")
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    bpy.context.preferences.themes[0].view_3d.edge_width = 3
    rec.area.spaces.active.overlay.show_stats = True
    rec.look((0.0, 0, 0.9), 6.3, 0, 20)


def at(seg, z):
    a = math.radians(-90) + 2 * math.pi * seg / SEG
    return (R * math.cos(a), R * math.sin(a), z + LIFT)


def play(rec):
    rec.mouse = list(rec.point((1.0, -1.6, 0)))
    rec.step("An edge loop", "You want the faces along it. Blender's own face mode, key 3, drops it: no face is complete.",
             ["Alt + LMB", "3"])
    yield from rec.move(rec.point(at(0.5, ROWS[LOOP])), 0.8)
    yield from rec.wait(0.2)
    rec.mods["alt"] = True
    yield from rec.click("Alt + LMB", after=0.1)
    rec.mods["alt"] = False
    yield from rec.wait(0.7)
    yield from rec.key("THREE", "3", after=0.9)
    yield from rec.key("Z", "Ctrl + Z", ctrl=True, after=0.6)
    rec.step("To Faces", "Takes every face that touches the selection, a band on both sides of the loop.", ["Alt + F3"])
    yield from rec.key("F3", "Alt + F3", alt=True, after=1.2)
    rec.step("Use it", "For example, raise the band to a rib.", ["Alt + E"])
    rec.chip("Alt + E › Extrude Faces Along Normals", 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.mesh.extrude_region_shrink_fatten("INVOKE_DEFAULT")
    yield from rec.wait(0.2)
    yield from rec.move((rec.mouse[0], rec.mouse[1] + 22), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.7)
    rec.step("To Edges, To Vertices", "Going down keeps everything: all edges of the band, then all its points.",
             ["Alt + F2", "Alt + F1"])
    yield from rec.key("F2", "Alt + F2", alt=True, after=1.0)
    yield from rec.key("F1", "Alt + F1", alt=True, after=1.1)
    yield from rec.orbit(-25, 1.8)
    yield from rec.wait(0.7)
