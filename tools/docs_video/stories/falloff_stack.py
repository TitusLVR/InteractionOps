import bmesh
import bpy
from kit import BODY, LIFT, edit, hide_cursor, obj_from, smooth

META = {"op": "iops.mesh_falloff_move", "title": "Falloff: fields that stack", "poster": 0.8}
HALF, N, H = 1.6, 32, 0.25


def scene(rec):
    bm = bmesh.new()
    top = [[bm.verts.new((-HALF + 2 * HALF * i / N, -HALF + 2 * HALF * j / N, H)) for j in range(N + 1)]
           for i in range(N + 1)]
    for i in range(N):
        for j in range(N):
            bm.faces.new((top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]))
    rim = [top[i][0] for i in range(N)] + [top[N][j] for j in range(N)] \
        + [top[i][N] for i in range(N, 0, -1)] + [top[0][j] for j in range(N, 0, -1)]
    low = [bm.verts.new((v.co.x, v.co.y, 0)) for v in rim]
    n = len(rim)
    for i in range(n):
        bm.faces.new((rim[i], low[i], low[(i + 1) % n], rim[(i + 1) % n]))
    bm.faces.new(low)
    ob = obj_from(bm, "Panel", BODY, (0, 0, LIFT))
    smooth(ob)
    edit(ob, "EDGE")
    bm = bmesh.from_edit_mesh(ob.data)
    for v in bm.verts:
        v.hide = v.co.z < 0.01
    for seq in (bm.edges, bm.faces):
        for x in seq:
            x.hide = any(v.hide for v in x.verts)
    bmesh.update_edit_mesh(ob.data)
    hide_cursor()
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.wm.tool_set_by_id(name="iops.falloff_tool", space_type="VIEW_3D")
    rec.look((0.25, 0, 0.3), 7.2, 28, 34)


def add(rec, blend=None):
    rec.chip("Falloff Pie › Add Field › Radial", 40)
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.iops.mesh_falloff_field_add(type="RADIAL")
    f = bpy.context.scene.IOPS.falloff.fields[-1]
    return f


def pull(rec, f, radius):
    """Drag the End handle of field `f`; with Ctrl it snaps to a vertex of the panel."""
    yield from rec.move(rec.point(f.end), 0.7)
    yield from rec.wait(0.15)
    yield from rec.press("LMB drag")
    rec.mods["ctrl"] = True
    rec.send("LEFT_CTRL", "PRESS")
    rec.chip("Ctrl", 40)
    yield
    d = f.end - f.start
    yield from rec.move(rec.point(f.start + d.normalized() * radius), 0.9)
    yield from rec.wait(0.2)
    yield from rec.release()
    rec.mods["ctrl"] = False
    rec.send("LEFT_CTRL", "RELEASE")
    yield from rec.wait(0.5)


def play(rec):
    rec.mouse = list(rec.point((1.2, -2.2, 0)))
    rec.step("A round field", "A radial field weighs the vertices by their distance to its center.", ["Add Field"])
    yield from rec.wait(0.6)
    f = add(rec)
    yield from rec.wait(0.7)
    rec.step("Set its size", "Drag the End handle, and hold Ctrl to snap it to a vertex. The colors show the weight.", ["LMB drag", "Ctrl"])
    yield from pull(rec, f, 1.3)
    rec.step("Take a second one away", "Another radial field with Blend set to Subtract leaves only a ring.",
             ["Add Field", "Subtract"])
    f = add(rec)
    yield from rec.wait(0.7)
    f.blend = "SUBTRACT"
    rec.chip("Falloff Pie › Blend › Subtract", 40)
    yield from rec.wait(0.6)
    yield from pull(rec, f, 0.7)
    rec.step("Lift the ring", "Move along Z raises the vertices by their weight.", ["G", "Z"])
    yield from rec.move(rec.point((1.0, -0.8, H)), 0.6)
    yield from rec.key("G", after=0.2)
    yield from rec.key("Z", after=0.2)
    yield from rec.type("1.2", after=0.6)
    rec.step("Try another curve", "The brackets switch the falloff curve while the move is live.", ["]"])
    yield from rec.key("RIGHT_BRACKET", "]", after=1.2)
    yield from rec.click(after=0.5)
    rec.step("A ring from a flat panel", "No extra loops were cut: two fields made the shape.")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    yield from rec.orbit(50, 2.2)
    yield from rec.wait(0.7)
