import math

import bmesh
import bpy
from align_between_two import call, panel_on, widget
from kit import BODY, LIFT, edit, hide_cursor, obj_from, prism
from mathutils import Matrix, Vector

META = {"op": "iops.z_mirror", "title": "Z Ops: clean up half, mirror it", "poster": 0.9}
H = 0.5                                     # plate thickness
HOLE, R, N = (0.8, 0.0), 0.42, 24
BUMPS = [0.0, 0.07, -0.05, 0.04, 0.09, -0.06, 0.02, -0.08, 0.05, 0.07, -0.04, 0.03, -0.07, 0.06, 0.0, -0.05, 0.08,
         -0.03, 0.05, -0.08, 0.06, 0.02, -0.06, 0.04]
WAVE = [0.0, 0.10, -0.10, 0.06, 0.15, -0.08, 0.10, -0.09, 0.0]         # the front edge, out of line
XS = [0.0, 0.16, 0.36, 0.6, 0.8, 0.98, 1.2, 1.36, 1.5]
Y = 0.85
FOOT = 2.15                                 # the slope goes from x = 1.5 at the top to here


def scene(rec):
    panel_on(rec)
    bm = bmesh.new()

    def loops(z, right):
        hole = [bm.verts.new((HOLE[0] + (R + BUMPS[i]) * math.cos(2 * math.pi * i / N),
                              HOLE[1] + (R + BUMPS[i]) * math.sin(2 * math.pi * i / N), z)) for i in range(N)]
        front = [bm.verts.new((x if x < 1.5 else right, -Y + w * (z > 0), z)) for x, w in zip(XS, WAVE)]
        back = [bm.verts.new((x, Y, z)) for x in (right, 0.8, 0.0)]
        return hole, front, back

    top, bottom = loops(H, 1.5), loops(0.0, FOOT)
    q, mid = N // 4, 4                      # hole point at the back, at the front; the front point below the hole
    for hole, front, back in (top, bottom):
        bm.faces.new([*front[mid:], back[0], back[1], hole[q], *reversed(hole[:q]), *reversed(hole[3 * q:])])
        bm.faces.new([*front[:mid + 1], *reversed(hole[q:3 * q + 1]), back[1], back[2]])
    for i in range(N):
        j = (i + 1) % N
        bm.faces.new((top[0][i], top[0][j], bottom[0][j], bottom[0][i]))
    a, b = top[1] + top[2], bottom[1] + bottom[2]
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    # a lug, loose in the same mesh, lies on the floor with its foot to the viewer
    c = [(-0.3, 0), (0.3, 0), (0.3, 0.1), (0.13, 0.16), (0.13, 0.36), (0.07, 0.43), (-0.07, 0.43), (-0.13, 0.36),
         (-0.13, 0.16), (-0.3, 0.1)]
    lug = bmesh.new()
    prism(c, -0.09, 0.09, bm=lug)
    lug.transform(Matrix.Translation((0.1, -1.75, 0.09)) @ Matrix.Rotation(math.radians(12), 4, "Z")
                  @ Matrix.Rotation(math.radians(-90), 4, "X"))
    me = bpy.data.meshes.new("tmp")
    lug.to_mesh(me)
    lug.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    edit(obj_from(bm, "Bracket", BODY, (0, 0, LIFT)), "EDGE")
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    rec.look((0.35, -0.35, 0.15), 5.9, 24, 36)


def mesh():
    return bmesh.from_edit_mesh(bpy.context.edit_object.data)


def choose(test, mode="EDGE"):
    bpy.ops.mesh.select_mode(type=mode)
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = mesh()
    for e in (bm.edges if mode == "EDGE" else bm.faces):
        if test(e):
            e.select_set(True)
    bmesh.update_edit_mesh(bpy.context.edit_object.data)
    bpy.ops.ed.undo_push(message="Select")


def hole_edge(e):
    a, b = (v.co for v in e.verts)
    return abs(a.z - b.z) < 1e-4 and all((Vector(v.co[:2]) - Vector(HOLE)).length < R + 0.12 for v in e.verts)


def click_face(rec, co, extend=False):
    yield from rec.move(rec.point(co), 0.6)
    yield from rec.wait(0.2)
    rec.mods["shift"] = extend
    yield from rec.click("Shift + LMB" if extend else "LMB", after=0.1)
    rec.mods["shift"] = False
    yield from rec.wait(0.3)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.9, 0)))
    rec.step("Half a bracket, still rough", "Line Up pulls a chain of edges straight. Its ends stay, the spacing keeps its "
             "proportions.", ["LMB", "Ctrl + LMB", "Line Up"])
    yield from rec.wait(0.9)
    for i, key in ((0, ""), (7, "ctrl")):                    # the first edge, then the path to the last one
        co = [(XS[i] + XS[i + 1]) / 2, -Y + (WAVE[i] + WAVE[i + 1]) / 2, H + LIFT]
        yield from rec.move(rec.point(co), 0.6)
        yield from rec.wait(0.2)
        if key:
            rec.mods[key] = True
        yield from rec.click("Ctrl + LMB" if key else "LMB", after=0.1)
        rec.mods["ctrl"] = False
        yield from rec.wait(0.2)
    call(rec, "z_line_up_edges", "Search › Line Up")
    yield from rec.wait(1.0)
    rec.step("Equalize makes circles", "On a closed chain the points go onto a circle, evenly spaced. Both rims at once.",
             ["Equalize"])
    yield from rec.move(rec.point((HOLE[0] + R, HOLE[1], H + LIFT)), 0.7)
    choose(hole_edge)
    yield from rec.wait(0.5)
    call(rec, "z_eq_edges", "Search › Equalize")
    yield from rec.wait(1.1)

    rec.step("Put On", "Select the foot of a loose part, then the face it belongs on.", ["LMB", "Shift + LMB"])
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from click_face(rec, (0.1, -1.75, 0.09 + LIFT))
    yield from click_face(rec, ((1.5 + FOOT) / 2, 0.1, H / 2 + LIFT), extend=True)
    call(rec, "z_put_on", "Search › Put On")
    yield from rec.wait(1.2)
    yield from rec.move(widget(rec, 90, 24), 0.6)
    yield from rec.click(after=0.4)
    rec.step("Turn angle", "Spins the part on its new place.", ["Turn angle"])
    yield from rec.move(widget(rec, 350, 92), 0.5)
    yield from rec.click(after=0.2)
    names = {"9": "NINE", "0": "ZERO"}
    for ch in "90":                                         # a number field wants characters, not only keys
        rec.chip(ch)
        xy = {"x": int(rec.region.x + rec.mouse[0]), "y": int(rec.region.y + rec.mouse[1])}
        rec.win.event_simulate(type=names[ch], value="PRESS", unicode=ch, **xy)
        yield
        rec.win.event_simulate(type=names[ch], value="RELEASE", **xy)
        yield from rec.wait(0.2)
    yield from rec.key("RET", "Enter", after=0.9)
    yield from rec.orbit(-52, 1.0)
    rec.step("Mirror", "Select the cut face. The half is copied across it and welded, the face in between is gone.",
             ["Mirror"])
    yield from click_face(rec, (0, 0, H / 2 + LIFT))
    call(rec, "z_mirror", "Search › Mirror")
    yield from rec.wait(1.0)
    panel_on(rec, False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(30, 2.0)
    yield from rec.wait(0.8)
